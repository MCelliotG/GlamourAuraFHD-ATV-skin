# GlamClock renderer (Python 3)
# Coded by MCelliotG for use in Glamour skins or standalone
# If you use this Renderer for other skins and rename it, please keep the lines above adding your credits below
#
# A hand of an analogue clock, from ready made pictures: one for each of the 60 positions.
#   <path>/hour_00.png .. hour_59.png, minute_00.png .. minute_59.png, second_00.png .. second_59.png
# The hour hand moves every 12 minutes, so at half past ten it is between 10 and 11.
#
# Attributes:
#   hand      hour, minute or second
#   path      folder of the pictures: absolute, or under /usr/share/enigma2/
#
# Example:
#   <widget source="global.CurrentTime" render="GlamClock" hand="minute" path="GlamourAuraFHD-ATV/clock/hands"
#       position="58,8" size="184,184" alphatest="blend" transparent="1" zPosition="4" />

from os.path import isfile, join
from time import localtime, time

from Components.Renderer.Renderer import Renderer
from enigma import ePixmap

ROOT = "/usr/share/enigma2"


def handPosition(hand, now):
	"""0..59: where a hand points at a time.struct_time"""
	if hand == "hour":
		return (now.tm_hour % 12) * 5 + now.tm_min // 12
	if hand == "minute":
		return now.tm_min
	return min(now.tm_sec, 59)


class GlamClock(Renderer):
	GUI_WIDGET = ePixmap

	def __init__(self):
		Renderer.__init__(self)
		self.hand = "minute"
		self.path = ""
		self.shown = None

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
		self.update()
		return result

	def changed(self, what):
		if what[0] != self.CHANGED_CLEAR:
			self.update()

	def update(self):
		if self.instance is None or not self.path:
			return
		now = getattr(self.source, "time", None)
		position = handPosition(self.hand, localtime(now if isinstance(now, (int, float)) else time()))
		if position == self.shown:
			return
		self.shown = position
		picture = join(self.path, "%s_%02d.png" % (self.hand, position))
		if isfile(picture):
			self.instance.setPixmapFromFile(picture)
			self.instance.show()
		else:
			self.instance.hide()
