# The additional screens of the skin (allScreens/skin_*.xml): which of them are on, for every GlamourAura skin.
# The same links as the setup of AtileHD, so both always show the same state:
#   mySkin_off/skin_X.xml -> allScreens/skin_X.xml   a chosen screen
#   mySkin -> mySkin_off                             enigma2 loads mySkin/skin_*.xml after the skin
import os

import GlamSkinMaker

ALL, OFF, ON = "allScreens", "mySkin_off", "mySkin"


def path(folder, *parts):
	return os.path.join(GlamSkinMaker.ENIGMA, folder, *parts)


def folders():
	"""the master and every variant"""
	out = [GlamSkinMaker.MASTER] if GlamSkinMaker.masterInstalled() else []
	return out + [v["folder"] for v in GlamSkinMaker.variants()]


def available(folder=None):
	"""the files of the additional screens that a skin has"""
	folder = folder or GlamSkinMaker.MASTER
	try:
		names = os.listdir(path(folder, ALL))
	except OSError:
		return []
	return sorted((f for f in names if f.startswith("skin_") and f.endswith(".xml") and os.path.isfile(path(folder, ALL, f))), key=str.lower)


def isOn(folder, name):
	return os.path.isfile(path(folder, ON, name))


def chosen(folder):
	return [f for f in available(folder) if isOn(folder, f)]


def _remove(p):
	if os.path.islink(p) or os.path.isfile(p):
		os.remove(p)


def apply(folder, names, known=None):
	"""the screens "names" on and the other ones of the list off, in one skin.
	A screen that this skin does not have yet comes with the next rebuild of the variant (GlamSkinMaker.makeVariant)."""
	known = set(known or available()) | set(available(folder))
	off, on = path(folder, OFF), path(folder, ON)
	if not os.path.isdir(off):
		_remove(off)
		os.makedirs(off)
	places = [off]
	if os.path.isdir(on) and not os.path.islink(on):
		places.append(on)  # a real folder (older versions copied the files): kept, with the same content
	elif os.path.islink(on) and not os.path.isdir(on):
		os.remove(on)
	if not os.path.isdir(on):
		# it was off as a whole: what is left in mySkin_off was not shown, and is not shown now unless it is chosen
		for f in os.listdir(off):
			if f in known:
				_remove(os.path.join(off, f))
	for place in places:
		for f in known:
			p = os.path.join(place, f)
			_remove(p)
			if f in names and os.path.isfile(path(folder, ALL, f)):
				os.symlink(path(folder, ALL, f), p)
	if names and not os.path.isdir(on):
		os.symlink(OFF, on)


def handsGlow(folder):
	"""the glow of the clock's hands in a skin (clock/hands/hands.json); None: no clock, or one from before this setting"""
	import json
	try:
		with open(path(folder, "clock", "hands", "hands.json")) as fd:
			return json.load(fd).get("glow", "?")
	except (IOError, OSError, ValueError, AttributeError):
		return None


def otherGlow(glow):
	"""the skins whose hands have another glow than the setting"""
	return [f for f in folders() if handsGlow(f) not in (None, glow)]


def applyAll(names):
	"""returns the skins that lack a chosen screen (variants to be rebuilt)"""
	known = available()
	missing = []
	for folder in folders():
		apply(folder, names, known)
		if any(not os.path.isfile(path(folder, ALL, f)) for f in names):
			missing.append(folder)
	return missing
