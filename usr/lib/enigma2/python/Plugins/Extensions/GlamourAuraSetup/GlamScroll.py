# -*- coding: utf-8 -*-
# Text scrolling for every GlamourAura skin (the master and all variants): the user's own options for the GlamRun
# widgets. General settings for all (percentages on the skin's values, so the design is kept: titles start sooner
# than descriptions, the next events of the channel list one after the other) and, over them, settings of single
# places. Saved in /etc/enigma2/glamscroll.json; GlamRun reads it when a screen is made, by the id of each place
# (options="...,id=<screen>.<n>"). Nothing is written while everything is as in the skin.
# No Pillow and no enigma here.
import json
import os
import re

import GlamSkinMaker

SCREEN = re.compile(r'<screen\s+name="([^"]+)"(.*?)</screen>', re.S)
OPTIONS = re.compile(r'options="([^"]*)"')
CONVERT = re.compile(r'<convert type="([^"]+)">([^<]*)<')
SOURCE = re.compile(r'source="([^"]*)"')
DEFAULT_SPEED = {"h": 80.0, "v": 40.0}  # GlamRun's own, px/s
GENERAL = {"move": "skin", "hspeed": 100, "vspeed": 100, "delay": 100, "repeat": "skin", "ellipsis": "skin"}
SETTINGS_FILE = os.environ.get("GLAM_SCROLLFILE", "/etc/enigma2/glamscroll.json")
RENDERER = os.environ.get("GLAM_RENDERER", "/usr/lib/enigma2/python/Components/Renderer/GlamRun.py")


def parseOptions(text):
	"""'movetype=running,direction=top,wrap' -> [('movetype', 'running'), ('direction', 'top'), ('wrap', None)]"""
	out = []
	for raw in text.split(","):
		raw = raw.strip()
		if raw:
			key, sep, value = raw.partition("=")
			out.append((key.strip(), value.strip() if sep else None))
	return out


def joinOptions(tokens):
	return ",".join(k if v is None else "%s=%s" % (k, v) for k, v in tokens)


def _get(tokens, key, default=None):
	for k, v in tokens:
		if k == key:
			return v
	return default


def _has(tokens, key):
	return any(k == key for k, v in tokens)


def _flag(tokens, key):
	"""an option that is on: 'key', 'key=1', 'key=yes' ..."""
	for k, v in tokens:
		if k == key:
			return v is None or v.lower() not in ("0", "false", "no", "off")
	return False


def _set(tokens, key, value):
	"""value None removes the option"""
	out, done = [], False
	for k, v in tokens:
		if k == key:
			if value is not None and not done:
				out.append((k, value))
			done = True
		else:
			out.append((k, v))
	if not done and value is not None:
		out.append((key, value))
	return out


def _what(screen, body, attrs):
	"""a short description of a place: its converters, else its source"""
	conv = CONVERT.findall(body)
	if conv:
		return "/".join("%s %s" % (t, a.strip()) if a.strip() else t for t, a in conv)
	src = SOURCE.search(attrs)
	return src.group(1) if src else "?"


WIDGET_TAG = re.compile(r'<widget\b(?:[^>"]|"[^"]*")*>')


def _widgets(block):
	"""(attrs, body, start of the tag) of the GlamRun widgets of a screen, self-closing ones too"""
	for tm in WIDGET_TAG.finditer(block):
		tag = tm.group(0)
		if 'render="GlamRun"' not in tag:
			continue
		if tag.endswith("/>"):
			yield tag, "", tm.start()
		else:
			end = block.find("</widget>", tm.end())
			yield tag, block[tm.end():end if end >= 0 else tm.end()], tm.start()


def _walk(text):
	"""(screen, key, what, options, span of the options value) for every GlamRun widget of an XML, in order"""
	seen = {}
	for sm in SCREEN.finditer(text):
		screen = sm.group(1)
		base = sm.start(2)
		for attrs, body, at in _widgets(sm.group(2)):
			om = OPTIONS.search(attrs)
			if not om:
				continue
			what = _what(screen, body, attrs)
			ident = "%s|%s" % (screen, what)
			seen[ident] = seen.get(ident, 0) + 1
			start = base + at + om.start(1)
			yield screen, "%s|%d" % (ident, seen[ident]), what, om.group(1), (start, start + len(om.group(1)))


def scan(folder=None):
	"""every scrolling text of the master skin: [{"key", "legacy", "file", "screen", "what", "options", "dir": "h"|"v"}],
	by file and order; key is the id of the place in the skin (empty for a skin without ids)"""
	folder = folder or os.path.join(GlamSkinMaker.ENIGMA, GlamSkinMaker.MASTER)
	files = [f for f in sorted(os.listdir(folder)) if f.endswith(".xml")] if os.path.isdir(folder) else []
	sub = os.path.join(folder, "allScreens")
	if os.path.isdir(sub):
		files += [os.path.join("allScreens", f) for f in sorted(os.listdir(sub)) if f.endswith(".xml")]
	out = []
	for name in files:
		try:
			with open(os.path.join(folder, name), "rb") as fd:
				text = fd.read().decode("utf-8")
		except (IOError, OSError, UnicodeDecodeError):
			continue
		for screen, key, what, options, span in _walk(text):
			tokens = parseOptions(options)
			direction = _get(tokens, "direction", "left")
			out.append({"key": _get(tokens, "id") or "", "legacy": fileKey(os.path.basename(name)) + "|" + key, "file": name,
				"screen": screen, "what": what, "options": options, "dir": "v" if direction in ("top", "bottom") else "h"})
	return out


def fileKey(name):
	"""the master's file name without the part that differs in a variant (skin_glamouraurafhd_x.xml -> skin_x.xml)"""
	return name.replace(GlamSkinMaker.MASTER_KEY + "_", "").replace("glamouraura", "")


def effective(entry, settings):
	"""the options of a place with the general settings and its own"""
	tokens = parseOptions(entry["options"])
	general = dict(GENERAL, **(settings.get("general") or {}))
	own = (settings.get("items") or {}).get(entry["key"]) or {}
	horizontal = entry["dir"] == "h"

	# general: percentages on the skin's values, choices over them
	if general["move"] in ("on", "off"):
		tokens = _set(tokens, "movetype", "running" if general["move"] == "on" else "none")
	pct = general["hspeed" if horizontal else "vspeed"]
	if pct != 100:
		speed = float(_get(tokens, "speed") or DEFAULT_SPEED[entry["dir"]])
		tokens = _set(tokens, "speed", str(int(round(max(1, min(1000, speed * pct / 100.0))))))
	if general["delay"] != 100:
		delay = int(_get(tokens, "startdelay") or 0)
		tokens = _set(tokens, "startdelay", str(int(round(delay * general["delay"] / 1000.0)) * 10))
	if general["repeat"] != "skin":
		tokens = _set(tokens, "repeat", str(general["repeat"]))
	if horizontal and general["ellipsis"] in ("on", "off"):
		tokens = _set(tokens, "ellipsis", "1" if general["ellipsis"] == "on" else None)

	# the place's own settings win
	if "move" in own:
		tokens = _set(tokens, "movetype", "running" if own["move"] else "none")
	if "speed" in own:
		tokens = _set(tokens, "speed", str(int(own["speed"])))
	if "startdelay" in own:
		tokens = _set(tokens, "startdelay", str(int(own["startdelay"])))
	if "repeat" in own:
		tokens = _set(tokens, "repeat", str(int(own["repeat"])))
	if horizontal and "ellipsis" in own:
		tokens = _set(tokens, "ellipsis", "1" if own["ellipsis"] else None)
	return joinOptions(tokens)


def isDefault(settings):
	"""True when the settings change nothing"""
	general = dict(GENERAL, **((settings or {}).get("general") or {}))
	return general == GENERAL and not (settings or {}).get("items")


def load():
	"""the saved settings {"general", "items"} (the skin's own when there are none)"""
	try:
		with open(SETTINGS_FILE) as fd:
			data = json.load(fd)
		settings = data.get("settings") or {}
	except (IOError, OSError, ValueError, AttributeError):
		settings = {}
	items = dict(settings.get("items") or {})
	height = settings.get("height") or 1080
	if height != GlamSkinMaker.SIZE[1]:  # they were made in another resolution: pixels per second
		items = dict((k, dict(v, speed=max(1, min(1000, int(v["speed"] * GlamSkinMaker.SIZE[1] / float(height) + .5)))) if "speed" in v else v) for k, v in items.items())
	return {"general": dict(GENERAL, **(settings.get("general") or {})), "items": items}


def save(settings, entries=None):
	"""writes the settings and, for every place they change, the options GlamRun will use; removes the file when
	nothing changes. Returns the number of changed places."""
	entries = scan() if entries is None else entries
	if isDefault(settings):
		if os.path.exists(SETTINGS_FILE):
			os.remove(SETTINGS_FILE)
		return 0
	options = {}
	for entry in entries:
		if not entry["key"]:
			continue
		new = effective(entry, settings)
		if new != entry["options"]:
			options[entry["key"]] = {"skin": entry["options"], "user": new}
	data = {"version": 1, "settings": {"general": settings.get("general") or dict(GENERAL), "items": settings.get("items") or {}, "height": GlamSkinMaker.SIZE[1]}, "options": options}
	tmp = SETTINGS_FILE + ".tmp"
	with open(tmp, "w") as fd:
		json.dump(data, fd, indent=1, sort_keys=True)
	os.rename(tmp, SETTINGS_FILE)
	return len(options)


def refresh():
	"""after a skin update: the options again from the skin as it is now (the settings stay)"""
	if os.path.exists(SETTINGS_FILE):
		try:
			save(load())
		except (IOError, OSError) as e:
			print("[GlamScroll] %s" % e)


def supported(entries=None):
	"""the installed GlamRun reads the settings and the skin has ids for its places"""
	try:
		with open(RENDERER) as fd:
			if "GLAMSCROLL" not in fd.read():
				return False
	except (IOError, OSError):
		return False
	entries = scan() if entries is None else entries
	return any(e["key"] for e in entries)


def migrate(recipeScroll, entries=None):
	"""the scrolling settings of a 1.6 variant (keys by file, screen and text) as settings by id"""
	if not recipeScroll or not recipeScroll.get("enabled"):
		return None
	entries = scan() if entries is None else entries
	byLegacy = {e["legacy"]: e["key"] for e in entries if e["key"]}
	items = {}
	for old, own in (recipeScroll.get("items") or {}).items():
		if old in byLegacy and own:
			items[byLegacy[old]] = own
	return {"general": dict(GENERAL, **(recipeScroll.get("general") or {})), "items": items}


def summary(options, direction):
	"""what a place does, in a few words (for the lists): ('h'|'v', moves, speed, delay, repeat, ellipsis)"""
	tokens = parseOptions(options)
	moves = _get(tokens, "movetype", "none") == "running"
	speed = int(float(_get(tokens, "speed") or DEFAULT_SPEED[direction]))
	delay = int(_get(tokens, "startdelay") or 0)
	repeat = int(_get(tokens, "repeat") or 0)
	ellipsis = direction == "h" and _flag(tokens, "ellipsis")
	return direction, moves, speed, delay, repeat, ellipsis
