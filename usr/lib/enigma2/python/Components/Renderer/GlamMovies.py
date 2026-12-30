# GlamMovies for the GlamourAura skins (openATV): the selection of the movie lists.
# Every list style of openATV 8 and the legacy list, with rows of any height, get the selection that fits them:
#   legacy, compact, classic    the picture selections/row_*.png with exactly this height, or the gradient "selectionRow"
#   all the other styles        they draw it themselves (skinTemplates.xml)
# Used by the skin, as the condition of the list: prepare() completes the attributes of the widget before it is made.
# openATV changes the style of an open list without loading the skin again: then this does it.
from glob import glob
from os.path import basename, dirname, join
from struct import unpack

from enigma import eTimer

from Components.config import config
from Tools.Directories import SCOPE_SKINS, resolveFilename

PICTURED = ("", "compact", "classic")
OWN = ("selectionPixmap", "itemGradientSelected", "itemAlignment", "backgroundColorSelected", "foregroundColorSelected")
SIZES = {}


def rows(folder):
	"""[(width, height, name)] of the pictures for rows"""
	if folder not in SIZES:
		found = []
		for path in glob(join(resolveFilename(SCOPE_SKINS, folder), "selections", "row_*.png")):
			with open(path, "rb") as fd:
				found.append(unpack(">II", fd.read(24)[16:24]) + (basename(path),))
		SIZES[folder] = sorted(found)
	return SIZES[folder]


def styleOf(movies):
	style = getattr(movies, "styleOverride", None)
	if style is None:
		style = getattr(getattr(config.movielist, "widgetStyle", None), "value", "")
	return style or ""


def legacyHeight(movies, height):
	"""as MovieList.setItemsPerPage"""
	row = max(movies.fontSize + config.movielist.fontsize.value + 4, height // config.movielist.itemsperpage.value)
	return row * (2 if config.movielist.useextlist.value != "0" else 1)


def attributes(movies, width, height):
	"""the attributes of the list for its style now"""
	style = styleOf(movies)
	template = None
	if style:
		from skin import getcomponentTemplate
		template = getcomponentTemplate("movieList", style)
		if template is None:
			style = ""
	if style not in PICTURED:
		own = {"backgroundColorSelected": "selectionBack", "foregroundColorSelected": "accentlight"}
		modes = [template] + template.findall("mode")
		if any(x.get("orientation") == "grid" for x in modes):
			own["itemAlignment"] = "centerTop"
		return own
	if style:
		row = int(next(x.get("itemHeight") for x in [*template.findall("mode"), template] if x.get("itemHeight")))
	else:
		row = legacyHeight(movies, height)
	folder = dirname(config.skin.primary_skin.value)
	fit = [(abs(w - width), name) for w, h, name in rows(folder) if h == row and w >= width * .9]
	if fit:
		return {"selectionPixmap": f"{folder}/selections/{min(fit)[1]}", "backgroundColorSelected": "background20", "foregroundColorSelected": "accentlight"}
	return {"itemGradientSelected": "selectionRow", "foregroundColorSelected": "accentlight"}


def prepare(screen, widget):
	"""always True: the list is always shown"""
	try:
		movies = screen["list"]
		if not hasattr(movies, "setItemsPerPage"):
			return True
		width, height = [int(x) for x in widget.get("size").split(",")]
		now = attributes(movies, width, height)
		for name in OWN:
			widget.attrib.pop(name, None)
		widget.attrib.update(now)
		watch = getattr(movies, "glamWatch", None)
		if watch is None:
			watch = movies.glamWatch = Watch(screen, movies)
		watch.made = (now, width, height)
	except Exception as err:
		print(f"[GlamMovies] {type(err).__name__}: {err}")
	return True


class Watch:
	"""loads the skin of the screen again when the style of its list needs another selection"""

	def __init__(self, screen, movies):
		self.screen = screen
		self.movies = movies
		self.made = None
		self.timer = eTimer()
		self.timer.callback.append(self.reload)
		self.original = movies.setItemsPerPage
		movies.setItemsPerPage = self.setItemsPerPage

	def changed(self):
		now, width, height = self.made
		return attributes(self.movies, width, height) != now

	def setItemsPerPage(self):
		self.original()
		try:
			if self.made and self.movies.instance is not None and self.changed():
				self.timer.start(10, True)  # when openATV has finished its own work
		except Exception as err:
			print(f"[GlamMovies] {type(err).__name__}: {err}")

	def reload(self):
		try:
			if self.movies.instance is None or not self.changed():
				return
			index = self.movies.getCurrentIndex()
			self.screen.reloadSkin()
			self.movies.moveToIndex(index)
			if not getattr(self.screen, "libraryActive", False) and hasattr(self.screen, "updateDescription"):
				self.screen.updateDescription()
		except Exception as err:
			print(f"[GlamMovies] {type(err).__name__}: {err}")
