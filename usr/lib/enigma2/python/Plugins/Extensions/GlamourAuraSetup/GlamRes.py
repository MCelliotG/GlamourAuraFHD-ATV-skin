# -*- coding: utf-8 -*-
# The skin in another resolution, for GlamBuild.py (outside enigma2) and, without Pillow, for the plugin's screens:
#   FHD    the installed skin itself
#   HD     made here from the FHD one: XMLs and pictures at two thirds
#   WQHD   a package of its own, from a file on the receiver or from GitHub, unpacked next to the FHD skin
# Everything is made in <folder>.new and put in place only when it is complete. The space is checked before each step.
import glob
import json
import os
import re
import shutil

import GlamSkinMaker
from GlamSkinMaker import RESOLUTIONS

ENGINE = 1  # one higher when the scaling changes: HD is made again
INFO = "glamres.json"
MB = 1024 * 1024
MARGIN = 20 * MB  # stays free where the skins are
PACKAGE = "enigma2-plugin-skins-glamouraurawqhd"
TEST_PACKAGE = PACKAGE + "-test"
RELEASE = os.environ.get("GLAM_RELEASE", "https://github.com/MCelliotG/GlamourAuraFHD-ATV-skin/releases/download/wqhd/")
RELEASE_INFO = "glamouraura-wqhd.json"  # {"version", "file", "size", "installed", "sha256"}
PLACES = os.environ.get("GLAM_PLACES", "/tmp:/media/hdd:/media/usb").split(":")
DOWNLOAD = "glamouraura-wqhd.download"
SIZES = {"download": 25 * MB, "wqhd": 34 * MB}  # when neither a file nor GitHub has said it yet


def path(*parts):
	return os.path.join(GlamSkinMaker.ENIGMA, *parts)


# ---------------- space ----------------
def folderSize(folder):
	"""what a folder takes on the disk"""
	total = 0
	for root, dirs, files in os.walk(folder):
		for f in files:
			try:
				total += (os.lstat(os.path.join(root, f)).st_size + 4095) // 4096 * 4096
			except OSError:
				pass
	return total


def free(place=None):
	st = os.statvfs(place or os.path.realpath(GlamSkinMaker.ENIGMA))
	return st.f_bavail * st.f_frsize


class NoRoom(Exception):
	def __init__(self, need, have):
		Exception.__init__(self, "NOROOM %d %d" % (need // MB + 1, have // MB))


def checkRoom(need, place=None, margin=MARGIN):
	have = free(place)
	if have < need + margin:
		raise NoRoom(need + margin, have)


def masterNeed(res):
	if res == "hd":
		return int((folderSize(path(RESOLUTIONS["fhd"]["master"])) + folderSize(path(RESOLUTIONS["fhd"]["common"]))) * .8)
	return SIZES["wqhd"] if res == "wqhd" else 0


def variantNeed(res):
	master = path(RESOLUTIONS[res]["master"])
	if ready(res):
		return folderSize(master)
	return masterNeed(res) // 2


# ---------------- what there is ----------------
def info(res):
	try:
		with open(path(RESOLUTIONS[res]["master"], INFO)) as fd:
			data = json.load(fd)
		return data if isinstance(data, dict) else {}
	except (IOError, OSError, ValueError):
		return {}


def hdPrint():
	"""what the HD skin is made from"""
	fhd = RESOLUTIONS["fhd"]
	return [ENGINE, GlamSkinMaker.masterXmlPrint(master=fhd["master"]), GlamSkinMaker.masterPngPrint(master=fhd["master"]), GlamSkinMaker.masterPngPrint(master=fhd["common"])]


def ready(res):
	"""the master of this resolution is there, with the names this version of the plugin knows"""
	r = RESOLUTIONS[res]
	return os.path.isfile(path(r["master"], "skin.xml")) and os.path.isdir(path(r["common"])) and (res == "fhd" or os.path.isfile(path(r["master"], "selections", "row_L1.png")))


def outdated(res):
	return res == "hd" and ready("hd") and info("hd").get("from") != hdPrint()


def localPackage():
	"""the newest WQHD package that lies on the receiver"""
	found = []
	for place in PLACES:
		found += glob.glob(os.path.join(place, PACKAGE + "_*.ipk"))
	return max(found, key=os.path.getmtime) if found else None


def stages(job):
	"""the steps that are needed for a job {"to", "variant", "glow", "selection", "screens", "update"}; the resolution of the job must be in use"""
	import GlamScreens
	import GlamSelect
	to = job["to"]
	out = []
	if not ready(to) or outdated(to) or job.get("update"):
		return ["master", "clock", "selection"] + (["variant"] if job.get("variant") else [])
	if job.get("glow") and GlamScreens.otherGlow(job["glow"]):
		out.append("clock")
	if job.get("selection") and GlamSelect.todo(GlamSelect.clean(job["selection"])):
		out.append("selection")
	if job.get("variant") and not any(v["name"] == job["variant"]["name"] and not v["outdated"] for v in GlamSkinMaker.variants()):
		out.append("variant")
	return out


def need(job, steps):
	return (masterNeed(job["to"]) if "master" in steps else 0) + (variantNeed(job["to"]) if "variant" in steps else 0)


# ---------------- FHD -> HD ----------------
def names(text, res):
	a, b = RESOLUTIONS["fhd"], RESOLUTIONS[res]
	for k in ("master", "key", "title", "common"):
		text = text.replace(a[k], b[k])
	return text.replace(b["common"] + "/fonts/", a["common"] + "/fonts/")


def scaledSize(rel, size, scale):
	from GlamScale import half, row
	num, den = scale
	rows = os.path.dirname(rel).endswith("selections")  # as high as the rows of the lists
	return max(1, half(size[0], num, den)), max(1, (row if rows else half)(size[1], num, den))


def scalePicture(src, dst, rel, scale):
	"""for the workers of GlamColorizer -> ("8bit" | "32bit", dst)"""
	from PIL import Image
	with Image.open(src) as image:
		image.load()
		mode = image.mode
		size = scaledSize(rel, image.size, scale)
		if mode == "RGB":
			image.resize(size, Image.HAMMING).save(dst, "PNG")
			return "32bit", dst
		small = image.convert("RGBA").convert("RGBa").resize(size, Image.HAMMING).convert("RGBA")
	out = Image.composite(small, Image.new("RGBA", size, (0, 0, 0, 0)), small.getchannel("A").point(lambda a: 255 if a else 0))
	out.save(dst, "PNG")
	return ("8bit" if mode in ("P", "PA") else "32bit"), dst


def _quantize(paths, report):
	import subprocess
	import GlamColorizer as GC
	todo = sorted(paths, key=lambda f: -os.path.getsize(f))
	failed = list(todo)
	if todo and os.path.exists(GC.PNGQUANT):
		parts = [todo[i:i + 10] for i in range(0, len(todo), 10)]
		running, done = [], 0
		while parts or running:
			while parts and len(running) < GC.quantizeWorkers():
				running.append((subprocess.Popen([GC.PNGQUANT, "--force", "--speed", "3", "--ext", ".png", "256"] + parts[0], preexec_fn=GC._lowPriority), parts.pop(0)))
			p, part = running.pop(0)
			p.wait()
			done += len(part)
			report("pngquant", done, len(todo))
		failed = [f for f in todo if not GC._isPalette(f)]
	from PIL import Image
	for f in failed:
		with Image.open(f) as image:
			image.load()
			image.convert("RGBA").quantize(256, method=Image.Quantize.FASTOCTREE).save(f, "PNG")


def makeHd(report):
	import GlamColorizer as GC
	from GlamScale import scaleXml
	scale = (2, 3)
	a, b = RESOLUTIONS["fhd"], RESOLUTIONS["hd"]
	mark = hdPrint()
	clean("hd")
	jobs = []
	for kind in ("master", "common"):
		src, dst = path(a[kind]), path(b[kind] + ".new")
		for root, dirs, files in os.walk(src):
			rel = os.path.relpath(root, src).replace(os.sep, "/")
			dirs[:] = [d for d in dirs if d not in GlamSkinMaker.USER_PARTS and not (kind == "common" and rel == "." and d == "fonts")]
			if rel == "clock/hands":
				continue  # turned again below
			target = os.path.join(dst, rel)
			os.makedirs(target, exist_ok=True)
			for f in files:
				s, r = os.path.join(root, f), os.path.normpath(os.path.join(rel, f))
				d = os.path.join(target, names(f, "hd"))
				if f in GlamSkinMaker.USER_PARTS or f == "style.json":
					continue
				if f.endswith(".xml"):
					with open(s, "rb") as fd:
						text = fd.read().decode("utf-8")
					with open(d, "wb") as fd:
						fd.write(names(scaleXml(text, *scale), "hd").encode("utf-8"))
				elif f.endswith(".png") and f != "prev.png" and not r.startswith(("preview/", "selections/source/")):
					jobs.append((s, d, r))
				else:
					shutil.copyfile(s, d)
	report("scale", 0, len(jobs))
	workers = min(GC.defaultWorkers(), max(1, len(jobs) // 8))
	jobs.sort(key=lambda j: -os.path.getsize(j[0]))
	done = GC._runWorkers([jobs[i::workers] for i in range(workers)], {"scale": scale}, lambda step, n, total: report("scale", n, total), len(jobs))
	if len(done) != len(jobs):
		raise IOError("%d pictures were not made" % (len(jobs) - len(done)))
	_quantize([p for kind, p in done if kind == "8bit"], report)
	clock = path(b["master"] + ".new", "clock")
	if os.path.isfile(os.path.join(clock, "hand_hour.png")):
		glow = GC.handsGlow(path(a["master"], "clock"))
		GC.remakeHands(os.path.dirname(clock), glow if glow in GC.GLOWS else GC.GLOW, lambda n, total: report("hands", n, total))
	with open(path(b["master"] + ".new", INFO), "w") as fd:
		json.dump({"from": mark}, fd)
	place("hd")


# ---------------- the WQHD package ----------------
class _Part:
	"""a part of a file, read as if it were a file"""

	def __init__(self, fd, start, size):
		self.fd, self.left = fd, size
		fd.seek(start)

	def read(self, n=-1):
		n = self.left if n is None or n < 0 else min(n, self.left)
		data = self.fd.read(n)
		self.left -= len(data)
		return data


def _members(fd):
	"""an ipk is an ar archive: {name: (start, size)}"""
	fd.seek(0)
	if fd.read(8) != b"!<arch>\n":
		raise IOError("not a package")
	out, at = {}, 8
	while True:
		fd.seek(at)
		head = fd.read(60)
		if len(head) < 60:
			return out
		size = int(head[48:58])
		out[head[:16].decode("ascii", "replace").strip().rstrip("/")] = (at + 60, size)
		at += 60 + size + size % 2


def packageInfo(file):
	"""the control file of a package"""
	import tarfile
	with open(file, "rb") as fd:
		where = _members(fd)
		with tarfile.open(fileobj=_Part(fd, *where["control.tar.gz"]), mode="r|gz") as tar:
			for member in tar:
				if os.path.basename(member.name) == "control" and member.isfile():
					return dict(re.findall(r"^([\w-]+):\s*(.*)$", tar.extractfile(member).read().decode("utf-8", "replace"), re.M))
	raise IOError("not a package")


def unpack(file, report):
	import tarfile
	r = RESOLUTIONS["wqhd"]
	control = packageInfo(file)
	if control.get("Package") != PACKAGE:
		raise IOError("%s is not the WQHD package" % os.path.basename(file))
	checkRoom(int(control.get("Installed-Size") or 0) * 1024 or SIZES["wqhd"])
	clean("wqhd", keep=file)
	inside = re.compile(r"^(?:\./)?usr/share/enigma2/(%s|%s)/(.+)$" % (r["master"], r["common"]))
	with open(file, "rb") as fd:
		start, size = _members(fd)["data.tar.gz"]
		part = _Part(fd, start, size)
		with tarfile.open(fileobj=part, mode="r|gz") as tar:
			for i, member in enumerate(tar):
				m = inside.match(member.name)
				if not m or not member.isfile() or ".." in m.group(2).split("/"):
					continue
				target = path(m.group(1) + ".new", m.group(2))
				os.makedirs(os.path.dirname(target), exist_ok=True)
				with open(target, "wb") as out:
					shutil.copyfileobj(tar.extractfile(member), out)
				if i % 20 == 0:
					report("unpack", size - part.left, size)
	new = path(r["master"] + ".new")
	if not os.path.isfile(os.path.join(new, "skin.xml")) or not os.path.isfile(os.path.join(new, "selections", "row_L1.png")) or not os.path.isdir(path(r["common"] + ".new")):
		raise IOError("the WQHD package is not complete")
	with open(os.path.join(new, INFO), "w") as fd:
		json.dump({"version": control.get("Version", "")}, fd)


def downloadPlace(size):
	"""a disk if there is one, else the memory: never the flash"""
	for p in PLACES[1:]:
		if os.path.ismount(os.path.realpath(p)) and os.access(p, os.W_OK) and free(p) > size + MARGIN:
			return p
	checkRoom(size, PLACES[0], 10 * MB)
	return PLACES[0]


def download(report):
	import hashlib
	from urllib.request import Request, urlopen

	def get(name):
		return urlopen(Request(RELEASE + name, headers={"User-Agent": "GlamourAuraSetup"}), timeout=30)
	try:
		with get(RELEASE_INFO) as answer:
			what = json.loads(answer.read(65536).decode("utf-8"))
		name, size = os.path.basename(what["file"]), int(what["size"])
	except Exception as e:
		raise IOError("NOSOURCE %s" % e)
	checkRoom(int(what.get("installed") or 0) or SIZES["wqhd"])  # before anything is downloaded
	file = os.path.join(downloadPlace(size), DOWNLOAD)
	digest, done = hashlib.sha256(), 0
	try:
		with get(name) as answer, open(file, "wb") as out:
			while True:
				data = answer.read(131072)
				if not data:
					break
				out.write(data)
				digest.update(data)
				done += len(data)
				report("download", done, max(size, done))
		if done != size or digest.hexdigest() != what["sha256"]:
			raise IOError("the download is not complete")
	except Exception:
		os.path.exists(file) and os.remove(file)
		raise
	return file


def installWqhd(report):
	file = localPackage()
	mine = file is None
	if mine:
		file = download(report)
	try:
		unpack(file, report)
	finally:
		if mine and os.path.exists(file):
			os.remove(file)
	_removeTest()
	place("wqhd")


def _removeTest():
	"""the test package owned the same folders: its removal later would delete them"""
	base = os.environ.get("GLAM_OPKG", "/usr/lib/opkg/info")
	if os.path.isfile(os.path.join(base, TEST_PACKAGE + ".control")):
		import subprocess
		try:
			subprocess.call(["opkg", "remove", "--force-depends", TEST_PACKAGE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
		except OSError:
			pass


# ---------------- putting in place, cleaning up ----------------
def place(res):
	"""the two finished folders in the place of the old ones, with the user's own files of the old skin; if anything fails the old ones come back"""
	r = RESOLUTIONS[res]
	folders = [r["master"], r["common"]]
	old, new = path(r["master"]), path(r["master"] + ".new")
	if os.path.isdir(old):
		for f in os.listdir(old):
			s, d = os.path.join(old, f), os.path.join(new, f)
			if f in GlamSkinMaker.USER_PARTS or f.startswith("skin_user"):
				if os.path.islink(s):
					os.symlink(os.readlink(s), d)
				elif os.path.isdir(s):
					shutil.copytree(s, d, symlinks=True)
				elif not os.path.exists(d):
					shutil.copy2(s, d)
	moved = []
	try:
		for f in folders:
			shutil.rmtree(path(f + ".old"), ignore_errors=True)
			if os.path.isdir(path(f)):
				os.rename(path(f), path(f + ".old"))
			moved.append(f)
			os.rename(path(f + ".new"), path(f))
	except OSError:
		for f in moved:
			if os.path.isdir(path(f + ".old")):
				shutil.rmtree(path(f), ignore_errors=True)
				os.rename(path(f + ".old"), path(f))
		raise
	for f in folders:
		shutil.rmtree(path(f + ".old"), ignore_errors=True)


def clean(res, keep=None):
	"""what a stopped or failed run left; the skins themselves are not touched"""
	r = RESOLUTIONS[res]
	for f in (r["master"], r["common"]):
		if res != "fhd":
			if not os.path.isdir(path(f)) and os.path.isdir(path(f + ".old")):  # stopped between the two names
				os.rename(path(f + ".old"), path(f))
			shutil.rmtree(path(f + ".new"), ignore_errors=True)
			shutil.rmtree(path(f + ".old"), ignore_errors=True)
	for p in PLACES:
		f = os.path.join(p, DOWNLOAD)
		if f != keep and os.path.isfile(f):
			os.remove(f)


def variantsOf(res):
	out = []
	for f in sorted(os.listdir(GlamSkinMaker.ENIGMA)):
		if f.startswith("GlamourAura") and f not in [r["master"] for r in RESOLUTIONS.values()] and GlamSkinMaker.resolutionOf(f) == res:
			out.append(f)
	return out


def delete(res):
	"""the files of HD or WQHD, with their variants"""
	if res == "fhd":
		raise ValueError("the FHD skin belongs to its package")
	for f in variantsOf(res) + [RESOLUTIONS[res]["master"], RESOLUTIONS[res]["common"]]:
		shutil.rmtree(path(f), ignore_errors=True)
	clean(res)


# ---------------- the whole work, in the process of GlamBuild ----------------
def switch(job, say):
	"""job: {"to": "hd", "variant": {"name", "preset"} or None, "glow", "selection", "screens": [...], "update": bool}"""
	import GlamScreens
	import GlamSelect
	to = job["to"]
	GlamSkinMaker.useResolution(to)
	steps = stages(job)
	last = [None, 0.0]

	def reporter(i):
		def report(step, done, total):
			import time
			now = time.time()
			if step != last[0] or done == total or now - last[1] > .25:
				last[:] = [step, now]
				say("R", i, len(steps), step, done, total)
		return report
	try:
		for i, step in enumerate(steps):
			report = reporter(i)
			if step == "master":
				if to == "hd":
					checkRoom(masterNeed("hd"))
					makeHd(report)
				elif to == "wqhd":
					installWqhd(report)
			elif step == "clock":
				import GlamColorizer
				skins = GlamScreens.otherGlow(job["glow"]) if job.get("glow") else []
				for n, folder in enumerate(skins):
					GlamColorizer.remakeHands(path(folder), job["glow"], lambda done, total: report("hands", n * total + done, len(skins) * total))
			elif step == "selection":
				settings = GlamSelect.clean(job.get("selection") or {})
				# HD: always, from the source pictures and not from the smaller copies
				skins = sorted(set(GlamSelect.todo(settings)) | (set([GlamSkinMaker.MASTER]) if to == "hd" and "master" in steps else set()))
				for n, folder in enumerate(skins):
					GlamSelect.make(path(folder), settings, lambda done, total: report("selection", n * total + done, len(skins) * total))
			elif step == "variant":
				checkRoom(variantNeed(to))
				name = job["variant"]["name"]
				GlamSkinMaker.makeVariant(name, job["variant"]["preset"], progress=lambda s, done, total: report(s, done, total))
				problems = GlamSkinMaker.check(name)
				say("CHECK", name, len(problems))
		if job.get("screens") is not None:
			GlamScreens.applyAll(job["screens"])
	except BaseException:
		clean(to)
		if job.get("variant"):
			GlamSkinMaker.cleanUnfinished(job["variant"]["name"])
		raise
