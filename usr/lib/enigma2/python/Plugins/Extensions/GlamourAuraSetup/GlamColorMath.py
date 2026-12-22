# -*- coding: utf-8 -*-
# Colour arithmetic of the GlamourAura colorizer without Pillow,
# so the plugin can load it inside enigma2 without pulling in the imaging library.
import colorsys


def hexColor(value):
	"""'#rrggbb' or '#aarrggbb' -> (r, g, b)"""
	value = value.lstrip("#")[-6:]
	return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def toHex(rgb):
	return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def isHex(value):
	value = (value or "").strip().lstrip("#").lower()
	return len(value) in (6, 8) and all(c in "0123456789abcdef" for c in value)


def _hsv(color):
	c = hexColor(color) if isinstance(color, str) else tuple(color)
	h, s, v = colorsys.rgb_to_hsv(c[0] / 255.0, c[1] / 255.0, c[2] / 255.0)
	return h, s


def gradientHS(colors, t):
	"""hue (0..1) and saturation of the gradient at t; the hue goes the short way round"""
	hs = [_hsv(c) for c in colors]
	if len(hs) == 1:
		return hs[0]
	x = t * (len(hs) - 1)
	i = min(int(x), len(hs) - 2)
	f = x - i
	(h0, s0), (h1, s1) = hs[i], hs[i + 1]
	d = h1 - h0
	if d > 0.5:
		d -= 1.0
	elif d < -0.5:
		d += 1.0
	return (h0 + d * f) % 1.0, s0 + (s1 - s0) * f


def hsvHex(h, s, v):
	"""h 0..360, s and v 0..100 -> '#rrggbb'"""
	r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, s / 100.0, v / 100.0)
	return toHex((r * 255, g * 255, b * 255))


def hexHsv(value):
	"""'#rrggbb' -> (h 0..360, s 0..100, v 0..100)"""
	r, g, b = hexColor(value)
	h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
	return int(round(h * 360)) % 360, int(round(s * 100)), int(round(v * 100))


# ---------------- the gradient at 256 places with colour stops and transitions (also used without Pillow) ----------------
TRANSITION_SIGMA = {"normal": 0.0, "soft": 14.0, "softer": 30.0}


def stopPositions(n, stops=None):
	"""where the n colours sit (0..1, never going back); even when stops is missing or does not fit"""
	if n == 1:
		return [0.0]
	if not stops or len(stops) != n:
		return [i / float(n - 1) for i in range(n)]
	out, last = [], 0.0
	for v in stops:
		v = min(max(float(v), last), 1.0)
		out.append(v)
		last = v
	return out


def _evenPlace(t, positions):
	"""t (0..1 on the picture) -> the place on an evenly spread gradient that gives the colour of the stops"""
	n = len(positions)
	if n == 1 or t <= positions[0]:
		return 0.0
	if t >= positions[-1]:
		return 1.0
	for i in range(n - 1):
		if t <= positions[i + 1]:
			span = positions[i + 1] - positions[i]
			f = (t - positions[i]) / span if span > 1e-6 else 1.0
			return (i + f) / (n - 1)
	return 1.0


def _blur(rows, sigma):
	"""gaussian blur of a list of equal-length tuples, the ends held"""
	if not sigma:
		return rows
	import math
	r = int(math.ceil(sigma * 3))
	weights = [math.exp(-(k * k) / (2.0 * sigma * sigma)) for k in range(-r, r + 1)]
	total = sum(weights)
	n, width = len(rows), len(rows[0])
	out = []
	for i in range(n):
		acc = [0.0] * width
		for k, w in zip(range(-r, r + 1), weights):
			row = rows[min(max(i + k, 0), n - 1)]
			for c in range(width):
				acc[c] += row[c] * w
		out.append(tuple(v / total for v in acc))
	return out



_HS_TABLES = {}


def hsTable(preset):
	"""(hue 0..1, saturation 0..1) of a preset's gradient at 256 places, stops and transition applied.
	Kept per gradient, stops and transition: the screens ask for it many times (a soft transition costs)."""
	key = (tuple(c.lower() for c in preset["gradient"]), tuple(preset.get("stops") or ()), preset.get("transition") or "normal")
	if key not in _HS_TABLES:
		if len(_HS_TABLES) > 64:
			_HS_TABLES.clear()
		_HS_TABLES[key] = _hsTable(preset)
	return _HS_TABLES[key]


def _hsTable(preset):
	import math
	colors = preset["gradient"]
	positions = stopPositions(len(colors), preset.get("stops"))
	table = [gradientHS(colors, _evenPlace(i / 255.0, positions)) for i in range(256)]
	sigma = TRANSITION_SIGMA.get(preset.get("transition") or "normal", 0.0)
	if not sigma:
		return table
	vectors = _blur([(sat * math.cos(hue * 2 * math.pi), sat * math.sin(hue * 2 * math.pi)) for hue, sat in table], sigma)
	return [((math.atan2(y, x) / (2 * math.pi)) % 1.0, min(1.0, math.hypot(x, y))) for x, y in vectors]
