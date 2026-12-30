# GlamourAura: scales a skin (xml and pictures) to another resolution.
# x4/3 made the first WQHD master from FHD; x2/3 makes HD from FHD (GlamRes).
from re import DOTALL, compile as reCompile

RESOLUTIONS = {"WQHD": (2560, 1440), "FHD": (1920, 1080), "HD": (1280, 720)}


def half(value, num, den):
	"""value * num / den, halves go up (away from zero for negative numbers)"""
	sign = -1 if value < 0 else 1
	return sign * ((abs(value) * num * 2 + den) // (den * 2))


def row(value, num, den):
	"""heights of list rows: never larger than the exact size, or the last row does not fit"""
	return max(1, value * num // den)


# names of attributes with pixels; everything not here stays as it is
SIZE = {
	"size", "position", "offset", "padding", "spacing", "itemWidth", "height", "width", "iconWidth", "iconHeight", "iconMargin", "borderWidth",
	"widgetBorderWidth", "ServiceBorderWidth", "EventBorderWidth", "progressbarBorderWidth", "progressBarWidth", "progressbarHeight", "progressBarHeight",
	"itemsDistances", "fieldMargins", "nonplayableMargins", "listMarginLeft", "listMarginRight", "satPosLeft", "colPosition", "colposition", "topHeight",
	"bottomHeight", "indent", "statusOffset", "setTime", "setPict", "setTemp", "setTempUnits", "setWindPict", "setWind", "setWindUnits", "text1Pos",
	"text2Pos", "text3Pos", "text4Pos", "rowSplit", "rowSplit1", "rowSplit2", "pathIconSize", "dataIconSize", "progressIconSize", "progressBarSize",
	"pbarShift", "pbarHeight", "pbarLargeWidth", "partIconeShift", "spaceIconeText", "iconsWidth", "trashShift", "dirShift", "spaceRight", "dateWidth",
	"xres", "yres", "resolution", "posWidth", "nameWidth", "cornerRadius", "itemCornerRadius", "itemCornerRadiusSelected", "shadowOffset", "textOffset",
	"textPadding", "itemSpacing", "scrollbarWidth", "scrollbarOffset", "scrollbarBorderWidth", "scrollbarLength", "columnWidth", "separatorHeight",
	"CoolCSPos", "CoolBarHPos", "CoolBarPos", "CoolBarSizeSa", "CoolDateHPos", "CoolDatePos", "CoolDateWidth", "CoolDirInfoWidth", "CoolFolderSize",
	"CoolIconPos", "CoolIconSize", "CoolMovieHPos", "CoolMoviePiconPos", "CoolMoviePiconSize", "CoolMoviePos", "CoolMovieSize", "CoolPiconHPos",
	"CoolPiconHeight", "CoolPiconPos", "CoolProgressPos", "CoolSelNumTxtWidth",
}
ROW = {"itemHeight", "itemHeights", "serviceItemHeight", "rowHeight"}

COMMENT = reCompile(r"<!--.*?-->", DOTALL)
DISPLAY = reCompile(r"<screen\b(?=[^>]*\sid=\"[1-9]\")[^>]*?(?:/>|>.*?</screen>)", DOTALL)  # front panel screens have their own size
TAG = reCompile(r"<(\w+)((?:[^<>\"]|\"[^\"]*\")*)>", DOTALL)
ATTRIBUTE = reCompile(r"([\w:]+)(\s*=\s*\")([^\"]*)\"")
NUMBER = reCompile(r"(?<![\w.#%])\d+(?![\d.%\w])")
FONTSIZE = reCompile(r"(;\s*)(\d+)")
POINTER = reCompile(r"(:\s*)(\d+)(\s*,\s*)(\d+)")
RUN = reCompile(r"\b(speed|gap)=(\d+)")
PAIR = reCompile(r"\b(pos|size)(\s*=\s*\(\s*)(-?\d+)(\s*,\s*)(-?\d+)")
GFONT = reCompile(r"(gFont\(\s*\"[^\"]*\"\s*,\s*|parseFont\(\s*\"[^\";]*;\s*|\"itemWidth\"\s*:\s*)(\d+)")
PLUS = reCompile(r"(\)\s*\+\s*)(\d+)(?=\s*\))")  # applets: size().height() + 60
HEIGHT = reCompile(r"(\"itemHeight\"\s*:\s*|\"\s*:\s*\(\s*)(\d+)(?=\s*(?:,\s*\[|[,}\]]|\s|$))")


def scaleXml(text, num, den):
	def pixels(value):
		return NUMBER.sub(lambda m: str(half(int(m.group()), num, den)), value)

	def rows(value):
		return NUMBER.sub(lambda m: str(row(int(m.group()), num, den)), value)

	def attributes(tag, body):
		parameter = ""
		if tag == "parameter":
			found = reCompile(r"\bname\s*=\s*\"([^\"]*)\"").search(body)
			parameter = found.group(1) if found else ""

		def one(match):
			name, equals, value = match.groups()
			if name == "value" and tag == "parameter":
				if "Color" in parameter or "Colour" in parameter:
					pass
				elif ";" in value:
					value = FONTSIZE.sub(lambda m: m.group(1) + str(half(int(m.group(2)), num, den)), value)
				elif parameter.endswith("ItemHeight"):
					value = rows(value)
				else:
					value = pixels(value)
			elif name in ROW or (name == "height" and tag == "alias"):
				value = rows(value)
			elif name in SIZE:
				value = pixels(value)
			elif name == "options":
				value = RUN.sub(lambda m: f"{m.group(1)}={half(int(m.group(2)), num, den)}", value)
			elif name == "pointer":
				value = POINTER.sub(lambda m: f"{m.group(1)}{half(int(m.group(2)), num, den)}{m.group(3)}{half(int(m.group(4)), num, den)}", value)
			elif name.lower().startswith("font") and "color" not in name.lower() or name.endswith(("Font", "FontVertical", "Fonts")):
				value = FONTSIZE.sub(lambda m: m.group(1) + str(half(int(m.group(2)), num, den)), value)
			return f"{name}{equals}{value}\""
		return ATTRIBUTE.sub(one, body)

	def template(part):
		part = PAIR.sub(lambda m: f"{m.group(1)}{m.group(2)}{half(int(m.group(3)), num, den)}{m.group(4)}{half(int(m.group(5)), num, den)}", part)
		part = GFONT.sub(lambda m: m.group(1) + str(half(int(m.group(2)), num, den)), part)
		part = PLUS.sub(lambda m: m.group(1) + str(half(int(m.group(2)), num, den)), part)
		return HEIGHT.sub(lambda m: m.group(1) + str(row(int(m.group(2)), num, den)), part)

	def live(part):
		out = []
		last = 0
		for match in TAG.finditer(part):
			between = part[last:match.start()]
			out.append(template(between) if "(" in between or "\"item" in between else between)
			out.append(f"<{match.group(1)}{attributes(match.group(1), match.group(2))}>")
			last = match.end()
		between = part[last:]
		out.append(template(between) if "(" in between or "\"item" in between else between)
		return "".join(out)

	# comments and front panel screens pass through untouched
	keep = sorted([m.span() for m in COMMENT.finditer(text)])
	bare = list(text)
	for start, end in keep:
		bare[start:end] = " " * (end - start)
	keep += [m.span() for m in DISPLAY.finditer("".join(bare))]
	out = []
	last = 0
	for start, end in sorted(keep):
		if start < last:
			continue
		out.append(live(text[last:start]))
		out.append(text[start:end])
		last = end
	out.append(live(text[last:]))
	return "".join(out)
