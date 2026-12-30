# -*- coding: utf-8 -*-
# GlamourAura colorizer engine: Pillow only (no numpy), pngquant for the 8-bit pictures.
#
# What is recolored: the pixels whose hue is cyan/blue (the accent of the master skin),
# in proportion to how colorful they are. The luminance of every pixel is kept, so glows,
# shadows and highlights stay as they are; red/green/yellow/orange/grey stay untouched.
# The new color is a gradient over the colored part of each picture.
#
# Bit depth: a 32-bit picture stays 32-bit, an 8-bit picture stays 8-bit (pngquant,
# the same libimagequant as on a PC) unless the caller asks for another mode.
from __future__ import division

import math
import os
import subprocess
from PIL import Image, ImageChops

LUMA = (299, 587, 114)  # the weights of Pillow's RGB -> L

# hue band that is recolored, in Pillow HSV units (0..255 = 0..360 degrees)
HUE_FROM = (162.0, 174.0)  # ramps in between
HUE_TO = (240.0, 255.0)
STRENGTH = 1.3  # saturation -> weight (fitted on the hand-made Berry pictures)


def luma(rgb):
	return (rgb[0] * LUMA[0] + rgb[1] * LUMA[1] + rgb[2] * LUMA[2]) / 1000.0


from GlamColorMath import hexColor, gradientHS  # noqa: F401 (also used by GlamPresets through here)


def chromaStops(colors):
	"""the chroma (color minus its own luminance) of every stop of the gradient"""
	out = []
	for c in colors:
		c = hexColor(c) if isinstance(c, str) else tuple(c)
		l = luma(c)
		out.append(tuple(v - l for v in c))
	return out


def chromaAt(stops, t):
	if len(stops) == 1:
		return stops[0]
	x = t * (len(stops) - 1)
	i = min(int(x), len(stops) - 2)
	f = x - i
	return tuple(a * (1 - f) + b * f for a, b in zip(stops[i], stops[i + 1]))


# ---------------- the gradient as a table of 256 places: colour stops and softer transitions ----------------
# stops: where every colour of the gradient sits (0..1), None = spread evenly.
# transition: "normal" (straight between the colours), "soft", "softer" (the colours melt over a wider stretch).
from GlamColorMath import TRANSITION_SIGMA  # noqa: E402


from GlamColorMath import stopPositions, _evenPlace, _blur  # noqa: E402 (also without Pillow)


_TABLES = {}


def gradientTable(preset, kind="hs"):
	"""the gradient of a preset at 256 places: kind "hs" -> (hue 0..1, saturation 0..1), "chroma" -> chroma (r, g, b)"""
	key = (kind, tuple(preset["gradient"]), tuple(preset.get("stops") or ()), preset.get("transition") or "normal")
	if key not in _TABLES:  # once per run, not once per picture
		_TABLES[key] = _gradientTable(preset, kind)
	return _TABLES[key]


def _gradientTable(preset, kind):
	colors = preset["gradient"]
	positions = stopPositions(len(colors), preset.get("stops"))
	places = [_evenPlace(i / 255.0, positions) for i in range(256)]
	sigma = TRANSITION_SIGMA.get(preset.get("transition") or "normal", 0.0)
	if kind == "chroma":
		stops = chromaStops(colors)
		return _blur([chromaAt(stops, x) for x in places], sigma)
	from GlamColorMath import hsTable
	return hsTable(preset)


def _hueTable():
	def w(h):
		h = h * 360.0 / 255.0
		a = min(max((h - HUE_FROM[0]) / (HUE_FROM[1] - HUE_FROM[0]), 0.0), 1.0)
		b = min(max((HUE_TO[1] - h) / (HUE_TO[1] - HUE_TO[0]), 0.0), 1.0)
		return int(round(255 * a * b))
	return [w(h) for h in range(256)]


HUE_TABLE = _hueTable()
GAIN_TABLE = [min(255, int(round(v * STRENGTH))) for v in range(256)]


def _limitTable(up, down):
	"""how much of the chroma fits at a luminance without clipping (0..255 scale):
	the brightest channel may not pass 255 and the darkest not go under 0 (hue kept)"""
	up, down = max(up, 1.0), max(down, 1.0)
	return [int(round(255 * min(1.0, (255 - l) / up, l / down))) for l in range(256)]


# where the first color of the gradient goes: the names of 1.0 .. 1.8 and their opposites
OPPOSITE = {"left": "horizontal", "up": "vertical", "diagonal_back": "diagonal", "diagonal_down_left": "diagonal_up"}
DIRECTIONS = ("horizontal", "left", "vertical", "up", "diagonal", "diagonal_back", "diagonal_up", "diagonal_down_left")


def _accentMask(rgb, a):
	"""weight of every pixel (how much it belongs to the accent) and the box of the colored part"""
	hh, ss, vv = rgb.convert("HSV").split()
	# its hue and its saturation (not its brightness, so the dark parts of a glow change color too)
	weight = ImageChops.multiply(hh.point(HUE_TABLE), ss.point(GAIN_TABLE))
	strong = ImageChops.multiply(ss.point(lambda v: 255 if v > 76 else 0), a.point(lambda v: 255 if v > 76 else 0))
	box = ImageChops.multiply(strong, hh.point(lambda v: 255 if HUE_TABLE[v] > 127 else 0)).getbbox()
	return hh, ss, vv, weight, box


def _tMap(size, box, direction):
	"""an 'L' image: where every pixel is on the gradient (0 = first color, 255 = last).
	box: the part the gradient spans (left, top, right, bottom), outside it the end colors"""
	if direction in OPPOSITE:  # the same gradient from its other end
		return ImageChops.invert(_tMap(size, box, OPPOSITE[direction]))
	w, h = size
	x0, y0, x1, y1 = box
	def ramp(n, lo, hi):
		span = max(1, hi - 1 - lo)
		return [int(round(255 * min(max((i - lo) / span, 0.0), 1.0))) for i in range(n)]
	horizontal = Image.new("L", (w, 1))
	horizontal.putdata(ramp(w, x0, x1))
	horizontal = horizontal.resize((w, h), Image.Resampling.NEAREST)
	vertical = Image.new("L", (1, h))
	vertical.putdata(ramp(h, y0, y1))
	vertical = vertical.resize((w, h), Image.Resampling.NEAREST)
	if direction == "vertical":
		return vertical
	if direction == "diagonal":  # top left -> bottom right
		return ImageChops.add(horizontal, vertical, scale=2.0)
	if direction == "diagonal_up":  # bottom left -> top right
		return ImageChops.add(horizontal, ImageChops.invert(vertical), scale=2.0)
	return horizontal


def _box(size, box, fit):
	if fit == "image" or not box:
		return (0, 0) + tuple(size)
	return box


def recolorImage(image, stops, direction="horizontal", fit="content", table=None):
	"""soft painting (luminance kept); stops: chromaStops() (or table: gradientTable(preset, "chroma")); returns RGBA"""
	rgba = image.convert("RGBA")
	w, h = rgba.size
	r, g, b, a = rgba.split()
	rgb = Image.merge("RGB", (r, g, b))
	hh, ss, vv, weight, box = _accentMask(rgb, a)
	if weight.getbbox() is None:
		return rgba
	t = _tMap((w, h), _box((w, h), box, fit), direction)
	if table is None:
		table = [chromaAt(stops, i / 255.0) for i in range(256)]
	up = max(max(c) for c in table)
	down = max(-min(c) for c in table)
	lum = rgb.convert("L")
	limit = lum.point(_limitTable(up, down))
	chans = []
	for ch in range(3):
		p = ImageChops.multiply(t.point([int(round(max(c[ch], 0))) for c in table]), limit)
		n = ImageChops.multiply(t.point([int(round(max(-c[ch], 0))) for c in table]), limit)
		chans.append(ImageChops.subtract(ImageChops.add(lum, p), n))
	out = Image.composite(Image.merge("RGB", chans), rgb, weight)
	out.putalpha(a)
	return out


# ---------------- HSV model ("vivid": how the hand-made Mango, Lime and Rose were painted) ----------------
# new hue and saturation from the gradient, the brightness (V) of every pixel kept (times "brightness").

def recolorImageHSV(image, colors, brightness=1.0, direction="horizontal", fit="content", table=None):
	"""vivid painting (brightness kept); colors: the gradient ('#rrggbb') or table: gradientTable(preset); returns RGBA"""
	rgba = image.convert("RGBA")
	w, h = rgba.size
	r, g, b, a = rgba.split()
	rgb = Image.merge("RGB", (r, g, b))
	hh, ss, vv, weight, box = _accentMask(rgb, a)
	if weight.getbbox() is None:
		return rgba
	t = _tMap((w, h), _box((w, h), box, fit), direction)
	if table is None:
		table = [gradientHS(colors, i / 255.0) for i in range(256)]
	hue = t.point([int(round(c[0] * 255)) % 256 for c in table])
	sat = ImageChops.multiply(t.point([int(round(c[1] * 255)) for c in table]), ss)
	val = vv if brightness == 1.0 else vv.point(lambda v: min(255, int(round(v * brightness))))
	target = Image.merge("HSV", (hue, sat, val)).convert("RGB")
	out = Image.composite(target, rgb, weight)
	out.putalpha(a)
	return out


# ---------------- what kind of picture: the direction of the gradient per category ----------------
# (category, group, rule): the first rule that fits a picture's path decides; rules are fnmatch patterns
import fnmatch
CATEGORY_RULES = (
	("title", "panels", ("menu/title_aura*",)),  # the big title picture (1920 x 135), before glows: menu/*aura* would take it
	("selections", "selections", ("selections/*",)),
	("vhalos", "panels", ()),  # pictures with "halo" in the name, tall: see category()
	("hhalos", "panels", ()),  # ... and wide (the halos of the windows: their bright edge is at the top)
	# the big aura panels of the channel list, the event view and the satfinder, each with a direction of its own
	# (before the glows: menu/*aura* would take them; by default they follow the panels as before)
	("chanselaura", "panels", ("menu/chanselaura*",)),
	("eventviewaura", "panels", ("menu/eventviewaura*",)),
	("satfinderaura", "panels", ("menu/satfinderaura*",)),
	# the halos of the infobars and the movie infobar: wide halos without "halo" in the name, their bright edge is at the bottom
	("ibhalos", "panels", ("infobar/infobar_chname*", "infobar/infobar_moviename*")),
	# single pictures with a direction of their own (by default as their group)
	("triangle", "panels", ("menu/triangle*",)),
	("cpupanel", "panels", ("infobar/infobar_cpu.png",)),
	("weatherpanel", "panels", ("menu/weather_back*",)),
	("digitalclock", "panels", ("menu/clock_back*",)),
	("clock", "panels", ("clock/*",)),  # the analogue clock; its hands: see directionFor()
	("glows", "panels", ("menu/accentglow*", "menu/clockglow*", "menu/*aura*")),
	("menu", "panels", ("menu/*",)),
	("infobar", "panels", ("infobar/*",)),
	("epg", "panels", ("epg/*",)),
	("window", "panels", ("window/*",)),
	("buttons", "icons", ("buttons/*",)),
	("ecm", "icons", ("ecm/*",)),
	("weather", "icons", ("WeatherIcons/*",)),
	("mediaicons", "icons", ("icons/audio/*", "icons/codecs/*", "icons/resolution/*", "icons/dab/*")),
	("infobaricons", "icons", ("icons/infobar/*", "icons/tuner/*", "icons/network/*", "icons/curve/*")),
	("othericons", "icons", ("icons/*", "extensions/*", "switches/*")),  # not "icons": that is the group
	("pointers", "pointers", ("pointers/*",)),
	("spinner", "spinner", ("spinner/*",)),
	("other", "panels", ("*",)),
)
CATEGORY_NAMES = tuple(c for c, g, r in CATEGORY_RULES)
GROUP_NAMES = ("selections", "panels", "icons", "pointers", "spinner")
# the frames of an animation must all have the same colors: their gradient spans the whole picture
FIT = {"spinner": "image"}
# categories with a direction of their own unless the user sets that category (or the picture) himself:
# a tall halo looks best with a horizontal gradient, a wide one with a vertical
# (the wide halos: the last color is at their bright edge, so it is the same in the infobars and the windows)
CATEGORY_DIRECTION = {"vhalos": "horizontal", "hhalos": "up", "ibhalos": "vertical", "clock": "diagonal"}
# the hands of the analogue clock: painted while they point at 12, from the centre to the tip, then turned (makeHands)
HANDS = ("hour", "minute", "second")
HAND_FRAMES = "clock/hands/"
HAND_DIRECTION = "up"
# where the pictures' sizes are read (the same paths in every variant)
ROOT = os.path.join(os.environ.get("GLAM_ENIGMA", "/usr/share/enigma2"), "GlamourAuraFHD-ATV")
_SIZES = {}


def pngSize(rel):
	"""(width, height) from the PNG header of the master's picture, without Pillow; None if unknown"""
	if rel not in _SIZES:
		size = None
		try:
			with open(os.path.join(ROOT, rel), "rb") as fd:
				head = fd.read(24)
			if head[:8] == b"\x89PNG\r\n\x1a\n":
				size = (int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big"))
		except (IOError, OSError):
			pass
		_SIZES[rel] = size
	return _SIZES[rel]


def _haloCategory(rel):
	size = pngSize(rel)
	if size:
		return "vhalos" if size[1] >= size[0] else "hhalos"
	name = os.path.basename(rel).lower()
	return "hhalos" if ("bottom" in name or "top" in name) else "vhalos"


def category(rel):
	"""(category, group) of a picture, from its path in the skin"""
	rel = rel.replace("\\", "/")
	if fnmatch.fnmatchcase(os.path.basename(rel).lower(), "*halo*"):
		return _haloCategory(rel), "panels"
	for cat, group, rules in CATEGORY_RULES:
		for rule in rules:
			if fnmatch.fnmatchcase(rel, rule):
				return cat, group
	return "other", "panels"


def _settingFor(setting, rel, fallback):
	"""setting: one value for all, or a dict whose keys are, from the strongest:
	a path or pattern (icons/audio, menu/accentglow*, buttons/key_ok_big.png), a category, a group, "default"."""
	if not isinstance(setting, dict):
		return setting or fallback
	rel = rel.replace("\\", "/")
	paths = [k for k in setting if "/" in k or "*" in k or k.endswith(".png")]
	best = None
	for k in paths:
		pattern = k.rstrip("/")
		if fnmatch.fnmatchcase(rel, pattern) or fnmatch.fnmatchcase(rel, pattern + "/*"):
			if best is None or len(k) > len(best):
				best = k
	if best is not None:
		return setting[best]
	cat, group = category(rel)
	for key in (cat, group, "default", "all"):
		if key in setting:
			return setting[key]
	return fallback


def directionFor(preset, rel):
	setting = preset.get("direction")
	cat = category(rel)[0]
	if rel.replace("\\", "/").startswith("clock/hand_"):
		return HAND_DIRECTION
	if cat in CATEGORY_DIRECTION:
		own = isinstance(setting, dict) and (cat in setting or any(("/" in k or "*" in k or k.endswith(".png")) and
			(fnmatch.fnmatchcase(rel, k.rstrip("/")) or fnmatch.fnmatchcase(rel, k.rstrip("/") + "/*")) for k in setting))
		if not own:
			return CATEGORY_DIRECTION[cat]
	return _settingFor(setting, rel, "horizontal")


def paintImage(image, preset, rel):
	"""a picture of the skin in the colours of a preset (direction, fit, stops, transition), RGBA"""
	direction = directionFor(preset, rel)
	fit = fitFor(preset, rel)
	if preset.get("paint", "hue") == "hue":
		return recolorImageHSV(image, preset["gradient"], preset.get("brightness", 1.0), direction, fit, gradientTable(preset, "hs"))
	return recolorImage(image, None, direction, fit, gradientTable(preset, "chroma"))


def fitFor(preset, rel):
	cat, group = category(rel)
	return _settingFor(preset.get("fit"), rel, FIT.get(cat, FIT.get(group, "content")))


# the glow round the hands: (blur radius on the screen, strength); made from their own shape and colours
GLOWS = {"none": None, "minimal": (2.0, .28), "subtle": (2.6, .55), "strong": (3.5, 1.2)}
GLOW = "subtle"
HANDS_INFO = "hands.json"  # in clock/hands: the glow that the pictures there have


def handsGlow(folder):
	"""the glow of the ready positions in <skin>/clock; None if there are none, "?" if their making was stopped"""
	import json
	try:
		with open(os.path.join(folder, "hands", HANDS_INFO)) as fd:
			return json.load(fd).get("glow", "?")
	except (IOError, OSError, ValueError, AttributeError):
		return None


def _writeInfo(folder, glow):
	import json
	target = os.path.join(folder, "hands")
	if not os.path.isdir(target):
		os.makedirs(target)
	with open(os.path.join(target, HANDS_INFO), "w") as fd:
		json.dump({"glow": glow}, fd)


def _values(image):
	return list(image.get_flattened_data() if hasattr(image, "get_flattened_data") else image.getdata())


def glowHand(hand, glow):
	"""a hand (twice the size of the screen) with its glow under it"""
	if not GLOWS.get(glow):
		return hand
	from PIL import ImageFilter
	radius, strength = GLOWS[glow]
	small = hand.resize((hand.size[0] // 2, hand.size[1] // 2), Image.Resampling.BOX)
	alpha = small.getchannel("A")
	# its colour changes along the hand: at every height the mean of the coloured pixels near it, so the light middle
	# of the hand glows in the colours next to it and not in white
	weight = ImageChops.multiply(alpha, small.convert("RGB").convert("HSV").getchannel("S"))
	height = small.size[1]
	def rows(channel):
		return [v * 1000.0 for v in _values(ImageChops.multiply(channel, weight).convert("F").resize((1, height), Image.Resampling.BOX))]
	sums = [rows(c) for c in small.convert("RGB").split()]
	total = [v * 1000.0 for v in _values(weight.convert("F").resize((1, height), Image.Resampling.BOX))]
	near = [math.exp(-(k * k) / 128.0) for k in range(-24, 25)]
	column = []
	for y in range(height):
		span = [(y + k, n) for k, n in zip(range(-24, 25), near) if 0 <= y + k < height]
		w = sum(total[i] * n for i, n in span)
		if w <= 0:
			column.append((255, 255, 255))  # a hand without any colour
			continue
		c = [sum(s[i] * n for i, n in span) * 255.0 / w for s in sums]
		low, top = min(c), max(max(c), 1.0)
		# full brightness, more saturated
		column.append(tuple(int(round(max(0.0, 255.0 * (v - .8 * low) / max(top - .8 * low, 1.0)))) for v in c))
	line = Image.new("RGB", (1, height))
	line.putdata(column)
	vivid = line.resize(small.size, Image.Resampling.NEAREST)
	vivid.putalpha(alpha.filter(ImageFilter.GaussianBlur(radius)).point(lambda v: min(255, int(round(v * strength)))))
	out = vivid.resize(hand.size, Image.Resampling.BICUBIC)
	out.alpha_composite(hand)
	return out


def makeHands(folder, names=HANDS, glow=GLOW, target=None, progress=None):
	"""clock/hand_<name>.png (twice the size, pointing at 12, without a glow) -> clock/hands/<name>_00.png .. _59.png; returns the files"""
	out = []
	target = target or os.path.join(folder, "hands")
	names = [n for n in names if os.path.isfile(os.path.join(folder, "hand_%s.png" % n))]
	for name in names:
		if not os.path.isdir(target):
			os.makedirs(target)
		with Image.open(os.path.join(folder, "hand_%s.png" % name)) as image:
			image.load()
			hand = glowHand(image.convert("RGBA"), glow)
		size = (hand.size[0] // 2, hand.size[1] // 2)
		for i in range(60):
			path = os.path.join(target, "%s_%02d.png" % (name, i))
			hand.rotate(-6 * i, resample=Image.Resampling.BICUBIC).resize(size, Image.Resampling.BOX).save(path, "PNG", compress_level=1)
			out.append(path)
			if progress:
				progress(len(out), len(names) * 60)
	return out


def trimHands(paths):
	"""cuts the empty part round the ready positions of a hand. Where the rest belongs is written in the file itself (the
	chunk oFFs of PNG), for the renderer GlamClock. A picture of 245 x 245 needs 240 KB of graphics memory, the hand in it 25"""
	import struct
	import zlib
	for path in paths:
		with open(path, "rb") as fd:
			if fd.read(41)[37:41] == b"oFFs":
				continue  # done before
		with Image.open(path) as image:
			image.load()
			box = image.convert("RGBA").getchannel("A").getbbox() or (0, 0, 1, 1)
			options = {"transparency": image.info["transparency"]} if "transparency" in image.info else {}
			image.crop(box).save(path + ".new", "PNG", **options)
		with open(path + ".new", "rb") as fd:
			data = fd.read()
		chunk = b"oFFs" + struct.pack(">iiB", box[0], box[1], 0)
		with open(path + ".new", "wb") as fd:  # right after IHDR
			fd.write(data[:33] + struct.pack(">I", 9) + chunk + struct.pack(">I", zlib.crc32(chunk) & 0xffffffff) + data[33:])
		os.rename(path + ".new", path)


def _handKey(key, glow):
	return "hand2" + key + glow  # 2: trimmed


def remakeHands(skin, glow, progress=None):
	"""the 180 positions of a skin again, with another glow; every picture is replaced when it is ready"""
	folder = os.path.join(skin, "clock")
	tmp = os.path.join(folder, "hands", "new")  # inside hands: nothing of a stopped work gets into a variant
	import shutil
	shutil.rmtree(tmp, ignore_errors=True)
	try:
		made = makeHands(folder, HANDS, glow, tmp, progress)
		if made and os.path.exists(PNGQUANT):
			pngquantBatch(made, chunk=60)
		trimHands(made)
		_writeInfo(folder, "?")
		state = readState(skin)
		for path in made:
			rel = HAND_FRAMES + os.path.basename(path)
			source = "clock/hand_%s.png" % os.path.basename(path).split("_")[0]
			if source in state:
				state[rel] = [state[source][0], _handKey(state[source][1], glow), _fileSize(path)]
			os.rename(path, os.path.join(folder, "hands", os.path.basename(path)))
		if state:
			_writeState(skin, state)
		_writeInfo(folder, glow)
	finally:
		shutil.rmtree(tmp, ignore_errors=True)
	return len(made)


PNGQUANT = "/usr/bin/pngquant"

# pictures that hardcoded screens need in their own color (remote control keys etc.):
# a color word at the start of the name or of a part of it (key_blue, vkey_red_l, redx),
# but not inside a word (configured, wired)
import re
KEEP_NAME = re.compile(r"(^|[_\-. ])(blue|grey|gray|green|yellow|red)", re.I)


def keepColor(rel):
	return bool(KEEP_NAME.search(os.path.basename(rel)))


def pngquantBatch(paths, pngquant=PNGQUANT, chunk=50, progress=None):
	"""quantizes RGBA files in place to 8-bit in a few pngquant runs; returns the ones that failed"""
	failed = []
	for i in range(0, len(paths), chunk):
		if progress:
			progress(i, len(paths))
		part = paths[i:i + chunk]
		try:
			subprocess.check_call([pngquant, "--force", "--speed", "3", "--ext", ".png", "256"] + part)
		except (OSError, subprocess.CalledProcessError):
			failed.extend(part)  # pngquant leaves a file it can not do as it was
	return failed


def _recolorOne(job):
	"""worker: (src, dst, rel, preset) -> ("8bit"|"32bit"|"copied", dst)"""
	src, dst, rel, preset = job
	if preset.get("scale"):  # not a variant: the skin in another resolution
		import GlamRes
		return GlamRes.scalePicture(src, dst, rel, preset["scale"])
	folder = os.path.dirname(dst)
	if not os.path.isdir(folder):
		try:
			os.makedirs(folder)
		except OSError:
			pass
	with Image.open(src) as image:
		image.load()
		mode = image.mode
		if rel in preset.get("keep", ()) or keepColor(rel) or mode in ("L", "LA", "1", "I", "I;16"):
			import shutil
			shutil.copyfile(src, dst)
			return "copied", dst
		out = paintImage(image, preset, rel)
	# black under the fully transparent pixels (Photoshop writes white there): what enigma2 blends over them would turn grey
	out = Image.composite(out, Image.new("RGBA", out.size, (0, 0, 0, 0)), out.getchannel("A").point(lambda v: 255 if v else 0))
	if mode in ("P", "PA"):
		out.save(dst, "PNG")
		return "8bit", dst
	(out.convert("RGB") if mode == "RGB" else out).save(dst, "PNG")
	return "32bit", dst


def cpuCount():
	try:
		return max(1, len(os.sched_getaffinity(0)))
	except (AttributeError, OSError):
		return max(1, os.cpu_count() or 1)


def memAvailableMB():
	try:
		with open("/proc/meminfo") as fd:
			for line in fd:
				if line.startswith("MemAvailable:"):
					return int(line.split()[1]) // 1024
	except (OSError, ValueError):
		pass
	return 0


def defaultWorkers():
	"""as many processes as cores (they run at low priority, so the GUI still comes first),
	at most 6, and only as many as the free memory allows (a full-screen picture needs about 80 MB)"""
	workers = min(cpuCount(), 6)
	mem = memAvailableMB()
	if mem:
		workers = min(workers, max(1, (mem - 150) // 80))
	return max(1, workers)


def quantizeWorkers():
	"""pngquant processes at the same time: one per core (at most 6), about 40 MB each"""
	workers = min(cpuCount(), 6)
	mem = memAvailableMB()
	if mem:
		workers = min(workers, max(1, (mem - 100) // 40))
	return max(1, workers)


def _fileSize(path):
	try:
		return os.path.getsize(path)
	except OSError:
		return 0


def _lowPriority():
	try:
		os.nice(10)
	except OSError:
		pass


RUNNING = []  # the worker and pngquant processes of the current run


def stopAll():
	"""ends every worker and pngquant of the current run (the build was stopped)"""
	for p in list(RUNNING):
		try:
			p.kill()
		except OSError:
			pass
	del RUNNING[:]


def _runWorkers(chunks, preset, progress, total):
	"""no multiprocessing module on the receivers: plain python3 processes, each with a job file;
	every finished picture is reported as one line "kind<TAB>path" on its stdout"""
	import json
	import select
	import tempfile
	procs = []
	for chunk in chunks:
		fd, job = tempfile.mkstemp(prefix="glamcolor", suffix=".json")
		with os.fdopen(fd, "w") as f:
			json.dump({"preset": preset, "jobs": chunk}, f)
		p = subprocess.Popen([_python(), os.path.abspath(__file__), "--worker", job], stdout=subprocess.PIPE, preexec_fn=_lowPriority)
		procs.append((p, job))
		RUNNING.append(p)
	results = []
	buffers = {p.stdout.fileno(): b"" for p, job in procs}
	open_ = {p.stdout.fileno(): p for p, job in procs}
	while open_:
		ready, _, _ = select.select(list(open_), [], [], 1.0)
		for fd in ready:
			data = os.read(fd, 65536)
			if not data:
				del open_[fd]
				continue
			buffers[fd] += data
			while b"\n" in buffers[fd]:
				line, buffers[fd] = buffers[fd].split(b"\n", 1)
				kind, path = line.decode("utf-8").split("\t", 1)
				results.append((kind, path))
				if progress:
					progress("recolor", len(results), total)
	for p, job in procs:
		p.wait()
		try:
			os.remove(job)
		except OSError:
			pass
	return results


def _python():
	"""the python3 that runs the workers (inside enigma2 sys.executable is not python)"""
	import sys
	exe = sys.executable or ""
	return exe if "python" in os.path.basename(exe) else "/usr/bin/python3"


def _worker(jobfile):
	import json
	import sys
	with open(jobfile) as f:
		data = json.load(f)
	preset = data["preset"]
	for src, dst, rel in data["jobs"]:
		kind, path = _recolorOne((src, dst, rel, preset))
		sys.stdout.write("%s\t%s\n" % (kind, path))
		sys.stdout.flush()


# ---------------- what a picture was made from: the ones that would come out the same are kept ----------------
STATE = "colorizer_png.json"  # in the folder of a variant
ENGINE = 1  # one higher when the painting itself changes, so that every picture is made again


def fileHash(path):
	import hashlib
	digest = hashlib.sha1()
	with open(path, "rb") as fd:
		digest.update(fd.read())
	return digest.hexdigest()[:16]


def pictureKey(preset, rel):
	"""everything of a preset that shows on this picture; the fonts and the colours of the XMLs do not"""
	import hashlib
	import json
	if rel in preset.get("keep", ()) or keepColor(rel):
		what = "copy"
	else:
		what = [ENGINE, preset["gradient"], preset.get("stops"), preset.get("transition") or "normal", preset.get("paint", "hue"),
			preset.get("brightness", 1.0), directionFor(preset, rel), fitFor(preset, rel)]
	return hashlib.sha1(json.dumps(what, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def readState(folder):
	import json
	try:
		with open(os.path.join(folder, STATE)) as fd:
			data = json.load(fd)
		return data if isinstance(data, dict) else {}
	except (IOError, OSError, ValueError):
		return {}


def _writeState(folder, state):
	import json
	path = os.path.join(folder, STATE)
	with open(path + ".tmp", "w") as fd:
		json.dump(state, fd, separators=(",", ":"), sort_keys=True)
	os.rename(path + ".tmp", path)


def _keepPicture(old, new):
	"""the picture of the old variant for the new one: a second name of the same file, or a copy"""
	folder = os.path.dirname(new)
	if not os.path.isdir(folder):
		os.makedirs(folder)
	try:
		os.link(old, new)
	except OSError:
		import shutil
		shutil.copy2(old, new)


def recolorTree(src, dst, preset, progress=None, workers=None, previous=None):
	"""recolors every PNG of the skin folder src into dst (same layout), keeping each bit depth.
	preset: {"gradient": ["#rrggbb", ...], "paint": "hue"|"luminance", "brightness": 1.0, "keep": [...]}
	progress(step, done, total): step is "recolor", "pngquant" or "done"
	workers: processes; None = as many as the receiver's cores and memory allow
	previous: the folder of the variant that this one replaces: its pictures that would come out the same are kept"""
	if workers is None:
		workers = defaultWorkers()
	preset = dict(preset)
	preset["keep"] = sorted(preset.get("keep", ()))
	pictures = []
	state = {}
	oldState = readState(previous) if previous else {}
	import GlamSelect
	skipSelections = GlamSelect.supported(src)
	kept = 0

	def same(rel):
		"""the old variant has this picture, made from the same source with the same settings, and nobody changed it since"""
		was = oldState.get(rel)
		if not was or was[:2] != state[rel][:2]:
			return False
		return _fileSize(os.path.join(previous, rel)) == was[2]

	for root, dirs, files in os.walk(src):
		for name in sorted(files):
			if name.lower().endswith(".png"):
				s = os.path.join(root, name)
				rel = os.path.relpath(s, src)
				if rel.replace(os.sep, "/").startswith(HAND_FRAMES):
					continue  # made below from the painted hands
				if skipSelections and os.path.dirname(rel) == "selections":  # made after this from selections/source (GlamSelect)
					continue
				state[rel] = [fileHash(s), pictureKey(preset, rel), 0]
				if same(rel):
					_keepPicture(os.path.join(previous, rel), os.path.join(dst, rel))
					kept += 1
					continue
				pictures.append((s, os.path.join(dst, rel), rel))
	total = len(pictures)
	stats = {"32bit": 0, "8bit": 0, "copied": 0, "octree": 0, "workers": workers, "kept": kept}
	workers = min(workers, max(1, total // 8))  # a few pictures: not worth the start of more processes
	if progress and total:
		progress("recolor", 0, total)
	if workers > 1 and total > 1:
		# the biggest pictures first, dealt round so every process gets a fair share
		order = sorted(pictures, key=lambda j: -os.path.getsize(j[0]))
		chunks = [order[i::workers] for i in range(workers)]
		results = _runWorkers(chunks, preset, progress, total)
	else:
		results = []
		for s, d, rel in pictures:
			results.append(_recolorOne((s, d, rel, preset)))
			if progress:
				progress("recolor", len(results), total)
	quant = []
	for kind, path in results:
		stats[kind] += 1
		if kind == "8bit":
			quant.append(path)
	# the hands of the clock: turned again only if the painted one is new
	hands = []
	glow = handsGlow(os.path.join(src, "clock"))
	glow = glow if glow in GLOWS else GLOW  # as the master's: the setting is for all the skins
	for name in HANDS:
		rel = "clock/hand_%s.png" % name
		if rel not in state:
			continue
		frames = [HAND_FRAMES + "%s_%02d.png" % (name, i) for i in range(60)]
		for f in frames:
			state[f] = [state[rel][0], _handKey(state[rel][1], glow), 0]
		if all(same(f) for f in frames):
			for f in frames:
				_keepPicture(os.path.join(previous, f), os.path.join(dst, f))
			kept += 60
		else:
			hands.append(name)
	quant.extend(makeHands(os.path.join(dst, "clock"), hands, glow))
	if "clock/hand_hour.png" in state:
		_writeInfo(os.path.join(dst, "clock"), glow)
	stats["kept"] = kept
	failed = quant
	if quant and os.path.exists(PNGQUANT):
		failed = []
		# the big pictures first, in small parts, so all the cores finish together; pngquant needs much less memory
		# than a recolouring worker, so it may run on more cores
		quant.sort(key=lambda f: -_fileSize(f))
		size = 10
		parts = [quant[i:i + size] for i in range(0, len(quant), size)]
		running = []
		done = 0
		quantWorkers = max(workers, quantizeWorkers())
		while parts or running:
			while parts and len(running) < quantWorkers:
				part = parts.pop(0)
				p = subprocess.Popen([PNGQUANT, "--force", "--speed", "3", "--ext", ".png", "256"] + part, preexec_fn=_lowPriority)
				running.append((p, part))
				RUNNING.append(p)
			p, part = running[0]
			if p.wait() != 0:  # pngquant leaves a file it can not do as it was
				failed.extend(part)
			running.pop(0)
			done += len(part)
			if progress:
				progress("pngquant", done, len(quant))
		failed = [f for f in failed if not _isPalette(f)]
	for d in failed:  # no pngquant: Pillow's octree, never as good
		with Image.open(d) as image:
			image.load()
			image.convert("RGBA").quantize(256, method=Image.Quantize.FASTOCTREE).save(d, "PNG")
	trimHands([os.path.join(dst, HAND_FRAMES + "%s_%02d.png" % (name, i)) for name in hands for i in range(60)])
	stats["octree"] = len(failed)
	for rel in list(state):
		state[rel][2] = _fileSize(os.path.join(dst, rel))
	for d in failed:  # without pngquant: better ones next time, if it is there then
		state.pop(os.path.relpath(d, dst), None)
	_writeState(dst, state)
	if progress:
		progress("done", total, total)
	return stats


def _isPalette(path):
	try:
		with Image.open(path) as image:
			return image.mode in ("P", "PA")
	except OSError:
		return False


if __name__ == "__main__":
	import sys
	if len(sys.argv) == 3 and sys.argv[1] == "--worker":
		_worker(sys.argv[2])
	elif len(sys.argv) == 3 and sys.argv[1] == "--hands":  # new hand_*.png in the master: its 180 positions again
		clock = sys.argv[2].rstrip("/")
		glow = handsGlow(clock)
		print("%d pictures" % remakeHands(os.path.dirname(os.path.abspath(clock)), glow if glow in GLOWS else GLOW))
