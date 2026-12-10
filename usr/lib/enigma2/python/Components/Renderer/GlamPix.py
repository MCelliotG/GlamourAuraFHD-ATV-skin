# GlamPix renderer (Python 3)
# Coded by MCelliotG for use in Glamour skins or standalone
# If you use this Renderer for other skins and rename it, please keep the lines above adding your credits below
#
# One renderer for every picture a converter names: it shows the picture whose name or path is the
# converter's text. What the picture is (an icon, a weather symbol, a song cover, a DAB slide) is the
# converter's business.
#
#   text "/tmp/x/cover.jpg"  an absolute path: that file
#   text "wifi_3"            a name: <name>.svg, .png or .jpg searched under "path"
#
# Attributes (all optional):
#   path      folder of the named pictures. Absolute: only there. Relative: under the active skin,
#             /usr/share/enigma2/, skin_default and the same folder on every mounted disk
#   scale     none (default): the picture as it is, in the widget
#             fit: scaled into the widget keeping its proportions, and centred
#   fallback  hide (default): no widget when there is no picture
#             <name>: that picture instead (e.g. fallback="na")
#   case      upper / lower: the name in capitals / small letters before the search
#   refresh   milliseconds: look again at that interval for a new picture at the same path
#             (a DAB slide is replaced in place)
#
# Examples:
#   <widget source="session.CurrentService" render="GlamPix" path="icons/audio" position="1538,947" size="84,30"
#       alphatest="blend" transparent="1" zPosition="4">
#     <convert type="GlamourBase">AudioIcon</convert>
#   </widget>
#   <widget source="session.CurrentService" render="GlamPix" scale="fit" position="1690,10" size="180,180"
#       alphatest="blend" transparent="1" zPosition="17">
#     <convert type="GlamourBase">RadioPicture</convert>
#   </widget>
#   <widget source="session.CurrentService" render="GlamPix" scale="fit" refresh="1000" position="105,325"
#       size="600,400" alphatest="on" transparent="1" zPosition="7">
#     <convert type="GlamourBase">DABSlide</convert>
#   </widget>

from os import stat
from os.path import isfile, join
from struct import unpack
from time import monotonic

from Components.Renderer.Renderer import Renderer
from enigma import ePixmap, ePoint, eSize, eTimer

try:
	from Tools.Directories import SCOPE_GUISKIN as _SKIN_SCOPE, resolveFilename
except ImportError:
	try:
		from Tools.Directories import SCOPE_CURRENT_SKIN as _SKIN_SCOPE, resolveFilename
	except ImportError:
		_SKIN_SCOPE = resolveFilename = None

EXTENSIONS = ("svg", "png", "jpg")
MOUNTS_TTL = 60      # seconds: /proc/mounts is read at most this often, for all the widgets together
MISSING_TTL = 60     # seconds: a name that was not found is not searched again before this


def imageSize(path):
	"""(width, height) of a PNG or JPEG file without image libraries; (0, 0) for other files"""
	try:
		with open(path, "rb") as image:
			header = image.read(24)
			if header.startswith(b"\x89PNG\r\n\x1a\n") and len(header) == 24:
				return unpack(">II", header[16:24])
			if not header.startswith(b"\xff\xd8"):
				return 0, 0
			image.seek(2)
			while True:
				marker = image.read(1)
				if not marker:
					break
				if marker != b"\xff":
					continue
				while marker == b"\xff":
					marker = image.read(1)
				if not marker or marker in (b"\xd9", b"\xda"):
					break
				if marker in (b"\xd8", b"\x01") or 0xd0 <= marker[0] <= 0xd7:
					continue
				lengthData = image.read(2)
				if len(lengthData) != 2:
					break
				length = unpack(">H", lengthData)[0]
				if length < 2:
					break
				if marker[0] in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
					frame = image.read(5)
					if len(frame) == 5:
						height, width = unpack(">HH", frame[1:])
						return width, height
					break
				image.seek(length - 2, 1)
	except (OSError, ValueError):
		pass
	return 0, 0


class GlamPix(Renderer):
	GUI_WIDGET = ePixmap

	_mounts = (-MOUNTS_TTL, ())
	_found = {}      # (folder, name) -> file
	_missing = {}    # (folder, name) -> when it was not found

	def __init__(self):
		Renderer.__init__(self)
		self.path = ""
		self.scale = "none"
		self.fallback = "hide"
		self.case = ""
		self.refresh = 0
		self.box = None
		self.signature = None
		self.timer = eTimer()
		self.timer.callback.append(self.update)

	def applySkin(self, desktop, parent):
		attribs = []
		for attrib, value in self.skinAttributes:
			if attrib == "path":
				self.path = join(value.strip(), "") if value.strip() else ""
			elif attrib == "scale" and value.strip().lower() in ("fit", "none"):
				self.scale = value.strip().lower()
			elif attrib == "fallback":
				self.fallback = value.strip() or "hide"
			elif attrib == "case" and value.strip().lower() in ("upper", "lower"):
				self.case = value.strip().lower()
			elif attrib == "refresh":
				try:
					self.refresh = max(0, int(value))
				except ValueError:
					self.refresh = 0
			else:
				attribs.append((attrib, value))
		self.skinAttributes = attribs
		result = Renderer.applySkin(self, desktop, parent)
		if self.instance is not None:
			position, size = self.instance.position(), self.instance.size()
			self.box = (position.x(), position.y(), size.width(), size.height())
			self.signature = None
			self.update()
		return result

	def postWidgetCreate(self, instance):
		instance.hide()

	def preWidgetRemove(self, instance):
		self.timer.stop()
		self.signature = None
		self.box = None
		instance.hide()

	def changed(self, what):
		if what[0] == self.CHANGED_CLEAR:
			self.showPicture(self.picture(""))  # nothing to show: the fallback, if there is one
		else:
			self.update()

	def onShow(self):
		Renderer.onShow(self)
		self.update()

	def onHide(self):
		Renderer.onHide(self)
		self.timer.stop()  # nothing to look at while the screen is hidden

	# ----- finding the picture -----

	@classmethod
	def mountFolders(cls):
		now = monotonic()
		if now - cls._mounts[0] >= MOUNTS_TTL:
			folders = []
			try:
				with open("/proc/mounts") as mounts:
					for line in mounts:
						fields = line.split()
						if len(fields) > 1 and fields[0].startswith("/dev/sd"):
							folders.append(fields[1].replace("\\040", " "))
			except OSError:
				pass
			cls._mounts = (now, tuple(folders))
		return cls._mounts[1]

	def folders(self):
		if self.path.startswith("/"):
			return (self.path,)
		bases = []
		if resolveFilename is not None:
			try:
				bases.append(resolveFilename(_SKIN_SCOPE))
			except Exception:
				pass
		bases += ["/usr/share/enigma2/", "/usr/share/enigma2/skin_default/"]
		bases += [join(mount, "") for mount in self.mountFolders()]
		folders = []
		for base in bases:
			folder = join(base, self.path)
			if folder not in folders:
				folders.append(folder)
		return folders

	def find(self, name):
		"""file of a named picture, or ''"""
		name = (name or "").strip()
		if self.case == "upper":
			name = name.upper()
		elif self.case == "lower":
			name = name.lower()
		if not name or name.lower() == "unknown" or "/" in name:
			return ""
		key = (self.path, name)
		found = GlamPix._found.get(key)
		if found and isfile(found):
			return found
		missing = GlamPix._missing.get(key)
		if missing is not None and monotonic() - missing < MISSING_TTL:
			return ""
		for folder in self.folders():
			for ext in EXTENSIONS:
				candidate = "%s%s.%s" % (folder, name, ext)
				if isfile(candidate):
					GlamPix._found[key] = candidate
					GlamPix._missing.pop(key, None)
					return candidate
		GlamPix._missing[key] = monotonic()
		return ""

	def picture(self, text):
		text = (text or "").strip() if isinstance(text, str) else ""
		if text.startswith("/"):
			path = text if isfile(text) else ""
		else:
			path = self.find(text)
		if not path and self.fallback.lower() != "hide":
			path = self.fallback if self.fallback.startswith("/") and isfile(self.fallback) else self.find(self.fallback)
		return path

	# ----- showing it -----

	def update(self):
		self.timer.stop()
		if self.instance is None:
			return
		try:
			self.showPicture(self.picture(getattr(self.source, "text", "")))
		except (AttributeError, TypeError, ValueError, RuntimeError):
			self.showPicture("")
		if self.refresh and not getattr(self, "suspended", False):
			self.timer.start(self.refresh, True)

	def hidePicture(self):
		self.signature = None
		if self.instance is not None:
			self.instance.hide()

	def showPicture(self, path):
		if self.instance is None:
			return
		if not path:
			self.hidePicture()
			return
		try:
			status = stat(path)
		except OSError:
			self.hidePicture()
			return
		signature = (path, status.st_mtime_ns, status.st_size)
		if signature == self.signature:
			return
		try:
			if self.scale == "fit" and self.box is not None:
				left, top, boxWidth, boxHeight = self.box
				width, height = imageSize(path)
				if width > 0 and height > 0:
					factor = min(float(boxWidth) / width, float(boxHeight) / height)
					targetWidth, targetHeight = max(1, int(width * factor)), max(1, int(height * factor))
				else:  # SVG: drawn at the size of the widget
					targetWidth, targetHeight = boxWidth, boxHeight
				self.instance.hide()
				self.instance.move(ePoint(left + (boxWidth - targetWidth) // 2, top + (boxHeight - targetHeight) // 2))
				self.instance.resize(eSize(targetWidth, targetHeight))
				self.instance.setScale(1)
				try:
					self.instance.setPixmapFromFile(path, True)
				except TypeError:
					self.instance.setPixmapFromFile(path)
			else:
				self.instance.setPixmapFromFile(path)
		except (AttributeError, TypeError, ValueError, RuntimeError):
			self.hidePicture()
			return
		self.signature = signature
		self.instance.show()
