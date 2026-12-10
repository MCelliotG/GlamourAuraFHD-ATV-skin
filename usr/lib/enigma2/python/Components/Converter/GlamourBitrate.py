#GlamourBitrate converter (Python 3) - FINAL DAB/media/OpenATV 7.6 compatible
#Modded and recoded by MCelliotG for use in Glamour skins or standalone
#If you use this Converter for other skins and rename it, please keep the lines above adding your credits below

import os
import re
import shutil
from Components.Converter.Converter import Converter
from enigma import eTimer, iServiceInformation, eConsoleAppContainer, iPlayableService, eServiceReference
from Components.Element import cached

BITRATE_BINARY_PATH = 'bitrate'
binaryfound = shutil.which(BITRATE_BINARY_PATH) is not None

class _Reaper(object):
	"""eConsoleAppContainer.kill() does not collect the killed process: it stayed as a zombie of enigma2."""

	def __init__(self):
		self.pids = {}
		self.timer = None

	def add(self, pid):
		self.pids[pid] = 0
		if self.timer is None:
			self.timer = eTimer()
			self.timer.callback.append(self.reap)
		self.timer.start(200, True)

	def reap(self):
		for pid in list(self.pids):
			try:
				done = os.waitpid(pid, os.WNOHANG)[0]
			except Exception:  # already collected / not our child
				done = pid
			self.pids[pid] += 1
			if done or self.pids[pid] > 50:
				del self.pids[pid]
		if self.pids:
			self.timer.start(200, True)


_reaper = _Reaper()


def killContainer(container):
	"""kills the program of an eConsoleAppContainer and collects it (no zombie)"""
	pid = -1
	try:
		pid = container.getPID()
	except Exception:
		pass
	try:
		container.kill()
	except Exception:
		pass
	if pid and pid > 0:
		_reaper.add(pid)


FIELDS = ("vmin", "vmax", "vavg", "vcur", "amin", "amax", "aavg", "acur")


def sanitize(value):
	return value if value <= 999999 else 0


class BitrateMonitor(object):
	"""One measurement shared by every GlamourBitrate widget.
	DVB: one "bitrate" process for the playing service, started only while a widget is visible.
	DAB / media: the values of the service, read once per second while a widget is visible."""

	def __init__(self):
		self.clients = []
		self.source = None
		self.mode = "unknown"
		self.cmd = None
		self.running = False
		self.mediaTotal = 0
		self.values = dict.fromkeys(FIELDS, 0)
		self.container = eConsoleAppContainer()
		self.container.dataAvail.append(self.processOutput)
		self.container.appClosed.append(self.processClosed)
		self.timer = eTimer()
		self.timer.callback.append(self.tick)

	# ---- widgets
	def connect(self, client):
		if client not in self.clients:
			self.clients.append(client)
		self.source = client.source
		self.update()

	def disconnect(self, client):
		if client in self.clients:
			self.clients.remove(client)
		if not self.clients:
			self.stop()

	def notify(self):
		for client in tuple(self.clients):
			client.valuesChanged()

	# ---- measurement
	def clear(self):
		self.values = dict.fromkeys(FIELDS, 0)
		self.mediaTotal = 0

	def stop(self):
		self.timer.stop()
		self.killProcess()
		self.mode = "unknown"
		self.clear()

	def killProcess(self):
		if self.running:
			killContainer(self.container)
		self.running = False
		self.cmd = None

	def serviceEnded(self):
		self.killProcess()
		self.mode = "unknown"
		self.clear()
		self.notify()

	def update(self):
		"""(re)starts the measurement for the playing service; nothing is restarted when it is already running"""
		if not self.clients:
			return
		mode = getServiceMode(self.source)
		if mode != self.mode:
			self.killProcess()
			self.clear()
			self.mode = mode
		if mode == "dab":
			self.readDAB()
		elif mode == "media":
			self.readMedia()
		elif mode == "dvb" and binaryfound:
			self.startProcess()
		self.notify()
		if mode in ("dab", "media") or (mode == "dvb" and binaryfound and not self.running):
			self.timer.start(1000, True)
		else:
			self.timer.stop()

	def tick(self):
		self.update()

	def startProcess(self):
		service = getattr(self.source, 'service', None)
		if service is None:
			self.killProcess()
			self.clear()
			return
		info = service.info()
		vpid = info.getInfo(iServiceInformation.sVideoPID)
		apid = info.getInfo(iServiceInformation.sAudioPID)
		if vpid <= 0 and apid <= 0:
			self.killProcess()
			self.clear()
			return
		adapter, demux = 0, 0
		try:
			streamdata = service.stream().getStreamingData()
			adapter = streamdata.get('adapter', 0)
			demux = streamdata.get('demux', 0)
		except Exception:
			pass
		cmd = f"{BITRATE_BINARY_PATH} {adapter} {demux} {vpid} {apid}"
		if self.running and cmd == self.cmd:
			return
		self.killProcess()
		self.clear()
		if self.container.execute(cmd) == 0:
			self.running = True
			self.cmd = cmd

	def processClosed(self, retval):
		self.running = False
		self.cmd = None
		if self.clients and self.mode == "dvb":
			self.timer.start(1000, True)  # started again (it ended or the PIDs were not ready)

	def processOutput(self, data):
		# A killed bitrate process can still deliver buffered output: DVB output never overwrites DAB/media values.
		if self.mode != "dvb" or not self.running:
			return
		try:
			lines = data.decode('utf-8', 'ignore').strip().split("\n")
			if len(lines) >= 2:
				vdata = [int(x) if x.isdigit() else 0 for x in lines[0].split()]
				adata = [int(x) if x.isdigit() else 0 for x in lines[1].split()]
				v = (vdata + [0, 0, 0, 0])[:4]
				a = (adata + [0, 0, 0, 0])[:4]
				values = dict(zip(FIELDS, [sanitize(x) for x in v + a]))
				if values != self.values:
					self.values = values
					self.notify()
		except Exception as e:
			print(f"[GlamourBitrate] Error processing bitrate output: {e}")
			self.clear()
			self.notify()

	def readDAB(self):
		"""the bitrate of the selected DAB audio component in kbit/s"""
		value = 0
		service = getattr(self.source, 'service', None)
		if service is not None:
			try:
				# sTransferBPS is the total DAB ensemble throughput, not the bitrate of the selected service.
				tagBitrate = service.info().getInfoString(iServiceInformation.sTagBitrate)
				match = re.search(r"(\d+(?:\.\d+)?)", tagBitrate or "")
				if match:
					value = sanitize(int(round(float(match.group(1)))))
			except Exception:
				pass
		self.clear()
		if value > 0:
			# DAB exposes the service bitrate, not DVB-style statistics: min/max/avg show the same value.
			for k in ("acur", "amin", "amax", "aavg"):
				self.values[k] = value

	def readMedia(self):
		value, hasVideo, isTotal = getMediaBitrate(self.source)
		self.clear()
		self.mediaTotal = value if isTotal and value > 0 else 0
		if isTotal:
			pass  # one container value: not reported as audio or video
		elif hasVideo:
			for k in ("vmin", "vmax", "vavg", "vcur"):
				self.values[k] = value
		else:
			for k in ("acur", "amin", "amax", "aavg"):
				self.values[k] = value


def getServiceMode(source):
	service = getattr(source, 'service', None)
	if service is None:
		return "unknown"
	try:
		serviceRef = service.info().getInfoString(iServiceInformation.sServiceref)
		if not serviceRef:
			return "unknown"
		serviceType = eServiceReference(serviceRef).type
		dabType = getattr(eServiceReference, "idServiceDAB", None)
		if dabType is not None and serviceType == dabType:
			return "dab"
		dvbTypes = (eServiceReference.idDVB, getattr(eServiceReference, "idDVBScrambled", eServiceReference.idDVB + 0x100))
		if serviceType in dvbTypes:
			return "dvb"
		return "media"
	except Exception:
		return "unknown"


def getMediaBitrate(source):
	"""Return (bitrate, has_video, is_total_media_bitrate)."""
	service = getattr(source, 'service', None)
	if service is None:
		return 0, False, False
	try:
		serviceInfo = service.info()
		serviceRef = serviceInfo.getInfoString(iServiceInformation.sServiceref)
		path = eServiceReference(serviceRef or "").getPath()
		hasVideo = False
		try:
			hasVideo = serviceInfo.getInfo(iServiceInformation.sVideoWidth) > 0 and serviceInfo.getInfo(iServiceInformation.sVideoHeight) > 0
		except Exception:
			pass
		if not hasVideo and path:
			hasVideo = os.path.splitext(path.split("?")[0].lower())[1] in (".mp4", ".mkv", ".ts", ".mts", ".m2ts", ".avi", ".mov", ".m4v", ".webm", ".wmv")
		# GStreamer reports GST_TAG_BITRATE in bit/s for eServiceMP3.
		bitrate = serviceInfo.getInfo(iServiceInformation.sTagBitrate)
		if bitrate > 0:
			# For a video container this is one aggregate value, not a separate audio or video bitrate.
			return sanitize(int(round(bitrate / 1000.0))), hasVideo, hasVideo
		if "://" in (path or "") and not hasVideo:
			# ServiceApp (exteplayer3/gstplayer) reports no bitrate tag: the value the radio's server announces
			kbps = streamBitrate(serviceInfo, path)
			if kbps > 0:
				return sanitize(kbps), False, False
		# Local files do not always carry a bitrate tag: their average container bitrate as a last resort.
		if not path or "://" in path or not os.path.isfile(path):
			return 0, hasVideo, False
		seek = service.seek()
		length = seek and seek.getLength()
		if length and length[0] == 0 and length[1] > 0:
			seconds = length[1] / 90000.0
			return sanitize(int(round(os.path.getsize(path) * 8 / seconds / 1000.0))), hasVideo, hasVideo
	except Exception as e:
		print(f"[GlamourBitrate] Error getting media bitrate: {e}")
	return 0, False, False


def streamBitrate(serviceInfo, url):
	"""kbit/s of an internet radio without a numeric bitrate tag: a textual tag, else the ICY/Icecast headers"""
	try:
		match = re.search(r"(\d+(?:\.\d+)?)", serviceInfo.getInfoString(iServiceInformation.sTagBitrate) or "")
		if match:
			value = float(match.group(1))
			return int(round(value / 1000.0 if value > 2000 else value))
	except Exception:
		pass
	if url.split("?")[0].lower().endswith((".m3u8", ".mpd")):
		return 0  # HLS/DASH: no ICY headers
	try:
		from Components.Converter.GlamourBase import icyBitrate
		return icyBitrate(url)
	except Exception:
		return 0


monitor = None


def getMonitor():
	global monitor
	if monitor is None:
		monitor = BitrateMonitor()
	return monitor


class GlamourBitrate(Converter, object):
	VIDEOBITRATE = -1
	AUDIOBITRATE = 0
	VCUR = 1
	VMIN = 2
	VMAX = 3
	VAVG = 4
	ACUR = 5
	AMIN = 6
	AMAX = 7
	AAVG = 8
	ALL = 9

	def __init__(self, type):
		Converter.__init__(self, type)
		self.type = type
		self.active = False

	def doSuspend(self, suspended):
		# the measurement runs only while a bitrate widget is shown
		self.active = not suspended
		if suspended:
			getMonitor().disconnect(self)
		else:
			getMonitor().connect(self)

	def destroy(self):
		if monitor is not None:
			monitor.disconnect(self)
		Converter.destroy(self)

	def valuesChanged(self):
		Converter.changed(self, (self.CHANGED_POLL,))

	@cached
	def getText(self):
		m = getMonitor()
		mode = m.mode if self.active else getServiceMode(self.source)
		v = m.values
		showNA = mode == "media"
		display = lambda value: "N/A" if showNA and value <= 0 else str(value)
		rate = lambda label, value: f"{label}:{value}" if value == "N/A" else f"{label}:{value} Kbit/s"
		vcur, vmin, vmax, vavg = display(v["vcur"]), display(v["vmin"]), display(v["vmax"]), display(v["vavg"])
		acur, amin, amax, aavg = display(v["acur"]), display(v["amin"]), display(v["amax"]), display(v["aavg"])
		if mode == "media" and m.mediaTotal > 0:
			return f"Bitrate: {m.mediaTotal} Kbit/s"
		if not binaryfound and mode != "dab" and mode != "media":
			return "N/A"
		if self.type == "VIDEOBITRATE":
			if showNA and v["vcur"] <= 0:
				return "Video: N/A"
			return f"Video: Cur:{vcur} Min:{vmin} Max:{vmax} Avg:{vavg}"
		elif self.type == "AUDIOBITRATE":
			if showNA and v["acur"] <= 0:
				return "Audio: N/A"
			return f"Audio: Cur:{acur} Min:{amin} Max:{amax} Avg:{aavg}"
		elif self.type == "VCUR":
			return rate("Cur", vcur)
		elif self.type == "VMIN":
			return rate("Min", vmin)
		elif self.type == "VMAX":
			return rate("Max", vmax)
		elif self.type == "VAVG":
			return rate("Avg", vavg)
		elif self.type == "ACUR":
			return rate("Cur", acur)
		elif self.type == "AMIN":
			return rate("Min", amin)
		elif self.type == "AMAX":
			return rate("Max", amax)
		elif self.type == "AAVG":
			return rate("Avg", aavg)
		elif self.type == "ALL":
			if showNA and v["vcur"] <= 0 and v["acur"] <= 0:
				return "Video: N/A\nAudio: N/A"
			return f"Video: Cur:{vcur} Min:{vmin} Max:{vmax} Avg:{vavg}\nAudio: Cur:{acur} Min:{amin} Max:{amax} Avg:{aavg}"
		values = {
			"%VCUR": vcur, "%VMIN": vmin, "%VMAX": vmax, "%VAVG": vavg,
			"%ACUR": acur, "%AMIN": amin, "%AMAX": amax, "%AAVG": aavg
		}
		text = self.type
		for key, value in values.items():
			text = text.replace(key, value)
		if showNA:
			text = re.sub(r"N/A\s*(?:kbit/s|kb/s)", "N/A", text, flags=re.IGNORECASE)
		return text

	text = property(getText)

	def changed(self, what):
		if what[0] == self.CHANGED_SPECIFIC:
			if self.active:
				m = getMonitor()
				m.source = self.source
				if what[1] in (iPlayableService.evStart, iPlayableService.evUpdatedInfo):
					m.update()  # every widget forwards the event: the monitor restarts nothing that already runs
				elif what[1] == iPlayableService.evEnd:
					m.serviceEnded()
			Converter.changed(self, what)
		elif what[0] == self.CHANGED_POLL:
			Converter.changed(self, what)
		else:
			Converter.changed(self, what)
