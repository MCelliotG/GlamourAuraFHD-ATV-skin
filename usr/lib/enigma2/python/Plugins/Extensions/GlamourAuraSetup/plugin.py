# -*- coding: utf-8 -*-
# GlamourAura Setup: the colour variants of the GlamourAura skin.
#   list of variants -> colorizer (gradient, painting, directions, XML colours, live preview)
#   -> build in a separate process with a progress bar -> activate.
# The pictures are made by GlamBuild.py / GlamPreview.py with python3 outside enigma2,
# so Pillow is never loaded into the GUI and the GUI never stops while a skin is made.
import json
import os
import shutil
import sys
from glob import glob

from enigma import eConsoleAppContainer, ePoint, eSize, eTimer, getDesktop, gRGB

from Components.ActionMap import ActionMap
from Components.config import ConfigSelection, ConfigSelectionNumber, ConfigSubsection, ConfigText, ConfigYesNo, ConfigNothing, ConfigSlider, NoSave, config, configfile
from Components.ConfigList import ConfigListScreen
from Components.Label import Label
from Components.MenuList import MenuList
from Components.Pixmap import Pixmap
from Components.ProgressBar import ProgressBar
from Components.Sources.StaticText import StaticText
from Plugins.Plugin import PluginDescriptor
from Screens.ChoiceBox import ChoiceBox
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.Standby import TryQuitMainloop
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Tools.LoadPixmap import LoadPixmap

from . import _

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
if PLUGIN_DIR not in sys.path:
	sys.path.insert(0, PLUGIN_DIR)

import GlamContrast  # noqa: E402
import GlamFonts  # noqa: E402
import GlamRes  # noqa: E402
import GlamScroll  # noqa: E402
import GlamScreens  # noqa: E402
import GlamSelect  # noqa: E402
import GlamSkin  # noqa: E402
import GlamSkinMaker  # noqa: E402 (no Pillow in these four)
from GlamColorMath import hexColor, hexHsv, hsvHex, isHex  # noqa: E402
from GlamPresets import ACCENTS, PRESETS, ROLES, deriveColors  # noqa: E402

VERSION = "2.1.0"
QUIT_RESTART = 3
PYTHON = "/usr/bin/python3"
TMP = "/tmp/glamaura"
PREVIEW_PNG = TMP + "/preview.png"

config.plugins.GlamourAuraSetup = ConfigSubsection()
config.plugins.GlamourAuraSetup.checkUpgrade = ConfigYesNo(default=True)
config.plugins.GlamourAuraSetup.ignoredVersion = ConfigText(default="")
config.plugins.GlamourAuraSetup.scrollMigrated = ConfigYesNo(default=False)
# parts of the skin: the skin shows them unless these are set (condition="!config.plugins.GlamourAuraSetup.hide...")
config.plugins.GlamourAuraSetup.hideWeatherPanel = ConfigYesNo(default=False)
config.plugins.GlamourAuraSetup.hideCPUPanel = ConfigYesNo(default=False)
config.plugins.GlamourAuraSetup.hideClockTime = ConfigYesNo(default=False)
PARTS = (
	("weather", "hideWeatherPanel", _("Weather panel"), _("The weather of today and the forecast (infobars, radio, subservices); the weather on the infobar is not this.")),
	("cpu", "hideCPUPanel", _("CPU info panel"), _("Temperature, CPU load and speed, fan, uptime and IP addresses in the second infobar.")),
	("clocktime", "hideClockTime", _("Digital time in the analogue clock"), _("The hours and minutes under the date, inside the analogue clock (Additional screens).")),
)
# the additional screens that are known by name; any other file of allScreens is shown by its file name
SCREENS = {
	"skin_Analog_Clock.xml": (_("Analogue clock"), _("A round clock with hands in the menus and windows, in the place of the digital one. Its time in digits: Parts of the skin.")),
	"skin_Main_Infobar_with_Posters.xml": (_("Infobar with posters"), _("Posters of the current and the next event in the infobar.")),
	"skin_Second_Infobar_with_Posters.xml": (_("Second infobar with posters"), _("Posters and ratings of the current and the next event in the second infobar.")),
	"skin_Channel_Selection_with_Posters.xml": (_("Channel list with posters"), _("Pictures of the current and the next event in the channel list.")),
	"skin_EPG_Screens_with_Posters.xml": (_("EPG with posters"), _("Pictures of the selected event in the EPG screens.")),
	"skin_EventView_with_Posters.xml": (_("Event view with posters"), _("Pictures and rating of the event in the event view.")),
}
GLOWS = (("none", _("none")), ("minimal", _("minimal")), ("subtle", _("subtle")), ("strong", _("strong")))
config.plugins.GlamourAuraSetup.handGlow = ConfigSelection(default="subtle", choices=list(GLOWS))
PREVIEWS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "previews")
GITHUB = "https://github.com/MCelliotG/GlamourAuraFHD-ATV-skin"

PRESET_ORDER = [n for n in ("Sky", "Mango", "Lime", "Rose", "Berry", "Xmas") if n in PRESETS] + sorted(n for n in PRESETS if n not in ("Sky", "Mango", "Lime", "Rose", "Berry", "Xmas"))

# the palette in families (the blue key of the colour picker), and as one list sorted by hue (LEFT / RIGHT)
PALETTE_FAMILIES = (
	(_("Reds"), (
		("#ff0000", _("Red")),
		("#ff2400", _("Scarlet")),
		("#e34234", _("Vermilion")),
		("#cf1020", _("Lava")),
		("#d93a1e", _("Blood orange")),
		("#cd4a4c", _("Mahogany")),
		("#b55239", _("Terracotta")),
		("#9b111e", _("Ruby red")),
		("#900020", _("Burgundy")),
		("#8c1622", _("Bordeaux red")),
		("#8b0000", _("Dark red")),
		("#800000", _("Maroon")),
		("#992a55", _("Wine red")),
		("#7b1235", _("Sour cherry")),
		("#7b1e2b", _("Garnet")),
		("#5a1f2b", _("Bordeaux")),
		("#592720", _("Caput mortuum")),
	)),
	(_("Pinks"), (
		("#ff10f0", _("Neon pink")),
		("#ff00aa", _("Magenta")),
		("#ff007f", _("Rosé")),
		("#ff0059", _("Rose")),
		("#e1306c", _("Raspberry")),
		("#e8476a", _("Watermelon")),
		("#f56fa1", _("Cyclamen")),
		("#fe87e1", _("Carnation")),
		("#fc8eac", _("Flamingo")),
		("#ff9ec4", _("Pink")),
		("#f4a6a0", _("Salmon")),
		("#f6c8dc", _("Sugared almond")),
		("#cc8899", _("Puce")),
		("#b76e79", _("Old rose")),
	)),
	(_("Purples"), (
		("#e38dfc", _("Lavender")),
		("#c8a2c8", _("Lilac")),
		("#c154c1", _("Fuchsia")),
		("#c13584", _("Red violet")),
		("#9f51ff", _("Purple")),
		("#9966cc", _("Amethyst")),
		("#8352ff", _("Violet")),
		("#833ab4", _("Vivid violet")),
		("#943a94", _("Plum")),
		("#4b1f3a", _("Aubergine")),
		("#4b0082", _("Indigo")),
	)),
	(_("Blues and cyans"), (
		("#00deff", _("Cyan")),
		("#7fffd4", _("Aquamarine")),
		("#30d5c8", _("Light turquoise")),
		("#03b8a9", _("Turquoise")),
		("#149baf", _("Teal")),
		("#89cff0", _("Baby blue")),
		("#65bce4", _("Sea blue")),
		("#0090e6", _("Sky")),
		("#007ba7", _("Cerulean")),
		("#007bff", _("Electric blue")),
		("#5d8aa8", _("Air force blue")),
		("#6082b6", _("Glaucous")),
		("#4169e1", _("Royal blue")),
		("#26619c", _("Azure")),
		("#003cff", _("Blue")),
		("#3f00ff", _("Ultramarine")),
		("#3f4c9a", _("Indigo blue")),
		("#1b445a", _("Petrol")),
		("#1f3a93", _("Navy blue")),
		("#000080", _("Marine blue")),
	)),
	(_("Greens"), (
		("#d0fa70", _("Lime")),
		("#c2ff00", _("Lime yellow")),
		("#a8ce39", _("Cabbage green")),
		("#b0bf1a", _("Acid green")),
		("#7fff00", _("Chartreuse")),
		("#4aff00", _("Chlorophyll")),
		("#00c000", _("Green")),
		("#00ff7f", _("Spring green")),
		("#aeebb2", _("Mint green")),
		("#c4dcb8", _("Green almond")),
		("#b9d99b", _("Pistachio")),
		("#a9ba9d", _("Laurel green")),
		("#87a96b", _("Asparagus")),
		("#80a967", _("Tea green")),
		("#71bc78", _("Fern")),
		("#50c878", _("Emerald")),
		("#80cbb3", _("Sea green")),
		("#00d2a0", _("Mint")),
		("#29ab87", _("Jungle green")),
		("#8a9a5b", _("Moss")),
		("#8f9779", _("Artichoke")),
		("#7d8061", _("Khaki")),
		("#788671", _("Greyish green")),
		("#4f7942", _("Fern green")),
		("#4b8c26", _("Laurel")),
		("#568203", _("Avocado")),
		("#228b22", _("Forest green")),
		("#49796b", _("Hooker's green")),
		("#4b6f44", _("Artichoke green")),
		("#6b6a2e", _("Olive")),
		("#4a5d23", _("Dark moss")),
		("#01796f", _("Pine")),
		("#234f32", _("Cypress green")),
	)),
	(_("Yellows"), (
		("#ffff00", _("Yellow")),
		("#f7ef28", _("Sunflower")),
		("#ffe54a", _("Bright yellow")),
		("#ffd873", _("Melon")),
		("#ffd000", _("Gold")),
		("#ffbf00", _("Amber")),
		("#f4bb29", _("Egg yolk")),
		("#f5b51b", _("Saffron")),
		("#fcaf45", _("Marigold")),
		("#daa520", _("Goldenrod")),
		("#d4a017", _("Mustard")),
		("#cc9c17", _("Ochre")),
	)),
	(_("Oranges"), (
		("#fdd5b1", _("Light apricot")),
		("#fbceb1", _("Apricot")),
		("#ffb58f", _("Peach")),
		("#f29d33", _("Tangerine")),
		("#ff7f6e", _("Coral")),
		("#f77737", _("Pumpkin")),
		("#ff8000", _("Fire orange")),
		("#ff6f20", _("Orange")),
	)),
	(_("Browns"), (
		("#d2b48c", _("Tan")),
		("#c49c79", _("Café au lait")),
		("#c19a6b", _("Camel")),
		("#d2691e", _("Cinnamon")),
		("#b66a50", _("Clay")),
		("#a04a2a", _("Rust")),
		("#8b5a2b", _("Cinnamon brown")),
		("#73512b", _("Snuff brown")),
		("#704214", _("Sepia")),
		("#6f4e37", _("Brown")),
		("#5c3a21", _("Chocolate")),
		("#4c2f27", _("Acajou")),
	)),
	(_("Beiges and off-whites"), (
		("#fff8e7", _("Sugar white")),
		("#fffff0", _("Ivory")),
		("#f7e7ce", _("Champagne")),
		("#f3e5c8", _("Ecru")),
		("#eae0c8", _("Pearl")),
		("#e8d5b0", _("Beige")),
		("#d8c3a5", _("Sand")),
	)),
	(_("Greys"), (
		("#ffffff", _("White")),
		("#e5e4e2", _("Platinum")),
		("#989995", _("Cement")),
		("#8a9092", _("Fog grey")),
		("#7b888e", _("Mouse grey")),
		("#777574", _("Taupe grey")),
		("#6f7476", _("Smoke")),
		("#555b60", _("Lead")),
		("#4a4a4a", _("Graphite")),
		("#30343b", _("Anthracite")),
	)),
	(_("Pastels"), (
		("#f4f0ec", _("Isabelline")),
		("#ffd1dc", _("Pastel pink")),
		("#fdfd96", _("Pastel yellow")),
		("#ffb347", _("Pastel orange")),
		("#77dd77", _("Pastel green")),
		("#99e2d0", _("Pastel turquoise")),
		("#aec6cf", _("Pastel blue")),
		("#c3b1e1", _("Pastel purple")),
	)),
	(_("Neon"), (
		("#dfff00", _("Neon yellow")),
		("#39ff14", _("Neon green")),
		("#00fefc", _("Neon cyan")),
		("#1f51ff", _("Neon blue")),
		("#8f00ff", _("Electric purple")),
		("#9000e6", _("Deep electric purple")),
		("#ff5f1f", _("Neon orange")),
	)),
	(_("Metallics"), (
		("#d4af37", _("Metallic gold")),
		("#c0c0c0", _("Silver")),
		("#cd7f32", _("Bronze")),
		("#b87333", _("Copper")),
	)),
)


def _hueKey(item):
	h, s, v = hexHsv(item[0])
	return (1, v) if s < 15 else (0, h, -s)  # greys and whites at the end


PALETTE = tuple(sorted([c for family, colors in PALETTE_FAMILIES for c in colors], key=_hueKey))
# named by where the colour goes, with an arrow: "vertical" is a colour that changes from top to bottom
DIRECTIONS = (
	("horizontal", "\u2192  " + _("left to right")), ("left", "\u2190  " + _("right to left")),
	("vertical", "\u2193  " + _("top to bottom")), ("up", "\u2191  " + _("bottom to top")),
	("diagonal", "\u2198  " + _("diagonally down")), ("diagonal_back", "\u2196  " + _("diagonally up, to the left")),
	("diagonal_up", "\u2197  " + _("diagonally up")), ("diagonal_down_left", "\u2199  " + _("diagonally down, to the left")),
)
GROUP_LABELS = {"selections": _("Selection bars"), "panels": _("Panels and backgrounds"), "icons": _("Icons and buttons"), "pointers": _("Pointers"), "spinner": _("Spinner")}
GROUP_ORDER = ("selections", "panels", "icons", "pointers", "spinner")
CATEGORY_LABELS = {
	"title": _("Big title picture (title_aura)"),
	"vhalos": _("Vertical halos"), "ibhalos": _("Infobar halos"), "hhalos": _("Window halos"),
	"chanselaura": _("Channel list aura (chanselaura)"), "eventviewaura": _("Event view aura (eventviewaura)"),
	"satfinderaura": _("Satfinder aura (satfinderaura)"),
	"triangle": _("Menu triangle"), "cpupanel": _("CPU info panel"), "weatherpanel": _("Weather panel"),
	"digitalclock": _("Digital clock aura"), "clock": _("Analogue clock"),
	"selections": _("Selection bars"), "glows": _("Glows and halos"), "menu": _("Menu"), "infobar": _("Infobar"),
	"epg": _("EPG"), "window": _("Windows"), "buttons": _("Buttons"), "ecm": _("ECM"), "weather": _("Weather icons"),
	"mediaicons": _("Audio, codec and resolution icons"), "infobaricons": _("Infobar icons"), "othericons": _("Other icons"),
	"pointers": _("Pointers"), "spinner": _("Spinner"), "other": _("Everything else"),
}
CATEGORY_ORDER = ("title", "vhalos", "ibhalos", "hhalos", "chanselaura", "eventviewaura", "satfinderaura", "triangle", "cpupanel", "weatherpanel", "digitalclock", "clock", "selections", "glows", "menu", "infobar", "epg", "window", "buttons", "ecm", "weather", "mediaicons", "infobaricons", "othericons", "pointers", "spinner", "other")
XML_LABELS = {
	"accent": _("Main accent"), "accent1": _("Accent 1 (selected text)"), "accent2": _("Accent 2"), "accent3": _("Accent 3"),
	"accentdeep": _("Deep accent"), "accentlight": _("Light accent"), "secondary": _("Secondary"),
	"clearaccent": _("Clear accent (translucent)"), "clearsecondary": _("Clear secondary (translucent)"),
}
CATEGORY_DIRECTION = {"vhalos": "horizontal", "hhalos": "up", "ibhalos": "vertical", "clock": "diagonal"}  # as GlamColorizer
TOP_CATEGORIES = ("title", "vhalos", "ibhalos", "hhalos", "chanselaura", "eventviewaura", "satfinderaura", "triangle", "cpupanel", "weatherpanel", "digitalclock", "clock")  # shown with the groups, not under "More settings"
TRANSITIONS = (("normal", _("Normal")), ("soft", _("Soft")), ("softer", _("Softer")))
FONT_LABELS = {"Regular": _("Font: Regular (texts)"), "RegularB": _("Font: RegularB (bold)"), "Caps": _("Font: Caps (dates, days)"), "Numbers": _("Font: Numbers (clock, numbers)")}
SCRIPT_LABELS = {"greek": _("Greek"), "cyrillic": _("Cyrillic"), "accents": _("accented Latin"), "latin": _("Latin"), "digits": _("digits")}
SCROLL_MOVE = (("skin", _("as the skin")), ("on", _("all scroll")), ("off", _("none scrolls")))
SCROLL_REPEAT = (("skin", _("as the skin")), ("1", _("once")), ("2", _("2 times")), ("3", _("3 times")), ("0", _("continuously")))
SCROLL_ELLIPSIS = (("skin", _("as the skin")), ("on", _("yes")), ("off", _("no")))


def scrollSummary(options, direction):
	"""what a scrolling text does, in a few words"""
	d, moves, speed, delay, repeat, ellipsis = GlamScroll.summary(options, direction)
	if not moves:
		return (_("horizontal") if d == "h" else _("vertical")) + ", " + _("does not scroll") + (", ..." if ellipsis else "")
	times = _("continuously") if repeat == 0 else _("once") if repeat == 1 else _("%d times") % repeat
	return "%s, %d px/s, %d ms, %s%s" % (_("horizontal") if d == "h" else _("vertical"), speed, delay, times, ", ..." if ellipsis else "")


def liveSample(screen, entry, options):
	"""the sample texts of a screen scroll as a place would, with the GlamRun renderer of the skin"""
	horizontal = entry["dir"] == "h"
	screen["sampleH"].text = _("A long title that scrolls when it does not fit in its place: GlamourAura text scrolling") if horizontal else ""
	screen["sampleV"].text = "" if horizontal else _("A long description that scrolls upwards when it does not fit in its place. ") * 6
	for renderer in getattr(screen, "renderer", []):
		source = getattr(renderer, "source", None)
		if source is not screen[("sampleH" if horizontal else "sampleV")] or not hasattr(renderer, "_read_options"):
			continue
		try:
			module = sys.modules[renderer.__class__.__module__]
			renderer.type = getattr(module, "NONE", 0)
			renderer.speed, renderer.startdelay, renderer.repeat, renderer.ellipsis = None, 0, 0, False
			renderer._read_options(options)
			renderer._source_text = None  # so it starts again
			renderer.changed((renderer.CHANGED_DEFAULT,))
		except Exception as e:  # the sample is a help only
			print("[GlamourAuraSetup] scrolling sample: %s" % e)


CLEAR_OF = (("accent", "clearaccent"), ("secondary", "clearsecondary"))

FRAME_WIDGETS = ("frameHalo", "frameGlowTL", "frameClock", "frameClockGlow", "frameTimeSep", "frameTitle", "frameGlowT", "frameGlowB")
# which picture each frame widget shows (for the live preview of the colorizer)
FRAME_FILES = {"frameHalo": "menu/menuhalo.png", "frameGlowTL": "menu/accentglowtl.png", "frameClock": "menu/clock_back.png",
	"frameClockGlow": "menu/clockglowtl.png", "frameTimeSep": "menu/timesep.png", "frameTitle": "menu/title_aura.png",
	"frameGlowT": "menu/accentglowt810.png", "frameGlowB": "menu/accentglowb810.png"}


def screenHeight():
	return getDesktop(0).size().height()


def glamScreen(screen, name):
	"""the skin of a screen of the plugin, made now from the active variant, and the widgets of its frame"""
	screen.skin = GlamSkin.screenSkin(name, config.skin.primary_skin.value, screenHeight())
	screen.skinName = name
	for widget in FRAME_WIDGETS:
		screen[widget] = Pixmap()


def activeFolder():
	return config.skin.primary_skin.value.split("/")[0]


def followSkin():
	"""the plugin works in the resolution of the active GlamourAura skin (FHD when another skin is active)"""
	if not BUILD.running:
		res = GlamSkinMaker.resolutionOf(activeFolder())
		GlamSkinMaker.useResolution(res if res and os.path.isfile(GlamRes.path(GlamSkinMaker.RESOLUTIONS[res]["master"], "skin.xml")) else "fhd")


def pillowInstalled():
	return bool(glob("/usr/lib/python3*/site-packages/PIL/__init__.py") or glob("/usr/lib/python3*/site-packages/PIL/__init__.pyc"))


def pngquantInstalled():
	return os.path.exists("/usr/bin/pngquant")


PREVIEW_SIZE = (1320, 270)  # the preview widget of the colorizer
PREVIEW_WIDE = (1760, 360)  # and at 2560 x 1440


def paletteFamily(color):
	"""the family of a palette colour, or of the palette colour nearest to it"""
	color = (color or "").lower()
	for name, colors in PALETTE_FAMILIES:
		if color in [c for c, n in colors]:
			return name, colors
	try:
		h, s, v = hexHsv(color)
	except (ValueError, TypeError):
		return PALETTE_FAMILIES[0]
	best = None
	for name, colors in PALETTE_FAMILIES:
		for c, n in colors:
			ch, cs, cv = hexHsv(c)
			dh = min(abs(h - ch), 360 - abs(h - ch)) * (min(s, cs) / 100.0)
			d = dh * dh + (s - cs) ** 2 * 0.3 + (v - cv) ** 2 * 0.3
			if best is None or d < best[0]:
				best = (d, (name, colors))
	return best[1]


def colorName(color):
	for name, colors in PALETTE_FAMILIES:
		for c, n in colors:
			if c == (color or "").lower():
				return n
	return None


def colorChoices(current):
	"""LEFT / RIGHT go through the family of the colour; OK opens the whole swatch book"""
	family, colors = paletteFamily(current)
	choices = [(c, "%s  %s" % (n, c)) for c, n in colors]
	if current and current.lower() not in [c for c, n in colors]:
		choices.append((current.lower(), _("Own") + "  " + current.lower()))
	return choices


def uniqueName(base):
	name = base
	n = 2
	while os.path.exists(os.path.join(GlamSkinMaker.ENIGMA, GlamSkinMaker.variantDir(name))):
		name = "%s%d" % (base, n)
		n += 1
	return name


def describeRecipe(recipe):
	lines = []
	gradient = recipe.get("gradient")
	if gradient:
		lines.append(_("Gradient: %s") % " > ".join(gradient))
		if recipe.get("stops"):
			lines.append(_("Colour stops: %s") % " / ".join("%d%%" % round(v * 100) for v in recipe["stops"]))
		lines.append(_("Painting: %s") % (_("vivid") if recipe.get("paint", "hue") == "hue" else _("soft")))
		if recipe.get("transition", "normal") != "normal":
			lines.append(_("Transition: %s") % dict(TRANSITIONS).get(recipe["transition"], recipe["transition"]))
		direction = recipe.get("direction") or "horizontal"
		if isinstance(direction, dict):
			names = dict(DIRECTIONS)
			labels = dict(GROUP_LABELS, **CATEGORY_LABELS)
			lines.append(_("Direction: %s") % names.get(direction.get("default", "horizontal"), direction.get("default", "")))
			for k, v in sorted(direction.items()):
				if k not in ("default", "all"):
					lines.append("  %s: %s" % (labels.get(k, k), names.get(v, v)))
		else:
			lines.append(_("Direction: %s") % dict(DIRECTIONS).get(direction, direction))
	else:
		lines.append(_("Gradient: %s") % _("the master's pictures"))
	if recipe.get("own"):
		lines.append(_("Own XML colours: %s") % ", ".join(recipe["own"]))
	for role, choice in sorted((recipe.get("fonts") or {}).items()):
		lines.append("%s: %s %d%%" % (role, GlamFonts.label(choice.get("file") or GlamFonts.skinFonts().get(role, ("?",))[0]), choice.get("scale") or 100))
	lines.append(_("Made: %s") % recipe.get("made", "?"))
	lines.append(_("Master version: %s") % (recipe.get("masterVersion") or "?"))
	return "\n".join(lines)


# ---------------------------------------------------------------- the list of variants
SETTINGS = ("resolution", "selection", "scroll", "parts", "screens", "weather", "about")


def partsSupported():
	"""the installed master skin hides its parts by the setup's settings"""
	try:
		with open(os.path.join(GlamSkinMaker.ENIGMA, GlamSkinMaker.MASTER, "skin.xml"), "rb") as fd:
			return b"config.plugins.GlamourAuraSetup.hide" in fd.read()
	except (IOError, OSError):
		return False


def oaweatherInstalled():
	return os.path.isdir("/usr/lib/enigma2/python/Plugins/Extensions/OAWeather")


def imageVersion():
	"""the openATV version as a number (8.1), 0 if unknown"""
	try:
		from Components.SystemInfo import BoxInfo
		return float(BoxInfo.getItem("imageversion") or 0)
	except Exception:
		return 0


# ---------------------------------------------------------------- the resolution of the skin
RESOLUTION_NAMES = (("wqhd", "WQHD", "2560 x 1440"), ("fhd", "FHD", "1920 x 1080"), ("hd", "HD", "1280 x 720"))


def resolutionLabel(res):
	return dict((r, name) for r, name, size in RESOLUTION_NAMES).get(res, "FHD")


def glesActive():
	"""2560 x 1440 needs the OpenGL ES drawing of openATV 8"""
	try:
		from Components.SystemInfo import BoxInfo
		return bool(BoxInfo.getItem("HasEGLRenderer", False)) and config.usage.osdRenderer.value == "gles"
	except Exception:
		return False


def megabytes(size):
	return int((size + GlamRes.MB - 1) // GlamRes.MB)


def resolutionJob(to, update=False):
	"""what GlamRes.switch needs for the active skin in another resolution"""
	active = activeFolder()
	variant = None
	recipe = GlamSkinMaker.readRecipe(active) if GlamSkinMaker.resolutionOf(active) else None
	if recipe and recipe.get("name"):
		variant = {"name": recipe["name"], "preset": GlamSkinMaker.presetFromRecipe(recipe)}
	screens = GlamScreens.chosen(active if GlamSkinMaker.resolutionOf(active) else GlamSkinMaker.MASTER)
	return {"to": to, "variant": variant, "glow": config.plugins.GlamourAuraSetup.handGlow.value, "selection": GlamSelect.load(), "screens": screens, "update": update}


def resolutionPlan(job):
	"""(steps, bytes needed, bytes free, why not) of a change of the resolution"""
	was = GlamSkinMaker.RESOLUTION
	GlamSkinMaker.useResolution(job["to"])
	try:
		steps = GlamRes.stages(job)
		need = GlamRes.need(job, steps)
		have = GlamRes.free()
	finally:
		GlamSkinMaker.useResolution(was)
	why = ""
	if job["to"] == "wqhd" and not glesActive():
		why = _("WQHD needs OpenGL ES (GLES): OSD Settings, OSD renderer.")
	elif steps and not pillowInstalled():
		why = _("python3-pillow is missing.\nInstall it with: opkg install python3-pillow")
	elif need and have < need + GlamRes.MARGIN:
		why = _("Not enough space: %d MB needed (%d MB of them stay free), %d MB free.") % (megabytes(need + GlamRes.MARGIN), GlamRes.MARGIN // GlamRes.MB, have // GlamRes.MB)
	return steps, need, have, why


def resolutionTarget(job):
	res = job["to"]
	return GlamSkinMaker.variantDir(job["variant"]["name"], res) if job["variant"] else GlamSkinMaker.RESOLUTIONS[res]["master"]


def resolutionError(text):
	"""the errors of GlamRes in the user's language"""
	parts = text.split(" ")
	if "NOROOM" in parts:
		i = parts.index("NOROOM")
		return _("Not enough space: %d MB needed (%d MB of them stay free), %d MB free.") % (int(parts[i + 1]), GlamRes.MARGIN // GlamRes.MB, int(parts[i + 2]))
	if "NOSOURCE" in parts:
		return _("The WQHD files were not found, neither on the receiver (/tmp or the disk) nor on GitHub.")
	return text


class RendererWatch:
	"""2560 x 1440 with the classic framebuffer can freeze the receiver at the next start: when that is chosen, the skin goes to FHD too"""

	def __init__(self):
		self.was = None

	def start(self):
		renderer = getattr(getattr(config, "usage", None), "osdRenderer", None)
		if renderer is not None and self.changed not in renderer.notifiers:
			renderer.addNotifier(self.changed, initial_call=False)

	def changed(self, element):
		if element.value != "framebuffer":
			if self.was and GlamSkinMaker.resolutionOf(activeFolder()) != "wqhd":
				self.set(self.was)
			self.was = None
			return
		active = activeFolder()
		if GlamSkinMaker.resolutionOf(active) != "wqhd":
			return
		fhd = GlamSkinMaker.RESOLUTIONS["fhd"]["master"]
		recipe = GlamSkinMaker.readRecipe(active)
		if recipe and os.path.isfile(GlamRes.path(GlamSkinMaker.variantDir(recipe.get("name", ""), "fhd"), "skin.xml")):
			fhd = GlamSkinMaker.variantDir(recipe["name"], "fhd")
		self.was = active
		self.set(fhd)

	def set(self, folder):
		print("[GlamourAuraSetup] OSD renderer changed: skin %s" % folder)
		config.skin.primary_skin.value = folder + "/skin.xml"
		config.skin.primary_skin.save()


rendererWatch = RendererWatch()


def fastReload():
	"""openATV 8 can load a skin again without restarting the GUI (Settings > Skin: fast skin reload)"""
	fast = getattr(getattr(config, "usage", None), "fastSkinReload", None)
	return fast is not None and fast.value


def reloadSkin(session, primary=None, done=None, restart=False):
	"""shows a new skin or changed skin settings: at once with the fast skin reload of openATV 8, else after a GUI restart.
	done(reloaded) is called when the skin was loaded again (True) or the user said no to a restart (False)."""
	if primary:
		config.skin.primary_skin.value = primary + "/skin.xml"
		config.skin.primary_skin.save()
	configfile.save()
	if restart:  # already asked; another size of the screen needs it
		session.open(TryQuitMainloop, QUIT_RESTART)
		return
	if fastReload():
		try:
			from skin import reloadSkins
			from Components.PluginComponent import plugins
			reloadSkins()
			if primary:
				for plugin in plugins.getPlugins(PluginDescriptor.WHERE_SKINCHANGE):
					plugin(session=session)
			exclude = {id(session.current_dialog)}
			for dialog, shown in session.dialog_stack:
				exclude.add(id(dialog))
				exclude.update(id(x) for x in getattr(dialog, "summaries", []))
			try:
				from Screens.ChannelSelection import ChannelSelection, ChannelSelectionSetup
				for dialog in session.allDialogs:
					if isinstance(dialog, ChannelSelection):
						exclude.add(id(dialog))
			except ImportError:
				ChannelSelectionSetup = None
			session.reloadDialogs(exclude=exclude)
			if ChannelSelectionSetup:
				ChannelSelectionSetup.updateSettings(session, force=True)
			if done:
				done(True)
			return
		except Exception as e:  # then as before: a restart
			print("[GlamourAuraSetup] fast skin reload: %s" % e)

	def answered(answer):
		if answer:
			session.open(TryQuitMainloop, QUIT_RESTART)
		elif done:
			done(False)
	session.openWithCallback(answered, MessageBox, _("Restart the GUI now so that the changes are shown?"), MessageBox.TYPE_YESNO)


def askClose(screen, changed, close):
	"""close at once, or ask first when there are changes that were not saved"""
	if not changed:
		close()
		return
	screen.session.openWithCallback(lambda answer: answer and close(), MessageBox, _("Close without saving the changes?"), MessageBox.TYPE_YESNO, default=False)


class GlamourAuraSetup(Screen):
	def __init__(self, session):
		Screen.__init__(self, session)
		followSkin()
		glamScreen(self, "GlamourAuraSetup")
		self.setTitle(_("GlamourAura Setup") + " " + VERSION)
		self["list"] = MenuList([])
		self["preview"] = Pixmap()
		self["info"] = Label()
		self["status"] = Label()
		self["hint"] = Label()
		self["key_red"] = StaticText(_("Delete"))
		self["key_green"] = StaticText(_("Activate"))
		self["key_yellow"] = StaticText(_("Rebuild"))
		self["key_blue"] = StaticText(_("New variant"))
		for key in ("Ok", "Menu", "Info"):
			self["bar" + key] = Label()
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "MenuActions", "InfoActions"], {
			"ok": self.keyOk,
			"cancel": self.close,
			"red": self.keyDelete,
			"green": self.keyGreen,
			"yellow": self.keyRebuild,
			"blue": self.keyNew,
			"menu": self.keyMenu,
			"info": self.keyInfo,
		}, -1)
		self["list"].onSelectionChanged.append(self.selectionChanged)
		self.entries = []
		self.onLayoutFinish.append(self.refresh)
		self.wasRunning = BUILD.running
		BUILD.watchers.append(self.buildChanged)
		self.onClose.append(self.cleanup)
		self.askTimer = eTimer()  # what finished while it was hidden: the question comes when this screen is there
		self.askTimer.callback.append(self.askUnseen)
		if BUILD.unseen:
			self.askTimer.start(300, True)
		migrateScroll()

	def cleanup(self):
		self.askTimer.stop()
		if self.buildChanged in BUILD.watchers:
			BUILD.watchers.remove(self.buildChanged)

	def buildChanged(self):
		if BUILD.screen is None:
			if self.wasRunning and not BUILD.running:
				v = self.current()
				self.refresh(v["folder"] if isinstance(v, dict) else v)
				if BUILD.unseen:
					self.askTimer.start(300, True)
			else:
				self.showStatus()
				self.showKeys()
		self.wasRunning = BUILD.running

	def askUnseen(self):
		if BUILD.unseen and not BUILD.running and getattr(self.session, "current_dialog", self) is self:
			BUILD.ask(self.session)

	def showKeys(self):
		"""what the keys do for the selected row: the coloured ones and the bar with OK, MENU, INFO"""
		v = self.current()
		variant = self.variant()
		active = self.onSkin() and (v["folder"] if v else GlamSkinMaker.MASTER) == activeFolder()
		missing = bool(variant and variant.get("missing"))
		self["key_red"].setText(_("Delete") if variant and not active and not missing else "")
		self["key_green"].setText(_("Make") if missing else "" if not self.onSkin() or (active and not v) else _("Edit") if active else _("Activate"))
		self["key_yellow"].setText(_("Progress") if BUILD.running else "" if missing else _("Rebuild") if variant else "")
		if variant:
			ok = _("edit")
		elif self.onSkin():
			ok = "" if active else _("activate")
		else:
			ok = _("open") if v != "line" else ""
		self["barOk"].setText(ok or "-")
		self["barMenu"].setText(_("progress") if BUILD.running else _("rebuild more, presets"))
		self["barInfo"].setText(_("about"))

	def refresh(self, select=None):
		if not select or select == HIDDEN:  # the same row as before
			v = self.current()
			select = v["folder"] if isinstance(v, dict) else v
		self.entries = []
		active = activeFolder()
		master = GlamSkinMaker.MASTER
		if GlamSkinMaker.masterInstalled():
			mark = "  " + _("(active)") if active == master else ""
			self.entries.append(("%s  [%s]%s" % (GlamSkinMaker.MASTER_TITLE, _("master"), mark), None))
		for v in GlamSkinMaker.variants():
			text = v["folder"]
			if v["folder"] == active:
				text += "  " + _("(active)")
			if v["outdated"]:
				text += "  " + _("(outdated)")
			self.entries.append((text, v))
		for v in GlamSkinMaker.otherVariants():  # made in another resolution only
			self.entries.append((v["folder"] + "  " + _("(not made yet)"), v))
		self.entries.append(("―――――  " + _("Settings for every GlamourAura skin") + "  ―――――", "line"))
		self.entries.append(("    " + _("Resolution") + ":  " + resolutionLabel(GlamSkinMaker.RESOLUTION), "resolution"))
		self.entries.append(("    " + _("Selection style"), "selection"))
		self.entries.append(("    " + _("Text scrolling"), "scroll"))
		self.entries.append(("    " + _("Parts of the skin"), "parts"))
		self.entries.append(("    " + _("Additional screens"), "screens"))
		self.entries.append(("    " + _("Weather (OAWeather)"), "weather"))
		self.entries.append(("    " + _("About"), "about"))
		self["list"].setList(self.entries)
		if select:
			for i, (text, v) in enumerate(self.entries):
				if (isinstance(v, dict) and v["folder"] == select) or v == select:
					self["list"].moveToIndex(i)
		self.selectionChanged()

	def current(self):
		cur = self["list"].getCurrent()
		return cur[1] if cur else None

	def variant(self):
		"""the selected variant, or None for the master and the settings"""
		v = self.current()
		return v if isinstance(v, dict) else None

	def onSkin(self):
		"""a skin is selected (the master or a variant), not a setting"""
		return not isinstance(self.current(), str)

	def selectionChanged(self):
		v = self.current()
		if isinstance(v, str):
			self.settingSelected(v)
			return
		folder = v["folder"] if v else GlamSkinMaker.MASTER
		active = folder == activeFolder()
		self.showPicture(os.path.join(GlamSkinMaker.ENIGMA, folder, "prev.png"))
		if v:
			self["info"].setText(self.whyText(v) + describeRecipe(v["recipe"]))
		else:
			self["info"].setText(_("The master skin. Every variant is a full copy of it with its own colours.") + "\n\n" + _("Screens with posters and the analogue clock: Additional screens, below."))
		if v and active:
			self["hint"].setText(_("This is the active theme.") + "\n" + _("Press OK or GREEN to edit it."))
		elif active:
			self["hint"].setText(_("This is the active theme.") + "\n" + _("The master is not edited: press BLUE for a new variant of it."))
		else:
			self["hint"].setText(_("Made only in another resolution up to now.") + "\n" + _("GREEN: make it here too.") if v and v.get("missing") else "")
		self.showStatus()
		self.showKeys()

	def whyText(self, v):
		"""why a variant is out of date, and the key for it"""
		if not v["outdated"]:
			return ""
		reason = {"version": _("the master skin has a new version"), "xml": _("the XML files of the master skin changed"), "png": _("pictures of the master skin changed")}[v["why"]]
		text = _("Outdated: %s.") % reason + "\n"
		others = len([e for t, e in self.entries if isinstance(e, dict) and e["outdated"]])
		if others > 1:
			return text + _("YELLOW: rebuild it. MENU: all the %d outdated ones together.") % others + "\n\n"
		return text + _("YELLOW: rebuild it.") + "\n\n"

	def settingSelected(self, what):
		self["hint"].setText("")
		self.showPicture(None)
		if what == "resolution":
			text = _("The size in which the skin is drawn: WQHD, FHD or HD. The active theme changes together with its colours and settings.")
			text += "\n\n" + _("Now: %s") % " ".join([name + "  " + size for res, name, size in RESOLUTION_NAMES if res == GlamSkinMaker.RESOLUTION])
			text += "\n" + _("Free space: %d MB") % (GlamRes.free() // GlamRes.MB)
		elif what == "selection":
			text = _("How the selected row or tile of the lists looks in every GlamourAura skin: the pictures of the skin, or a gradient with your own colours.")
			if not GlamSelect.folders():
				text += "\n\n" + _("Needs a newer GlamourAura skin.")
			else:
				text += "\n\n" + _("Now: %s") % selectionSummary(GlamSelect.load())
		elif what == "scroll":
			text = _("How the long texts of every GlamourAura skin scroll: speeds, delays, repeats, ellipsis; for all of them or place by place.")
			if not GlamScroll.supported():
				text += "\n\n" + _("Needs a newer GlamourAura skin.")
			else:
				settings = GlamScroll.load()
				text += "\n\n" + (_("Now: as in the skin.") if GlamScroll.isDefault(settings) else _("Now: own settings (changed places: %d).") % len(settings["items"]))
		elif what == "parts":
			text = _("Show or hide parts of the skin: weather panel, CPU info panel; digital time and glow of the hands in the analogue clock.")
			if not partsSupported():
				text += "\n\n" + _("Needs a newer GlamourAura skin.")
			else:
				hidden = [label for key, cfg, label, desc in PARTS if getattr(config.plugins.GlamourAuraSetup, cfg).value]
				text += "\n\n" + (_("Hidden: %s") % ", ".join(hidden) if hidden else _("All are shown."))
		elif what == "screens":
			text = _("Other versions of some screens: with posters, with an analogue clock. The same choices as in the setup of AtileHD.")
			on = [screenLabel(f)[0] for f in GlamScreens.chosen(screensFolder())]
			text += "\n\n" + (_("On: %s") % ", ".join(on) if on else _("All are off."))
		elif what == "weather":
			text = _("Location and units of the weather that the skin shows (OAWeather).")
			text += "\n\n" + weatherSummary()
		elif what == "about":
			text = _("GlamourAura Setup %s by MCelliotG.") % VERSION
		else:
			text = ""
		self["info"].setText(text)
		self.showStatus()
		self.showKeys()

	def showPicture(self, path):
		if path and self["preview"].instance and os.path.isfile(path):
			self["preview"].instance.setPixmapFromFile(path)
			self["preview"].show()
		else:
			self["preview"].hide()

	def showStatus(self):
		status = []
		if BUILD.running:
			status.append(_("Being made: %s") % (BUILD.variant or "...") + "  %d%%" % BUILD.percent)
		if not GlamSkinMaker.masterInstalled():
			status.append(_("The master skin %s is not installed.") % GlamSkinMaker.MASTER)
		elif not GlamSkinMaker.masterHasNeutralNames():
			status.append(_("The installed master skin is older than the colorizer: please update it."))
		if not pillowInstalled():
			status.append(_("python3-pillow is missing: opkg install python3-pillow"))
		if not pngquantInstalled():
			status.append(_("pngquant is missing: the 8-bit pictures will be of lower quality."))
		version = GlamSkinMaker.masterVersion()
		if version:
			status.append(_("Master version: %s") % version)
		self["status"].setText("\n".join(status))

	def canBuild(self):
		if not GlamSkinMaker.masterInstalled() or not GlamSkinMaker.masterHasNeutralNames():
			self.session.open(MessageBox, _("The master skin %s (with the neutral colour names) is needed to make variants.") % GlamSkinMaker.MASTER, MessageBox.TYPE_ERROR)
			return False
		if not pillowInstalled():
			self.session.open(MessageBox, _("python3-pillow is missing.\nInstall it with: opkg install python3-pillow"), MessageBox.TYPE_ERROR)
			return False
		return True

	def keyOk(self):
		v = self.current()
		if isinstance(v, str):
			self.openSetting(v)
		elif v:
			self.keyEdit()
		else:  # the master is not edited: OK activates it, if it is not active
			self.keyGreen()

	def keyInfo(self):
		self.openSetting("about")

	def openSetting(self, what):
		if what == "resolution":
			self.chooseResolution()
		elif what == "selection":
			if not GlamSelect.folders():
				self.session.open(MessageBox, _("The installed GlamourAura skin does not have these settings yet: please update it."), MessageBox.TYPE_INFO)
			elif not pillowInstalled():
				self.session.open(MessageBox, _("python3-pillow is missing.\nInstall it with: opkg install python3-pillow"), MessageBox.TYPE_ERROR)
			else:
				self.session.openWithCallback(lambda *a: self.refresh("selection"), GlamSelectionScreen)
		elif what == "scroll":
			if not GlamScroll.supported():
				self.session.open(MessageBox, _("The installed GlamourAura skin does not have the text scrolling settings yet: please update it."), MessageBox.TYPE_INFO)
				return
			self.session.openWithCallback(lambda *a: self.refresh("scroll"), GlamScrollSettings)
		elif what == "parts":
			if not partsSupported():
				self.session.open(MessageBox, _("The installed GlamourAura skin does not have these settings yet: please update it."), MessageBox.TYPE_INFO)
				return
			self.session.openWithCallback(lambda *a: self.refresh("parts"), GlamPartsScreen)
		elif what == "screens":
			if not GlamScreens.available():
				self.session.open(MessageBox, _("The installed GlamourAura skin does not have these settings yet: please update it."), MessageBox.TYPE_INFO)
				return
			self.session.openWithCallback(lambda *a: self.refresh("screens"), GlamScreensScreen)
		elif what == "weather":
			if not oaweatherInstalled():
				self.session.open(MessageBox, _("OAWeather is not installed.\nInstall it with: opkg install enigma2-plugin-extensions-oaweather"), MessageBox.TYPE_INFO)
				return
			try:
				from Plugins.Extensions.OAWeather.plugin import WeatherSettingsView
			except Exception as e:
				self.session.open(MessageBox, _("OAWeather could not be opened: %s") % e, MessageBox.TYPE_ERROR)
				return
			self.session.openWithCallback(lambda *a: self.refresh("weather"), WeatherSettingsView)
		elif what == "about":
			self.session.open(GlamAbout)

	def chooseResolution(self):
		if BUILD.running:
			self.startBuild(None)
			return
		active = GlamSkinMaker.resolutionOf(activeFolder())
		choices = []
		for res, name, size in RESOLUTION_NAMES:
			text = "%s  %s" % (name, size)
			if res == active:
				text += "  " + _("(active)")
			else:
				steps, need, have, why = resolutionPlan(resolutionJob(res))
				text += "   -   " + (_("not possible now") if why else _("%d MB needed, %d MB free") % (megabytes(need), have // GlamRes.MB) if need else _("ready"))
			choices.append((text, res))
		if os.path.isdir(GlamRes.path(GlamSkinMaker.RESOLUTIONS["wqhd"]["master"])):
			choices.append((_("Get the WQHD files again (new version)"), "update"))
		for res in ("wqhd", "hd"):
			if res != active and os.path.isdir(GlamRes.path(GlamSkinMaker.RESOLUTIONS[res]["master"])):
				choices.append((_("Delete the files of %s") % resolutionLabel(res), "delete:" + res))
		at = [i for i, c in enumerate(choices) if c[1] == active]
		self.session.openWithCallback(self.resolutionAnswer, ChoiceBox, title=_("Resolution"), list=choices, selection=at[0] if at else 1)

	def resolutionAnswer(self, answer):
		if not answer:
			return
		what = answer[1]
		if what.startswith("delete:"):
			res = what.split(":", 1)[1]
			folders = GlamRes.variantsOf(res)
			text = _("Delete the files of %s?") % resolutionLabel(res)
			if folders:
				text += "\n" + _("These variants go with them: %s") % ", ".join(folders)
			self.session.openWithCallback(lambda yes: yes and self.deleteResolution(res), MessageBox, text, MessageBox.TYPE_YESNO, default=False)
			return
		update = what == "update"
		if not update and what == GlamSkinMaker.resolutionOf(activeFolder()):
			return
		job = resolutionJob("wqhd" if update else what, update)
		steps, need, have, why = resolutionPlan(job)
		if why:
			self.session.open(MessageBox, why, MessageBox.TYPE_INFO)
			return
		if not steps:
			GlamSkinMaker.useResolution(job["to"])
			GlamScreens.applyAll(job["screens"])
			followSkin()
			askResolution(self.session, job)
			return
		text = _("%s has to be prepared.") % resolutionTarget(job)
		if need:
			text += "\n" + _("Space needed: %d MB, free: %d MB.") % (megabytes(need), have // GlamRes.MB)
		if job["to"] == "wqhd" and "master" in steps:
			local = GlamRes.localPackage()
			text += "\n" + (_("From the file %s") % local if local else _("Download from GitHub: about %d MB.") % megabytes(GlamRes.SIZES["download"]))
		text += "\n\n" + _("Start now? (the receiver stays usable)")
		self.session.openWithCallback(lambda yes: yes and self.session.openWithCallback(self.buildClosed, GlamBuildScreen, None, {"resolution": job}), MessageBox, text, MessageBox.TYPE_YESNO)

	def deleteResolution(self, res):
		try:
			GlamRes.delete(res)
		except (IOError, OSError) as e:
			self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)
		self.refresh("resolution")

	def keyNew(self):
		if self.canBuild():
			self.session.openWithCallback(self.editClosed, GlamColorizerScreen, None)

	def keyEdit(self):
		v = self.variant()
		if v and self.canBuild():
			self.session.openWithCallback(self.editClosed, GlamColorizerScreen, v)

	def editClosed(self, folder=None):
		self.refresh(folder)

	def keyGreen(self):
		if not self.onSkin():
			return
		v = self.variant()
		if v and v.get("missing"):
			if self.canBuild():
				self.startBuild([v])
			return
		folder = v["folder"] if v else GlamSkinMaker.MASTER
		if folder == activeFolder():
			self.keyEdit()  # on the active theme green edits it
			return
		question = _("Activate %s now?") % folder if fastReload() else _("Activate %s and restart the GUI now?") % folder
		self.session.openWithCallback(lambda answer: answer and activate(self.session, folder, self), MessageBox, question, MessageBox.TYPE_YESNO)

	def keyDelete(self):
		v = self.variant()
		if not v or v.get("missing") or v["folder"] == activeFolder() or (BUILD.running and v["folder"] in BUILD.folders()):
			return

		def answered(answer):
			if answer:
				try:
					GlamSkinMaker.deleteVariant(v["name"])
				except (IOError, OSError) as e:
					self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)
				self.refresh()
		self.session.openWithCallback(answered, MessageBox, _("Delete %s?") % v["folder"], MessageBox.TYPE_YESNO, default=False)

	def keyRebuild(self):
		if BUILD.running:
			self.startBuild(None)
		elif self.variant() and not self.variant().get("missing") and self.canBuild():
			self.startBuild([self.variant()])

	def startBuild(self, todo, full=False):
		"""makes these variants again; while others are being made it shows that work"""
		jobs = None if BUILD.running else [{"name": v["name"], "preset": GlamSkinMaker.presetFromRecipe(v["recipe"]), "full": full} for v in todo]
		self.session.openWithCallback(self.buildClosed, GlamBuildScreen, jobs)

	def keyMenu(self):
		if BUILD.running:
			self.startBuild(None)
			return
		outdated = [v for v in GlamSkinMaker.variants() if v["outdated"]]
		choices = []
		if outdated:
			choices.append((_("Rebuild the outdated variants (%d)") % len(outdated), "outdated"))
		current = self.variant() and not self.variant().get("missing")
		if current:
			choices.append((_("Rebuild %s") % self.variant()["folder"], "current"))
		if GlamSkinMaker.variants():
			choices.append((_("Rebuild all variants"), "all"))
		if current:
			choices.append((_("Full rebuild of %s: every picture again") % self.variant()["folder"], "full"))
		others = [v["name"] for v in GlamSkinMaker.otherVariants()]
		for name in PRESET_ORDER:
			if name not in others and not os.path.exists(os.path.join(GlamSkinMaker.ENIGMA, GlamSkinMaker.variantDir(name))):
				choices.append((_("Make the preset %s as it is") % name, "preset:" + name))
		if not choices:
			return
		self.session.openWithCallback(self.menuAnswer, ChoiceBox, title=_("GlamourAura Setup"), list=choices)

	def menuAnswer(self, answer):
		if not answer or not self.canBuild():
			return
		what = answer[1]
		if what == "outdated":
			todo = [v for v in GlamSkinMaker.variants() if v["outdated"]]
		elif what in ("current", "full"):
			todo = [self.variant()]
		elif what == "all":
			todo = GlamSkinMaker.variants()
		else:
			name = what.split(":", 1)[1]
			preset = dict(PRESETS[name])
			preset["preset"] = name
			self.session.openWithCallback(self.buildClosed, GlamBuildScreen, [{"name": name, "preset": preset}])
			return
		self.startBuild(todo, what == "full")

	def buildClosed(self, folder=None):
		self.refresh(folder)


def askResolution(session, job):
	"""the files are there: activate the theme in its new resolution"""
	folder = resolutionTarget(job)
	if folder == activeFolder():
		text = _("%s is the active skin. Restart the GUI now to see the changes?") % folder
	else:
		text = _("%s is ready. Activate it and restart the GUI now?") % folder

	def answered(answer):
		if answer and job["to"] == "wqhd" and not glesActive():  # changed in the meantime
			session.open(MessageBox, _("WQHD needs OpenGL ES (GLES): OSD Settings, OSD renderer."), MessageBox.TYPE_INFO)
		elif answer:
			reloadSkin(session, folder, restart=True)
	session.openWithCallback(answered, MessageBox, text, MessageBox.TYPE_YESNO)


def activate(session, folder, screen=None):
	"""makes a GlamourAura skin the active one; with the fast skin reload the setup closes and the new skin is there"""
	def done(reloaded):
		if reloaded and screen is not None:
			screen.close()
	size = GlamSkinMaker.RESOLUTIONS.get(GlamSkinMaker.resolutionOf(folder) or "fhd")["size"]
	reloadSkin(session, folder, done, restart=size[1] != screenHeight())  # the fast reload is for skins of the same size


def weatherSummary():
	if not oaweatherInstalled():
		return _("OAWeather is not installed.")
	try:
		weather = config.plugins.OAWeather
		location = weather.weatherlocation.getText() if hasattr(weather, "weatherlocation") else weather.weathercity.value
		return _("Location: %s") % (location or "-") + "\n" + _("Temperature: %s") % weather.tempUnit.getText()
	except Exception:
		return _("OAWeather: open it once from the plugins to set it up.")


def migrateScroll():
	"""1.6 kept the scrolling settings in the recipe of a variant: once, those of the active one become the settings of all"""
	cfg = config.plugins.GlamourAuraSetup.scrollMigrated
	if cfg.value:
		return
	try:
		if not os.path.exists(GlamScroll.SETTINGS_FILE) and GlamScroll.supported():
			for v in GlamSkinMaker.variants():
				if v["folder"] == activeFolder() or not os.path.exists(GlamScroll.SETTINGS_FILE):
					settings = GlamScroll.migrate((v.get("recipe") or {}).get("scroll"))
					if settings:
						GlamScroll.save(settings)
						if v["folder"] == activeFolder():
							break
		elif not GlamScroll.supported():
			return  # again when the skin can use them
	except (IOError, OSError) as e:
		print("[GlamourAuraSetup] scrolling settings: %s" % e)
	cfg.value = True
	cfg.save()


# ---------------------------------------------------------------- text scrolling of every GlamourAura skin
class GlamScrollSettings(ConfigListScreen, Screen):
	def __init__(self, session):
		Screen.__init__(self, session)
		glamScreen(self, "GlamScrollSettings")
		self.setTitle(_("Text scrolling"))
		self.entries = GlamScroll.scan()
		self.entries = [e for e in self.entries if e["key"]]
		saved = GlamScroll.load()
		self.saved = saved
		self.own = dict(saved["items"])
		general = saved["general"]
		self.cfgMove = NoSave(ConfigSelection(default=general["move"], choices=list(SCROLL_MOVE)))
		self.cfgH = NoSave(ConfigSelectionNumber(25, 300, 25, default=max(25, min(300, int(general["hspeed"]) // 25 * 25))))
		self.cfgV = NoSave(ConfigSelectionNumber(25, 300, 25, default=max(25, min(300, int(general["vspeed"]) // 25 * 25))))
		self.cfgDelay = NoSave(ConfigSelectionNumber(25, 300, 25, default=max(25, min(300, int(general["delay"]) // 25 * 25))))
		self.cfgRepeat = NoSave(ConfigSelection(default=str(general["repeat"]), choices=list(SCROLL_REPEAT)))
		self.cfgEllipsis = NoSave(ConfigSelection(default=general["ellipsis"], choices=list(SCROLL_ELLIPSIS)))
		self.cfgPlaces = NoSave(ConfigNothing())
		ConfigListScreen.__init__(self, [], session=session, on_change=self.changed)
		self["details"] = Label()
		self["description"] = Label()
		self["hint"] = Label(_("These settings are for every GlamourAura skin, the master and all variants.") + "\n" + _("Yellow: everything as in the skin"))
		self["sampleH"] = StaticText("")
		self["sampleV"] = StaticText("")
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("Save"))
		self["key_yellow"] = StaticText(_("As the skin"))
		self["key_blue"] = StaticText("")
		self["setupActions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"ok": self.keyOk,
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keySave,
			"yellow": self.keyDefaults,
		}, -2)
		self["config"].onSelectionChanged.append(self.changed)
		self.createSetup()
		self.onLayoutFinish.append(self.changed)

	def createSetup(self):
		changed = len(self.own)
		rows = [
			(_("Scrolling"), self.cfgMove, _("As the skin has it, or every scrolling text on or off.")),
			(_("Horizontal speed %"), self.cfgH, _("On the speeds of the skin (100 = as it is): titles, names, radio text.")),
			(_("Vertical speed %"), self.cfgV, _("On the speeds of the skin (100 = as it is): descriptions.")),
			(_("Start delay %"), self.cfgDelay, _("On the delays of the skin: titles still start before descriptions, the next events one after the other.")),
			(_("Repeats"), self.cfgRepeat, _("How many times a text scrolls.")),
			(_("Ellipsis (...)"), self.cfgEllipsis, _("Three dots at the end of a horizontal text that does not fit.")),
			(_("Single places (%d, changed: %d)") % (len(self.entries), changed) + ("  *" if changed else ""), self.cfgPlaces,
				_("OK: every scrolling text of the skin with its settings; your own for a place win over the general ones.")),
		]
		self["config"].list = rows

	def settings(self):
		general = {"move": self.cfgMove.value, "hspeed": self.cfgH.value, "vspeed": self.cfgV.value, "delay": self.cfgDelay.value,
			"repeat": self.cfgRepeat.value if self.cfgRepeat.value == "skin" else int(self.cfgRepeat.value), "ellipsis": self.cfgEllipsis.value}
		return {"general": general, "items": dict(self.own)}

	def isChanged(self):
		return self.settings() != {"general": self.saved["general"], "items": self.saved["items"]}

	def sampleEntry(self):
		"""a place to show in the sample: vertical for the vertical speed, else horizontal"""
		cur = self["config"].getCurrent()
		want = "v" if cur and cur[1] is self.cfgV else "h"
		for entry in self.entries:
			if entry["dir"] == want:
				return entry
		return self.entries[0] if self.entries else None

	def changed(self):
		cur = self["config"].getCurrent()
		self["description"].setText(cur[2] if cur and len(cur) > 2 else "")
		entry = self.sampleEntry()
		if not entry:
			return
		options = GlamScroll.effective(entry, self.settings())
		self["details"].setText("\n".join([_("Sample: %s") % entry["screen"], entry["what"], "",
			_("Now: %s") % scrollSummary(options, entry["dir"]), _("In the skin: %s") % scrollSummary(entry["options"], entry["dir"])]))
		liveSample(self, entry, options + ",repeat=0")

	def keyOk(self):
		if self["config"].getCurrent() and self["config"].getCurrent()[1] is self.cfgPlaces:
			settings = self.settings()
			self.session.openWithCallback(self.placesClosed, GlamScrollList, self.entries, settings)

	def placesClosed(self, items=None):
		if items is not None:
			self.own = items
			index = self["config"].getCurrentIndex()
			self.createSetup()
			self["config"].setCurrentIndex(index)
			self.changed()

	def keyDefaults(self):
		def answered(answer):
			if answer:
				self.cfgMove.value, self.cfgH.value, self.cfgV.value, self.cfgDelay.value = "skin", 100, 100, 100
				self.cfgRepeat.value, self.cfgEllipsis.value = "skin", "skin"
				self.own = {}
				self.createSetup()
				self.changed()
		self.session.openWithCallback(answered, MessageBox, _("Every text scrolls again as in the skin. Go on?"), MessageBox.TYPE_YESNO, default=False)

	def keySave(self):
		if not self.isChanged():
			self.close()
			return
		try:
			GlamScroll.save(self.settings())
		except (IOError, OSError) as e:
			self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)
			return
		reloadSkin(self.session, done=lambda reloaded: self.close())

	def keyCancel(self):
		askClose(self, self.isChanged(), self.close)


# ---------------------------------------------------------------- the style of the selections
SELECT_STYLES = (("aura", _("Aura (pictures of the skin)")), ("gradient", _("Gradient")))
SELECT_PRESETS = {"skin": _("The colours of each skin"), "ocean": _("Ocean"), "sunset": _("Sunset"), "forest": _("Forest"), "berry": _("Berry"), "ember": _("Ember"), "silver": _("Silver"), "own": _("My own colours")}
SELECT_DIRECTIONS = (("middle", _("light in the middle")), ("across", _("from left to right")), ("top", _("light at the top")), ("edges", _("light at the top and the bottom")))
SELECT_CORNERS = (("0", _("square")), ("10", _("round")), ("25", _("very round")))


def selectionSummary(settings):
	"""the style of the selections in a few words"""
	if settings["style"] == "aura":
		return dict(SELECT_STYLES)["aura"]
	return "%s, %s, %s" % (dict(SELECT_STYLES)["gradient"], SELECT_PRESETS.get(settings["preset"], SELECT_PRESETS["own"]), dict(SELECT_DIRECTIONS)[settings["direction"]])


class GlamSelectionScreen(ConfigListScreen, Screen):
	"""the style of the selection bars, with a sample that follows the settings"""
	def __init__(self, session):
		Screen.__init__(self, session)
		glamScreen(self, "GlamSelection")
		self.setTitle(_("Selection style"))
		self.started = s = GlamSelect.load()
		self.folder = activeFolder() if activeFolder() in GlamSelect.folders() else GlamSkinMaker.MASTER
		self.cfgStyle = NoSave(ConfigSelection(default=s["style"], choices=list(SELECT_STYLES)))
		names = [name for name, colors in GlamSelect.PRESETS] + ["own"]
		self.cfgPreset = NoSave(ConfigSelection(default=s["preset"] if s["preset"] in names else "own", choices=[(n, SELECT_PRESETS[n]) for n in names]))
		colors = s["colors"] or GlamSelect.skinColors(os.path.join(GlamSkinMaker.ENIGMA, self.folder))
		self.cfgColors = [NoSave(ConfigSelection(default=c, choices=colorChoices(c))) for c in colors]
		self.cfgDirection = NoSave(ConfigSelection(default=s["direction"], choices=list(SELECT_DIRECTIONS)))
		self.cfgStrength = NoSave(ConfigSelectionNumber(20, 100, 5, default=s["strength"] // 5 * 5))
		self.cfgOpacity = NoSave(ConfigSelectionNumber(30, 100, 5, default=s["opacity"] // 5 * 5))
		self.cfgLines = NoSave(ConfigYesNo(default=s["lines"]))
		corners = str(min((int(k) for k, t in SELECT_CORNERS), key=lambda k: abs(k - s["corners"])))
		self.cfgCorners = NoSave(ConfigSelection(default=corners, choices=list(SELECT_CORNERS)))
		self.busy = False
		ConfigListScreen.__init__(self, [], session=session, on_change=self.changed)
		self["preview"] = Pixmap()
		self["previewStatus"] = Label()
		self["description"] = Label()
		self["hint"] = Label(_("For every GlamourAura skin, the master and all variants."))
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("Save"))
		self["key_yellow"] = StaticText(_("Defaults"))
		self["key_blue"] = StaticText("")
		self["setupActions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"ok": self.keyOk,
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keySave,
			"yellow": self.keyDefaults,
		}, -2)
		self.previewTimer = eTimer()
		self.previewTimer.callback.append(self.runPreview)
		self.container = None
		self.pending = False
		self.output = []
		self["config"].onSelectionChanged.append(self.describe)
		self.onLayoutFinish.append(self.first)
		self.onClose.append(self.cleanup)

	def first(self):
		self.createSetup()
		self.schedule(50)

	def cleanup(self):
		self.previewTimer.stop()
		if self.container is not None:
			self.container.appClosed.remove(self.previewClosed)
			self.container.kill()
			self.container = None

	def createSetup(self):
		rows = [(_("Style"), self.cfgStyle, _("Aura: the glow of the skin, in the colours of each variant. Gradient: drawn with the settings below."))]
		if self.cfgStyle.value == "gradient":
			rows.append((_("Colours"), self.cfgPreset, _("Ready colours, or three of your own.")))
			if self.cfgPreset.value == "own":
				for i, cfg in enumerate(self.cfgColors):
					rows.append(("    " + _("Colour %d") % (i + 1), cfg, _("LEFT / RIGHT: the shades of the family. OK: the swatch book.")))
			rows += [
				(_("Light"), self.cfgDirection, _("Where the bar is bright.")),
				(_("Brightness") + " %", self.cfgStrength, _("Lower values keep the text easier to read.")),
				(_("Opacity") + " %", self.cfgOpacity, _("Lower values let the picture behind show through.")),
				(_("Thin lines at the edges"), self.cfgLines, _("A bright line above and below; with round corners all round.")),
				(_("Corners"), self.cfgCorners, _("The tiles of the movie list keep their own frame.")),
			]
		self["config"].list = rows
		self.describe()

	def describe(self):
		cur = self["config"].getCurrent()
		self["description"].setText(cur[2] if cur and len(cur) > 2 else "")

	def settings(self):
		colors = dict(GlamSelect.PRESETS).get(self.cfgPreset.value)
		if self.cfgPreset.value == "own":
			colors = [c.value for c in self.cfgColors]
		return GlamSelect.clean({"style": self.cfgStyle.value, "preset": self.cfgPreset.value, "colors": colors, "direction": self.cfgDirection.value,
			"strength": self.cfgStrength.value, "opacity": self.cfgOpacity.value, "lines": self.cfgLines.value, "corners": int(self.cfgCorners.value)})

	def isChanged(self):
		return not GlamSelect.same(self.settings(), self.started)

	def changed(self):
		if self.busy:
			return
		cur = self["config"].getCurrent()
		if cur and cur[1] is self.cfgPreset and self.cfgPreset.value != "own":
			self.startColors(dict(GlamSelect.PRESETS)[self.cfgPreset.value] or GlamSelect.skinColors(os.path.join(GlamSkinMaker.ENIGMA, self.folder)))
		if cur and cur[1] in (self.cfgStyle, self.cfgPreset):
			self.createSetup()
		self.schedule()

	def startColors(self, colors):
		"""own colours start from the ones that were shown last"""
		self.busy = True
		for cfg, color in zip(self.cfgColors, colors):
			cfg.setChoices(colorChoices(color), default=color)
			cfg.value = color
		self.busy = False

	def keyOk(self):
		cur = self["config"].getCurrent()
		for i, cfg in enumerate(self.cfgColors):
			if cur and cur[1] is cfg:
				self.session.openWithCallback(lambda color, cfg=cfg: self.picked(cfg, color), GlamSwatchBook, cfg.value, _("Colour %d") % (i + 1))
				return
		self.keySelect()

	def picked(self, cfg, color):
		if color:
			cfg.setChoices(colorChoices(color), default=color)
			cfg.value = color
			self.createSetup()
			self.schedule()

	def schedule(self, delay=400):
		self.previewTimer.start(delay, True)

	def runPreview(self):
		if self.container is not None:
			self.pending = True
			return
		self.pending = False
		if not os.path.isdir(TMP):
			os.makedirs(TMP)
		width, height = PREVIEW_WIDE if GlamSkin.isWide(screenHeight(), config.skin.primary_skin.value) else PREVIEW_SIZE
		job = TMP + "/selection.json"
		with open(job, "w") as fd:
			json.dump({"settings": self.settings(), "folder": self.folder, "width": width, "height": height, "texts": [_("The selected row of a list"), _("Selected tile")]}, fd)
		self.output = []
		self.container = eConsoleAppContainer()
		self.container.dataAvail.append(self.previewData)
		self.container.appClosed.append(self.previewClosed)
		if self.container.execute("%s %s/GlamSelect.py --preview %s %s/selection.png" % (PYTHON, PLUGIN_DIR, job, TMP)):
			self.previewClosed(-1)

	def previewData(self, data):
		self.output.append(data.decode("utf-8", "replace") if isinstance(data, bytes) else data)

	def previewClosed(self, retval):
		self.container = None
		if retval == 0 and self["preview"].instance:
			self["preview"].instance.setPixmapFromFile(TMP + "/selection.png")
			self["preview"].show()
		self["previewStatus"].setText(_("Sample: a row, a high row and a tile, on %s") % self.folder if retval == 0 else _("Preview failed: %s") % ("".join(self.output).strip().split("\n")[-1] or retval))
		if self.pending:
			self.runPreview()

	def keyDefaults(self):
		self.busy = True
		self.cfgStyle.value = "aura"
		self.cfgPreset.value = "skin"
		self.cfgDirection.value = GlamSelect.DEFAULT["direction"]
		self.cfgStrength.value = GlamSelect.DEFAULT["strength"]
		self.cfgOpacity.value = GlamSelect.DEFAULT["opacity"]
		self.cfgLines.value = GlamSelect.DEFAULT["lines"]
		self.cfgCorners.value = "0"
		self.busy = False
		self.createSetup()
		self.schedule()

	def keySave(self):
		settings = self.settings()
		skins = GlamSelect.todo(settings)
		if not skins:
			if settings != self.started:
				self.write(settings)
			self.close()
			return
		if BUILD.running:
			self.session.open(MessageBox, _("Another skin is being made now. Try again when it is ready."), MessageBox.TYPE_INFO)
			return
		if self.write(settings):
			self.session.openWithCallback(lambda *a: self.close(), GlamBuildScreen, None, {"selection": settings, "skins": skins})

	def write(self, settings):
		try:
			GlamSelect.save(settings)
			return True
		except (IOError, OSError) as e:
			self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)
			return False

	def keyCancel(self):
		askClose(self, self.isChanged(), self.close)


# ---------------------------------------------------------------- parts of the skin that can be hidden
class GlamPartsScreen(ConfigListScreen, Screen):
	def __init__(self, session):
		Screen.__init__(self, session)
		glamScreen(self, "GlamParts")
		self.setTitle(_("Parts of the skin"))
		self.cfgs = []
		rows = []
		for key, name, label, desc in PARTS:
			cfg = NoSave(ConfigSelection(default="hide" if getattr(config.plugins.GlamourAuraSetup, name).value else "show",
				choices=[("show", _("shown")), ("hide", _("hidden"))]))
			cfg.part = key
			self.cfgs.append((name, cfg))
			rows.append((label, cfg, desc))
		self.cfgGlow = NoSave(ConfigSelection(default=config.plugins.GlamourAuraSetup.handGlow.value, choices=list(GLOWS)))
		self.cfgGlow.part = "clockglow"
		if GlamScreens.handsGlow(GlamSkinMaker.MASTER) and pillowInstalled():
			rows.append((_("Glow of the clock's hands"), self.cfgGlow, _("The light round the hands of the analogue clock. Their pictures are made again for every skin; it takes a little while.")))
		ConfigListScreen.__init__(self, rows, session=session, on_change=self.changed)
		self["preview"] = Pixmap()
		self["details"] = Label()
		self["description"] = Label()
		self["hint"] = Label(_("For every GlamourAura skin, the master and all variants."))
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("Save"))
		self["key_yellow"] = StaticText(_("Defaults"))
		self["key_blue"] = StaticText("")
		self["setupActions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keySave,
			"yellow": self.keyDefaults,
		}, -2)
		self["config"].onSelectionChanged.append(self.changed)
		self.onLayoutFinish.append(self.changed)

	def glowChanged(self):
		return self.cfgGlow.value != config.plugins.GlamourAuraSetup.handGlow.value

	def isChanged(self):
		return self.glowChanged() or any((cfg.value == "hide") != getattr(config.plugins.GlamourAuraSetup, name).value for name, cfg in self.cfgs)

	def changed(self):
		cur = self["config"].getCurrent()
		if not cur:
			return
		self["description"].setText(cur[2] if len(cur) > 2 else "")
		cfg = cur[1]
		picture = None
		for ext in (".png", ".jpg"):
			path = os.path.join(PREVIEWS, "%s_%s%s" % (cfg.part, cfg.value, ext))
			if os.path.isfile(path):
				picture = path
				break
		if picture and self["preview"].instance:
			self["preview"].instance.setPixmapFromFile(picture)
			self["preview"].show()
			self["details"].setText("")
		else:
			self["preview"].hide()
			self["details"].setText("%s: %s" % (cur[0], cfg.getText()) + "\n\n" + _("(no preview picture yet)"))

	def keyDefaults(self):
		for name, cfg in self.cfgs:
			cfg.value = "show"
		self.cfgGlow.value = "subtle"
		self["config"].list = self["config"].list
		self.changed()

	def keySave(self):
		if not self.isChanged():
			self.close()
			return
		for name, cfg in self.cfgs:
			setting = getattr(config.plugins.GlamourAuraSetup, name)
			setting.value = cfg.value == "hide"
			setting.save()
		if self.glowChanged():
			if BUILD.running:
				self.session.open(MessageBox, _("Another skin is being made now. Try again when it is ready."), MessageBox.TYPE_INFO)
				return
			setting = config.plugins.GlamourAuraSetup.handGlow
			setting.value = self.cfgGlow.value
			setting.save()
			configfile.save()
			skins = GlamScreens.otherGlow(setting.value)
			if skins:
				self.session.openWithCallback(lambda *a: self.close(), GlamBuildScreen, None, {"glow": setting.value, "skins": skins})
				return
		reloadSkin(self.session, done=lambda reloaded: self.close())

	def keyCancel(self):
		askClose(self, self.isChanged(), self.close)


# ---------------------------------------------------------------- the additional screens (allScreens)
def screensFolder():
	"""the skin whose choices are shown: the active one, or the master"""
	folder = activeFolder()
	return folder if folder in GlamScreens.folders() else GlamSkinMaker.MASTER


def screenLabel(name):
	return SCREENS.get(name) or (name[len("skin_"):-len(".xml")].replace("_", " "), "")


class GlamScreensScreen(ConfigListScreen, Screen):
	def __init__(self, session):
		Screen.__init__(self, session)
		glamScreen(self, "GlamParts")
		self.setTitle(_("Additional screens"))
		self.folder = screensFolder()
		self.cfgs = []
		rows = []
		for name in sorted(GlamScreens.available(), key=lambda f: (f not in SCREENS, screenLabel(f)[0].lower())):
			label, desc = screenLabel(name)
			cfg = NoSave(ConfigYesNo(default=GlamScreens.isOn(self.folder, name)))
			cfg.screen = name
			self.cfgs.append((name, cfg))
			rows.append((label, cfg, desc))
		ConfigListScreen.__init__(self, rows, session=session, on_change=self.changed)
		self["preview"] = Pixmap()
		self["details"] = Label()
		self["description"] = Label()
		self["hint"] = Label(_("For every GlamourAura skin, the master and all variants."))
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("Save"))
		self["key_yellow"] = StaticText(_("All off"))
		self["key_blue"] = StaticText("")
		self["setupActions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keySave,
			"yellow": self.keyDefaults,
		}, -2)
		self["config"].onSelectionChanged.append(self.changed)
		self.onLayoutFinish.append(self.changed)

	def isChanged(self):
		return any(cfg.value != GlamScreens.isOn(self.folder, name) for name, cfg in self.cfgs)

	def changed(self):
		cur = self["config"].getCurrent()
		if not cur:
			return
		self["description"].setText(cur[2])
		# the same picture as in the setup of AtileHD
		picture = GlamScreens.path(self.folder, "preview", "preview_" + cur[1].screen.replace(".xml", ".png"))
		if os.path.isfile(picture) and self["preview"].instance:
			self["preview"].instance.setPixmapFromFile(picture)
			self["preview"].show()
			self["details"].setText("")
		else:
			self["preview"].hide()
			self["details"].setText("%s: %s" % (cur[0], cur[1].getText()) + "\n\n" + _("(no preview picture yet)"))

	def keyDefaults(self):
		for name, cfg in self.cfgs:
			cfg.value = False
		self["config"].list = self["config"].list
		self.changed()

	def keySave(self):
		if not self.isChanged():
			self.close()
			return
		try:
			missing = GlamScreens.applyAll([name for name, cfg in self.cfgs if cfg.value])
		except (IOError, OSError) as e:
			self.session.open(MessageBox, str(e), MessageBox.TYPE_ERROR)
			return
		if missing:
			text = _("These variants were made before a screen that you chose existed. They get it when you rebuild them (MENU on the first screen):") + "\n" + ", ".join(missing)
			self.session.openWithCallback(self.reload, MessageBox, text, MessageBox.TYPE_INFO)
		else:
			self.reload()

	def reload(self, *args):
		reloadSkin(self.session, done=lambda reloaded: self.close())

	def keyCancel(self):
		askClose(self, self.isChanged(), self.close)


# ---------------------------------------------------------------- about
class GlamAbout(Screen):
	def __init__(self, session):
		Screen.__init__(self, session)
		glamScreen(self, "GlamAbout")
		self.setTitle(_("About"))
		version = GlamSkinMaker.masterVersion() or "?"
		image = imageVersion()
		lines = [
			"GlamourAura Setup %s" % VERSION,
			_("Colour variants and settings for the GlamourAura skin."),
			"",
			_("Skin: %s %s") % (GlamSkinMaker.MASTER, version),
			_("Image: openATV %s") % (image or "?") + ("  (" + _("fast skin reload on") + ")" if fastReload() else ""),
			_("Variants: %d") % len(GlamSkinMaker.variants()),
			"",
			_("Skin and plugin by MCelliotG"),
		]
		self["about"] = Label("\n".join(lines))
		self["qr"] = Pixmap()
		self["qrlabel"] = Label("GitHub")
		self["details"] = Label(GITHUB.replace("https://", ""))
		self["description"] = Label(_("Scan the code to open the skin on GitHub: news, questions and new versions."))
		self["hint"] = Label()
		self["key_red"] = StaticText(_("Close"))
		self["key_green"] = StaticText("")
		self["key_yellow"] = StaticText("")
		self["key_blue"] = StaticText("")
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {"ok": self.close, "cancel": self.close, "red": self.close}, -1)
		self.onLayoutFinish.append(self.showQr)

	def showQr(self):
		path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qr_github.png")
		if os.path.isfile(path) and self["qr"].instance:
			self["qr"].instance.setPixmapFromFile(path)


# ---------------------------------------------------------------- one colour
SWATCH_COLS, SWATCH_ROWS = 7, 4


class GlamSwatchBook(Screen):
	"""the palette as a swatch book: a family per page (CH+/CH- or past the edges), its colours as swatches.
	OK takes the colour, Yellow types a hex colour, Blue fine-tunes it (hue, saturation, brightness)."""
	def __init__(self, session, color, title=None, fineTune=True):
		Screen.__init__(self, session)
		glamScreen(self, "GlamSwatchBook")
		self.setTitle(title or _("Swatch book"))
		self.fineTune = fineTune
		self.start = (color or "").lower()
		name, colors = paletteFamily(self.start)
		self.family = [n for n, c in PALETTE_FAMILIES].index(name)
		codes = [c for c, n in colors]
		self.index = codes.index(self.start) if self.start in codes else 0
		for i in range(SWATCH_COLS * SWATCH_ROWS):
			self["swatch%d" % i] = Label()
			self["name%d" % i] = Label()
		self["frame"] = Label()
		self["family"] = Label()
		self["page"] = Label()
		self["sample"] = Label()
		self["sampleName"] = Label()
		self["description"] = Label()
		self["hint"] = Label(_("OK: take the colour") + "\n" + _("CH+ / CH-: next / previous family") + "\n" + _("Yellow: hex") + ("   " + _("Blue: fine tune") if fineTune else ""))
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("OK"))
		self["key_yellow"] = StaticText(_("Hex"))
		self["key_blue"] = StaticText(_("Fine tune") if fineTune else "")
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions", "DirectionActions", "ChannelSelectBaseActions"], {
			"ok": self.keyOk,
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keyOk,
			"yellow": self.keyHex,
			"blue": self.keyFine,
			"left": lambda: self.move(-1),
			"right": lambda: self.move(1),
			"up": lambda: self.move(-SWATCH_COLS),
			"down": lambda: self.move(SWATCH_COLS),
			"nextBouquet": lambda: self.turn(1),
			"prevBouquet": lambda: self.turn(-1),
		}, -1)
		self.onLayoutFinish.append(self.draw)

	def colors(self):
		return PALETTE_FAMILIES[self.family][1]

	def current(self):
		return self.colors()[self.index]

	def turn(self, step, last=False):
		self.family = (self.family + step) % len(PALETTE_FAMILIES)
		self.index = len(self.colors()) - 1 if last else 0
		self.draw()

	def move(self, step):
		new = self.index + step
		if new < 0:
			if step == -1:
				self.turn(-1, last=True)  # before the first colour: the end of the previous family
			return
		if new >= len(self.colors()):
			if step == 1:
				self.turn(1)
			return
		self.index = new
		self.draw()

	def draw(self):
		per = SWATCH_COLS * SWATCH_ROWS
		colors = self.colors()
		page, pages = self.index // per, -(-len(colors) // per)
		name = PALETTE_FAMILIES[self.family][0]
		self["family"].setText("\u25c0  %s  \u25b6" % name)
		self["page"].setText("%d / %d" % (self.family + 1, len(PALETTE_FAMILIES)) + ("   (%d / %d)" % (page + 1, pages) if pages > 1 else ""))
		for i in range(per):
			k = page * per + i
			swatch, label = self["swatch%d" % i], self["name%d" % i]
			if k < len(colors):
				c, n = colors[k]
				if swatch.instance:
					r, g, b = hexColor(c)
					swatch.instance.setBackgroundColor(gRGB(r, g, b))
					swatch.instance.invalidate()
				swatch.show()
				label.setText(n)
				label.show()
			else:
				swatch.hide()
				label.hide()
		cell = self.index - page * per
		target = self["swatch%d" % cell]
		if self["frame"].instance and target.instance:
			pos, size = target.instance.position(), target.instance.size()
			self["frame"].instance.move(ePoint(pos.x() - 6, pos.y() - 6))
			self["frame"].instance.resize(eSize(size.width() + 12, size.height() + 12))
		c, n = self.current()
		if self["sample"].instance:
			r, g, b = hexColor(c)
			self["sample"].instance.setBackgroundColor(gRGB(r, g, b))
			self["sample"].instance.invalidate()
		self["sampleName"].setText("%s\n%s" % (n, c))
		self["description"].setText("%s  %s  \u2014  %s" % (n, c, name) + ("   (" + _("now: %s") % (colorName(self.start) or self.start) + ")" if self.start and self.start != c else ""))

	def keyOk(self):
		self.close(self.current()[0])

	def keyCancel(self):
		self.close(None)

	def keyHex(self):
		def typed(text):
			if text is None:
				return
			text = text.strip().lower().lstrip("#")
			if isHex(text) and len(text) == 6:
				self.close("#" + text)
			else:
				self.session.open(MessageBox, _("%s is not a colour of the form rrggbb (e.g. ff6f20).") % text, MessageBox.TYPE_ERROR, timeout=5)
		self.session.openWithCallback(typed, VirtualKeyBoard, title=_("Colour as hex (rrggbb):"), text=self.current()[0].lstrip("#"))

	def keyFine(self):
		if self.fineTune:
			self.session.openWithCallback(lambda color: color and self.close(color), GlamColorPicker, self.current()[0], self.getTitle())


class GlamColorPicker(ConfigListScreen, Screen):
	def __init__(self, session, color, title=None):
		Screen.__init__(self, session)
		glamScreen(self, "GlamColorPicker")
		self.setTitle(title or _("Colour"))
		h, s, v = hexHsv(color if isHex(color) else "#0090e6")
		self.hue = NoSave(ConfigSlider(default=int(round(h / 5.0)) * 5 % 360, increment=5, limits=(0, 355)))
		self.sat = NoSave(ConfigSlider(default=int(round(s / 5.0)) * 5, increment=5, limits=(0, 100)))
		self.val = NoSave(ConfigSlider(default=int(round(v / 5.0)) * 5, increment=5, limits=(0, 100)))
		self.exact = "#" + color.lstrip("#")[-6:].lower() if isHex(color) else None  # kept until a slider moves
		ConfigListScreen.__init__(self, [
			(_("Hue"), self.hue),
			(_("Saturation"), self.sat),
			(_("Brightness"), self.val),
		], session=session, on_change=self.changed)
		self["swatch"] = Label()
		self["hex"] = Label()
		self["help"] = Label(_("LEFT / RIGHT change the value.\nYellow: type a hex colour (rrggbb).\nBlue: the swatch book."))
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("OK"))
		self["key_yellow"] = StaticText(_("Hex"))
		self["key_blue"] = StaticText(_("Swatch book"))
		self["pickerActions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"ok": self.keyOk,
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keyOk,
			"yellow": self.keyHex,
			"blue": self.keyPalette,
		}, -2)
		self.onLayoutFinish.append(self.show_)

	def color(self):
		return self.exact or hsvHex(self.hue.value, self.sat.value, self.val.value)

	def changed(self):
		self.exact = None
		self.show_()

	def show_(self):
		color = self.color()
		if self["swatch"].instance:
			r, g, b = hexColor(color)
			self["swatch"].instance.setBackgroundColor(gRGB(r, g, b))
			self["swatch"].instance.invalidate()
		self["hex"].setText(color)

	def setColor(self, color):
		h, s, v = hexHsv(color)
		self.hue.value = int(round(h / 5.0)) * 5 % 360
		self.sat.value = int(round(s / 5.0)) * 5
		self.val.value = int(round(v / 5.0)) * 5
		self.exact = color
		self["config"].invalidate(self.hue)
		self["config"].invalidate(self.sat)
		self["config"].invalidate(self.val)
		self.show_()

	def keyHex(self):
		def typed(text):
			if text is None:
				return
			text = text.strip().lower().lstrip("#")
			if isHex(text) and len(text) == 6:
				self.setColor("#" + text)
			else:
				self.session.open(MessageBox, _("%s is not a colour of the form rrggbb (e.g. ff6f20).") % text, MessageBox.TYPE_ERROR, timeout=5)
		self.session.openWithCallback(typed, VirtualKeyBoard, title=_("Colour as hex (rrggbb):"), text=self.color().lstrip("#"))

	def keyPalette(self):
		self.session.openWithCallback(lambda color: color and self.setColor(color), GlamSwatchBook, self.color(), self.getTitle(), False)

	def keyOk(self):
		self.close(self.color())

	def keyCancel(self):
		self.close(None)


# ---------------------------------------------------------------- text scrolling, place by place
class GlamScrollList(Screen):
	def __init__(self, session, entries, settings):
		Screen.__init__(self, session)
		glamScreen(self, "GlamScrollList")
		self.setTitle(_("Text scrolling"))
		self.entries = entries
		self.settings = settings
		self.own = dict(settings.get("items") or {})
		self["list"] = MenuList([])
		self["details"] = Label()
		self["description"] = Label()
		self["hint"] = Label(_("OK: edit a place") + "\n" + _("Yellow: back to the general settings") + "\n" + _("Blue: all back to the general settings"))
		self["sampleH"] = StaticText("")
		self["sampleV"] = StaticText("")
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("OK"))
		self["key_yellow"] = StaticText(_("General"))
		self["key_blue"] = StaticText(_("All general"))
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"ok": self.keyEdit,
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keyDone,
			"yellow": self.keyReset,
			"blue": self.keyResetAll,
		}, -1)
		self["list"].onSelectionChanged.append(self.selectionChanged)
		self.onLayoutFinish.append(self.refresh)

	def current(self):
		cur = self["list"].getCurrent()
		return cur[1] if cur else None

	def refresh(self, index=None):
		rows = []
		for entry in self.entries:
			mark = "* " if entry["key"] in self.own else ""
			rows.append(("%s%s: %s" % (mark, entry["screen"], entry["what"]), entry))
		self["list"].setList(rows)
		if index is not None:
			self["list"].moveToIndex(index)
		self.selectionChanged()

	def settingsNow(self):
		return dict(self.settings, enabled=True, items=self.own)

	def selectionChanged(self):
		entry = self.current()
		if not entry:
			return
		options = GlamScroll.effective(entry, self.settingsNow())
		lines = [entry["screen"], entry["what"], "",
			_("Now: %s") % scrollSummary(options, entry["dir"]),
			_("In the skin: %s") % scrollSummary(entry["options"], entry["dir"])]
		if entry["key"] in self.own:
			lines.append(_("(your own settings)"))
		self["details"].setText("\n".join(lines))
		self["description"].setText(_("The sample under it scrolls with these settings."))
		liveSample(self, entry, options + ",repeat=0")

	def keyEdit(self):
		entry = self.current()
		if entry:
			index = self["list"].getSelectionIndex() if hasattr(self["list"], "getSelectionIndex") else None
			self.session.openWithCallback(lambda own, index=index, entry=entry: self.edited(entry, own, index), GlamScrollEdit, entry, self.settingsNow())

	def edited(self, entry, own, index):
		if own is None:
			return
		if own:
			self.own[entry["key"]] = own
		else:
			self.own.pop(entry["key"], None)
		self.refresh(index)

	def keyReset(self):
		entry = self.current()
		if entry and entry["key"] in self.own:
			del self.own[entry["key"]]
			self.refresh(self["list"].getSelectionIndex() if hasattr(self["list"], "getSelectionIndex") else None)

	def keyResetAll(self):
		if self.own:
			def answered(answer):
				if answer:
					self.own = {}
					self.refresh()
			self.session.openWithCallback(answered, MessageBox, _("Every place back to the general settings?"), MessageBox.TYPE_YESNO, default=False)

	def keyDone(self):
		self.close(self.own)

	def keyCancel(self):
		self.close(None)


class GlamScrollEdit(ConfigListScreen, Screen):
	def __init__(self, session, entry, settings):
		Screen.__init__(self, session)
		glamScreen(self, "GlamScrollEdit")
		self.setTitle(entry["screen"])
		self.entry = entry
		self.settings = settings
		# what the place does with the general settings only, and with its own too
		general = dict(settings, items={})
		self.base = GlamScroll.summary(GlamScroll.effective(entry, general), entry["dir"])
		d, moves, speed, delay, repeat, ellipsis = GlamScroll.summary(GlamScroll.effective(entry, settings), entry["dir"])
		self.cfgMove = NoSave(ConfigYesNo(default=moves))
		self.cfgSpeed = NoSave(ConfigSelectionNumber(10, 400, 10, default=max(10, min(400, int(round(speed / 10.0)) * 10))))
		self.cfgDelay = NoSave(ConfigSelectionNumber(0, 20000, 100, default=max(0, min(20000, int(round(delay / 100.0)) * 100))))
		self.cfgRepeat = NoSave(ConfigSelection(default=str(repeat if repeat <= 5 else 0), choices=[("0", _("continuously")), ("1", _("once"))] + [(str(n), _("%d times") % n) for n in range(2, 6)]))
		self.cfgEllipsis = NoSave(ConfigYesNo(default=ellipsis))
		rows = [
			(_("Scrolling"), self.cfgMove, _("Off: the text stays where it is.")),
			(_("Speed (px/s)"), self.cfgSpeed, _("Pixels per second.")),
			(_("Start delay (ms)"), self.cfgDelay, _("How long the text waits before it scrolls.")),
			(_("Repeats"), self.cfgRepeat, _("How many times a text scrolls.")),
		]
		if entry["dir"] == "h":
			rows.append((_("Ellipsis (...)"), self.cfgEllipsis, _("Three dots at the end of a text that does not fit.")))
		ConfigListScreen.__init__(self, rows, session=session, on_change=self.changed)
		self["details"] = Label()
		self["description"] = Label()
		self["sampleH"] = StaticText("")
		self["sampleV"] = StaticText("")
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("Save"))
		self["key_yellow"] = StaticText(_("General"))
		self["key_blue"] = StaticText("")
		self["editActions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keySave,
			"yellow": self.keyReset,
		}, -2)
		self["config"].onSelectionChanged.append(self.showDescription)
		self.onLayoutFinish.append(self.changed)

	def own(self):
		"""only what differs from the general settings: the rest keeps following them"""
		d, moves, speed, delay, repeat, ellipsis = self.base
		out = {}
		if self.cfgMove.value != moves:
			out["move"] = self.cfgMove.value
		if self.cfgSpeed.value != speed:
			out["speed"] = self.cfgSpeed.value
		if self.cfgDelay.value != delay:
			out["startdelay"] = self.cfgDelay.value
		if int(self.cfgRepeat.value) != repeat:
			out["repeat"] = int(self.cfgRepeat.value)
		if self.entry["dir"] == "h" and self.cfgEllipsis.value != ellipsis:
			out["ellipsis"] = self.cfgEllipsis.value
		return out

	def options(self):
		return GlamScroll.effective(self.entry, dict(self.settings, items={self.entry["key"]: self.own()}))

	def showDescription(self):
		cur = self["config"].getCurrent()
		self["description"].setText(cur[2] if cur and len(cur) > 2 else "")

	def changed(self):
		options = self.options()
		self["details"].setText("\n".join([self.entry["what"], "", _("Now: %s") % scrollSummary(options, self.entry["dir"]),
			_("In the skin: %s") % scrollSummary(self.entry["options"], self.entry["dir"])]))
		self.showDescription()
		liveSample(self, self.entry, options + ",repeat=0")

	def keySave(self):
		self.close(self.own())

	def keyReset(self):
		self.close({})

	def keyCancel(self):
		self.close(None)


# ---------------------------------------------------------------- the colorizer
class GlamColorizerScreen(ConfigListScreen, Screen):
	def __init__(self, session, variant=None):
		Screen.__init__(self, session)
		glamScreen(self, "GlamColorizerScreen")
		self.variant = variant
		self.setTitle(_("Edit %s") % variant["folder"] if variant else _("New GlamourAura variant"))
		self.master = GlamSkinMaker.masterColors()
		self.extraDirections = {}  # path-level directions of a recipe made on the command line
		self.own = {}  # own XML colours, "#rrggbb"
		recipe = variant["recipe"] if variant else None

		if recipe:
			presetName = recipe.get("preset") or "own"
			if presetName not in PRESETS:
				presetName = "own"
			gradient = recipe.get("gradient")
			if not gradient:
				presetName = "Sky"
			paint = recipe.get("paint", "hue")
			brightness = recipe.get("brightness", 1.0)
			direction = recipe.get("direction") or "horizontal"
			stops = recipe.get("stops")
			transition = recipe.get("transition") or "normal"
			fonts = recipe.get("fonts") or {}
			self.roles = dict(ROLES, **(recipe.get("roles") or {}))
			for k in recipe.get("own") or []:
				if k in ACCENTS and recipe.get("colors", {}).get(k):
					self.own[k] = "#" + recipe["colors"][k][-6:]
			name = variant["name"]
		else:
			presetName = "Mango"
			p = PRESETS[presetName]
			gradient = p.get("gradient")
			paint = p.get("paint", "hue")
			brightness = p.get("brightness", 1.0)
			direction = "horizontal"
			stops = p.get("stops")
			transition = p.get("transition") or "normal"
			fonts = {}
			self.roles = dict(ROLES, **(p.get("roles") or {}))
			name = uniqueName(presetName)

		colors = list(gradient or PRESETS["Mango"]["gradient"])
		while len(colors) < 5:
			colors.append(PALETTE[(len(colors) * 5) % len(PALETTE)][0])
		self.cfgName = NoSave(ConfigText(default=name, fixed_size=False))
		self.nameTouched = bool(variant)
		self.cfgPreset = NoSave(ConfigSelection(default=presetName, choices=[("own", _("Own colours"))] + [(n, n) for n in PRESET_ORDER]))
		self.cfgCount = NoSave(ConfigSelectionNumber(1, 5, 1, default=max(1, min(5, len(gradient or colors[:3])))))
		self.cfgColors = [NoSave(ConfigSelection(default=c.lower(), choices=colorChoices(c))) for c in colors[:5]]
		self.cfgPaint = NoSave(ConfigSelection(default=paint, choices=[("hue", _("Vivid (keeps brightness)")), ("luminance", _("Soft (keeps luminance)"))]))
		self.cfgBright = NoSave(ConfigSelectionNumber(50, 120, 5, default=max(50, min(120, int(round(brightness * 20)) * 5))))
		self.cfgTransition = NoSave(ConfigSelection(default=transition if transition in dict(TRANSITIONS) else "normal", choices=list(TRANSITIONS)))
		self.cfgStopsOwn = NoSave(ConfigSelection(default="own" if stops else "auto", choices=[("auto", _("evenly")), ("own", _("my own"))]))
		self.cfgStops = [NoSave(ConfigSelectionNumber(0, 100, 5, default=0)) for i in range(5)]
		self.setStops(stops, len(gradient or colors[:3]))
		self.masterFonts = GlamFonts.skinFonts()
		fontChoices = [("", _("as the master"))] + [(path, label) for path, label in GlamFonts.available()]
		self.cfgFont, self.cfgFontScale = {}, {}
		for role in GlamFonts.ROLES:
			choice = fonts.get(role) or {}
			file = choice.get("file") or ""
			if file and file not in [c[0] for c in fontChoices]:
				fontChoices.append((file, GlamFonts.label(file)))
			self.cfgFont[role] = NoSave(ConfigSelection(default=file, choices=fontChoices))
			base = self.masterFonts.get(role, ("", 100))[1]
			scale = int(choice.get("scale") or base)
			self.cfgFontScale[role] = NoSave(ConfigSelectionNumber(70, 130, 5, default=max(70, min(130, int(round(scale / 5.0)) * 5))))

		if isinstance(direction, dict):
			default = direction.get("default", direction.get("all", "horizontal"))
		else:
			default, direction = direction, {}
		self.cfgDirection = NoSave(ConfigSelection(default=default, choices=list(DIRECTIONS)))
		same = [("", _("as the others"))] + list(DIRECTIONS)
		# selections, pointers and spinner are a group and a category with the same name: set by the group
		self.cfgGroup = dict((g, NoSave(ConfigSelection(default=direction.get(g, ""), choices=same))) for g in GROUP_ORDER)
		sameGroup = [("", _("as its group"))] + list(DIRECTIONS)
		self.cfgCat = {}
		for c in CATEGORY_ORDER:
			# a name that is a group and a category too (selections, pointers, spinner) is set by the group
			if c in CATEGORY_DIRECTION:  # halos: a direction of their own, always set
				self.cfgCat[c] = NoSave(ConfigSelection(default=direction.get(c, CATEGORY_DIRECTION[c]), choices=list(DIRECTIONS)))
				continue
			value = direction.get(c, "") if c not in GROUP_ORDER else ""
			self.cfgCat[c] = NoSave(ConfigSelection(default=value, choices=sameGroup))
		for k, v in direction.items():
			if k not in GROUP_ORDER and k not in CATEGORY_ORDER and k not in ("default", "all"):
				self.extraDirections[k] = v

		self.cfgXml = dict((k, NoSave(ConfigSelection(default="own" if k in self.own else "auto", choices=[("auto", ""), ("own", "")] if k in self.own else [("auto", "")]))) for k in ACCENTS)
		self.cfgAdvanced = NoSave(ConfigYesNo(default=bool(self.own) or bool(fonts)))
		self.cfgContrast = NoSave(ConfigYesNo(default=(recipe or {}).get("contrastFix", True)))

		self.lastPreset = presetName

		self.previewTimer = eTimer()
		self.previewTimer.callback.append(self.runPreview)
		self.previewContainer = None
		self.previewPending = False
		self.previewFocus = None
		self.previewTitle = None
		self.liveKey = None  # the colours the screen shows now (None: the active variant's)
		self.liveRunning = None
		self.liveCount = 0

		ConfigListScreen.__init__(self, [], session=session, on_change=self.changed)
		self["preview"] = Pixmap()
		self["previewStatus"] = Label()
		self["description"] = Label()
		self["hint"] = Label(_("OK on a colour: colour picker") + "\n" + _("LEFT / RIGHT: palette") + "\n" + _("Yellow on an XML colour: back to automatic"))
		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("Make skin"))
		self["key_yellow"] = StaticText("")
		self["key_blue"] = StaticText(_("More settings"))
		self["colorizerActions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"cancel": self.keyCancel,
			"red": self.keyCancel,
			"green": self.keyBuild,
			"yellow": self.keyYellow,
			"blue": self.keyBlue,
		}, -2)
		self["config"].onSelectionChanged.append(self.selectionChanged)
		self.refreshXmlChoices()
		self.createSetup()
		self.onLayoutFinish.append(self.schedulePreview)
		self.onLayoutFinish.append(self.snapshot)
		self.started = None
		self.onClose.append(self.cleanup)

	# --- what the settings make
	def gradient(self):
		if self.cfgPreset.value == "Sky":
			return None
		return [c.value for c in self.cfgColors[:self.cfgCount.value]]

	def autoColors(self):
		gradient = self.gradient()
		preset = PRESETS.get(self.cfgPreset.value)
		if gradient is None:
			return dict(PRESETS["Sky"]["colors"])
		if preset and preset.get("gradient") == gradient:
			return GlamContrast.ensureContrast(preset["colors"], self.paintSettings())[0]  # hand-made: only what is unreadable changes
		return deriveColors(gradient, self.roles, self.paintSettings())

	def paintSettings(self):
		"""what decides the colour of the selection bar (for the contrast of the selected texts)"""
		settings = {"gradient": self.gradient(), "paint": self.cfgPaint.value, "brightness": self.cfgBright.value / 100.0,
			"transition": self.cfgTransition.value}
		if self.cfgStopsOwn.value == "own" and settings["gradient"] and len(settings["gradient"]) > 1:
			settings["stops"] = [c.value / 100.0 for c in self.cfgStops[:len(settings["gradient"])]]
		return settings

	def finalColors(self):
		out = self.autoColors()
		chosen = [k for k in ACCENTS if self.cfgXml[k].value == "own" and k in self.own]
		for k in chosen:
			out[k] = GlamSkinMaker.colorFor(k, self.own[k], self.master)
		if chosen and self.cfgContrast.value:  # your own colours too, unless you turned it off
			out = GlamContrast.ensureContrast(out, self.paintSettings(), chosen)[0]
		for solid, clear in CLEAR_OF:
			if solid in chosen and clear not in chosen:
				out[clear] = GlamSkinMaker.colorFor(clear, out[solid][-6:], self.master)
		return out, chosen

	def directions(self):
		d = dict(self.extraDirections)
		d["default"] = self.cfgDirection.value
		for g, c in self.cfgGroup.items():
			if c.value:
				d[g] = c.value
		for k, c in self.cfgCat.items():
			if c.value:
				d[k] = c.value
		return d if len(d) > 1 else self.cfgDirection.value

	def makePreset(self):
		colors, own = self.finalColors()
		preset = {"colors": colors, "own": own, "gradient": self.gradient(), "direction": self.directions(), "roles": self.roles,
			"preset": self.cfgPreset.value if self.cfgPreset.value != "own" else None}
		if preset["gradient"]:
			preset["paint"] = self.cfgPaint.value
			preset["brightness"] = self.cfgBright.value / 100.0
			preset["transition"] = self.cfgTransition.value
			if self.cfgStopsOwn.value == "own" and len(preset["gradient"]) > 1:
				preset["stops"] = [c.value / 100.0 for c in self.cfgStops[:len(preset["gradient"])]]
		fonts = {}
		for role in GlamFonts.ROLES:
			file, scale = self.cfgFont[role].value, self.cfgFontScale[role].value
			if file or scale != self.masterFonts.get(role, ("", 100))[1]:
				fonts[role] = {"file": file or self.masterFonts.get(role, ("",))[0], "scale": scale}
		if fonts:
			preset["fonts"] = fonts
		preset["contrastFix"] = self.cfgContrast.value
		return preset

	def setStops(self, stops, count):
		"""the positions of the colours: the given ones (0..1), else spread evenly"""
		count = max(1, min(5, count))
		for i in range(5):
			if stops and i < len(stops):
				value = stops[i] * 100
			else:
				value = 100.0 * i / (count - 1) if count > 1 else 0
			self.cfgStops[i].value = max(0, min(100, int(round(value / 5.0)) * 5))
		self.stopsCount = count

	# --- the list
	def createSetup(self):
		items = [
			(_("Name"), self.cfgName, _("The variant is made as /usr/share/enigma2/GlamourAura<name>: letters and digits, starting with a letter.")),
			(_("Preset"), self.cfgPreset, _("A ready-made variant, or 'Own colours'. Changing a colour of a preset makes it your own.")),
		]
		sky = self.cfgPreset.value == "Sky"
		if not sky:
			items.append((_("Colours of the gradient"), self.cfgCount, _("From 1 to 5 colours; the pictures go from the first to the last.")))
			for i in range(self.cfgCount.value):
				items.append(("    " + _("Colour %d") % (i + 1), self.cfgColors[i], _("LEFT / RIGHT: palette, OK: colour picker, Yellow: type a hex colour.")))
			if self.cfgCount.value > 1:
				items.append((_("Colour stops"), self.cfgStopsOwn, _("Where every colour sits on the pictures: spread evenly, or your own positions.")))
				if self.cfgStopsOwn.value == "own":
					for i in range(self.cfgCount.value):
						items.append(("    " + _("Position of colour %d %%") % (i + 1), self.cfgStops[i], _("0 is the start of a picture, 100 its end. E.g. 0 / 70 / 100: the first colour covers most of it.")))
			items.append((_("Painting"), self.cfgPaint, _("Vivid paints like the hand-made Mango, Lime and Rose; soft like Berry.")))
			if self.cfgPaint.value == "hue":
				items.append((_("Brightness %"), self.cfgBright, _("Lower than 100 makes the coloured parts darker (Lime was painted at 80).")))
			items.append((_("Transition"), self.cfgTransition, _("How the colours melt into each other: soft and softer spread every change over a wider stretch.")))
			items.append((_("Direction of the gradient"), self.cfgDirection, _("For every picture, unless set below for a kind of picture.")))
			for g in GROUP_ORDER:
				items.append(("    " + GROUP_LABELS[g], self.cfgGroup[g], _("The direction for this kind of picture. The preview shows its pictures.")))
			items.append(("    " + CATEGORY_LABELS["title"], self.cfgCat["title"], _("The big title picture (1920 x 135) has its own direction; 'as its group' follows the panels.")))
			items.append(("    " + CATEGORY_LABELS["vhalos"], self.cfgCat["vhalos"], _("Tall halos look best with the colour going from left to right. The preview shows them.")))
			items.append(("    " + CATEGORY_LABELS["ibhalos"], self.cfgCat["ibhalos"], _("The halos of the infobars are bright at the bottom: from top to bottom, the last colour is on their bright edge.")))
			items.append(("    " + CATEGORY_LABELS["hhalos"], self.cfgCat["hhalos"], _("The wide halos of the windows are bright at the top: from bottom to top, the last colour is on their bright edge.")))
			for c in ("chanselaura", "eventviewaura", "satfinderaura"):
				items.append(("    " + CATEGORY_LABELS[c], self.cfgCat[c], _("A direction of its own for this big aura panel; 'as its group' follows the panels. The preview shows it.")))
			for c in ("triangle", "cpupanel", "weatherpanel", "digitalclock"):
				items.append(("    " + CATEGORY_LABELS[c], self.cfgCat[c], _("A direction of its own for this picture; 'as its group' follows the panels. The preview shows it.")))
			items.append(("    " + CATEGORY_LABELS["clock"], self.cfgCat["clock"], _("The dial and the aura of the analogue clock. Its hands always go from the centre to the tip.")))
		items.append((_("More settings"), self.cfgAdvanced, _("Directions for each category of picture, your own colours for the texts and lines of the XMLs, and the fonts.")))
		if self.cfgAdvanced.value:
			if not sky:
				items.append((_("Directions per category"), NoSave(ConfigNothing()), ""))
				for c in CATEGORY_ORDER:
					if c not in GROUP_ORDER and c not in TOP_CATEGORIES:
						items.append(("    " + CATEGORY_LABELS[c], self.cfgCat[c], _("The direction for this category, over the one of its group. The preview shows its pictures.")))
			items.append((_("Colours of texts and lines (XML)"), NoSave(ConfigNothing()), ""))
			items.append(("    " + _("Fix the contrast automatically"), self.cfgContrast, _("Your own text colours get lighter where they would be hard to read (on the dark panels and on the selection bar). The number is the contrast; '!' marks a hard one.")))
			for k in ACCENTS:
				items.append(("    " + XML_LABELS[k], self.cfgXml[k], _("Automatic follows the gradient. OK: choose your own, Yellow: back to automatic.") + " (%s)" % k))
			items.append((_("Fonts"), NoSave(ConfigNothing()), ""))
			for role in GlamFonts.ROLES:
				items.append(("    " + FONT_LABELS[role], self.cfgFont[role], _("The font of this role in the whole variant. The preview shows it and warns about missing letters.")))
				items.append(("        " + _("Size %"), self.cfgFontScale[role], _("Fonts differ in size at the same points: this scales the role (100 = as the master).")))
		current = self.getCurrentItem()
		self["config"].list = items
		for i, item in enumerate(items):  # back to the same setting after the rows changed
			if current is not None and item[1] is current:
				self["config"].setCurrentIndex(i)
				break
		self.selectionChanged()

	def refreshXmlChoices(self):
		auto = self.autoColors()
		final, chosen = self.finalColors()
		settings = self.paintSettings()

		def label(key, value):
			text = "#" + value[-6:]
			if key in GlamContrast.TEXT_MIN:
				text += "  %.1f:1" % GlamContrast.contrastOf(key, value, settings)
				if not GlamContrast.isReadable(key, value, settings):
					text += " !"
			return text
		for k in ACCENTS:
			choices = [("auto", _("automatic") + "  " + label(k, final[k] if k not in chosen else auto[k]))]
			if k in self.own:
				choices.append(("own", _("own") + "  " + label(k, final[k] if k in chosen else GlamSkinMaker.colorFor(k, self.own[k], self.master))))
			value = self.cfgXml[k].value
			self.cfgXml[k].setChoices(choices, default="auto")
			self.cfgXml[k].value = value if value in [c[0] for c in choices] else "auto"

	def focus(self):
		"""what the preview shows for the current row: (focus, title) or (None, None) for the whole skin"""
		item = self.getCurrentItem()
		for role in GlamFonts.ROLES:
			if item is self.cfgFont[role] or item is self.cfgFontScale[role]:
				return "font:" + role, FONT_LABELS[role]
		if self.cfgPreset.value != "Sky":
			for g, c in self.cfgGroup.items():
				if item is c:
					return "group:" + g, GROUP_LABELS[g]
			for k, c in self.cfgCat.items():
				if item is c:
					return "cat:" + k, CATEGORY_LABELS[k]
		return None, None

	def selectionChanged(self):
		if hasattr(self, "previewFocus") and self.focus()[0] != self.previewFocus:
			self.schedulePreview(250)
		cur = self["config"].getCurrent()
		self["description"].setText(cur[2] if cur and len(cur) > 2 else "")
		item = self.getCurrentItem()
		if any(item is c for c in self.cfgColors):
			self["key_yellow"].setText(_("Hex"))
		elif any(item is c for c in self.cfgXml.values()):
			self["key_yellow"].setText(_("Automatic"))
		else:
			self["key_yellow"].setText("")

	def changed(self):
		if self.getCurrentItem() is self.cfgName:
			self.nameTouched = True
			return  # typing the name changes nothing else
		self.refreshAll()

	def refreshAll(self):
		"""everything that follows a change of a setting (not of the name)"""
		if self.cfgPreset.value != self.lastPreset:
			self.applyPreset(self.cfgPreset.value)
		preset = PRESETS.get(self.cfgPreset.value)
		if preset and preset.get("gradient") and preset["gradient"] != self.gradient():
			self.cfgPreset.value = "own"  # a colour of the preset changed: it is your own now
		self.lastPreset = self.cfgPreset.value
		if self.cfgCount.value != self.stopsCount:  # another number of colours: the positions start even again
			self.setStops(None, self.cfgCount.value)
		self.refreshXmlChoices()
		self.createSetup()
		self.schedulePreview()

	def applyPreset(self, name):
		preset = PRESETS.get(name)
		if not preset:
			return
		gradient = preset.get("gradient")
		if gradient:
			self.cfgCount.value = len(gradient)
			for i, c in enumerate(gradient[:5]):
				self.cfgColors[i].setChoices(colorChoices(c), default=c.lower())
				self.cfgColors[i].value = c.lower()
			self.cfgPaint.value = preset.get("paint", "hue")
			self.cfgBright.value = max(50, min(120, int(round(preset.get("brightness", 1.0) * 20)) * 5))
			self.cfgTransition.value = preset.get("transition") or "normal"
			self.cfgStopsOwn.value = "own" if preset.get("stops") else "auto"
			self.setStops(preset.get("stops"), len(gradient))
		self.roles = dict(ROLES, **(preset.get("roles") or {}))
		for k in ACCENTS:
			self.cfgXml[k].value = "auto"
		if not self.nameTouched:
			self.cfgName.value = uniqueName(name)

	# --- keys
	def keySelect(self):
		item = self.getCurrentItem()
		for i, c in enumerate(self.cfgColors):
			if item is c:
				self.session.openWithCallback(lambda color, c=c: self.colorPicked(c, color), GlamSwatchBook, c.value, _("Colour %d of the gradient") % (i + 1))
				return
		for k, c in self.cfgXml.items():
			if item is c:
				final, chosen = self.finalColors()
				start = self.own.get(k) if c.value == "own" else "#" + final[k][-6:]
				self.session.openWithCallback(lambda color, k=k: self.xmlPicked(k, color), GlamSwatchBook, start, XML_LABELS[k])
				return
		ConfigListScreen.keySelect(self)

	def colorPicked(self, cfg, color):
		if color:
			cfg.setChoices(colorChoices(color), default=color)
			cfg.value = color
			self.refreshAll()

	def xmlPicked(self, key, color):
		if color:
			self.own[key] = color
			self.cfgXml[key].value = "auto"  # so setChoices keeps a valid value, then own
			self.refreshXmlChoices()
			self.cfgXml[key].value = "own"
			self.refreshAll()

	def keyYellow(self):
		item = self.getCurrentItem()
		for c in self.cfgColors:
			if item is c:
				def typed(text, c=c):
					if text is None:
						return
					text = text.strip().lower().lstrip("#")
					if isHex(text) and len(text) == 6:
						self.colorPicked(c, "#" + text)
					else:
						self.session.open(MessageBox, _("%s is not a colour of the form rrggbb (e.g. ff6f20).") % text, MessageBox.TYPE_ERROR, timeout=5)
				self.session.openWithCallback(typed, VirtualKeyBoard, title=_("Colour as hex (rrggbb):"), text=c.value.lstrip("#"))
				return
		for k, c in self.cfgXml.items():
			if item is c:
				c.value = "auto"
				self.refreshAll()
				return

	def keyBlue(self):
		self.cfgAdvanced.value = not self.cfgAdvanced.value
		self.createSetup()

	def snapshot(self):
		self.started = (self.cfgName.value, self.makePreset())

	def keyCancel(self):
		changed = self.started is not None and self.started != (self.cfgName.value, self.makePreset())
		askClose(self, changed, lambda: self.close(None))

	def keyBuild(self):
		name = self.cfgName.value.strip()
		if not GlamSkinMaker.validName(name):
			self.session.open(MessageBox, _("The name may have only letters (a-z) and digits, starting with a letter, up to 24 characters."), MessageBox.TYPE_ERROR)
			return
		folder = GlamSkinMaker.variantDir(name)
		exists = os.path.exists(os.path.join(GlamSkinMaker.ENIGMA, folder))
		editingIt = self.variant is not None and self.variant["folder"] == folder
		if exists and not editingIt:
			self.session.openWithCallback(lambda answer: answer and self.build(name), MessageBox, _("%s exists already. Replace it?") % folder, MessageBox.TYPE_YESNO, default=False)
		else:
			self.build(name)

	def build(self, name):
		if BUILD.running:
			self.session.open(MessageBox, _("Another skin is being made now. Try again when it is ready."), MessageBox.TYPE_INFO)
			return
		self.session.openWithCallback(self.buildClosed, GlamBuildScreen, [{"name": name, "preset": self.makePreset()}])

	def buildClosed(self, folder=None):
		if folder:
			self.close(folder)

	# --- preview
	def schedulePreview(self, delay=700):
		self.previewTimer.start(delay, True)

	def runPreview(self):
		if self.previewContainer is not None:
			self.previewPending = True
			return
		if not pillowInstalled():
			self["previewStatus"].setText(_("No preview: python3-pillow is missing."))
			return
		if not os.path.isdir(TMP):
			os.makedirs(TMP)
		job = TMP + "/preview.json"
		focus, title = self.focus()
		self.previewFocus = focus
		preset = self.makePreset()
		width, height = PREVIEW_WIDE if GlamSkin.isWide(screenHeight(), config.skin.primary_skin.value) else PREVIEW_SIZE
		data = {"preset": preset, "focus": focus, "title": title, "width": width, "height": height, "labels": CATEGORY_LABELS}
		key = json.dumps(preset, sort_keys=True)
		self.liveRunning = None
		if key != self.liveKey:  # the colours changed: the screen itself is repainted too
			self.liveCount += 1
			folder = "%s/live/%d" % (TMP, self.liveCount)
			shutil.rmtree(folder, ignore_errors=True)
			data["live"] = {"dir": folder, "from": GlamSkin.pictureFolder(GlamSkinMaker.MASTER, screenHeight()), "files": list(FRAME_FILES.values()) + [GlamSkin.COLORIZER_WIDE]}
			self.liveRunning = (key, folder, preset["colors"])
		with open(job, "w") as fd:
			json.dump(data, fd)
		self["previewStatus"].setText(_("Preview..."))
		self.previewPending = False
		self.previewOutput = []
		self.previewTitle = title
		self.previewContainer = eConsoleAppContainer()
		self.previewContainer.dataAvail.append(self.previewData)
		self.previewContainer.appClosed.append(self.previewClosed)
		if self.previewContainer.execute("%s %s/GlamPreview.py %s %s" % (PYTHON, PLUGIN_DIR, job, PREVIEW_PNG)):
			self.previewClosed(-1)

	def previewData(self, data):
		self.previewOutput.append(data.decode("utf-8", "replace") if isinstance(data, bytes) else data)

	def previewClosed(self, retval):
		output = "".join(self.previewOutput).strip()
		self.previewContainer = None
		if retval == 0 and self.liveRunning:
			self.applyLive(*self.liveRunning)
		if retval == 0 and os.path.isfile(PREVIEW_PNG):
			if self["preview"].instance:
				self["preview"].instance.setPixmapFromFile(PREVIEW_PNG)
				self["preview"].show()
			parts = (output.split() + ["0", "0", "0", "0", "-"])[1:6]
			if self.previewFocus and self.previewFocus.startswith("font:"):
				missing = [SCRIPT_LABELS.get(m, m) for m in parts[4].split(",") if m and m != "-"]
				text = self.previewTitle + ": " + (_("no letters for: %s") % ", ".join(missing) if missing else _("has every letter of the sample"))
				self["previewStatus"].setText(text)
			elif self.previewFocus:
				painted, kept, shown = int(parts[1]), int(parts[2]), int(parts[3])
				text = _("%s: 1 picture is recoloured") % self.previewTitle if painted == 1 else _("%s: %d pictures are recoloured") % (self.previewTitle, painted)
				if shown < painted:
					text += ", " + _("%d shown") % shown
				if kept == 1:
					text += ", " + _("1 keeps its colour (blue, red ... in the name)")
				elif kept:
					text += ", " + _("%d keep their colour (blue, red ... in the name)") % kept
				self["previewStatus"].setText(text)
			else:
				self["previewStatus"].setText(_("Preview of a few pictures (%s s). On a kind of picture it shows only its pictures.") % parts[0])
		else:
			self["previewStatus"].setText(_("Preview failed: %s") % (output or retval))
		if self.previewPending:
			self.runPreview()

	def applyLive(self, key, folder, colors):
		"""the whole screen in the colours being edited: frame pictures, selection bar, text colours"""
		def picture(rel):
			path = os.path.join(folder, rel.replace("/", "_"))
			return path if os.path.isfile(path) else None
		for widget, rel in FRAME_FILES.items():
			path = picture(rel)
			if path and self[widget].instance:
				self[widget].instance.setPixmapFromFile(path)
		config = self["config"].instance
		if config:
			path = picture(GlamSkin.COLORIZER_WIDE)
			pixmap = path and LoadPixmap(path, cached=False)
			if pixmap:
				config.setSelectionPixmap(pixmap)
			if colors.get("accent1"):
				config.setForegroundColorSelected(gRGB(*hexColor(colors["accent1"])))
			config.invalidate()
		if colors.get("secondary") and self["description"].instance:
			self["description"].instance.setForegroundColor(gRGB(*hexColor(colors["secondary"])))
		self.liveKey = key
		# the pictures of earlier runs are not needed any more
		for old in glob(TMP + "/live/*"):
			if old != folder:
				shutil.rmtree(old, ignore_errors=True)

	def cleanup(self):
		self.previewTimer.stop()
		shutil.rmtree(TMP + "/live", ignore_errors=True)
		if self.previewContainer is not None:
			self.previewContainer.dataAvail.remove(self.previewData)
			self.previewContainer.appClosed.remove(self.previewClosed)
			self.previewContainer.kill()
			self.previewContainer = None


# ---------------------------------------------------------------- making the variants
HIDDEN = "hidden"  # what the screen returns when the work goes on without it


def canToast(session):
	"""openATV 8 shows short messages over the picture (toasts)"""
	return callable(getattr(session, "showInfo", None))


def toast(session, text, timeout=6):
	if not canToast(session):
		return
	try:
		session.showInfo(text, timeout=timeout, replaceId="GlamourAuraSetup")
	except TypeError:  # before replaceId
		session.showInfo(text, timeout=timeout)
	except Exception as e:
		print("[GlamourAuraSetup] toast: %s" % e)


class Builder:
	"""makes the variants with a process of its own; it goes on when its screen is hidden"""
	PART = {"scale": (0, .6), "download": (0, .7), "unpack": (.7, .3), "recolor": (0, .7), "pngquant": (.7, .2), "hands": (.9, .1), "selection": (.9, .1)}  # of one step
	STEPS = {"recolor": _("Recolouring the pictures"), "pngquant": _("8-bit pictures (pngquant)"), "hands": _("Turning the hands of the clock"), "selection": _("Painting the selections"), "scale": _("Pictures in the new size"), "download": _("Downloading from GitHub"), "unpack": _("Unpacking"), "done": _("Finishing")}

	def __init__(self):
		self.running = False
		self.unseen = False  # finished while hidden: the question about the restart is still to be asked
		self.watchers = []  # called at every change
		self.clock = eTimer()
		self.clock.callback.append(self.tick)
		self.reset([])

	def reset(self, jobs, hands=None):
		self.jobs = jobs or []
		self.hands = hands  # {"glow": ..., "skins": [...]}: only the hands of the clock; {"selection": {...}, "skins": [...]}: only the selections
		self.quiet = False  # after an upgrade of the skin: no message at the end
		self.buffer = ""
		self.current = None
		self.handsReady = False
		self.handsPart = (0, 1)
		self.variant = ""
		self.percent = 0
		self.step = _("Starting...")
		self.elapsed = "0:00"
		self.done = []
		self.kept = []
		self.errors = []
		self.container = None
		self.screen = None

	def folders(self):
		return [GlamSkinMaker.variantDir(job["name"]) for job in self.jobs]

	def changed(self):
		for watcher in list(self.watchers):
			watcher()

	def start(self, session, jobs, hands=None):
		import time
		self.reset(jobs, hands)
		self.session = session
		self.running, self.unseen = True, False
		if not os.path.isdir(TMP):
			os.makedirs(TMP)
		job = TMP + "/build.json"
		with open(job, "w") as fd:
			json.dump({"variants": self.jobs, "hands": hands}, fd)
		self.started = time.time()
		self.clock.start(1000)

	def execute(self):
		self.container = eConsoleAppContainer()
		self.container.dataAvail.append(self.data)
		self.container.appClosed.append(self.closed)
		if self.container.execute("%s %s/GlamBuild.py %s" % (PYTHON, PLUGIN_DIR, TMP + "/build.json")):
			self.closed(-1)

	def tick(self):
		import time
		seconds = int(time.time() - self.started)
		self.elapsed = "%d:%02d" % (seconds // 60, seconds % 60)
		self.changed()

	def data(self, data):
		self.buffer += data.decode("utf-8", "replace") if isinstance(data, bytes) else data
		while "\n" in self.buffer:
			line, self.buffer = self.buffer.split("\n", 1)
			self.line(line.strip())
		self.changed()

	def line(self, line):
		parts = line.split(" ")
		kind = parts[0]
		if kind == "VARIANT" and len(parts) >= 4:
			self.current = parts[3]
			self.variant = "%s  (%s / %s)" % (GlamSkinMaker.variantDir(self.current), parts[1], parts[2])
			self.percent = 0
		elif kind == "HANDS" and len(parts) >= 4:
			self.variant = "%s  (%s / %s)" % (parts[3], parts[1], parts[2])
			self.handsPart = (int(parts[1]) - 1, max(1, int(parts[2])))
		elif kind == "HANDSERR" and len(parts) >= 2:
			self.errors.append("%s: %s" % (parts[1], resolutionError(" ".join(parts[2:]))))
		elif kind == "R" and len(parts) == 6:  # another resolution: R <step> <steps> <what> <done> <total>
			i, n, done, total = int(parts[1]), max(1, int(parts[2])), int(parts[4]), max(1, int(parts[5]))
			self.percent = max(self.percent, int(100.0 * (i + self.PART.get(parts[3], (0, 1))[0] + self.PART.get(parts[3], (0, 1))[1] * done / float(total)) / n))
			self.step = self.STEPS.get(parts[3], parts[3]) + ("  %d%%" % (100 * done // total) if parts[3] in ("download", "unpack") else "  %d / %d" % (done, total))
		elif kind == "P" and parts[1] == "hands" and len(parts) == 4:
			done, total = int(parts[2]), max(1, int(parts[3]))
			self.percent = int(100.0 * (self.handsPart[0] + done / float(total)) / self.handsPart[1])
			self.step = self.STEPS["selection" if self.hands and self.hands.get("selection") else "hands"]
		elif kind == "P" and len(parts) == 4:
			step, done, total = parts[1], int(parts[2]), int(parts[3])
			# recolouring is most of the work, pngquant the rest
			self.percent = done * 80 // max(1, total) if step == "recolor" else 80 + done * 15 // max(1, total) if step == "pngquant" else 95 + done * 5 // max(1, total) if step == "selection" else 95
			self.step = self.STEPS.get(step, step) + ("  %d / %d" % (done, total) if total else "")
		elif kind == "DONE" and len(parts) >= 2:
			self.done.append(GlamSkinMaker.variantDir(parts[1]))
			try:
				stats = json.loads(" ".join(parts[2:]))
				if stats.get("kept"):
					self.kept.append(_("%s: pictures made %d, kept as they were %d") % (GlamSkinMaker.variantDir(parts[1]), stats.get("32bit", 0) + stats.get("8bit", 0) + stats.get("copied", 0), stats["kept"]))
			except ValueError:
				pass
		elif kind == "CHECK" and len(parts) == 3:
			if parts[2] != "0":
				self.errors.append(_("%s: %s problems in the XMLs (see the log)") % (GlamSkinMaker.variantDir(parts[1]), parts[2]))
		elif kind == "ERR" and len(parts) >= 2:
			self.errors.append("%s: %s" % (GlamSkinMaker.variantDir(parts[1]), resolutionError(" ".join(parts[2:]))))
		elif kind == "END":
			self.handsReady = bool(self.hands) and not (self.hands.get("resolution") and self.errors and parts[1] == "0")
		elif line:
			print("[GlamourAuraSetup] %s" % line)

	def closed(self, retval):
		if not self.running:
			return
		self.running = False
		self.clock.stop()
		self.container = None
		ready = bool(self.done) or self.handsReady
		self.percent = 100 if ready else 0
		self.step = _("Nothing was made.") if not ready else _("Done, with problems.") if self.errors else _("Done.")
		if self.screen is None and not self.quiet:
			self.unseen = ready
			toast(self.session, self.resultText(), 10)
		self.tick()

	def resultText(self):
		if self.handsReady and self.hands.get("resolution"):
			return _("GlamourAura: %s is ready. Open GlamourAura Setup to activate it.") % resolutionTarget(self.hands["resolution"])
		if self.handsReady and self.hands.get("selection"):
			return _("GlamourAura: the new selections are ready. Open GlamourAura Setup to see them.")
		if self.handsReady:
			return _("GlamourAura: the hands of the clock are ready. Open GlamourAura Setup to see them.")
		if not self.done:
			return _("GlamourAura: nothing was made.") + (" " + self.errors[0] if self.errors else "")
		text = _("Ready: %s") % ", ".join(self.done)
		if activeFolder() in self.done:
			text += "\n" + _("The new look of the active skin comes with a GUI restart.")
		return text

	def stop(self):
		if not self.running:
			return
		if self.container is not None:
			self.container.dataAvail.remove(self.data)
			self.container.appClosed.remove(self.closed)
			self.container.kill()  # the whole process group: the workers and pngquant too
			self.container = None
		if self.hands and self.hands.get("resolution"):
			job = self.hands["resolution"]
			GlamRes.clean(job["to"])
			if job["variant"]:
				shutil.rmtree(GlamRes.path(resolutionTarget(job) + ".new"), ignore_errors=True)
			self.errors.append(_("%s: stopped") % resolutionLabel(job["to"]))
		if self.current:
			GlamSkinMaker.cleanUnfinished(self.current)
			self.errors.append(_("%s: stopped") % GlamSkinMaker.variantDir(self.current))
		self.closed(-1)

	def ask(self, session):
		"""after the work: the restart for the active skin, or the activation of a new one"""
		self.unseen = False
		if self.hands and self.hands.get("resolution"):
			askResolution(session, self.hands["resolution"])
			return
		if self.hands:
			reloadSkin(session)
			return
		active = activeFolder()
		if active in self.done:
			# a restart even with the fast skin reload: the pictures have the same paths and may be kept in memory
			session.openWithCallback(lambda answer: answer and session.open(TryQuitMainloop, QUIT_RESTART), MessageBox,
				_("%s is the active skin. Restart the GUI now to see the new colours?") % active, MessageBox.TYPE_YESNO)
		elif len(self.done) == 1:
			folder = self.done[0]
			question = _("%s is ready. Activate it now?") % folder if fastReload() else _("%s is ready. Activate it and restart the GUI now?") % folder
			session.openWithCallback(lambda answer: answer and activate(session, folder), MessageBox, question, MessageBox.TYPE_YESNO)


BUILD = Builder()


class GlamBuildScreen(Screen):
	"""shows the work of BUILD. jobs or hands: what to make; none of them: the work that already goes on"""

	def __init__(self, session, jobs=None, hands=None):
		Screen.__init__(self, session)
		glamScreen(self, "GlamBuildScreen")
		self.fresh = bool(jobs or hands) and not BUILD.running
		if self.fresh:
			BUILD.start(session, jobs, hands)
		jobs = BUILD.jobs
		self.setTitle(_("Resolution") + ": " + resolutionLabel(BUILD.hands["resolution"]["to"]) if BUILD.hands and BUILD.hands.get("resolution") else _("Selection style") if BUILD.hands and BUILD.hands.get("selection") else _("Hands of the analogue clock") if BUILD.hands else _("Making GlamourAura variants") if len(jobs) != 1 else _("Making %s") % GlamSkinMaker.variantDir(jobs[0]["name"]))
		self.toasts = canToast(session)
		self["variant"] = Label()
		self["progress"] = ProgressBar()
		self["percent"] = Label("0%")
		self["step"] = Label(_("Starting..."))
		self["details"] = Label()
		note = _("The receiver stays usable; the pictures are made at low priority.")
		if self.toasts:
			note += "\n" + _("BLUE or EXIT: hide this screen; the work goes on and a message tells you when it is ready.")
		self["footnote"] = Label(note)
		self["key_red"] = StaticText(_("Stop"))
		self["key_green"] = StaticText("")
		self["key_yellow"] = StaticText("")
		self["key_blue"] = StaticText(_("Hide") if self.toasts else "")
		self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {
			"ok": self.keyOk,
			"cancel": self.keyExit,
			"red": self.keyStop,
			"green": self.keyOk,
			"blue": self.keyHide,
		}, -1)
		self.finished = False
		BUILD.screen = self
		BUILD.watchers.append(self.show_)
		self.onLayoutFinish.append(self.start)
		self.onClose.append(self.cleanup)

	def start(self):
		self.show_()
		if self.fresh:
			BUILD.execute()

	def show_(self):
		self["variant"].setText(BUILD.variant)
		self["progress"].setValue(BUILD.percent)
		self["percent"].setText("%d%%" % BUILD.percent if BUILD.running or BUILD.done or BUILD.handsReady else "")
		self["step"].setText(BUILD.step)
		lines = [_("Time: %s") % BUILD.elapsed]
		if BUILD.done:
			lines.append(_("Ready: %s") % ", ".join(BUILD.done))
		lines += BUILD.kept
		if BUILD.errors:
			lines.append(_("Failed: %s") % ", ".join(BUILD.errors))
		self["details"].setText("\n".join(lines))
		if not BUILD.running and not self.finished:
			self.finished = True
			self["key_red"].setText("")
			self["key_blue"].setText("")
			self["key_green"].setText(_("Close"))
			if BUILD.done or BUILD.handsReady:
				BUILD.ask(self.session)

	def result(self):
		return BUILD.done[-1] if BUILD.done else None

	def keyOk(self):
		if self.finished:
			self.close(self.result())

	def keyExit(self):
		if self.finished:
			self.close(self.result())
		elif self.toasts:
			self.keyHide()
		else:
			self.keyStop()

	def keyHide(self):
		if self.finished or not self.toasts:
			return
		toast(self.session, _("GlamourAura: the work goes on in the background."), 4)
		self.close(HIDDEN)

	def keyStop(self):
		if self.finished:
			self.close(self.result())
			return

		def answered(answer):
			if answer:
				BUILD.stop()
		self.session.openWithCallback(answered, MessageBox, _("Stop making the skin?"), MessageBox.TYPE_YESNO, default=False)

	def cleanup(self):
		if self.show_ in BUILD.watchers:
			BUILD.watchers.remove(self.show_)
		if BUILD.screen is self:
			BUILD.screen = None


# ---------------------------------------------------------------- after an upgrade of the master
class UpgradeCheck:
	def __init__(self):
		self.session = None
		self.timer = eTimer()
		self.timer.callback.append(self.check)

	def start(self, session):
		self.session = session
		self.timer.start(30000, True)  # after the GUI has settled

	def check(self):
		followSkin()
		if not BUILD.running and GlamSkinMaker.RESOLUTION == "hd" and GlamRes.outdated("hd") and pillowInstalled():
			job = dict(resolutionJob("hd"), variant=None)  # the FHD skin was upgraded: HD from it again, quietly; the variants below
			if not resolutionPlan(job)[3]:
				BUILD.start(self.session, None, {"resolution": job})
				BUILD.quiet = True
				BUILD.execute()
				self.timer.start(300000, True)
				return
		glow = config.plugins.GlamourAuraSetup.handGlow.value
		if not BUILD.running and GlamSkinMaker.masterInstalled() and pillowInstalled():
			skins = GlamScreens.otherGlow(glow)
			if skins:  # an upgrade of the skin brought its own hands (or their making was stopped): the setting again, quietly
				BUILD.start(self.session, None, {"glow": glow, "skins": skins})
				BUILD.quiet = True
				BUILD.execute()
				self.timer.start(120000, True)
				return
			settings = GlamSelect.load()
			skins = GlamSelect.todo(settings)
			if skins:  # the same for the selections
				BUILD.start(self.session, None, {"selection": settings, "skins": skins})
				BUILD.quiet = True
				BUILD.execute()
				self.timer.start(120000, True)
				return
		if BUILD.running or not config.plugins.GlamourAuraSetup.checkUpgrade.value or not GlamSkinMaker.masterInstalled():
			return
		version = GlamSkinMaker.masterVersion()
		if not version or version == config.plugins.GlamourAuraSetup.ignoredVersion.value:
			return
		outdated = [v for v in GlamSkinMaker.variants() if v["outdated"]]
		if not outdated or not GlamSkinMaker.masterHasNeutralNames() or not pillowInstalled():
			return
		names = ", ".join(v["folder"] for v in outdated)
		self.session.openWithCallback(lambda answer: self.answered(answer, outdated, version), MessageBox,
			_("GlamourAura was upgraded to %s.\nThese variants were made from an older version: %s\n\nMake them again now? (the receiver stays usable)") % (version, names),
			MessageBox.TYPE_YESNO, timeout=60, default=False)

	def answered(self, answer, outdated, version):
		if answer:
			jobs = [{"name": v["name"], "preset": GlamSkinMaker.presetFromRecipe(v["recipe"])} for v in outdated]
			self.session.open(GlamBuildScreen, jobs)
		else:  # not asked again until the next version of the master
			config.plugins.GlamourAuraSetup.ignoredVersion.value = version
			config.plugins.GlamourAuraSetup.ignoredVersion.save()
			configfile.save()


upgradeCheck = UpgradeCheck()


def main(session, **kwargs):
	session.open(GlamourAuraSetup)


def menu(menuid, **kwargs):
	if menuid == "system" and GlamSkinMaker.baseInstalled():
		return [(_("GlamourAura Setup"), main, "glamouraura_setup", 46)]
	return []


def sessionstart(reason, session=None, **kwargs):
	if reason == 0 and session is not None:
		followSkin()
		rendererWatch.start()
		GlamScroll.refresh()  # the skin may have been updated: the scrolling options again from it
		upgradeCheck.start(session)


def Plugins(**kwargs):
	if not GlamSkinMaker.baseInstalled():  # without the master GlamourAuraFHD-ATV the plugin is not shown anywhere
		return []
	return [
		PluginDescriptor(name=_("GlamourAura Setup"), description=_("Colour variants of the GlamourAura skin"), where=PluginDescriptor.WHERE_PLUGINMENU, icon="plugin.png", fnc=main),
		PluginDescriptor(name=_("GlamourAura Setup"), description=_("Colour variants of the GlamourAura skin"), where=PluginDescriptor.WHERE_MENU, fnc=menu),
		PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, fnc=sessionstart),
	]
