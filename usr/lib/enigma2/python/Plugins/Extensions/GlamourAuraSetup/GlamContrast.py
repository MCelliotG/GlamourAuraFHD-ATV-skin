# -*- coding: utf-8 -*-
# Readable text colours for every variant (no Pillow: used by the plugin's screens and by the build).
#
# 1. A colour made from the gradient keeps the perceived lightness (OKLab L) its role has in Sky,
#    so every variant has the light/dark balance designed in Sky; the gradient gives only hue and colourfulness.
# 2. Minimum contrasts (WCAG) on top: a text colour that does not reach them gets lighter, its hue kept:
#    on the dark panels (background20 over a picture) and, for the colours used as selected text,
#    on the variant's own recoloured selection bar.
import colorsys
import math

from GlamColorMath import hexColor, hsTable

DARK = (32, 32, 32)  # background20 (87 % black) over a mid-bright picture
TEXT_MIN = {"accent": 4.5, "accent2": 4.5, "secondary": 4.5, "accent1": 7.0, "accentlight": 7.0}
SELECTED = ("accent1", "accentlight", "accent2", "secondary")  # also foregroundColorSelected in the skin
BAR_MIN = 3.5  # selected list texts are large (30-32 px): WCAG asks 3:1, Sky itself reaches 3.6
# where text sits on the skin's selection bars (setupsel, aurasel, channelsel ... all alike):
# (place on the gradient, saturation, brightness) of a bright pixel of the coloured part, measured on the master
BAR_SAMPLES = ((0.05, 1.0, 0.063), (0.15, 1.0, 0.173), (0.25, 0.985, 0.259), (0.35, 0.987, 0.306), (0.45, 0.988, 0.329), (0.55, 0.989, 0.345))
BAR_MARGIN = 1.1  # the bars are ~90 % opaque: a bright picture behind them lifts them a little
SKY_BAR_HUE = 0.52  # the master's own bars (cyan)


# ---------------- colour science ----------------
def _lin(c):
	c /= 255.0
	return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb):
	r, g, b = (_lin(v) for v in rgb)
	return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
	la, lb = luminance(a), luminance(b)
	return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def toOklab(rgb):
	r, g, b = (_lin(v) for v in rgb)
	l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3.0)
	m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3.0)
	s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787996 * b) ** (1 / 3.0)
	return (0.2104542553 * l + 0.7936177850 * m - 0.0040720033 * s,
		1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
		0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _fromOklab(L, a, b):
	l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
	m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
	s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
	rgb = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
		-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
		-0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)

	def encode(c):
		return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
	return tuple(encode(c) for c in rgb)


def lch(L, C, hue):
	"""an sRGB colour of lightness L and hue hue (radians) with as much of chroma C as fits"""
	for i in range(80):
		rgb = _fromOklab(L, C * math.cos(hue), C * math.sin(hue))
		if all(-0.0005 <= v <= 1.0005 for v in rgb):
			break
		C *= 0.93
	else:
		rgb = _fromOklab(L, 0.0, 0.0)
	return tuple(int(round(min(1.0, max(0.0, v)) * 255)) for v in rgb)


def _hex(prefix, rgb):
	return prefix + "%02x%02x%02x" % rgb


def _split(value):
	"""'#aarrggbb' / '#rrggbb' -> ('#aa' or '#00', (r, g, b))"""
	v = value.lstrip("#")
	return ("#" + v[:2]) if len(v) == 8 else "#00", hexColor(value)


# ---------------- the selection bar of a variant ----------------
def barColors(preset):
	"""the colours of the variant's selection bar where text sits (approximate, brightened for safety)"""
	brightness = preset.get("brightness", 1.0) if preset.get("paint", "hue") == "hue" else 1.0
	if preset.get("gradient"):
		table = hsTable(preset)
	else:
		table = None
	out = []
	for t, s, v in BAR_SAMPLES:
		h, gs = table[int(round(t * 255))] if table else (SKY_BAR_HUE, 1.0)
		r, g, b = colorsys.hsv_to_rgb(h, gs * s, min(1.0, v * brightness * BAR_MARGIN))
		out.append((int(round(r * 255)), int(round(g * 255)), int(round(b * 255))))
	return out


_BARS = {}


def worstBar(preset):
	"""the brightest place of the bar under text; kept per setting that changes it"""
	key = (tuple(c.lower() for c in preset.get("gradient") or ()), tuple(preset.get("stops") or ()), preset.get("transition") or "normal",
		preset.get("paint", "hue"), preset.get("brightness", 1.0))
	if key not in _BARS:
		if len(_BARS) > 64:
			_BARS.clear()
		_BARS[key] = max(barColors(preset), key=luminance)
	return _BARS[key]


# ---------------- contrast ----------------
def meets(key, rgb, bar):
	if key in TEXT_MIN and ratio(rgb, DARK) < TEXT_MIN[key]:
		return False
	if key in SELECTED and ratio(rgb, bar) < BAR_MIN:
		return False
	return True


def readable(key, value, bar):
	"""value ('#aarrggbb') made light enough for its role, hue kept; unchanged when it already is"""
	prefix, rgb = _split(value)
	if key not in TEXT_MIN or meets(key, rgb, bar):
		return value
	L, a, b = toOklab(rgb)
	C, hue = math.hypot(a, b), math.atan2(b, a)
	while L < 0.995:
		L += 0.01
		rgb = lch(L, C, hue)
		if meets(key, rgb, bar):
			break
	return _hex(prefix, rgb)


def ensureContrast(colors, preset, keys=None):
	"""(colors with every text colour readable, [the keys that changed]); keys: only these (None: all)"""
	bar = worstBar(preset)
	out, changed = dict(colors), []
	for key in TEXT_MIN:
		if key in out and (keys is None or key in keys):
			new = readable(key, out[key], bar)
			if new.lower() != out[key].lower():
				out[key] = new
				changed.append(key)
	return out, changed


def contrastOf(key, value, preset):
	"""the contrast that matters for a colour's role: on the dark panels, or on the bar when lower"""
	rgb = _split(value)[1]
	values = [ratio(rgb, DARK)]
	if key in SELECTED:
		values.append(ratio(rgb, worstBar(preset)))
	return min(values)


def isReadable(key, value, preset):
	return meets(key, _split(value)[1], worstBar(preset))


# ---------------- XML colours from a gradient ----------------
def deriveColors(sky, gradient, where, preset=None):
	"""sky: Sky's XML colours; where: {key: place on the gradient}; preset: paint, brightness, stops, transition"""
	preset = dict(preset or {}, gradient=list(gradient))
	ref = toOklab(hexColor(sky["accent"]))
	refC = math.hypot(ref[1], ref[2]) or 1.0
	table = hsTable(preset)
	out = {}
	for key, value in sky.items():
		prefix, rgb = _split(value)
		L, a, b = toOklab(rgb)
		roleC = math.hypot(a, b) / refC  # pale roles stay pale
		h, s = table[int(round(where.get(key, 0.0) * 255))]
		r, g, bb = colorsys.hsv_to_rgb(h, s, 1.0)
		_, ga, gb = toOklab((r * 255, g * 255, bb * 255))
		out[key] = _hex(prefix, lch(L, math.hypot(ga, gb) * roleC, math.atan2(gb, ga)))
	out, changed = ensureContrast(out, preset)
	return out
