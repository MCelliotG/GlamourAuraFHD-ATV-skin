# GlamClock renderer (Python 3)
# Coded by MCelliotG for use in Glamour skins or standalone
# If you use this Renderer for other skins and rename it, please keep the lines above adding your credits below
#
# A hand of an analogue clock, from ready made pictures: one for each of the 60 positions.
#   <path>/hour_00.png .. hour_59.png, minute_00.png .. minute_59.png, second_00.png .. second_59.png
# The hour hand moves every 12 minutes, so at half past ten it is between 10 and 11.
#
# A picture may hold only the hand, without the empty part round it: where it belongs is then in the chunk oFFs of the
# PNG (GlamColorizer.trimHands writes it). This saves a lot of graphics memory. Without oFFs it is a full square.
# The pictures stay out of the cache of enigma2: 180 of them would push the icons of the skin out.
#
# Attributes:
#   hand      hour, minute or second
#   path      folder of the pictures: absolute, or under /usr/share/enigma2/
#
# Example:
#   <widget source="global.CurrentTime" render="GlamClock" hand="minute" path="GlamourAuraFHD-ATV/clock/hands"
#       position="58,8" size="184,184" alphatest="blend" transparent="1" zPosition="4" />

from os.path import join
from struct import unpack
from time import localtime, time

from Components.Renderer.Renderer import Renderer
from enigma import ePixmap, ePoint, eSize, getDesktop
from Tools.LoadPixmap import LoadPixmap

ROOT = "/usr/share/enigma2"


def handPosition(hand, now):
	"""0..59: where a hand points at a time.struct_time"""
	if hand == "hour":
		return (now.tm_hour % 12) * 5 + now.tm_min // 12
	if hand == "minute":
		return now.tm_min
	return min(now.tm_sec, 59)


def handPlace(picture):
	"""(x, y, width, height) of a trimmed picture in its square, None for a full one; OSError if there is no picture"""
	with open(picture, "rb") as fd:
		head = fd.read(49)
	if head[37:41] != b"oFFs" or len(head) < 49:
		return None
	return unpack(">ii", head[41:49]) + unpack(">II", head[16:24])


class GlamClock(Renderer):
	GUI_WIDGET = ePixmap

	def __init__(self):
		Renderer.__init__(self)
		self.hand = "minute"
		self.path = ""
		self.shown = None
		self.square = None  # the place of the widget in the skin: x, y, width, height

	def applySkin(self, desktop, parent):
		attribs = []
		for attrib, value in self.skinAttributes:
			if attrib == "hand":
				self.hand = value.strip().lower()
			elif attrib == "path":
				self.path = join(ROOT, value.strip())  # an absolute path stays as it is
			else:
				attribs.append((attrib, value))
		self.skinAttributes = attribs
		result = Renderer.applySkin(self, desktop, parent)
		self.shown = None  # after a reload of the skin: the pictures may be others
		if self.instance is not None:
			place, size = self.instance.position(), self.instance.size()
			self.square = (place.x(), place.y(), size.width(), size.height())
		self.update()
		return result

	def changed(self, what):
		if what[0] != self.CHANGED_CLEAR:
			self.update()

	def update(self):
		if self.instance is None or not self.path or self.square is None:
			return
		now = getattr(self.source, "time", None)
		position = handPosition(self.hand, localtime(now if isinstance(now, (int, float)) else time()))
		if position == self.shown:
			return
		self.shown = position
		picture = join(self.path, "%s_%02d.png" % (self.hand, position))
		try:
			place = handPlace(picture)
			pixmap = LoadPixmap(picture, getDesktop(0), cached=False)
		except OSError:
			pixmap = None
		if not pixmap:
			self.instance.hide()
			return
		x, y, width, height = self.square
		if place:
			x, y, width, height = x + place[0], y + place[1], place[2], place[3]
		self.instance.move(ePoint(x, y))
		self.instance.resize(eSize(width, height))
		self.instance.setPixmap(pixmap)
		self.instance.show()
