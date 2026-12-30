# -*- coding: utf-8 -*-
# Makes a complete colour variant of the GlamourAura master skin:
#   /usr/share/enigma2/GlamourAura<Name>/  = recolored PNGs + the master XMLs with the variant's
#   paths and colours + colorizer.json (the recipe, used to make it again after the master is upgraded).
# The variant is built in <dir>.new and only then put in place, so a failed run never leaves half a skin.
from __future__ import print_function

import json
import os
import re
import shutil
import time

from GlamPresets import ACCENTS, PRESETS, TEMPLATE_HEX

ENIGMA = os.environ.get("GLAM_ENIGMA", "/usr/share/enigma2")  # GLAM_ENIGMA: tests on a PC
# the same skin in three sizes; the key is the part of the file names (skin_glamouraurafhd_*.xml), the suffix that of the variants' folders
RESOLUTIONS = {
	"fhd": {"master": "GlamourAuraFHD-ATV", "common": "GACommon", "key": "glamouraurafhd", "title": "Glamour Aura FHD", "suffix": "", "size": (1920, 1080)},
	"wqhd": {"master": "GlamourAuraWQHD", "common": "GACommonWQHD", "key": "glamouraurawqhd", "title": "Glamour Aura WQHD", "suffix": "WQHD", "size": (2560, 1440)},
	"hd": {"master": "GlamourAuraHD", "common": "GACommonHD", "key": "glamouraurahd", "title": "Glamour Aura HD", "suffix": "HD", "size": (1280, 720)},
}
USER_PARTS = ("mySkin", "mySkin_off")  # the screens chosen in the skin's setup (AtileHD)


def useResolution(name):
	"""everything of the plugin works with the master and the variants of one resolution. The processes it starts get it with the environment"""
	global RESOLUTION, MASTER, MASTER_KEY, MASTER_TITLE, COMMON, SUFFIX, SIZE
	RESOLUTION = name if name in RESOLUTIONS else "fhd"
	r = RESOLUTIONS[RESOLUTION]
	MASTER, MASTER_KEY, MASTER_TITLE, COMMON, SUFFIX, SIZE = r["master"], r["key"], r["title"], r["common"], r["suffix"], r["size"]
	os.environ["GLAM_RESOLUTION"] = RESOLUTION


useResolution(os.environ.get("GLAM_RESOLUTION", "fhd"))


def resolutionOf(folder, enigma=ENIGMA):
	"""the resolution of a GlamourAura skin, None for any other skin"""
	for name, r in RESOLUTIONS.items():
		if folder == r["master"]:
			return name
	if not (folder or "").startswith("GlamourAura"):
		return None
	recipe = readRecipe(folder, enigma)
	return recipe.get("resolution", "fhd") if isinstance(recipe, dict) else None


def variantDir(name, resolution=None):
	return "GlamourAura" + name + (SUFFIX if resolution is None else RESOLUTIONS[resolution]["suffix"])


def masterColors(enigma=ENIGMA, master=None):
	"""name -> value of every colour the master skin.xml defines"""
	master = master or MASTER
	with open(os.path.join(enigma, master, "skin.xml"), "rb") as fd:
		text = fd.read().decode("utf-8", "replace")
	return dict(re.findall(r'<color name="([^"]+)" value="([^"]+)"', text))


def colorFor(name, value, master):
	"""a colour given by the user: #rrggbb keeps the transparency the master gives that colour
	(so a clear* colour stays clear), #aarrggbb is taken as it is"""
	value = value.strip().lower().lstrip("#")
	if not re.match(r"^([0-9a-f]{6}|[0-9a-f]{8})$", value):
		raise ValueError("%s: %r is not #rrggbb or #aarrggbb" % (name, value))
	if len(value) == 6:
		old = master.get(name, "#00000000").lstrip("#")
		value = (old[:2] if len(old) == 8 else "00") + value
	return "#" + value


def masterVersion():
	"""the version of the installed master package, to know when a variant is out of date"""
	if RESOLUTION == "wqhd":  # it comes on its own (GlamRes)
		try:
			with open(os.path.join(ENIGMA, MASTER, "glamres.json")) as fd:
				return str(json.load(fd).get("version", ""))
		except (IOError, OSError, ValueError, AttributeError):
			return ""
	info = os.environ.get("GLAM_OPKG", "/usr/lib/opkg/info")
	try:
		for f in os.listdir(info):
			if f.endswith(".control") and "glamour" in f and "aura" in f and "fhd" in f:
				with open(os.path.join(info, f)) as fd:
					for line in fd:
						if line.startswith("Version:"):
							return line.split(":", 1)[1].strip()
	except OSError:
		pass
	return ""


def _colorValue(value):
	value = value.strip().lower()
	if not value.startswith("#"):
		value = "#" + value
	if len(value) == 7:
		value = "#00" + value[1:]
	return value


def convertXml(text, name, colors, master=None, fonts=None):
	"""master XML -> variant XML: paths, file names, title, colour values, the template hex and the chosen fonts"""
	master = master or MASTER
	folder = variantDir(name)
	text = text.replace(master + "/", folder + "/").replace('"' + master + '"', '"' + folder + '"')
	text = text.replace(MASTER_KEY, "glamouraura" + name.lower())
	text = text.replace(MASTER_TITLE, "Glamour Aura " + name)

	text = re.sub(r'(<color name="([^"]+)" value=")([^"]+)(")',
		lambda m: m.group(1) + _colorValue(colors[m.group(2)]) + m.group(4) if m.group(2) in colors else m.group(0), text)

	newHex = {}
	for old, key in TEMPLATE_HEX.items():
		if key in colors:
			newHex[old] = "0x" + _colorValue(colors[key])[3:]

	def hexes(m):
		return re.sub(r"0x[0-9a-fA-F]+", lambda h: newHex.get(h.group(0).lower(), h.group(0)), m.group(0))
	text = re.sub(r"\bcolor(_sel)?\s*=\s*0x[0-9a-fA-F]+", hexes, text)
	text = re.sub(r"MultiContentTemplateColor\(0x[0-9a-fA-F]+\)", hexes, text)
	if fonts:
		import GlamFonts
		text = GlamFonts.convertFonts(text, fonts)
	return text


def _copyUserChoices(src, dst, name):
	"""the screens chosen in the master's setup, pointed to the variant's own files"""
	folder = variantDir(name)
	for part in USER_PARTS:
		path = os.path.join(src, part)
		if not (os.path.islink(path) or os.path.isdir(path)):
			continue
		target = os.path.join(dst, part)
		if os.path.islink(path):
			link = os.readlink(path).replace("/" + MASTER + "/", "/" + folder + "/").replace(MASTER_KEY, "glamouraura" + name.lower())
			os.symlink(link, target)
		else:
			os.makedirs(target)
			for f in os.listdir(path):
				p = os.path.join(path, f)
				t = os.path.join(target, f.replace(MASTER_KEY, "glamouraura" + name.lower()))
				if os.path.islink(p):
					os.symlink(os.readlink(p).replace("/" + MASTER + "/", "/" + folder + "/"), t)
				elif f.endswith(".xml"):
					with open(p, "rb") as fd:
						data = fd.read().decode("utf-8")
					with open(t, "wb") as fd:
						fd.write(convertXml(data, name, {}).encode("utf-8"))


def makeVariant(name, preset, enigma=ENIGMA, master=None, progress=None, workers=None, full=False):
	"""name: e.g. "Mango"; preset: a PRESETS entry (or a user's own one). Returns the stats.
	The pictures of the old variant that would come out the same are kept, unless full."""
	started = time.time()
	master = master or MASTER
	src = os.path.join(enigma, master)
	if not os.path.isfile(os.path.join(src, "skin.xml")):
		raise IOError("the master skin is not there: %s" % src)
	missing = [k for k in ACCENTS if k not in masterColors(enigma, master)]
	if missing:
		raise IOError("the master skin has no %s: it is older than the neutral colour names (accent ...)" % ", ".join(missing))
	final = os.path.join(enigma, variantDir(name))
	if os.path.realpath(final) == os.path.realpath(src):
		raise IOError("a variant can not take the master's place: %s" % final)
	work = final + ".new"
	shutil.rmtree(work, ignore_errors=True)
	os.makedirs(work)
	colors = dict(PRESETS["Sky"]["colors"])
	colors.update(preset.get("colors", {}))
	if preset.get("gradient"):  # readable texts, also for recipes made before 1.5; own colours unless turned off
		import GlamContrast
		own = preset.get("own") or []
		keys = [k for k in GlamContrast.TEXT_MIN if k not in own or preset.get("contrastFix", True)]
		colors = GlamContrast.ensureContrast(colors, preset, keys)[0]  # the clear* backgrounds stay as they are

	# XMLs and every other file but the PNGs
	for root, dirs, files in os.walk(src):
		rel = os.path.relpath(root, src)
		top = rel.split(os.sep)[0]
		if top in USER_PARTS:
			dirs[:] = []
			continue
		for f in files:
			if f.lower().endswith(".png") or f in USER_PARTS or f.startswith("skin_user") or f in ("colorizer.json", "colorizer_png.json", "style.json", "glamres.json"):
				continue
			s = os.path.join(root, f)
			d = os.path.join(work, rel, f.replace(MASTER_KEY, "glamouraura" + name.lower()))
			if not os.path.isdir(os.path.dirname(d)):
				os.makedirs(os.path.dirname(d))
			if f.lower().endswith(".xml"):
				with open(s, "rb") as fd:
					data = fd.read().decode("utf-8")
				with open(d, "wb") as fd:  # binary: CRLF/LF stay as they are
					fd.write(convertXml(data, name, colors, master, preset.get("fonts")).encode("utf-8"))
			else:
				shutil.copy2(s, d)

	# PNGs
	if preset.get("gradient"):
		import GlamColorizer  # Pillow only here: the plugin's screens load this module without it
		stats = GlamColorizer.recolorTree(src, work, preset, progress=progress, workers=workers, previous=None if full else final)
	else:  # Sky: the master's own pictures
		stats = {"copied": 0}
		for root, dirs, files in os.walk(src):
			for f in files:
				if f.lower().endswith(".png"):
					s = os.path.join(root, f)
					d = os.path.join(work, os.path.relpath(s, src))
					if not os.path.isdir(os.path.dirname(d)):
						os.makedirs(os.path.dirname(d))
					shutil.copy2(s, d)
					stats["copied"] += 1

	import GlamSelect
	if GlamSelect.supported(work):  # the selections, from their two sources in the colours of this variant, in the chosen style
		base = os.path.join(work, "selections")
		for f in os.listdir(os.path.join(src, "selections")):  # the size of each one comes from the master's
			if f.lower().endswith(".png") and not os.path.isfile(os.path.join(base, f)):
				shutil.copy2(os.path.join(src, "selections", f), os.path.join(base, f))
		stats["selections"] = GlamSelect.make(work, GlamSelect.load(), lambda done, total: progress and progress("selection", done, total))

	_copyUserChoices(src, work, name)

	recipe = {"name": name, "resolution": RESOLUTION, "master": master, "masterVersion": masterVersion(), "masterXml": masterXmlPrint(enigma, master), "masterPng": masterPngPrint(enigma, master), "made": time.strftime("%Y-%m-%d %H:%M"),
		"colors": colors, "gradient": preset.get("gradient"), "paint": preset.get("paint", "hue"),
		"brightness": preset.get("brightness", 1.0), "direction": preset.get("direction", "horizontal"), "roles": preset.get("roles"), "own": preset.get("own", []),
		"keep": preset.get("keep"), "fit": preset.get("fit"), "preset": preset.get("preset"),
		"stops": preset.get("stops"), "transition": preset.get("transition", "normal"), "fonts": preset.get("fonts"),
		"contrastFix": preset.get("contrastFix", True)}
	with open(os.path.join(work, "colorizer.json"), "w") as fd:
		json.dump(recipe, fd, indent=1, sort_keys=True)

	# additional screens that are on in the master and that the old variant did not have yet
	newScreens = []
	if os.path.isdir(os.path.join(src, "mySkin")):
		newScreens = [f for f in os.listdir(os.path.join(src, "mySkin")) if os.path.isfile(os.path.join(work, "allScreens", f)) and not os.path.isfile(os.path.join(final, "allScreens", f))]

	# in place of the old one
	old = final + ".old"
	shutil.rmtree(old, ignore_errors=True)
	if os.path.exists(final):
		# the user's own choices in the old variant win over the master's
		for part in USER_PARTS:
			p = os.path.join(final, part)
			if os.path.islink(p) or os.path.exists(p):
				t = os.path.join(work, part)
				if os.path.islink(t) or os.path.isfile(t):
					os.remove(t)
				elif os.path.isdir(t):
					shutil.rmtree(t)
				if os.path.islink(p):
					os.symlink(os.readlink(p), t)
				else:
					shutil.copytree(p, t, symlinks=True)
		for f in os.listdir(final):
			if f.startswith("skin_user"):
				shutil.copy2(os.path.join(final, f), os.path.join(work, f))
		for f in newScreens:
			off = os.path.join(work, "mySkin_off")
			if not os.path.isdir(off):
				os.makedirs(off)
			if not os.path.lexists(os.path.join(off, f)):
				os.symlink(os.path.join(final, "allScreens", f), os.path.join(off, f))
			if not os.path.lexists(os.path.join(work, "mySkin")):
				os.symlink("mySkin_off", os.path.join(work, "mySkin"))
		os.rename(final, old)
	os.rename(work, final)
	shutil.rmtree(old, ignore_errors=True)
	stats["seconds"] = int(time.time() - started)
	return stats


def check(name, enigma=ENIGMA):
	"""every XML parses and every picture of the variant that the XMLs name exists"""
	import xml.etree.ElementTree as ET
	folder = variantDir(name)
	base = os.path.join(enigma, folder)
	problems = []
	for root, dirs, files in os.walk(base):
		for f in files:
			if f.endswith(".xml"):
				p = os.path.join(root, f)
				try:
					ET.parse(p)
				except ET.ParseError as e:
					problems.append("%s: %s" % (os.path.relpath(p, base), e))
					continue
				with open(p, "rb") as fd:
					text = fd.read().decode("utf-8", "replace")
				for ref in set(re.findall(folder + r"/[A-Za-z0-9_./-]+\.(?:png|svg|jpg)", text)):
					if not os.path.exists(os.path.join(enigma, ref)):
						problems.append("%s: missing %s" % (os.path.relpath(p, base), ref))
				if MASTER + "/" in text:
					problems.append("%s: still points to %s" % (os.path.relpath(p, base), MASTER))
	return problems


# ---------------- for the plugin ----------------
NAME_OK = re.compile(r"^[A-Za-z][A-Za-z0-9]{0,23}$")


def validName(name):
	"""a variant's name: letters and digits, starting with a letter (it becomes a folder and part of file names)"""
	return bool(NAME_OK.match(name or "")) and not name.upper().endswith("HD")  # GlamourAura...HD, ...WQHD: the other resolutions


def readRecipe(folder, enigma=ENIGMA):
	try:
		with open(os.path.join(enigma, folder, "colorizer.json")) as fd:
			recipe = json.load(fd)
	except (IOError, OSError, ValueError):
		return None
	if isinstance(recipe, dict):
		recipe["direction"] = upgradeDirection(recipe.get("direction", "horizontal"))
	return recipe


def upgradeDirection(direction):
	"""recipes of 1.0 .. 1.8 had one setting for all the wide halos; now the halos of the infobars (bright edge at the bottom)
	have their own, and the ones of the windows (bright edge at the top) go from bottom to top"""
	if isinstance(direction, dict) and "hhalos" in direction and "ibhalos" not in direction:
		direction = dict(direction, ibhalos=direction["hhalos"])
		if direction["hhalos"] == "vertical":
			direction["hhalos"] = "up"
	return direction


_XML_PRINT = {}


def masterXmlPrint(enigma=ENIGMA, master=None):
	"""a fingerprint of the master's XMLs: a variant made from other XMLs is out of date, even when the files were
	replaced by hand without a new package version"""
	import hashlib
	src = os.path.join(enigma, master or MASTER)
	files = []
	for root, dirs, names in os.walk(src):
		dirs[:] = sorted(d for d in dirs if d not in USER_PARTS)  # the choice of the additional screens changes nothing in a variant
		for f in sorted(names):
			if f.endswith(".xml") and not f.startswith("skin_user") and not f.endswith("_selection.xml"):  # that one follows the style of the selections
				path = os.path.join(root, f)
				try:
					st = os.stat(path)
				except OSError:
					continue
				files.append((os.path.relpath(path, src), st.st_size, st.st_mtime))
	key = (src, tuple(files))
	if key not in _XML_PRINT:
		digest = hashlib.sha1()
		for rel, size, mtime in files:
			digest.update(rel.encode("utf-8"))
			try:
				with open(os.path.join(src, rel), "rb") as fd:
					digest.update(fd.read())
			except (IOError, OSError):
				pass
		_XML_PRINT.clear()
		_XML_PRINT[key] = digest.hexdigest()[:16]
	return _XML_PRINT[key]


def masterPngPrint(enigma=ENIGMA, master=None):
	"""a fingerprint of the names and the sizes of the master's pictures: new or changed ones make a variant out of date"""
	import hashlib
	src = os.path.join(enigma, master or MASTER)
	files = []
	for root, dirs, names in os.walk(src):
		if os.path.relpath(root, src).replace(os.sep, "/").startswith("clock/hands"):
			continue  # made from clock/hand_*.png; they follow the glow setting
		made = os.path.relpath(root, src) == "selections" and os.path.isdir(os.path.join(root, "source"))  # they follow the style: only their names count
		for f in names:
			if f.lower().endswith(".png"):
				path = os.path.join(root, f)
				try:
					files.append("%s %d" % (os.path.relpath(path, src), 0 if made else os.path.getsize(path)))
				except OSError:
					pass
	return hashlib.sha1("\n".join(sorted(files)).encode("utf-8")).hexdigest()[:16]


def variants(enigma=ENIGMA):
	"""every variant made by the colorizer in this resolution: [{"name", "folder", "recipe", "outdated"}], by name"""
	out = []
	current = masterVersion()
	xmlPrint = masterXmlPrint(enigma)
	pngPrint = masterPngPrint(enigma)
	try:
		folders = sorted(os.listdir(enigma))
	except OSError:
		return out
	for folder in folders:
		if not folder.startswith("GlamourAura") or folder == MASTER or folder.endswith((".new", ".old")):
			continue
		recipe = readRecipe(folder, enigma)
		if recipe is None or recipe.get("resolution", "fhd") != RESOLUTION or not os.path.isfile(os.path.join(enigma, folder, "skin.xml")):
			continue
		why = None
		if current and recipe.get("masterVersion", "") != current:
			why = "version"
		elif recipe.get("masterXml") != xmlPrint:
			why = "xml"
		elif recipe.get("masterPng", pngPrint) != pngPrint:
			why = "png"
		out.append({"name": recipe.get("name", folder[len("GlamourAura"):len(folder) - len(SUFFIX)]), "folder": folder, "recipe": recipe, "outdated": bool(why), "why": why})
	return out


def otherVariants(enigma=ENIGMA):
	"""the variants that there are only in other resolutions, as they would be in this one"""
	have = set(v["name"] for v in variants(enigma))
	out = []
	try:
		folders = sorted(os.listdir(enigma))
	except OSError:
		return out
	for folder in folders:
		if not folder.startswith("GlamourAura") or folder.endswith((".new", ".old")):
			continue
		recipe = readRecipe(folder, enigma)
		if recipe and recipe.get("name") and recipe.get("resolution", "fhd") != RESOLUTION and recipe["name"] not in have:
			have.add(recipe["name"])
			out.append({"name": recipe["name"], "folder": variantDir(recipe["name"]), "recipe": recipe, "outdated": False, "why": None, "missing": True})
	return out


def presetFromRecipe(recipe):
	"""colorizer.json -> the preset that makes the same variant again"""
	keys = ("colors", "gradient", "paint", "brightness", "direction", "roles", "own", "keep", "fit", "stops", "transition", "fonts", "preset", "contrastFix")
	return dict((k, recipe[k]) for k in keys if recipe.get(k) is not None)


def deleteVariant(name, enigma=ENIGMA):
	folder = variantDir(name)
	path = os.path.join(enigma, folder)
	if folder == MASTER or not os.path.isfile(os.path.join(path, "colorizer.json")):
		raise IOError("%s is not a variant of the colorizer" % folder)
	for p in (path, path + ".new", path + ".old"):
		shutil.rmtree(p, ignore_errors=True)


def cleanUnfinished(name, enigma=ENIGMA):
	"""after a stopped build: the half made folder goes"""
	shutil.rmtree(os.path.join(enigma, variantDir(name) + ".new"), ignore_errors=True)
	import glob
	import tempfile
	for job in glob.glob(os.path.join(tempfile.gettempdir(), "glamcolor*.json")):  # the job files of killed workers
		try:
			os.remove(job)
		except OSError:
			pass


def masterInstalled(enigma=ENIGMA):
	return os.path.isfile(os.path.join(enigma, MASTER, "skin.xml"))


def baseInstalled(enigma=ENIGMA):
	"""the FHD skin: the fonts and the python files of every resolution are in its package"""
	return os.path.isfile(os.path.join(enigma, RESOLUTIONS["fhd"]["master"], "skin.xml"))


def masterHasNeutralNames(enigma=ENIGMA):
	try:
		colors = masterColors(enigma)
	except (IOError, OSError):
		return False
	return all(k in colors for k in ACCENTS)
