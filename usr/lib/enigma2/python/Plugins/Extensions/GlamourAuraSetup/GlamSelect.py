# -*- coding: utf-8 -*-
# The selection bars of the lists, for every GlamourAura skin (the master and all variants), in one of two styles:
#   aura      made from two source pictures of the skin, selections/source/listgeneral.png (rows) and listgrid.png (tiles):
#             the corner, the thin lines and the fade at the end keep their size, only the middle stretches
#   gradient  drawn from up to three colours, with a direction, brightness, opacity, thin lines and round corners
# Every selections/*.png keeps its name and its size, so the XMLs of the skin stay as they are. The lists that draw their
# own selection (the tiles of the movie list) take it from skin_*_selection.xml, which is written here too.
# Pillow only in the functions that paint; those run outside enigma2:
#   python3 GlamSelect.py --preview job.json out.png
import json
import os
import re

import GlamSkinMaker

SETTINGS_FILE = os.environ.get("GLAM_SELECTFILE", "/etc/enigma2/glamselect.json")
ENGINE = 1  # one higher when the painting changes: every picture is made again
SOURCE = "selections/source"
ROWS, TILES = "listgeneral.png", "listgrid.png"  # drawn for 2560 x 1440
MARK = "style.json"  # in selections: which gradient the pictures there have; not there: aura
DIRECTIONS = ("middle", "across", "top", "edges")
DEFAULT = {"style": "aura", "preset": "skin", "colors": None, "direction": "middle", "strength": 60, "opacity": 90, "lines": True, "corners": 0}
PRESETS = (  # ready-made gradients; "skin": the colours of each skin
	("skin", None), ("ocean", ("#18b9ce", "#0090e6", "#3a3ad6")), ("sunset", ("#ffb400", "#ff5a00", "#e1107c")),
	("forest", ("#a2bd3a", "#0cac5c", "#149baf")), ("berry", ("#ff5fa8", "#b670ff", "#706dff")), ("ember", ("#ce0020", "#ff6f20", "#ffcc00")),
	("silver", ("#7d8790", "#c8d0d8", "#7d8790")),
)


def load():
	settings = dict(DEFAULT)
	try:
		with open(SETTINGS_FILE) as fd:
			data = json.load(fd)
		if isinstance(data, dict):
			settings.update((k, data[k]) for k in DEFAULT if k in data)
	except (IOError, OSError, ValueError):
		pass
	return clean(settings)


def clean(settings):
	"""only values that can be painted"""
	s = dict(DEFAULT, **settings)
	colors = s["colors"]
	if colors and (len(colors) != 3 or not all(re.match(r"^#[0-9a-f]{6}$", str(c)) for c in colors)):
		colors = None
	s["colors"] = list(colors) if colors else None
	s["style"] = s["style"] if s["style"] in ("aura", "gradient") else "aura"
	s["direction"] = s["direction"] if s["direction"] in DIRECTIONS else "middle"
	for key, low, high in (("strength", 20, 100), ("opacity", 30, 100), ("corners", 0, 30)):
		try:
			s[key] = min(high, max(low, int(s[key])))
		except (TypeError, ValueError):
			s[key] = DEFAULT[key]
	s["lines"] = bool(s["lines"])
	return s


def save(settings):
	with open(SETTINGS_FILE + ".tmp", "w") as fd:
		json.dump(settings, fd, indent=1, sort_keys=True)
	os.rename(SETTINGS_FILE + ".tmp", SETTINGS_FILE)


def same(a, b):
	"""the two settings give the same pictures"""
	if a["style"] == "aura" and b["style"] == "aura":
		return True
	return all(a[k] == b[k] for k in DEFAULT if k != "preset")


# ---------------- what there is and what is to be done (no Pillow) ----------------
def supported(folder):
	"""a skin folder with the source pictures"""
	return all(os.path.isfile(os.path.join(folder, SOURCE, f)) for f in (ROWS, TILES))


def folders(enigma=None):
	enigma = enigma or GlamSkinMaker.ENIGMA
	out = [GlamSkinMaker.MASTER] if GlamSkinMaker.masterInstalled(enigma) else []
	out += [v["folder"] for v in GlamSkinMaker.variants(enigma)]
	return [f for f in out if supported(os.path.join(enigma, f))]


def skinColors(folder):
	"""the three colours of a skin: secondary, accent, accentdeep"""
	try:
		with open(os.path.join(folder, "skin.xml"), "rb") as fd:
			found = dict(re.findall(r'<color name="([^"]+)" value="#([0-9a-fA-F]{6,8})"', fd.read().decode("utf-8", "replace")))
	except (IOError, OSError):
		found = {}
	return ["#" + found.get(name, value)[-6:].lower() for name, value in (("secondary", "18b9ce"), ("accent", "0090e6"), ("accentdeep", "0064c7"))]


def colorsFor(folder, settings):
	return settings["colors"] or skinColors(folder)


def _pictures(folder):
	base = os.path.join(folder, "selections")
	try:
		return sorted(f for f in os.listdir(base) if f.lower().endswith(".png") and os.path.isfile(os.path.join(base, f)))
	except OSError:
		return []


def _key(folder, settings):
	return [ENGINE] + [settings[k] for k in ("direction", "strength", "opacity", "lines", "corners")] + colorsFor(folder, settings)


def _mark(folder):
	try:
		with open(os.path.join(folder, "selections", MARK)) as fd:
			data = json.load(fd)
		return data if isinstance(data, dict) and isinstance(data.get("files"), dict) else None
	except (IOError, OSError, ValueError):
		return None


def _ours(folder, mark):
	"""how many of the pictures are still the ones that were made (an upgrade of the skin brings its own)"""
	n = 0
	for name, size in mark["files"].items():
		try:
			n += os.path.getsize(os.path.join(folder, "selections", name)) == size
		except OSError:
			pass
	return n


def stale(folder, settings):
	"""the pictures of a skin do not have this style"""
	if not supported(folder):
		return False
	mark = _mark(folder)
	if settings["style"] == "aura":
		return bool(mark) and (mark.get("key") is None or _ours(folder, mark) > 0)
	return not mark or mark.get("key") != _key(folder, settings) or set(mark["files"]) != set(_pictures(folder)) or _ours(folder, mark) != len(mark["files"])


def todo(settings, enigma=None):
	enigma = enigma or GlamSkinMaker.ENIGMA
	return [f for f in folders(enigma) if stale(os.path.join(enigma, f), settings)]


# ---------------- the lists that draw their selection themselves ----------------
AURA = {"selectionRow": "background20,veraman,background20,horizontal", "selectionTile": "accent3,veraman,background20,vertical",
	"selectionLine": "background20,secondary,background20,horizontal", "selectionBack": "#45005050"}
MASTER_SECONDARY = "#18b9ce"


def _argb(color, strength, opacity):
	r, g, b = (int(int(color[i:i + 2], 16) * strength / 100.0 + .5) for i in (1, 3, 5))
	return "#%02x%02x%02x%02x" % (255 - int(opacity * 255 / 100.0 + .5), r, g, b)


def xmlValues(folder, settings):
	if settings["style"] == "aura":
		second = skinColors(folder)[0]
		if second == MASTER_SECONDARY:
			return dict(AURA)
		dark = "#45" + _argb(second, 43, 100)[3:]  # a variant: the dark teal of the master in its own colour
		return dict((k, v.replace("veraman", dark).replace(AURA["selectionBack"], dark)) for k, v in AURA.items())
	colors = colorsFor(folder, settings)
	c = [_argb(x, settings["strength"], settings["opacity"]) for x in colors]
	dark = _argb("#000000", 100, settings["opacity"])
	row = {"middle": (dark, c[1], dark, "horizontal"), "across": (c[0], c[1], c[2], "horizontal"),
		"top": (c[1], _argb(colors[1], settings["strength"] * .35, settings["opacity"]), dark, "vertical"), "edges": (c[1], dark, c[1], "vertical")}[settings["direction"]]
	line = _argb(colors[1], 100, 100)
	ends = line if settings["direction"] == "across" else dark
	# no lines: a transparent picture blended over the row
	lines = (ends, line, ends, "horizontal") if settings["lines"] else ("#ff000000", "#ff000000", "#ff000000", "horizontal", "1")
	return {"selectionRow": ",".join(row), "selectionTile": ",".join(row), "selectionLine": ",".join(lines),
		"selectionBack": _argb(colors[1], settings["strength"] * .35, settings["opacity"])}


def writeXml(folder, settings):
	import glob
	values = xmlValues(folder, settings)
	for path in glob.glob(os.path.join(folder, "skin_*_selection.xml")):
		with open(path, "rb") as fd:
			old = fd.read().decode("utf-8")
		new = re.sub(r'(<color name="(selection\w+)" value=")[^"]*(")', lambda m: m.group(1) + values.get(m.group(2), "") + m.group(3) if m.group(2) in values else m.group(0), old)
		if new != old:
			with open(path + ".tmp", "wb") as fd:
				fd.write(new.encode("utf-8"))
			os.rename(path + ".tmp", path)


# ---------------- painting ----------------
def scaleOf(folder):
	"""1 for a skin of 2560 x 1440, 0.75 for 1920 x 1080"""
	try:
		with open(os.path.join(folder, "skin.xml"), "rb") as fd:
			m = re.search(r'<resolution [^>]*yres="(\d+)"', fd.read().decode("utf-8", "replace"))
		return int(m.group(1)) / 1440.0 if m else .75
	except (IOError, OSError):
		return .75


def stretch(source, width, height, scale, left, right, top, bottom):
	"""source: premultiplied (RGBa). left ... bottom: the parts of the source that keep their size"""
	from PIL import Image
	sw, sh = source.size
	part = height / scale / sh
	v = min(1.0, part) * scale
	u = max(.6, min(1.0, part)) * scale  # the corner of a low row gets smaller, but not as small as the row
	t, b = max(1, int(top * v + .5)), max(1, int(bottom * v + .5))
	l, r = max(1, int(left * u + .5)), max(1, int(right * u + .5))
	if l + r > width * .4:
		k = width * .4 / (l + r)
		l, r = max(1, int(l * k + .5)), max(1, int(r * k + .5))
	out = Image.new("RGBa", (width, height))
	for x0, x1, a0, a1 in ((0, left, 0, l), (left, sw - right, l, width - r), (sw - right, sw, width - r, width)):
		for y0, y1, b0, b1 in ((0, top, 0, t), (top, sh - bottom, t, height - b), (sh - bottom, sh, height - b, height)):
			out.paste(source.resize((a1 - a0, b1 - b0), Image.LANCZOS, box=(x0, y0, x1, y1)), (a0, b0))
	return out.convert("RGBA")


def sources(folder):
	from PIL import Image
	out = []
	for name in (ROWS, TILES):
		with Image.open(os.path.join(folder, SOURCE, name)) as image:
			out.append(image.convert("RGBA").convert("RGBa"))
	return out


def aura(source, width, height, scale):
	if width >= 3 * height:
		return stretch(source[0], width, height, scale, 60, 110, 14, 14)
	return stretch(source[1], width, height, scale, 14, 30, 20, 22)


def _ramp(n, stops):
	"""n values along the stops [(place 0..1, value or rgb)], smoothly"""
	out = []
	for i in range(n):
		p = (i + .5) / n
		for (p0, v0), (p1, v1) in zip(stops, stops[1:]):
			if p <= p1:
				break
		t = min(1.0, max(0.0, (p - p0) / float(p1 - p0)))
		t = t * t * (3 - 2 * t)
		out.append(tuple(int(a + (b - a) * t + .5) for a, b in zip(v0, v1)) if isinstance(v0, tuple) else int(v0 + (v1 - v0) * t + .5))
	return out


def gradient(colors, settings, width, height, scale):
	from PIL import Image, ImageChops, ImageDraw
	rgb = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in colors]

	def strip(mode, values, across):
		image = Image.new(mode, (len(values), 1) if across else (1, len(values)))
		image.putdata(values)
		return image.resize((width, height), Image.NEAREST)
	hue = strip("RGB", _ramp(width, [(0, rgb[0]), (.5, rgb[1]), (1, rgb[2])]), True)
	full = int(settings["strength"] * 255 / 100.0 + .5)
	how = settings["direction"]
	if how == "middle":
		light = strip("L", _ramp(width, [(0, 0), (.5, full), (1, 0)]), True)
	elif how == "top":
		light = strip("L", _ramp(height, [(0, full), (1, 0)]), False)
	elif how == "edges":
		light = strip("L", _ramp(height, [(0, full), (.5, full // 10), (1, full)]), False)
	else:
		light = Image.new("L", (width, height), full)
	out = ImageChops.multiply(hue, Image.merge("RGB", (light,) * 3))
	alpha = Image.new("L", (width, height), int(settings["opacity"] * 255 / 100.0 + .5))
	thick = max(1, int(3 * scale + .5))
	corners = min(int(settings["corners"] / .75 * scale + .5), height // 2, width // 2)
	mask = None
	if corners:
		big = Image.new("L", (width * 4, height * 4), 0)
		ImageDraw.Draw(big).rounded_rectangle((0, 0, width * 4 - 1, height * 4 - 1), corners * 4, fill=255)
		mask = big.resize((width, height), Image.LANCZOS)
	if settings["lines"]:
		if how == "across" or corners:
			bright = Image.new("L", (width, height), 255)
		else:
			bright = strip("L", _ramp(width, [(0, 0), (.3, 255), (.7, 255), (1, 0)]), True)
		edge = Image.new("L", (width, height), 0)
		draw = ImageDraw.Draw(edge)
		if corners:  # a line all round
			big = Image.new("L", (width * 4, height * 4), 0)
			ImageDraw.Draw(big).rounded_rectangle((0, 0, width * 4 - 1, height * 4 - 1), corners * 4, outline=255, width=thick * 4)
			edge = big.resize((width, height), Image.LANCZOS)
		else:
			draw.rectangle((0, 0, width - 1, thick - 1), fill=255)
			draw.rectangle((0, height - thick, width - 1, height - 1), fill=255)
		edge = ImageChops.multiply(edge, bright)
		out = Image.composite(hue, out, edge)
		alpha = ImageChops.lighter(alpha, edge)
	if mask:
		alpha = ImageChops.multiply(alpha, mask)
	out.putalpha(alpha)
	return out


def make(folder, settings, progress=None):
	"""every selection of a skin in the style of the settings; returns how many. An old picture is replaced only by a finished one,
	never written over: it may be the same file as in the variant that is being replaced"""
	from PIL import Image
	names = _pictures(folder)
	base = os.path.join(folder, "selections")
	scale = scaleOf(folder)
	source = sources(folder) if settings["style"] == "aura" else None
	colors = colorsFor(folder, settings)
	files, made = {}, {}
	mark = os.path.join(base, MARK)
	if os.path.isfile(mark):
		os.remove(mark)
	if names and settings["style"] != "aura":  # already now: a stopped run leaves pictures of both styles
		with open(mark, "w") as fd:
			json.dump({"key": None, "files": files}, fd)
	for i, name in enumerate(names):
		path = os.path.join(base, name)
		with Image.open(path) as image:
			size = image.size
		if size not in made:
			made[size] = aura(source, size[0], size[1], scale) if source else gradient(colors, settings, size[0], size[1], scale)
		made[size].save(path + ".tmp", "PNG")
		os.rename(path + ".tmp", path)
		files[name] = os.path.getsize(path)
		if progress:
			progress(i + 1, len(names))
	writeXml(folder, settings)
	if settings["style"] != "aura":
		with open(mark + ".tmp", "w") as fd:
			json.dump({"key": _key(folder, settings), "files": files}, fd, sort_keys=True)
		os.rename(mark + ".tmp", mark)
	return len(names)


# ---------------- the sample in the setup ----------------
def preview(job, out):
	"""job: {"settings", "folder", "width", "height", "texts": [row, tile]}"""
	from PIL import Image, ImageDraw
	import GlamPreview
	folder = os.path.join(GlamSkinMaker.ENIGMA, job["folder"])
	settings = clean(job["settings"])
	width, height = job["width"], job["height"]
	z = height / 270.0
	scale = z * .75
	GlamPreview.REGULAR = os.path.join(GlamSkinMaker.ENIGMA, "GACommon", "fonts", "aurar.ttf")
	source = sources(folder) if settings["style"] == "aura" else None
	colors = colorsFor(folder, settings)
	canvas = Image.new("RGBA", (width, height), (10, 14, 22, 255))
	draw = ImageDraw.Draw(canvas)
	for x in range(0, width, max(1, int(26 * z))):  # something behind, so that the opacity shows
		draw.line((x, 0, x - height // 2, height), fill=(38, 48, 66, 255), width=max(1, int(7 * z)))
	row, tile = job.get("texts") or ("GlamourAura", "GlamourAura")

	def put(x, y, w, h, text, size):
		x, y, w, h = (int(v * z + .5) for v in (x, y, w, h))
		image = aura(source, w, h, scale) if source else gradient(colors, settings, w, h, scale)
		canvas.alpha_composite(image, (x, y))
		font = GlamPreview._font(int(size * z))
		draw.text((x + int(22 * z), y + h // 2), text, font=font, fill=(200, 234, 255, 255), anchor="lm")
	put(10, 12, 880, 50, row, 32)
	put(10, 82, 880, 176, row, 40)
	put(920, 12, 390, 246, tile, 32)
	canvas.convert("RGB").save(out)


if __name__ == "__main__":
	import sys
	if len(sys.argv) == 4 and sys.argv[1] == "--preview":
		with open(sys.argv[2]) as fd:
			preview(json.load(fd), sys.argv[3])
