#(c) 2boom mod 2012 
# 26.09.2012 added search mountpoints
#  GlamPiconUni renderer
#  Modded and recoded by MCelliotG for use in Glamour skins or standalone
#  If you use this Renderer for other skins and rename it, please keep all the above lines adding your credits below

from Components.Renderer.Renderer import Renderer 
from enigma import ePixmap, eTimer 
from Tools.Directories import SCOPE_SKIN_IMAGE, SCOPE_CURRENT_SKIN, resolveFilename 
from Tools.LoadPixmap import LoadPixmap 
from Components.Pixmap import Pixmap 
from Components.config import * 
import os.path
import time

class GlamPiconUni(Renderer):
	__module__ = __name__
	def __init__(self):
		Renderer.__init__(self)
		self.path = 'piconUni'
		self.nameCache = {}
		self.pngname = ''

	def applySkin(self, desktop, parent):
		attribs = []
		for (attrib, value,) in self.skinAttributes:
			if (attrib == "path"):
				self.path = value
			else:
				attribs.append((attrib, value))
		self.skinAttributes = attribs
		return Renderer.applySkin(self, desktop, parent)

	GUI_WIDGET = ePixmap

	def changed(self, what):
		if self.instance:
			pngname = ""
			if (what[0] != self.CHANGED_CLEAR):
				sname = self.source.text
				sname = sname.upper()
				pngname = self.nameCache.get(sname, "")
				if (pngname == ""):
					pngname = self.findPicon(sname)
					if (pngname != ""):
						self.nameCache[sname] = pngname
			if (pngname == ""):
				pngname = self.nameCache.get("default", "")
				if (pngname == ""):
					pngname = self.findPicon("na")
					if (pngname == ""):
						tmp = resolveFilename(SCOPE_CURRENT_SKIN, "na.png")
						if os.path.exists(tmp):
							pngname = tmp
						else:
							pngname = resolveFilename(SCOPE_SKIN_IMAGE, "piconYWeather/na.png")
					self.nameCache["default"] = pngname
			if (self.pngname != pngname):
				self.pngname = pngname
				self.instance.setPixmapFromFile(self.pngname)

	_paths = (0, [])  # (time, search paths): the mounts are read at most once a minute for all widgets

	def findPicon(self, serviceName):
		now = time.time()
		if now - GlamPiconUni._paths[0] > 60:
			searchPaths = []
			try:
				with open("/proc/mounts") as mounts:
					for line in mounts:
						if line.find("/dev/sd") > -1:
							searchPaths.append(line.split()[1].replace("\\040", " ") + "/%s/")
			except OSError:
				pass
			searchPaths.append("/usr/share/enigma2/%s/")
			GlamPiconUni._paths = (now, searchPaths)
		for path in GlamPiconUni._paths[1]:
			pngname = (((path % self.path) + serviceName) + ".png")
			if os.path.exists(pngname):
				return pngname
		return ""
