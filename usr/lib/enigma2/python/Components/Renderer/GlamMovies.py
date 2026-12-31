# GlamMovies for the GlamourAura skins (openATV): the selection of the movie lists.
# Every list style of openATV 8 and the legacy list, with rows of any height, get the selection that fits them:
#   legacy, compact, classic    the picture selections/row_*.png with exactly this height, or the gradient "selectionRow"
#   all the other styles        they draw it themselves (skinTemplates.xml)
# Used by the skin, as the condition of the list: prepare() completes the attributes of the widget before it is made.
# The legacy list of openATV has sizes only for 1280x720 and 1920x1080: in 2560x1440 its texts, icons and bars are tiny.
# There they get the sizes of 1920x1080, enlarged.
# openATV changes the style of an open list without loading the skin again: then this does it.
from glob import glob
from os.path import basename, dirname, join
from struct import unpack
from weakref import ref

from enigma import eListboxPythonMultiContent, eTimer, getDesktop

from Components.config import config
from Tools.Directories import SCOPE_SKINS, resolveFilename

PICTURED = ("", "compact", "classic")
OWN = ("selectionPixmap", "itemGradientSelected", "itemAlignment", "backgroundColorSelected", "foregroundColorSelected")
SIZES = {}
TEXT = eListboxPythonMultiContent.TYPE_TEXT
# the picture or bar on the left, width as openATV makes it for the smaller screens: (width, start of the text) of FHD
LEFT = {25: (29, 40), 21: (25, 40), 48: (72, 87)}


def enlarge():
	"""how many times larger than FHD, 0 when openATV has the right sizes itself"""
	height = getDesktop(0).size().height()
	return height / 1080.0 if height > 1080 else 0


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


def enlarged(row, factor, line):
	"""a row of the legacy list with a larger picture or bar on the left; the texts next to it make room"""
	left = next((x for x in row if x and x[0] != TEXT and x[1] <= 3 and x[3] in LEFT), None)
	if left is None:
		return row
	x, y, width, height = left[1:5]
	new, text = [int(n * factor + .5) for n in LEFT[width]]
	newHeight = new * height // width
	if newHeight > line - 4:
		new, newHeight = new * (line - 4) // newHeight, line - 4
	newX = int(3 * factor + .5)
	start = x + width
	out = []
	for item in row:
		if item is left:
			item = (item[0], newX, max(0, y + height // 2 - newHeight // 2), new, newHeight) + tuple(item[5:])
		elif item and item[0] == TEXT and start <= item[1] <= start + 16:
			item = (item[0], text, item[2], item[3] + item[1] - text) + tuple(item[4:])
		out.append(item)
	return out


def prepare(screen, widget):
	"""always True: the list is always shown"""
	try:
		movies = screen["list"]
		if not hasattr(movies, "setItemsPerPage"):
			return True
		width, height = [int(x) for x in widget.get("size").split(",")]
		factor = enlarge()
		if factor:
			movies.fontSize = int(28 * factor + .5)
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
		self.screen = ref(screen)
		self.movies = movies
		self.made = None
		self.timer = eTimer()
		self.timer.callback.append(self.reload)
		self.original = movies.setItemsPerPage
		movies.setItemsPerPage = self.setItemsPerPage
		self.build = movies.buildMovieListEntry
		movies.buildMovieListEntry = self.buildEntry
		movies.l.setBuildFunc(self.buildEntry)

	def buildEntry(self, *args):
		row = self.build(*args)
		try:
			factor = enlarge()
			if factor and self.movies.listStyle is None:
				return enlarged(row, factor, self.movies.itemHeight // (2 if config.movielist.useextlist.value != "0" else 1))
		except Exception as err:
			print(f"[GlamMovies] {type(err).__name__}: {err}")
		return row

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
			screen = self.screen()
			if screen is None:
				return
			index = self.movies.getCurrentIndex()
			screen.reloadSkin()
			self.movies.moveToIndex(index)
			if not getattr(screen, "libraryActive", False) and hasattr(screen, "updateDescription"):
				screen.updateDescription()
		except Exception as err:
			print(f"[GlamMovies] {type(err).__name__}: {err}")
