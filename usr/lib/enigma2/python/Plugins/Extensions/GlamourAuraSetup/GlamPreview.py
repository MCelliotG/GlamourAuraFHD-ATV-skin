#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# A quick look at a variant before the whole skin is made: a few typical pictures of the master,
# recolored at the size they are shown, and the colours of the XMLs.
#   python3 GlamPreview.py job.json out.png
# job.json: {"preset": {...}, "focus": null | "group:<name>" | "cat:<name>", "title": "...", "width": 1320, "height": 270,
#            "labels": {"<category>": "<its name in the user's language>"},
#            "live": {"dir": "/tmp/...", "files": ["menu/menuhalo.png", ...]}}
#   live: the pictures of the plugin's own screen, recoloured at full size into dir, so the whole screen previews the colours.
#   focus null: a few typical pictures of the whole skin and the colours of the XMLs;
#   focus a group or a category: only its pictures, with their names, so the user sees what that setting paints.
# Runs outside enigma2, like GlamBuild.py.
# Prints "OK <seconds> <recoloured> <kept> <shown>" or "ERR <message>".
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# (path in the master, box: x, y, w, h on a 1320 x 270 canvas); a missing picture is left out.
# The skin can give its own list in colorizer_preview.txt: "path x y w h" per line (same canvas).
WIDTH, HEIGHT = 1320, 270
LAYOUT = (
	("selections/row_L4.png", (10, 8, 760, 40)),
	("selections/row_M8.png", (10, 54, 760, 32)),
	("menu/title_aura.png", (10, 92, 760, 52)),
	("prev.png", (10, 152, 112, 112)),
	("menu/accentglowbl.png", (130, 152, 120, 112)),
	("menu/menuhalo.png", (258, 152, 40, 112)),
	("infobar/infobar_chname.png", (306, 152, 300, 44)),
	("pointers/aurapointerbig.png", (306, 206, 160, 30)),
	("menu/clockglowtl.png", (476, 200, 82, 64)),
	("picon_default.png", (566, 200, 104, 64)),
	("menu/triangle.png", (680, 152, 90, 112)),
)
BACKGROUND = (10, 14, 22)
CELL = (20, 26, 38)


def layout(master):
	custom = os.path.join(master, "colorizer_preview.txt")
	if os.path.isfile(custom):
		out = []
		with open(custom) as fd:
			for line in fd:
				parts = line.split()
				if len(parts) == 5 and not line.startswith("#"):
					out.append((parts[0], tuple(int(v) for v in parts[1:])))
		if out:
			return out
	return LAYOUT


REGULAR = None  # the Regular font file of the skin (or of the variant being made)


def _font(size):
	from PIL import ImageFont
	for path in ((REGULAR,) if REGULAR else ()) + ("/usr/share/fonts/nmsbd.ttf", "/usr/share/enigma2/GACommon/fonts/Roboto-Regular.ttf", "/usr/share/fonts/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
		if os.path.isfile(path):
			try:
				return ImageFont.truetype(path, size)
			except (IOError, OSError):
				pass
	try:
		return ImageFont.load_default(size=size)
	except TypeError:  # Pillow older than 10.1
		return ImageFont.load_default()


def _paint(picture, rel, preset):
	import GlamColorizer
	if not preset.get("gradient") or GlamColorizer.keepColor(rel):
		return picture
	return GlamColorizer.paintImage(picture, preset, rel)


def picturesOf(master, focus):
	"""the pictures of a group or category: (recoloured, kept), paths relative to the master"""
	import GlamColorizer
	kind, name = focus.split(":", 1)
	paint, keep = [], []
	for root, dirs, files in os.walk(master):
		dirs.sort()
		for f in sorted(files):
			if not f.lower().endswith(".png"):
				continue
			rel = os.path.relpath(os.path.join(root, f), master).replace(os.sep, "/")
			if rel.startswith(GlamColorizer.HAND_FRAMES):
				continue  # the 180 positions of the clock's hands
			cat, group = GlamColorizer.category(rel)
			if (kind == "cat" and cat == name) or (kind == "group" and group == name):
				(keep if GlamColorizer.keepColor(rel) else paint).append(rel)
	return paint, keep


def _spread(items, n):
	"""n items spread evenly over the list (first and last included)"""
	if len(items) <= n:
		return list(items)
	if n == 1:
		return [items[0]]
	return [items[int(round(i * (len(items) - 1) / float(n - 1)))] for i in range(n)]


def _load(master, rel, size, preset):
	from PIL import Image
	with Image.open(os.path.join(master, rel)) as image:
		image.load()
		picture = image.convert("RGBA")
	picture = picture.resize((max(1, int(size[0])), max(1, int(size[1]))), Image.Resampling.LANCZOS)
	return _paint(picture, rel, preset)


def _label(draw, text, x, y, width, font):
	while text and draw.textlength(text, font=font) > width:
		text = text[:-1]
	draw.text((x, y), text, fill=(150, 150, 150), font=font)


def _rows(sizes, width, height, gap, label, maxRows=3, maxScale=2.0):
	"""the pictures in 1..maxRows rows, as big as they fit with their proportions kept: (scale, [[index, ...], ...])"""
	best = None
	for rows in range(1, min(maxRows, len(sizes)) + 1):
		per = -(-len(sizes) // rows)
		groups = [list(range(i, min(i + per, len(sizes)))) for i in range(0, len(sizes), per)]
		rowHeight = (height - rows * label - (rows - 1) * gap) / float(rows)
		scale = min(min(rowHeight / max(sizes[k][1] for k in g), (width - gap * (len(g) - 1)) / float(sum(sizes[k][0] for k in g))) for g in groups)
		if best is None or scale > best[0]:
			best = (scale, groups, rowHeight)
	scale, groups, rowHeight = best
	return min(scale, maxScale), groups, rowHeight


def renderFocus(preset, out, master, focus, title, width=WIDTH, height=HEIGHT, labels=None):
	"""a category: its pictures as big as they fit (a few of them if they are many);
	a group: one picture of each of its categories, in cells of the same size, with the category's name"""
	from PIL import Image, ImageDraw
	import GlamColorizer
	paint, keep = picturesOf(master, focus)
	canvas = Image.new("RGB", (width, height), BACKGROUND)
	draw = ImageDraw.Draw(canvas)
	draw.text((14, 6), title or focus, fill=(230, 230, 230), font=_font(20))
	small = _font(14)
	top, label, gap = 34, 18, 12
	areaW, areaH = width - 28, height - top - 6
	sizes = {}
	for rel in paint:
		with Image.open(os.path.join(master, rel)) as image:
			sizes[rel] = image.size
	shown = []

	def grid(items, names):
		"""cells of the same size, each picture as big as its cell allows"""
		count = len(items)
		rows = 1 if count <= 4 else 2 if count <= 12 else 3
		cols = -(-count // rows)
		cw = (areaW - gap * (cols - 1)) // cols
		ch = (areaH - rows * label - (rows - 1) * gap) // rows
		for k, rel in enumerate(items):
			w, h = sizes[rel]
			scale = min(cw / float(w), ch / float(h), 2.0)
			picture = _load(master, rel, (w * scale, h * scale), preset)
			cx, cy = 14 + (k % cols) * (cw + gap), top + (k // cols) * (ch + label + gap)
			draw.rectangle((cx, cy, cx + cw - 1, cy + ch - 1), fill=CELL)
			canvas.paste(picture, (cx + (cw - picture.size[0]) // 2, cy + (ch - picture.size[1]) // 2), picture)
			_label(draw, names[k], cx, cy + ch + 1, cw, small)

	def fileName(rel):
		return os.path.basename(rel)[:-4]

	byCat = {}
	for rel in paint:  # the biggest picture of each category speaks for it
		if rel.startswith("clock/") and rel != "clock/clock_face.png":
			continue
		cat = GlamColorizer.category(rel)[0]
		if cat not in byCat or sizes[rel][0] * sizes[rel][1] > sizes[byCat[cat]][0] * sizes[byCat[cat]][1]:
			byCat[cat] = rel
	clock = composeClock(preset, master) if focus == "cat:clock" else None
	if clock:  # the clock as it is on the screen, over a dark and over a lighter background
		shown = list(paint)
		side = min(areaH, 230)
		clock = clock.resize((side, side), Image.Resampling.LANCZOS)
		half = (areaW - gap) // 2
		for k, back in enumerate((CELL, (58, 84, 100))):
			x = 14 + k * (half + gap)
			draw.rectangle((x, top, x + half - 1, top + areaH - 1), fill=back)
			canvas.paste(clock, (x + (half - side) // 2, top + (areaH - side) // 2), clock)
	elif focus.startswith("group:") and len(byCat) >= 4:
		shown = sorted(byCat.values(), key=paint.index)
		grid(shown, [(labels or {}).get(GlamColorizer.category(r)[0], GlamColorizer.category(r)[0]) for r in shown])
	elif len(paint) > 4:  # many pictures: a few of them, different ones, in cells
		big = sorted(paint, key=lambda r: -sizes[r][0] * sizes[r][1])
		shown = sorted(_spread(big, 10), key=paint.index)
		grid(shown, [fileName(r) for r in shown])
	elif paint:  # a few pictures: as big as they fit, proportions kept
		shown = list(paint)
		scale, groups, rowHeight = _rows([sizes[r] for r in shown], areaW, areaH, gap, label)
		y = top
		for g in groups:
			widths = [int(sizes[shown[k]][0] * scale) for k in g]
			x = 14 + (areaW - sum(widths) - gap * (len(g) - 1)) // 2
			for k, w in zip(g, widths):
				rel = shown[k]
				picture = _load(master, rel, (w, sizes[rel][1] * scale), preset)
				py = y + (int(rowHeight) - picture.size[1]) // 2
				draw.rectangle((x - 2, py - 2, x + picture.size[0] + 1, py + picture.size[1] + 1), fill=CELL)
				canvas.paste(picture, (x, py), picture)
				_label(draw, fileName(rel), x, py + picture.size[1] + 3, max(w, 120), small)
				x += w + gap
			y += int(rowHeight) + label + gap
	else:
		draw.text((14, top + 10), "-", fill=(150, 150, 150), font=_font(22))
	_save(canvas, out, width, height)
	return len(paint), len(keep), len(shown)


def composeClock(preset, master, hour=10, minute=8, second=24):
	"""the analogue clock put together from its painted pictures, twice its size (440 x 440); None without them"""
	from PIL import Image
	import GlamColorizer
	clock = Image.new("RGBA", (440, 440), (0, 0, 0, 0))
	hands = {"hand_hour": hour * 5 + minute // 12, "hand_minute": minute, "hand_second": second}
	for name in ("clock_aura", "clock_face", "hand_hour", "hand_minute", "hand_second", "clock_cap"):
		rel = "clock/%s.png" % name
		path = os.path.join(master, rel)
		if not os.path.isfile(path):
			return None
		with Image.open(path) as image:
			image.load()
			picture = _paint(image.convert("RGBA"), rel, preset)
		if name in hands:
			glow = GlamColorizer.handsGlow(os.path.join(master, "clock"))
			picture = GlamColorizer.glowHand(picture, glow if glow in GlamColorizer.GLOWS else GlamColorizer.GLOW)
			picture = picture.rotate(-6 * hands[name], resample=Image.Resampling.BICUBIC)
		else:
			picture = picture.resize((picture.size[0] * 2, picture.size[1] * 2), Image.Resampling.LANCZOS)
		# the aura has its bottom at the bottom (it is cut at the top); the others are centred
		y = 440 - picture.size[1] if name == "clock_aura" else (440 - picture.size[1]) // 2
		layer = Image.new("RGBA", clock.size, (0, 0, 0, 0))
		layer.paste(picture, ((440 - picture.size[0]) // 2, y))
		clock.alpha_composite(layer)
	return clock


def _save(canvas, out, width, height):
	from PIL import Image
	if (width, height) != canvas.size:
		canvas = canvas.resize((width, height), Image.Resampling.LANCZOS)
	tmp = out + ".tmp.png"
	canvas.save(tmp, "PNG")
	os.rename(tmp, out)  # the plugin never reads half a picture


def render(preset, out, master, width=WIDTH, height=HEIGHT):
	"""a few typical pictures on the left, the colours of the XMLs on the right"""
	from PIL import Image, ImageDraw
	import GlamColorizer
	canvas = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
	for rel, (x, y, w, h) in layout(master):
		path = os.path.join(master, rel)
		if not os.path.isfile(path):
			continue
		with Image.open(path) as image:
			image.load()
			picture = image.convert("RGBA")
		picture.thumbnail((w, h), Image.Resampling.LANCZOS)
		picture = _paint(picture, rel, preset)
		canvas.paste(picture, (x + (w - picture.size[0]) // 2, y + (h - picture.size[1]) // 2), picture)

	# the colours of the XMLs, three in a row
	import GlamContrast
	from GlamPresets import ACCENTS
	colors = preset.get("colors") or {}
	draw = ImageDraw.Draw(canvas)
	font = _font(15)
	left, cols = 790, 3
	cw, ch = (WIDTH - left - 10) // cols, (HEIGHT - 12) // 3
	for i, key in enumerate(ACCENTS):
		value = colors.get(key)
		if not value:
			continue
		rgb = GlamColorizer.hexColor(value)
		alpha = 255 - int(value.lstrip("#")[:2], 16) if len(value.lstrip("#")) == 8 else 255
		x, y = left + (i % cols) * cw, 8 + (i // cols) * ch
		box = (x, y, x + cw - 10, y + 38)
		if alpha < 255:  # a clear colour: shown over the background as the skin shows it
			mix = tuple(int(round(c * alpha / 255.0 + b * (255 - alpha) / 255.0)) for c, b in zip(rgb, BACKGROUND))
			draw.rectangle(box, fill=mix, outline=rgb)
		else:
			draw.rectangle(box, fill=rgb)
		draw.text((x, y + 42), key, fill=(200, 200, 200), font=font)
		if key in GlamContrast.TEXT_MIN:  # how readable it is: red when it is not
			ok = GlamContrast.isReadable(key, value, preset)
			text = "%.1f:1" % GlamContrast.contrastOf(key, value, preset)
			draw.text((x + cw - 12 - draw.textlength(text, font=font), y + 42), text, fill=(170, 170, 170) if ok else (255, 70, 70), font=font)
	_save(canvas, out, width, height)


def renderLive(preset, master, live):
	"""the pictures of the plugin's screen in the new colours: dir/<path with _ for />"""
	from PIL import Image
	os.makedirs(live["dir"])
	for rel in live["files"]:
		path = os.path.join(master, rel)
		if not os.path.isfile(path):
			continue
		with Image.open(path) as image:
			image.load()
			picture = image.convert("RGBA")
		picture = _paint(picture, rel, preset)
		picture.save(os.path.join(live["dir"], rel.replace("/", "_")), "PNG")  # a temporary file: no 8-bit step


# ---------------- the fonts of a variant ----------------
SAMPLES = (
	("GlamourAura Setup", "latin"),
	("Ελληνικά: Γρήγορη καφέ αλεπού", "greek"),
	("Français: àéèçôù  Deutsch: äöüß", "accents"),
	("Кириллица: Быстрая лиса", "cyrillic"),
	("0123456789   20:45   12.12.2026", "digits"),
)
SIZES = {"Regular": (70, 32, 24), "RegularB": (44, 33), "Caps": (40, 30, 27), "Numbers": (75, 46, 30)}


def missingScripts(path, scale=100):
	"""the scripts of SAMPLES the font has no letters for: compared with the box of a character no font has"""
	from PIL import ImageFont
	font = ImageFont.truetype(path, 40)
	notdef = font.getmask("\U0010fffd")
	nothing = (notdef.size, bytes(notdef))
	out = []
	for script, chars in (("greek", "αβγΩ"), ("cyrillic", "бжЯ"), ("accents", "éçß"), ("latin", "agQ"), ("digits", "0259")):
		for ch in chars:
			mask = font.getmask(ch)
			if mask.getbbox() is None or (mask.size, bytes(mask)) == nothing:
				out.append(script)
				break
	return out


def renderFont(out, master, role, choice, title, width=WIDTH, height=HEIGHT):
	from PIL import Image, ImageDraw, ImageFont
	import GlamFonts
	current = GlamFonts.skinFonts().get(role, ("", 100))
	path = GlamFonts.realPath(choice.get("file") or current[0])
	scale = int(choice.get("scale") or current[1] or 100)
	canvas = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
	draw = ImageDraw.Draw(canvas)
	draw.text((14, 6), title, fill=(230, 230, 230), font=_font(20))
	draw.text((14 + draw.textlength(title, font=_font(20)) + 20, 9), "%s  %d%%" % (os.path.basename(path), scale), fill=(150, 150, 150), font=_font(16))
	# the first sample big on the left, the others in a column on the right
	sizes = SIZES.get(role, (40, 30))
	font = ImageFont.truetype(path, max(8, sizes[0] * scale // 100))
	draw.text((14, 40), SAMPLES[0][0], fill=(255, 255, 255), font=font)
	font = ImageFont.truetype(path, max(8, sizes[1 % len(sizes)] * scale // 100))
	draw.text((14, 40 + int(sizes[0] * scale / 100 * 1.3)), SAMPLES[4][0], fill=(255, 255, 255), font=font)
	y = 40
	font = ImageFont.truetype(path, max(8, min(sizes[-1], 30) * scale // 100))
	for text, script in SAMPLES[1:4]:
		draw.text((660, y), text, fill=(255, 255, 255), font=font)
		y += int(font.size * 1.3) + 14
	missing = missingScripts(path)
	_save(canvas, out, width, height)
	return missing


def main(jobfile, out):
	started = time.time()
	try:
		os.nice(5)
	except OSError:
		pass
	try:
		import GlamSkinMaker
		with open(jobfile) as fd:
			job = json.load(fd)
		master = os.path.join(GlamSkinMaker.ENIGMA, GlamSkinMaker.MASTER)
		global REGULAR
		import GlamFonts
		regular = (job["preset"].get("fonts") or {}).get("Regular", {}).get("file") or GlamFonts.skinFonts().get("Regular", ("",))[0]
		REGULAR = GlamFonts.realPath(regular) if regular else None
		if REGULAR and not os.path.isfile(REGULAR):
			REGULAR = None
		if job.get("live"):
			renderLive(job["preset"], os.path.join(GlamSkinMaker.ENIGMA, job["live"].get("from") or GlamSkinMaker.MASTER), job["live"])
		focus = job.get("focus") or ""
		if focus.startswith("font:"):
			role = focus.split(":", 1)[1]
			missing = renderFont(out, master, role, (job["preset"].get("fonts") or {}).get(role, {}), job.get("title") or role,
				job.get("width", WIDTH), job.get("height", HEIGHT))
			print("OK %.1f 0 0 0 %s" % (time.time() - started, ",".join(missing) or "-"))
			return 0
		if job.get("focus"):
			counts = renderFocus(job["preset"], out, master, job["focus"], job.get("title"), job.get("width", WIDTH), job.get("height", HEIGHT), job.get("labels"))
		else:
			render(job["preset"], out, master, job.get("width", WIDTH), job.get("height", HEIGHT))
			counts = (0, 0, 0)
	except Exception as e:
		print("ERR %s" % str(e).replace("\n", " "))
		return 1
	print("OK %.1f %d %d %d" % ((time.time() - started,) + tuple(counts)))
	return 0


if __name__ == "__main__":
	if len(sys.argv) != 3:
		sys.stderr.write("usage: GlamPreview.py job.json out.png\n")
		sys.exit(2)
	sys.exit(main(sys.argv[1], sys.argv[2]))
