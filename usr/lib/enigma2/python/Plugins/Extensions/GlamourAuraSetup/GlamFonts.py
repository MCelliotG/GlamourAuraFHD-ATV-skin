# -*- coding: utf-8 -*-
# The fonts of a variant: the skin names its fonts by role (Regular, RegularB, Caps, Numbers ...) and every alias
# (MenuList, ChoiceList ...) uses a role, so changing the file of a role changes it everywhere in that variant.
# No Pillow and no enigma here.
import os
import re

import GlamSkinMaker

ROLES = ("Regular", "RegularB", "Caps", "Numbers")  # Console and LCDA stay as they are
FONT_DIRS = (os.path.join(GlamSkinMaker.ENIGMA, "GACommon", "fonts"), os.environ.get("GLAM_FONTS", "/usr/share/fonts"))
EXTENSIONS = (".ttf", ".otf", ".ttc")
# symbols, not letters
SKIP = ("enigma2icons", "lcd", "analog", "time", "valis_enigma", "valis_hd", "meteocons",
	# fallbacks for other scripts only (no Latin or Greek letters)
	"abyssinicasil-regular", "ae_almateen", "md_khmurabi_10", "wqy-microhei")
KNOWN = {
	"aurar": "Aura Regular", "aurab": "Aura Bold", "aurasc": "Aura Small Caps", "misob": "Miso Bold",
	"consola": "Consolas", "digital": "Digital", "nmsbd": "NMS Bold", "verdana": "Verdana", "andale": "Andale Mono",
}
FONT_TAG = re.compile(r'<font\b[^>]*/>')
ATTR = re.compile(r'(\w+)="([^"]*)"')


def skinFonts(folder=None):
	"""{role: (file, scale)} of a skin's skin.xml (the master if no folder)"""
	path = os.path.join(GlamSkinMaker.ENIGMA, folder or GlamSkinMaker.MASTER, "skin.xml")
	out = {}
	try:
		with open(path) as fd:
			text = fd.read()
	except (IOError, OSError):
		return out
	for tag in FONT_TAG.findall(text):
		attrs = dict(ATTR.findall(tag))
		if "name" in attrs and "filename" in attrs:
			out[attrs["name"]] = (attrs["filename"], int(attrs.get("scale", "100") or 100))
	return out


def label(path):
	stem = os.path.splitext(os.path.basename(path))[0]
	name = KNOWN.get(stem.lower(), stem.replace("_", " ").replace("-", " "))
	source = "skin" if "/GACommon/" in path else "enigma2"
	return "%s (%s)" % (name, source)


def available():
	"""[(path, label)] of the fonts that can be chosen, the skin's first"""
	out, seen = [], set()
	for folder in FONT_DIRS:
		try:
			files = sorted(os.listdir(folder), key=str.lower)
		except OSError:
			continue
		for f in files:
			stem, ext = os.path.splitext(f)
			if ext.lower() not in EXTENSIONS or stem.lower() in SKIP or stem.lower() in seen:
				continue
			seen.add(stem.lower())
			out.append((os.path.join(folder, f), label(f if "/" in f else os.path.join(folder, f))))
	return out


def convertFonts(text, fonts):
	"""skin.xml of a variant: the chosen file and scale of every role in fonts {role: {"file", "scale"}}"""
	if not fonts:
		return text

	def one(m):
		tag = m.group(0)
		attrs = dict(ATTR.findall(tag))
		choice = fonts.get(attrs.get("name"))
		if not choice:
			return tag
		if choice.get("file"):
			tag = re.sub(r'filename="[^"]*"', 'filename="%s"' % choice["file"], tag)
		if choice.get("scale"):
			if 'scale="' in tag:
				tag = re.sub(r'scale="[^"]*"', 'scale="%d"' % int(choice["scale"]), tag)
			else:
				tag = tag.replace("/>", ' scale="%d" />' % int(choice["scale"]))
		return tag
	return FONT_TAG.sub(one, text)


def realPath(path):
	"""a font path of the skin, also when the skins are tried on a PC (GLAM_ENIGMA)"""
	if os.path.isfile(path):
		return path
	alt = path.replace("/usr/share/enigma2", GlamSkinMaker.ENIGMA, 1)
	return alt if os.path.isfile(alt) else path
