# -*- coding: utf-8 -*-
# GlamPosters renderer (Python 3) by MCelliotG, for Glamour skins or standalone - https://github.com/MCelliotG
# Posters, backdrops and ratings of the programmes, from databases, channel sites and the web.
#
#   <widget source="ServiceEvent" render="GlamPosters" nexts="0" usedImage="poster" position=".." size=".." />
#   usedImage = poster | backdrop | rating (the skin's star bars, with its alphatest / transparent)
#   usedText = "{source}: {rating}/10": a Label (all Label attributes) - {rating} {votes} {source} {stars}
#   nexts = 0 current event, 1 next...      ratingImages = <prefix> of <prefix>_empty.png / _filled.png
#
# Personal settings (API keys): /etc/enigma2/GlamPosters.conf
# Test on the receiver: python3 GlamPosters.py epg "<title>" "<channel>" [--dump]   (also: parse, search)

import os
import re
import sys
import json
import time
import html
import hashlib
import threading
import unicodedata
from difflib import SequenceMatcher
from collections import deque
from concurrent.futures import Future, wait
from urllib.parse import quote, unquote, urlparse
from functools import lru_cache

try:
	import queue
except ImportError:  # pragma: no cover
	import Queue as queue

# requests and PIL are loaded only where searches run (the search process): enigma2 itself does not need them
requests = None
Image = None
_heavy_done = []

def _heavy():
	global requests, Image
	if _heavy_done:
		return
	_heavy_done.append(1)
	try:
		import requests as _r
		requests = _r
	except ImportError:  # pragma: no cover
		pass
	try:
		from PIL import Image as _i
		Image = _i
	except ImportError:  # pragma: no cover
		pass

# ---------------------------------------------------------------- enigma2 (optional, so that the CLI test works)
try:
	from Components.Renderer.Renderer import Renderer
	from Components.Sources.ServiceEvent import ServiceEvent
	from Components.Sources.Event import Event
	from Components.Sources.EventInfo import EventInfo
	from Components.Sources.CurrentService import CurrentService
	from ServiceReference import ServiceReference
	from enigma import ePixmap, eTimer, loadJPG, eEPGCache, ePoint, eSize, eWidget, eLabel
	import NavigationInstance
	IN_ENIGMA = True
except Exception:
	IN_ENIGMA = False
	Renderer = object
	ServiceEvent = Event = EventInfo = CurrentService = ServiceReference = None
	ePixmap = eTimer = loadJPG = eEPGCache = NavigationInstance = ePoint = eSize = eWidget = eLabel = None


try:
	from enigma import ePicLoad
except Exception:
	ePicLoad = None

# ================================================================ SETTINGS
# Built-in keys. Personal keys go to /etc/enigma2/GlamPosters.conf (created on the first start, kept by skin updates
# and included in the settings backup): an empty value there means "use the built-in one".
tmdb_api = "3c3efcf47c3577558812bb9d64019d65"  # TMDB "API Key" (v3, 32 characters)
tmdb_token = ""  # TMDB "API Read Access Token" (v4, starts with eyJ...). When set, it is used instead of tmdb_api
tvdb_api = ""    # TheTVDB v4 project key: personal, set it in GlamPosters.conf
tvdb_pin = ""    # only for "user-supported" v4 keys
tvmaze_api = "-5Xwuu84at4GqV7byoNMO5DFqBtPpm8i"  # not needed by the public TVMaze API, kept for reference
fanart_api = "a512bd0eb8f2edd0e553a3addd9ddee2"
omdb_api = "54f9e831"

USE_DAEMON = True        # searches run in a separate low-priority process (the GUI never waits for them)
USE_DDG = False          # DuckDuckGo images: blocks automated requests (HTTP 202)
USE_IMPAWARDS = False    # IMPAwards: very slow, mostly time-outs

# usedImage="rating": the skin's star bar (<prefix>_empty.png and <prefix>_filled.png, same size as the widget);
# another one can be set with ratingImages="..." in the skin
RATING_IMAGES = "/usr/share/enigma2/GACommon/icons/menuicons/starsbar"

CONF_FILE = "/etc/enigma2/GlamPosters.conf"
CONF_TEMPLATE = """# GlamPosters - personal settings
# Empty value = the built-in default. This file is never overwritten by skin updates.
#
# TheTVDB v4 project key (https://thetvdb.com/api-information) - recommended
tvdb_api =
tvdb_pin =
# TMDB: v3 "API Key" or v4 "API Read Access Token" (eyJ...) - optional, a built-in key is used when empty
tmdb_api =
tmdb_token =
# OMDb and fanart.tv - optional
omdb_api =
fanart_api =
# searches in a separate process (yes/no), log detail (0 off, 1 info, 2 debug)
use_daemon =
log_level =
# extra web sources that are usually blocked or slow (yes/no)
use_ddg =
use_impawards =
"""

def _load_conf():
	"""reads /etc/enigma2/GlamPosters.conf (creates it with empty values the first time)"""
	g = globals()
	try:
		if not os.path.exists(CONF_FILE):
			if os.path.isdir(os.path.dirname(CONF_FILE)):
				with open(CONF_FILE, "w") as f:
					f.write(CONF_TEMPLATE)
			return
		with open(CONF_FILE) as f:
			for line in f:
				line = line.strip()
				if not line or line.startswith("#") or "=" not in line:
					continue
				k, v = [x.strip() for x in line.split("=", 1)]
				v = v.strip('"\'')
				if not v:
					continue
				if k in ("tvdb_api", "tvdb_pin", "tmdb_api", "tmdb_token", "omdb_api", "fanart_api"):
					g[k] = v
				elif k in ("use_daemon", "use_ddg", "use_impawards"):
					g[k.upper()] = v.lower() in ("1", "yes", "true", "on", "ναι")
				elif k == "log_level" and v.isdigit():
					g["LOG_LEVEL"] = int(v)
	except Exception:
		pass

# Stored image size (the widget scales it to its own size)
isz_poster = "500,750"
isz_backdrop = "1280,720"

JOB_WORKERS = 2          # events searched at the same time (only one of them for refreshes / prefetch)
BG_PAUSE = 4.0           # seconds of rest after every refresh / prefetch search (Python shares one CPU lock with the GUI)
SOURCE_WORKERS = 4       # parallel source requests (network bound, very low CPU)
THREAD_NICE = 10         # background threads run with lower CPU priority
HTTP_TIMEOUT = 10        # read timeout
CONNECT_TIMEOUT = 4      # connect timeout (per address)
MAX_IMAGE_BYTES = 12 * 1024 * 1024
JPEG_QUALITY = 88

# Re-check policy (seconds) - "as soon and as often as possible" without loading the box
RECHECK_MISSING = 1800       # an image type that was not found: first retry after 30', doubles up to RECHECK_MISSING_MAX
RECHECK_MISSING_MAX = 12 * 3600
RECHECK_WEAK = 3 * 3600      # found, but with a weak score
RECHECK_GOOD = 12 * 3600     # found with a good score
GOOD_SCORE = 0.80
RULES_VERSION = 13           # raised when the search rules change: programmes without images are searched again at once
MIN_SCORE = 0.45             # weakest acceptable result of a database / channel source
MIN_SCORE_WEB = 0.30         # weakest acceptable web image search result

AUTODB_FIRST_RUN = 300       # seconds after boot
AUTODB_INTERVAL = 2 * 3600
AUTODB_HOURS_AHEAD = 24
AUTODB_MAX_SERVICES = 60
CLEAN_DAYS = 7               # images not shown/needed for this many days are removed
MAX_FOLDER_MB = 400          # per folder (poster/backdrop), 30 MB when storing in /tmp

LOG_LEVEL = 1                # 0 = off, 1 = info, 2 = debug
LOG_FILE = "/tmp/GlamPosters.log"
LOG_MAX = 1024 * 1024
_load_conf()

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"

# Source weights (trust) used by the selection
SOURCE_WEIGHT = {
	"tmdb": 1.00, "fanart": 1.00, "tvdb": 0.95, "tvmaze": 0.90, "imdb": 0.90, "omdb": 0.85,
	"greekdubdb": 0.92, "filmy": 0.95, "wikipedia": 0.75, "channel": 0.92, "impawards": 0.85,
	"bing": 0.62, "ddg": 0.62, "ertflix": 1.00, "ishow": 0.85, "tvsimera": 0.92,
}

# ================================================================ CHANNELS
# One entry per channel group. "match" is how the service name is recognised (the first entry that matches wins),
# "sites" its official web sites, "words" the words that identify it in web results, "strong" the unambiguous ones
# (a result naming ANOTHER channel this way is rejected), "country" its country and "directory" (optional) how its
# site lists its programmes (see src_sites). A new channel - of any country - is a new entry here.
CHANNELS = (
	("ert", {"country": "GR", "sites": ("ertflix.gr", "ert.gr"),
		"words": ("ert", "ερτ", "ertflix", "ertnews", "ert1", "ert2", "ert3", "ertworld", "ert.gr"),
		"strong": ("ερτ", "ertflix", "ertnews", "ert1", "ert2", "ert3", "ertworld", "ert.gr")}),
	("mega", {"country": "GR", "sites": ("megatv.com",), "words": ("mega", "megatv"), "strong": ("megatv", "megatv.com", "mega channel"),
		"directory": {"base": "https://www.megatv.com", "pages": ("/",),
			"link": r"/ekpompes/\d+/[a-z0-9-]+/?",
			"news": (("μεσημβρ|μεσημ", "/ekpompes/55342/mesimvrino-deltio-eidisen/"), ("", "/ekpompes/55348/kentriko-deltio-eidisen/"))}}),
	("ant1", {"country": "GR", "sites": ("ant1live.com", "antenna.gr", "ant1news.gr"), "words": ("ant1", "αντ1", "antenna", "ant1live"),
		"strong": ("ant1", "αντ1", "antenna.gr", "ant1live")}),
	("antenna", {"country": "GR", "sites": ("ant1live.com", "antenna.gr", "ant1news.gr"), "words": ("ant1", "αντ1", "antenna", "ant1live"),
		"strong": ("ant1", "αντ1", "antenna.gr", "ant1live")}),
	("alpha", {"country": "GR", "sites": ("alphatv.gr",), "words": ("alpha", "alphatv", "αλφα"), "strong": ("alphatv", "alphatv.gr"),
		"directory": {"base": "https://www.alphatv.gr", "pages": ("/shows/", "/series/", "/"),
			"link": r"/(?:show|series|newscast)/[a-z0-9-]+/?",
			"news": (("", "/newscast/alpha-news/"),)}}),
	("star", {"country": "GR", "sites": ("star.gr",), "words": ("star", "star.gr", "σταρ"), "strong": ("star.gr", "star channel"),
		"directory": {"base": "https://www.star.gr", "pages": ("/tv", "/tv/psychagogia", "/tv/seires", "/tv/enimerosi", "/tv/starland"),
			"link": r"/tv/(?:psychagogia|seires|starland|enimerosi|tainies)/[a-z0-9-]+/?",
			"news": (("νοηματικ", "/tv/enimerosi/deltio-eidiseon-sti-noimatiki"), ("σαββατοκ|\\bσκ\\b", "/tv/enimerosi/kentriko-deltio-eidiseon-sabbatokuriakou"),
				("μεσημ", "/tv/enimerosi/mesimeriano-deltio-eidiseon"), ("", "/tv/enimerosi/kedriko-deltio-eidiseon"))}}),
	("skai", {"country": "GR", "sites": ("skai.gr", "skaitv.gr"), "words": ("skai", "σκαι", "skaitv"), "strong": ("skai", "σκαι", "skai.gr")}),
	("open", {"country": "GR", "sites": ("tvopen.gr",), "words": ("open", "tvopen", "opentv", "οπεν", "epsilon", "έψιλον", "εψιλον"),
		"strong": ("tvopen", "tvopen.gr", "open beyond"),
		"directory": {"base": "https://www.tvopen.gr", "pages": ("/shows", "/"),
			"link": r"/[a-z0-9]{3,90}",
			"skip": r"^/(?:shows|schedule|webtv|live|movies|contact|tag|watch|news|search|privacy|terms|cookies|about|series|kids|images|program|login|register)$",
			"news": (("νοηματικ", "/deltiosthnohmatikh"), ("σαββατοκ|\\bσκ\\b", "/kentrikodeltiosk"), ("μεσημ", "/meshmerianodeltio"), ("", "/kentrikodeltio"))}}),
	("makedonia", {"country": "GR", "sites": ("maktv.gr",), "words": ("maktv", "makedonia")}),
	("mak tv", {"country": "GR", "sites": ("maktv.gr",), "words": ("maktv", "makedonia")}),
	("vouli", {"country": "GR", "sites": ("hellenicparliament.gr",), "words": ("vouli", "βουλη", "hellenicparliament")}),
	("cosmote", {"country": "GR", "sites": ("cosmotetv.gr",), "words": ("cosmote",)}),
	("nova", {"country": "GR", "sites": ("novasports.gr", "nova.gr"), "words": ("nova", "novasports")}),
)
CHANNEL_SITES = tuple((g, c["sites"]) for g, c in CHANNELS)
CHANNEL_WORDS = dict((g, c["words"]) for g, c in CHANNELS)
CHANNEL_STRONG = dict((g, c["strong"]) for g, c in CHANNELS if c.get("strong"))
SITE_DIRS = dict((g, c["directory"]) for g, c in CHANNELS if c.get("directory"))
# generic programme names that exist on every channel (news, weather...): always kept per channel
_RE_GENERIC = re.compile(r"ειδ[ηή]σ|δελτ[ιί]ο|καιρ[οό]|νοηματικ|αθλητικ[αάό]|\bnews\b|weather|sports?\b|μεσημβριν|κεντρικ[οό]|"
	r"ενημ[εέ]ρωση|τηλεπ[ωώ]λησ|τηλεαγορ|πρ[οό]γραμμα|επαν[αά]ληψη|ταιν[ιί]α$|ξ[εέ]νη ταιν|παιδικ[οό] πρ[οό]γραμμα", re.I)

# ================================================================ LANGUAGE
try:
	from Components.config import config
	lng = config.osd.language.value
except Exception:
	lng = os.environ.get("GLAM_LOCALE") or None  # the search process gets the menu language from enigma2
	if not lng:
		try:  # command line test on the receiver: the language of the menus from the settings
			with open("/etc/enigma2/settings") as _f:
				for _line in _f:
					if _line.startswith("config.osd.language="):
						lng = _line.split("=", 1)[1].strip() or None
						break
		except Exception:
			pass
UI_LANG = os.environ.get("GLAM_LANG") or (lng or "en_US").split("_")[0].lower() or "en"
UI_REGION = os.environ.get("GLAM_REGION", (lng or "en_US").split("_")[-1].upper() if "_" in (lng or "") else "")
LANG3 = {"el": "ell", "en": "eng", "de": "deu", "fr": "fra", "it": "ita", "es": "spa", "ru": "rus", "tr": "tur",
	"pt": "por", "nl": "nld", "pl": "pol", "ar": "ara", "bg": "bul", "ro": "ron", "cs": "ces", "hu": "hun", "sv": "swe"}

# ================================================================ PATHS
def _pick_base():
	for p in ("/media/hdd", "/media/usb", "/media/mmc"):
		try:
			if os.path.ismount(p) and os.access(p, os.W_OK):
				return p + "/"
		except Exception:
			pass
	return "/tmp/"

path_folder = os.environ.get("GLAM_FOLDER") or _pick_base()
poster_folder = path_folder + "poster/"
backdrop_folder = path_folder + "backdrop/"
INDEX_FILE = path_folder + "poster/GlamPosters.index.json"
if path_folder == "/tmp/":
	MAX_FOLDER_MB = 30
for _d in (poster_folder, backdrop_folder):
	try:
		if not os.path.isdir(_d):
			os.makedirs(_d)
	except Exception:
		pass

def image_path(key, used_image):
	return (backdrop_folder if used_image == "backdrop" else poster_folder) + key + ".jpg"

# ================================================================ LOG
_log_lock = threading.Lock()

def log(msg, level=1):
	if level > LOG_LEVEL:
		return
	with _log_lock:
		try:
			if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > LOG_MAX:
				os.replace(LOG_FILE, LOG_FILE + ".old")
			with open(LOG_FILE, "a") as f:
				f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))
		except Exception:
			pass

def log_to_file(logmsg, log_type="operational"):  # backwards compatibility
	log(logmsg, 2 if log_type == "debug" else 1)

def _nice_thread():
	try:
		os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), THREAD_NICE)
	except Exception:
		pass

class SourcePool(object):
	"""minimal thread pool built on plain threading.Thread (the same kind of thread as the job workers)"""
	def __init__(self, workers, name="GlamSrc"):
		self.q = queue.Queue()
		for i in range(workers):
			t = threading.Thread(target=self._run, name="%s%d" % (name, i))
			t.daemon = True
			t.start()

	def _run(self):
		_nice_thread()
		while True:
			fut, fn, args = self.q.get()
			if not fut.set_running_or_notify_cancel():
				continue
			t0 = time.time()
			try:
				fut.set_result(fn(*args))
			except BaseException as e:
				fut.set_exception(e)
			dt = time.time() - t0
			if dt > 20:
				log("[SLOW] %s took %.1fs" % (getattr(fn, "__name__", fn), dt))

	def submit(self, fn, *args):
		fut = Future()
		self.q.put((fut, fn, args))
		return fut

# ================================================================ TEXT HELPERS
_L2G = {"A": "Α", "B": "Β", "E": "Ε", "H": "Η", "I": "Ι", "K": "Κ", "M": "Μ", "N": "Ν", "O": "Ο", "P": "Ρ", "T": "Τ",
	"X": "Χ", "Y": "Υ", "Z": "Ζ", "a": "α", "o": "ο", "e": "ε", "i": "ι", "k": "κ", "v": "ν", "u": "υ", "x": "χ", "p": "ρ", "t": "τ"}
_G2L = {"Α": "A", "Β": "B", "Ε": "E", "Η": "H", "Ι": "I", "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T",
	"Χ": "X", "Υ": "Y", "Ζ": "Z", "α": "a", "ο": "o", "ε": "e", "ι": "i", "κ": "k", "ν": "v", "υ": "u", "χ": "x", "ρ": "p", "τ": "t"}

def _is_greek(c):
	return "Ͱ" <= c <= "Ͽ" or "ἀ" <= c <= "῿"

def _is_latin(c):
	return ("a" <= c <= "z") or ("A" <= c <= "Z") or ("À" <= c <= "ɏ")

def fix_homoglyphs(text):
	"""Fixes words written with mixed Greek/Latin look-alike letters (e.g. 'Mουρμούρα', 'VIΙ', 'Eίναι')."""
	def fix(m):
		w = m.group(0)
		g = sum(1 for c in w if _is_greek(c))
		l = sum(1 for c in w if _is_latin(c))
		if not g or not l:
			return w
		if g >= l:
			if all((not _is_latin(c)) or c in _L2G for c in w):
				return "".join(_L2G.get(c, c) for c in w)
		else:
			if all((not _is_greek(c)) or c in _G2L for c in w):
				return "".join(_G2L.get(c, c) for c in w)
		return w
	text = re.sub(r"\w+", fix, text)
	parts = re.split(r"(\W+)", text)
	for i in range(2, len(parts) - 2, 2):
		w = parts[i]
		if len(w) == 1 and w in _G2L and parts[i - 2][-1:].isascii() and parts[i - 2][-1:].isalpha() and parts[i + 2][:1].isascii() and parts[i + 2][:1].isalpha():
			parts[i] = _G2L[w]
	return "".join(parts)

_TONOS = {"Α": "Ά", "Ε": "Έ", "Η": "Ή", "Ι": "Ί", "Ο": "Ό", "Υ": "Ύ", "Ω": "Ώ"}

def prep(text):
	if not text:
		return ""
	text = html.unescape(html.unescape(str(text)))
	text = text.replace("\xc2\x86", "").replace("\xc2\x87", "").replace("\x86", "").replace("\x87", "")
	text = unicodedata.normalize("NFC", text)
	text = text.replace("\xa0", " ").replace("’", "'").replace("‘", "'").replace("´", "'").replace("΄", "'").replace("`", "'")
	text = text.replace("–", "-").replace("—", "-").replace("“", '"').replace("”", '"')
	text = fix_homoglyphs(text)
	text = re.sub(r"(^|[\s(«\"-])'([ΑΕΗΙΟΥΩ])", lambda m: m.group(1) + _TONOS[m.group(2)], text)
	return re.sub(r"\s+", " ", text).strip()

def strip_accents(s):
	s = unicodedata.normalize("NFKD", s)
	return "".join(c for c in s if not unicodedata.combining(c))

_ROMAN = {"ii": "2", "iii": "3", "iv": "4", "vi": "6", "vii": "7", "viii": "8", "ix": "9", "xi": "11", "xii": "12",
	"xiii": "13", "xiv": "14", "xv": "15", "xvi": "16", "xvii": "17", "xviii": "18", "xix": "19", "xx": "20"}
_STOP = {"the", "a", "an", "o", "η", "το", "οι", "τα", "ο", "και", "and", "&", "of", "του", "της", "των", "le", "la", "les", "der", "die", "das", "el"}

@lru_cache(maxsize=8192)
def norm(s):
	"""Normalized form used for comparisons and file names."""
	if not s:
		return ""
	s = strip_accents(prep(s).lower()).replace("ς", "σ")
	s = s.replace("&", " και ")
	s = re.sub(r"[^\w]+", " ", s).replace("_", " ")
	toks = []
	for t in s.split():
		if len(t) > 1 and all(c in "ιvxiχ" for c in t):
			t = t.replace("ι", "i").replace("χ", "x")
		toks.append(_ROMAN.get(t, t))
	return " ".join(toks)

_GR2LAT = {"α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th", "ι": "i", "κ": "k", "λ": "l",
	"μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p", "ρ": "r", "σ": "s", "τ": "t", "υ": "y", "φ": "f", "χ": "ch",
	"ψ": "ps", "ω": "o"}
_GR2LAT_DI = (("ου", "ou"), ("αυ", "av"), ("ευ", "ev"), ("ει", "ei"), ("οι", "oi"), ("αι", "ai"), ("μπ", "b"), ("ντ", "nt"), ("γκ", "gk"))

@lru_cache(maxsize=8192)
def greeklish(s):
	s = norm(s)
	for a, b in _GR2LAT_DI:
		s = s.replace(a, b)
	return "".join(_GR2LAT.get(c, c) for c in s)

@lru_cache(maxsize=8192)
def greeklish_plain(s):
	"""letter by letter ('καμπαναριο' -> 'kampanario'), the other common way to write greeklish"""
	s = norm(s)
	for a, b in (("ου", "ou"), ("αυ", "av"), ("ευ", "ev")):
		s = s.replace(a, b)
	return "".join(_GR2LAT.get(c, c) for c in s).replace("ch", "h")

def convert_to_greeklish(text):  # backwards compatibility
	return greeklish(text)

@lru_cache(maxsize=8192)
def _lat_skeleton(s):
	# coarse phonetic skeleton so that "Φιλαράκια" ~ "filarakia", "Γκριντς" ~ "grints"
	s = greeklish(s)
	s = s.replace("ch", "h").replace("kh", "h").replace("ph", "f").replace("th", "t").replace("y", "i").replace("w", "o")
	s = s.replace("c", "k").replace("q", "k").replace("ee", "i").replace("oo", "ou").replace("e", "i").replace("u", "ou").replace("ouou", "ou")
	return re.sub(r"(.)\1+", r"\1", s)

def _tokens(s):
	return [t for t in s.split() if t not in _STOP] or s.split()

def _lost(p, q):
	"""p has a real word that q does not have (not even approximately)"""
	return any(len(w) > 2 and not any(SequenceMatcher(None, w, z).ratio() >= 0.8 for z in q) for w in p)

@lru_cache(maxsize=8192)
def similarity(a, b):
	"""0..1 similarity between two titles (accent, case, script, article and roman numeral insensitive)."""
	na, nb = norm(a), norm(b)
	if not na or not nb:
		return 0.0
	if na == nb:
		return 1.0
	best = 0.0
	pairs = [(na, nb, 1.0)]
	if any(_is_greek(c) for c in na) != any(_is_greek(c) for c in nb):  # cross-script only
		pairs += [(greeklish(na), greeklish(nb), 0.97), (_lat_skeleton(na), _lat_skeleton(nb), 0.93)]
	for x, y, f in pairs:
		if x == y:
			best = max(best, f)
			continue
		ta, tb = _tokens(x), _tokens(y)
		sa, sb = set(ta), set(tb)
		inter = len(sa & sb)
		tok = inter / float(max(len(sa), len(sb))) if sa and sb else 0.0
		seq = SequenceMatcher(None, " ".join(ta), " ".join(tb)).ratio()
		if min(len(ta), len(tb)) <= 1:  # one-word titles must (almost) match: "Bluey" is not "Blue"
			seq *= 0.7
		v = f * max(seq, tok * 0.98)
		if len(sa) >= 2 and len(sb) >= 2 and _lost(sa, sb) and _lost(sb, sa):
			v = min(v, 0.58)  # "Καλημέρα Ελλάδα" is not "Καλημέρα Είπαμε"
		best = max(best, v)
	return best

def containment(query, text):
	"""fraction of the query tokens contained in a (longer) text, for web results and file names
	('Φόνοι στο Καμπαναριό' ~ 'alphatv-series-fonoi-sto-kabanario-2-cover')"""
	q = set(_tokens(norm(query)))
	if not q:
		return 0.0
	text = re.sub(r"[-_/.+%]", " ", text)
	nq = norm(query).replace(" ", "")
	if len(nq) >= 9:  # words written together in urls: "superballshow", "fonoistokampanario"
		flat = norm(text).replace(" ", "")
		if nq in flat or greeklish(nq) in flat or greeklish_plain(nq) in flat:
			return 1.0
	t = set(norm(text).split()) | set(greeklish(text).split())
	ts = set(_lat_skeleton(w) for w in t)
	hit = 0
	for w in q:
		if w in t or greeklish(w) in t or greeklish_plain(w) in t or _lat_skeleton(w) in ts:
			hit += 1
		elif len(w) > 5 and any(len(x) > 4 and SequenceMatcher(None, _lat_skeleton(w), x).ratio() > 0.85 for x in ts):
			hit += 1
	return hit / float(len(q))

def make_key(title, year=None):
	k = norm(title)
	if year:
		k = "%s %s" % (k, year)
	k = re.sub(r"\s+", " ", k).strip()[:90] or "unknown"
	if len(k) >= 90:
		k = k[:80] + " " + hashlib.md5(k.encode("utf-8")).hexdigest()[:8]
	return k

# ================================================================ TITLE CLEANING / EVENT PARSING
_GREEK_NUM = {"Α": 1, "Β": 2, "Γ": 3, "Δ": 4, "Ε": 5, "Ϛ": 6, "Ζ": 7, "Η": 8, "Θ": 9, "Ι": 10, "Κ": 20, "Λ": 30, "Μ": 40,
	"Ν": 50, "Ξ": 60, "Ο": 70, "Π": 80, "Ϟ": 90, "Ρ": 100}

def greek_numeral(tok):
	"""'Δ' -> 4, 'ΙΑ' -> 11, 'ΚΓ' -> 23, 'ΣΤ' -> 6 (also accepts Latin look-alikes: 'B' -> 2)"""
	t = strip_accents(tok).upper().strip("'΄ ")
	t = "".join(_L2G.get(c, c) for c in t).replace("ΣΤ", "Ϛ")
	if not t or any(c not in _GREEK_NUM for c in t):
		return None
	vals = [_GREEK_NUM[c] for c in t]
	if vals != sorted(vals, reverse=True) or len(set(vals)) != len(vals):
		return None
	return sum(vals)

def roman_numeral(tok):
	t = "".join(_G2L.get(c, c) for c in tok.upper())
	if not t or not re.match(r"^[IVXL]+$", t):
		return None
	vals = {"I": 1, "V": 5, "X": 10, "L": 50}
	n, prev = 0, 0
	for c in reversed(t):
		v = vals[c]
		n = n - v if v < prev else n + v
		prev = max(prev, v)
	return n if 0 < n < 60 else None

_SEASON_WORDS = r"(?:κ[υύ]κλο[ςσυ]|σεζ[οό]ν|σαιζ[οό]ν|season|staffel|saison|temporada|stagione|sezon|sez[oó]na|seizoen|s[äa]song|s[æa]son|sesong|kausi|[ée]vad|s[ée]rie|сезон|series)"
# episode words of many languages ("Ep.", "Episódio", "Epizoda", "Aflevering", "Odcinek", "Avsnitt", "Jakso", "Rész"...)
_EPISODE_WORDS = (r"(?:επεισ[οό]δι[οα]|επ\.|ep\.?|episode|epis[oó]dio|[ée]pisode|epizod[ae]?|epiz[oó]da|epiz[oó]d|folge|aflevering|afl\.?|"
	r"odcinek|odc\.?|avsnitt|afsnit|jakso|r[ée]sz|серия|эпизод)")
_RE_SEASON = [
	re.compile(r"[\s\-,:(]*\b(\d{1,2})\s*(?:ος|ης|η|ο|ου|st|nd|rd|th|ª|º|-?я|-?й)?\.?\s*" + _SEASON_WORDS + r"\b\)?", re.I),
	re.compile(r"[\s\-,:(]*\b" + _SEASON_WORDS + r"\s*(\d{1,2})\b\)?", re.I),
	re.compile(r"[\s\-,:(]*(?<![\w'])([Α-ΩA-Z]{1,3})\s*'?\s*" + _SEASON_WORDS + r"\b\)?", re.I),
	re.compile(r"[\s\-,:(]*\b" + _SEASON_WORDS + r"\s*([IVXΙΧ]{1,5})\b\)?", re.I),
	re.compile(r"[\s\-,:]*\bS(\d{1,2})(?=\s*E\d|\b)", re.I),
	# abbreviations: "T.1 Ep.5" (Portuguese / Spanish), "Sez.2 Ep.4" (Italian), "Temp. 2", "St. 3": a season only when an
	# episode follows (or for the longer forms at the end), so that "Terminator T2" stays as it is
	re.compile(r"[\s\-,:(]*\b(?:T|St|Sz)\.?\s?(\d{1,2})\b(?=\s*[,.\-:]?\s*(?:E\d|Ep\b|Ep\.|Ep\d|" + _EPISODE_WORDS + r"))", re.I),
	re.compile(r"[\s\-,:(]*\b(?:Temp|Sez|Stg)\.?\s?(\d{1,2})\b\)?", re.I),
]
_RE_EPISODE = [
	re.compile(r"[\s\-,:(]*\b(?:S\d{1,2}\s*)?E[pP]?\.?\s?(\d{1,4})\b\)?"),
	re.compile(r"[\s\-,:(]*(?<!\w)" + _EPISODE_WORDS + r"\s*(\d{1,4})(?:ο|ος)?\b\)?", re.I),
	re.compile(r"[\s\-,:(]*\b(\d{1,4})\.\s*(?:r[ée]sz|epiz[oó]d|díl|dil|epizoda|odcinek)\b\)?", re.I),  # "4. rész", "4. díl"
	re.compile(r"[\s\-,:(]*\b[ΚK]\d{1,2}\s*[ΕE](\d{1,4})\b"),
	re.compile(r"[\s\-,:(]*\b(\d{1,3})\s*/\s*\d{1,3}\)?$"),
]
_RE_RATING = re.compile(r"\[\s*(?:[KΚkκ]\s*\d{0,2}|\d{1,2}|Ν/Γ|N/G)\s*\]|\(\s*[KΚ]\s*\d{1,2}\s*\)|\b[KΚ]-?(?:8|12|16|18)\b(?=\s*$)")
_MARKERS = (r"E|Ε|Z|Ζ|M|Μ|R|Υ|Live|LIVE|Ζωντανά|ζωντανό|Νέο|Νέο επεισόδιο|Νέα επεισόδια|Α'?\s*Τηλεοπτική\s*Μετάδοση|"
	r"Α'?\s*Προβολή|Α'\s*προβολή|Πρεμιέρα|Premiere|Επανάληψη|τελευταίο(?:\s*επεισόδιο)?|Ν/Γ|N/G|HD|UHD|4K|"
	r"Μεταγλωττισμένο|Με υπότιτλους|Subs?|Repeat|Wdh\.?|Neu|Nouveau|Inédit|Estreno|Rpt|ΕΠ\.?\s*\d+")
_RE_MARKER_PAR = re.compile(r"\(\s*(?:" + _MARKERS + r")\s*\)", re.I)
_RE_TAIL_TAGS = re.compile(r"\s*[-–|:]\s*(?:Ελληνική\s+Ταινία|Παιδική\s+Ταινία|Ξένη\s+Ταινία|Ταινία|Κινηματογραφική\s+Ταινία|"
	r"ΕΡΤ\s+Αρχείο|Μικρ[εέ]ς\s+Ιστορ[ιί]ες|Best\s+of|Cosmos\s+[\w ]+|Live|Ζωντανά|Ζωντανή\s+Μετάδοση|Highlights|Επανάληψη|Πρεμιέρα)\s*$", re.I)
_RE_NOT_ARTWORK = re.compile(r"logo|icon|sprite|avatar|newspaper|character|cast[-_]|actor|ηθοποι|gallery|thumbnail|thumb[-_]|placeholder|default|"
	r"og[-_]?image|share[-_]?image|fallback|no[-_]?image|banner[-_]?site|favicon", re.I)
_RE_SITE_GENERIC = re.compile(r"/themes?/|/assets/(?:img|images)/|/static/(?:img|images)/|og[-_]?image|share[-_]?image|default|placeholder|fallback|(?<!with_)(?<!with-)(?<!_)logo(?!_?x?\d)|"
	r"\bmht[-_]|/missing/|\.svg(?:$|\?)|//[^/]+/images/[^/]+\.(?:png|gif)(?:$|\?)|badge|sprite", re.I)
_RE_SPONSOR = re.compile(r"\s*[-–,]?\s+(?:powered|presented|sponsored|brought to you)\s+by\s+.+$|\s+[-–]?\s*(?:με\s+(?:τη|την)\s+)?χορηγ[ιί]α\s+.+$", re.I)
_RE_PREFIX = re.compile(r"^\s*(?:Ταιν[ιί]α|Ξ[εέ]νη\s+Ταιν[ιί]α|Ελληνικ[ηή]\s+Ταιν[ιί]α|Film|Movie|Kino|Cine|Πρεμι[εέ]ρα|Premiere|Ν[εέ]ο|Ν[εέ]α|Ντοκιμαντ[εέ]ρ)\s*[:\-|]\s+", re.I)
_RE_ROUND = re.compile(r"αγωνιστικ|φ[αά]ση\s*\d|^φ[αά]ση|τελικ[οό]ς|ημιτελικ|προημιτελικ|post\s*game|pre\s*game|highlights|\d+\s*η\s*μ[εέ]ρα|round|matchday|spieltag|journée|jornada|giornata|\bweek\s*\d", re.I)
_SPORTS = {"ποδοσφαιρο", "μπασκετ", "basket", "basketball", "volley", "βολει", "handball", "χαντμπολ", "τενισ", "tennis",
	"ποδοσφαιρο σαλασ", "volley γυναικων", "μπασκετ γυναικων", "υδατοσφαιριση", "πολο", "football", "soccer", "fussball",
	"fußball", "futbol", "calcio", "rugby", "hockey", "formula 1", "f1", "motogp", "golf", "boxing", "mma", "ufc", "athletics", "στιβοσ"}

_COUNTRY_ADJ = (("ελληνικ", "GR"), ("ελληνο", "GR"), ("κυπριακ", "CY"), ("αμερικαν", "US"), ("αμερικάν", "US"), ("βρετανικ", "GB"),
	("αγγλικ", "GB"), ("γαλλικ", "FR"), ("γερμανικ", "DE"), ("ιταλικ", "IT"), ("ισπανικ", "ES"), ("τουρκικ", "TR"),
	("αυστραλ", "AU"), ("καναδ", "CA"), ("ιρλανδ", "IE"), ("κορε", "KR"), ("ιαπων", "JP"), ("βελγ", "BE"), ("αυστριακ", "AT"),
	("ουγγρ", "HU"), ("αργεντιν", "AR"), ("μεξικ", "MX"), ("κολομβ", "CO"), ("βραζιλ", "BR"), ("ινδικ", "IN"), ("ρωσικ", "RU"),
	("σουηδ", "SE"), ("δανικ", "DK"), ("δανέζ", "DK"), ("νορβηγ", "NO"), ("ολλανδ", "NL"), ("πολωνικ", "PL"), ("κινεζ", "CN"),
	("κινέζ", "CN"), ("φινλανδ", "FI"), ("ισραηλ", "IL"), ("πορτογαλ", "PT"), ("τσεχ", "CZ"), ("ελβετ", "CH"),
	("νεοζηλανδ", "NZ"), ("νοτιοαφρικ", "ZA"), ("χιλ", "CL"), ("περουβ", "PE"), ("ουκρανικ", "UA"), ("σερβικ", "RS"))

_MOVIE_WORDS = re.compile(r"\bταιν[ιί]|\bfilm\b|\bmovie\b|\bspielfilm|\bpel[ií]cula|\bфильм|κινηματογραφικ|\btelefilm|\btv movie", re.I)
_TV_WORDS = re.compile(r"\bσειρ[αάέ]|επεισ[οό]δι|\bκ[υύ]κλο|\bεκπομπ|τηλεπαιχν|\bshow\b|\bseries\b|\bserie\b|\bseason|μαγκαζ[ιί]no|"
	r"μαγκαζ[ιί]νο|\bδελτ[ιί]ο|ειδ[ηή]σε|ενημερωτικ|τηλεπεριοδικ|\bενημ[εέ]ρωση|ψυχαγωγικ|reality|talk|\bsitcom|telenovela|τηλενουβ[εέ]λα|σαπουνόπερα|"
	r"κινουμ[εέ]νων σχεδ[ιί]ων|cartoon|anime|ντοκιμαντ[εέ]ρ|documentary|\bсериал|\bstaffel|\bfolge|\bépisode|αθλητικ", re.I)
_GENRE_MOVIE = re.compile(r"(?:κομεντ[ιί]|κωμωδ[ιί]α|περιπ[εέ]τεια|δρ[αά]μα|θρ[ιί]λερ|ταιν[ιί]α|γου[εέ]στερν|τρ[οό]μου|"
	r"επιστημονικ[ηή]ς φαντασ[ιί]ας|αισθηματικ[ηή]|δραματικ[ηή]|πολεμικ[ηή]|βιογραφικ[ηή]|μιο[υύ]ζικαλ|φαντασ[ιί]ας)"
	r"[^.]{0,60}παραγωγ[ηή]ς\s*(?:19|20)\d\d", re.I)

_COUNTRY_NOUN = (("βρεταν", "GB"), ("αγγλ[ιί]ας", "GB"), ("η\\.?π\\.?α\\b", "US"), ("γαλλ[ιί]ας", "FR"), ("γερμαν[ιί]ας", "DE"),
	("ιταλ[ιί]ας", "IT"), ("ισπαν[ιί]ας", "ES"), ("τουρκ[ιί]ας", "TR"), ("σιγκαπο[υύ]ρ", "SG"), ("καναδ[αά]", "CA"), ("ιαπων[ιί]ας", "JP"),
	("κορ[εέ]ας", "KR"), ("ινδ[ιί]ας", "IN"), ("αυστραλ[ιί]ας", "AU"), ("ιρλανδ[ιί]ας", "IE"), ("βελγ[ιί]ου", "BE"), ("ολλανδ[ιί]ας", "NL"),
	("δαν[ιί]ας", "DK"), ("σουηδ[ιί]ας", "SE"), ("νορβηγ[ιί]ας", "NO"), ("ρωσ[ιί]ας", "RU"), ("κ[ιί]νας", "CN"), ("μεξικο[υύ]", "MX"))

def _country_codes(low):
	codes = []
	for m in re.finditer(r"παραγωγ[ηή]ς|παραγωγ[ηή]|production", low):
		win = low[max(0, m.start() - 90):m.start()]
		after = low[m.end():m.end() + 70]
		for adj, code in _COUNTRY_ADJ:
			if re.search(re.escape(adj) + r"\w*[ηή]ς\b", win) and code not in codes:
				codes.append(code)
		for noun, code in _COUNTRY_NOUN:  # "παραγωγής Μ. Βρετανίας και Σιγκαπούρης 2016"
			if re.search(r"(?<!\w)" + noun, after) and code not in codes:
				codes.append(code)
	if re.search(r"ελληνικ[ηή] (?:\w+ ){0,2}(?:σειρ[αά]|ταιν[ιί]α|κωμωδ[ιί]α)|ελληνικ[ηή]ς παραγωγ|ελληνικ[οό] ντοκιμαντ|greek classics|ελληνικ[οό] σινεμ[αά]", low) and "GR" not in codes:
		codes.insert(0, "GR")
	return codes

def _extract_year(title, short, longd):
	m = re.search(r"\((?:19|20)\d{2}\)", title)
	if m:
		return m.group(0)[1:5]
	txt = "%s %s" % (short, longd)
	for rx in (r"[ΈΕέε]τος\s+παραγωγ[ηή]ς\s*:?\s*((?:19|20)\d{2})", r"παραγωγ[ηή]ς\s+(?:(?:[^\d.]|(?<=\b\w)\.){0,60}?)((?:19|20)\d{2})",
			r"(?:ταιν[ιί]α|σειρ[αά]|επιθε[ωώ]ρηση|κωμωδ[ιί]α|production|film|year)\s*,?\s*((?:19|20)\d{2})\b",
			r"\b(?:prod\.|produced|έτος|year|jahr|année|año)\s*:?\s*((?:19|20)\d{2})"):
		m = re.search(rx, txt, re.I)
		if m:
			return m.group(1)
	if not re.search(r"[α-ωά-ώ]", txt.lower()):
		# EPG of a foreign channel: "Americká komedie (2006)", "Komedie, USA, 2006", "(USA 2006)"
		for rx in (r"\((?:[^()\d]{0,30}?)((?:19|20)\d{2})\)", r"\b(?:USA|U\.S\.A\.|UK|GB|ČR|CZ|SR|SK|FR|DE|IT|ES|CA|AU|PL|HU|IE|NZ)\s*[,/]?\s*((?:19|20)\d{2})\b"):
			m = re.search(rx, txt)
			if m:
				return m.group(1)
	return None

_RE_DIRECTOR = re.compile(r"(?:Režie|Réžia|Rendező|Rendezte|Reżyseria|Regie|Regia|Režija|Director|Directed by|Dirigida por|Réalisation|Réalisateur|Σκηνοθεσία)\s*:?\s*"
	r"((?:[A-ZÀ-ŽΑ-Ω]\.|[A-ZÀ-ŽΑ-Ω][\w'’-]+)(?:\s+(?:[A-ZÀ-ŽΑ-Ω]\.|[A-ZÀ-ŽΑ-Ω][\w'’-]+)){1,2})")

def _director(text):
	m = _RE_DIRECTOR.search(text or "")
	if not m:
		return None
	words = m.group(1).split()
	while words and words[-1].lower() in ("starring", "stars", "with", "cast", "hrají", "hrajú", "mit", "con", "avec", "szereplők", "występują", "πρωταγωνιστούν", "παίζουν"):
		words.pop()
	return " ".join(words) if len(words) >= 2 else None

def _detect_kind(title, short, longd, season, episode):
	"""returns (kind, strong)"""
	text = ("%s %s %s" % (title, short, longd))[:260]
	mm = _MOVIE_WORDS.search(text)
	mt = _TV_WORDS.search(text)
	if season or episode:
		return "tv", True
	if mm and (not mt or mm.start() < mt.start()):
		return "movie", True
	if mt:
		return "tv", True
	if re.search(r"παραγωγ[ηή]ς\s*(?:19|20)\d\d\s*-\s*(?:19|20)?\d\d", text):
		return "tv", False
	if _GENRE_MOVIE.search(text):
		return "movie", False
	return None, False

def _choose_pipe_segment(t):
	segs = [s.strip() for s in t.split("|") if s.strip()]
	if len(segs) < 2:
		return t, []
	extra = segs[1:]
	segs = [s for s in segs if not _RE_ROUND.search(s)] or segs
	first = norm(segs[0])
	is_match = lambda x: bool(re.search(r"\S\s+-\s+\S", x)) and len(x.split(" - ")) == 2
	if len(segs) > 1 and first in _SPORTS and not is_match(segs[1]):
		return segs[1], [segs[0]] + segs[2:]
	if len(segs) > 1 and re.match(r"^(?:cosmos|ερτ|ert)\b", norm(segs[1])):
		return segs[0], []
	return segs[0], extra

def _season_from_match(g):
	if g is None:
		return None
	g = g.strip()
	if g.isdigit():
		return int(g)
	if any(_is_greek(c) for c in g):
		return greek_numeral(g) or roman_numeral(g)
	return roman_numeral(g) or greek_numeral(g)

def clean_title(raw):
	"""Returns (clean title, season, episode, year in title, alternative titles found in parentheses)"""
	t = prep(raw)
	alts = []
	season = episode = year = None
	t = _RE_RATING.sub(" ", t)
	t, _extra = _choose_pipe_segment(t)
	t = _RE_PREFIX.sub("", t)
	t = _RE_SPONSOR.sub("", t)
	for _ in range(3):
		t2 = _RE_MARKER_PAR.sub(" ", t)
		t2 = _RE_TAIL_TAGS.sub("", t2).strip()
		if t2 == t:
			break
		t = t2
	# seasons
	for rx in _RE_SEASON:
		m = rx.search(t)
		if m:
			n = _season_from_match(m.group(1))
			if n:
				season = season or n
				t = (t[:m.start()] + " " + t[m.end():]).strip()
	# Alpha style seasons ", II", ", VIΙ", ", XI"
	m = re.search(r",\s*([IVXLΙΧ]{1,5})\s*(?=$|[(\-])", t)
	if m and roman_numeral(m.group(1)):
		season = season or roman_numeral(m.group(1))
		t = (t[:m.start()] + " " + t[m.end():]).strip()
	for rx in _RE_EPISODE:
		m = rx.search(t)
		if m:
			try:
				episode = episode or int(m.group(1))
			except Exception:
				pass
			t = (t[:m.start()] + " " + t[m.end():]).strip()
	# parentheses: year / original title / aka
	def par(m):
		nonlocal year
		inner = m.group(1).strip()
		if re.match(r"^(?:19|20)\d{2}$", inner):
			year = year or inner
			return " "
		a = re.match(r"^(?:aka|a\.k\.a\.|ή|or|o\.t\.|orig\.?)\s+(.+)$", inner, re.I)
		if a:
			alts.append(a.group(1).strip())
			return " "
		if len(inner) > 1 and re.search(r"[^\W\d_]{2}", inner):
			alts.append(inner)
			return " "
		return " "
	t = re.sub(r"\(([^()]*)\)", par, t)
	t = re.sub(r"\[[^\]]*\]", " ", t)
	t = t.replace("«", "").replace("»", "").replace('"', "")
	t = re.sub(r"\s+", " ", t)
	t = re.sub(r"(?:\s*[-–:,;/|.]\s*)+$", "", t).strip()
	t = re.sub(r"^(?:\s*[-–:,;/|.]\s*)+", "", t).strip()
	t = re.sub(r"\.{2,}$", "", t).strip()
	alts = [prep(a).strip(" -:,") for a in alts if a and norm(a) and norm(a) != norm(t)]
	return t, season, episode, year, alts

_RE_NOT_TITLE = re.compile(r"^\s*(?:[KΚ]\s*\d|\d{1,2}\b|Ν/Γ|N/G)|περι[εέ]χει|ακατ[αά]λληλ|υπ[οό]τιτλ|subtitle|\bHD\b|^\s*(?:Ε|E|Live)\s*$", re.I)

def _originals_from_desc(longd, short):
	"""all the titles given in the description: ERT style '[Original Title / Other Title]  Έτος παραγωγής ...'
	(several brackets or several titles are possible), or 'Πρωτότυπος τίτλος: ...'"""
	out = []
	for txt in (longd, short):
		if not txt:
			continue
		for m in re.finditer(r"\[([^\[\]]{2,160})\]", txt[:300]):
			if m.start() > 0 and not re.match(r"^[\s\[\]A-ZΚΕa-z0-9/().:-]*$", txt[:m.start()]) and m.start() > 120:
				break
			inner = m.group(1).strip()
			if _RE_NOT_TITLE.search(inner):
				continue
			for o in re.split(r"\s+\|\s+|\s*/\s*(?=\S)|\s*;\s*", inner):
				o = o.strip(" -:,")
				if len(re.findall(r"[^\W\d_]", o)) >= 2 and o not in out:
					out.append(o)
		m = re.search(r"(?:πρωτ[οό]τυπος τ[ιί]τλος|original title|originaltitel|titre original|título original)\s*:\s*([^.\n\[]{2,100})", txt, re.I)
		if m and m.group(1).strip(' "«»') not in out:
			out.append(m.group(1).strip(' "«»'))
	return out

def _original_from_desc(longd, short):
	o = _originals_from_desc(longd, short)
	return o[0] if o else None

_RE_PRESENTER = re.compile(r"(?:\b[Μμ]ε\s+(?:τον|την|τη|τους|τις|το)|[Ππ]αρουσι[αά]ζ(?:ει|ουν)\s+(?:ο|η|οι)?|[Ππ]αρουσ[ιί]αση\s*:|"
	r"\b[Μμ]αζ[ιί]\s+(?:με\s+)?(?:τον|την|τη)|\b[Hh]osted by|\b[Ww]ith)\s+"
	r"((?:[Α-ΩΆΈΉΊΌΎΏ][α-ωάέήίόύώϊϋΐΰς]+|[A-Z][a-z]+)\s+(?:[Α-ΩΆΈΉΊΌΎΏ][α-ωάέήίόύώϊϋΐΰς]+|[A-Z][a-z]+))")
_CREDIT_WORDS = {"σκηνοθεσια", "σκηνοθετησ", "επιμελεια", "ιδεα", "αρχισυνταξια", "σεναριο", "παραγωγοσ", "παραγωγη", "μουσικη",
	"δημοσιογραφικη", "εκτελεση", "διευθυνση", "φωτογραφια", "μονταζ", "ερευνα", "κειμενα", "αφηγηση", "συμμετεχουν", "καλεσμενοι"}

def _presenters(text):
	"""'Τηλεπαιχνίδι, παρουσιάζει ο Θάνος Κιούσης' -> ['Θάνος Κιούσης']; 'με τον Βασίλη Χιώτη και τον Άκη Παυλόπουλο' -> both"""
	out = []
	for m in _RE_PRESENTER.finditer(text[:400]):
		names = [m.group(1).strip()]
		tail = text[m.end():m.end() + 80]
		m2 = re.match(r"\s*(?:,|και|&)\s+(?:τον|την|τη)?\s*([Α-ΩΆΈΉΊΌΎΏ][α-ωάέήίόύώϊϋΐΰς]+\s+[Α-ΩΆΈΉΊΌΎΏ][α-ωάέήίόύώϊϋΐΰς]+)", tail)
		if m2:
			names.append(m2.group(1).strip())
		for n in names:
			if not any(norm(w) in _CREDIT_WORDS for w in n.split()):
				out.append(n)
	return list(dict.fromkeys(out))[:3]

def _stem(w):
	w = norm(w)
	return w[:max(4, len(w) - 2)]

def _mentions_person(text, people):
	"""surname of a presenter in a text (Greek cases: 'Κιούση' ~ 'Κιούσης', also greeklish 'kiousis')"""
	if not people:
		return False
	toks = set(norm(text).split()) | set(greeklish(text).split()) | set(greeklish_plain(text).split())
	for p in people:
		last = p.split()[-1]
		for st in (_stem(last), greeklish(_stem(last)), greeklish_plain(_stem(last))):
			if len(st) >= 4 and any(t.startswith(st) for t in toks):
				return True
	return False

def _is_greek_text(s):
	g = sum(1 for c in s if _is_greek(c))
	l = sum(1 for c in s if _is_latin(c))
	return g > 0 and g >= l

class EventInfo2(dict):
	__getattr__ = dict.get

_parse_cache = {}
_parse_lock = threading.Lock()

def parse_event(title, shortdesc="", fulldesc="", channel=None):
	"""Turns an EPG event into everything needed for searching.
	Returns dict: title, queries, original, alts, year, season, episode, kind, countries, local, channel, key, sites"""
	ck = (title, (shortdesc or "")[:160], (fulldesc or "")[:320], channel)
	with _parse_lock:
		r = _parse_cache.get(ck)
	if r is not None:
		return r
	short = prep(shortdesc)
	longd = prep(fulldesc)
	ch = prep(channel or "")
	ch = re.sub(r"\s+(?:HD|UHD|4K|FHD|SD)\b.*$", "", ch, flags=re.I).strip()
	main, season, episode, tyear, alts = clean_title(title)
	originals = _originals_from_desc(longd, short)
	original = originals[0] if originals else None
	if original:
		o, s2, e2, y2, a2 = clean_title(original)
		original = o
		season = season or s2
		alts += a2
		for extra in originals[1:4]:  # "[Die schönsten Alpendörfer / The Most Beautiful Villages of the Alps]"
			e_ = clean_title(extra)[0]
			if e_ and e_ not in alts:
				alts.append(e_)
	from_original = False
	if not main and original:
		main = original  # "[K8]" alone in the title: the original title of the description ("At Our Neighbour's Table")
		from_original = True
	if not main:  # nothing usable in the title: try the first words of the short description
		main = clean_title(re.split(r"[.«(]", short)[0])[0] if short else ""
	year = tyear or _extract_year(prep(title), short, longd)
	# season in description ("11ος Κύκλος", "Season 5")
	if not season:
		for rx in _RE_SEASON[:2]:
			m = rx.search("%s %s" % (short[:120], longd[:200]))
			if m:
				season = _season_from_match(m.group(1))
				break
	if not episode:
		m = _RE_EPISODE[1].search("%s %s" % (short[:120], longd[:200]))
		if m:
			try:
				episode = int(m.group(1))
			except Exception:
				pass
	kind, kind_strong = _detect_kind(prep(title), short, longd, season, episode)
	if kind_strong and not season and not episode and re.search(r"ντοκιμαντ[εέ]ρ|documentary|dokumentation", "%s %s" % (short[:120], longd[:120]), re.I):
		kind_strong = False  # documentaries are films or series in the databases: search both
	low = ("%s %s %s" % (prep(title), short, longd[:400])).lower()
	countries = _country_codes(low)
	foreign_flag = bool(re.search(r"ξ[εέ]νη σειρ|ξ[εέ]νη ταιν|foreign|μεταγλωττισμ[εέ]ν|dubbed", low)) or any(c != "GR" for c in countries)
	latin_original = None
	for cand in ([original] if original else []) + alts:
		if cand and not _is_greek_text(cand) and norm(cand) != norm(main):
			latin_original = cand
			break
	greek_ctx = _is_greek_text(longd or short or main)
	if from_original and not _is_greek_text(main):
		local = False
	elif "GR" in countries and not any(c != "GR" for c in countries):
		local = True
	elif kind == "movie":
		local = False
	else:
		local = bool(greek_ctx and not foreign_flag and not latin_original)
	# tv: trailing small number is a season ("GNTM 7")
	variants = [main]
	if kind == "tv" and not _is_greek_text(main) and len(main.split()) <= 3:
		m = re.match(r"^(.*\D)\s+(\d{1,2})$", main)
		if m and len(m.group(1).strip()) > 2 and not re.search(r"(?:league|liga|ligue|division|formula|serie|cup|channel|tv|studio|at|from|στις|στο|στα|τις|από)$", m.group(1).strip(), re.I):
			season = season or int(m.group(2))
			variants.append(m.group(1).strip())
	for sep in (":", " - ", " / "):
		if sep in main:
			head = main.split(sep)[0].strip()
			if len(head) > 2:
				variants.append(head)
	if original:
		variants.append(original)
		for sep in (":", " - "):
			if sep in original:
				head, tail = original.split(sep, 1)[0].strip(), original.split(sep, 1)[1].strip()
				if len(head.split()) >= 2 or (len(head) > 3 and len(tail.split()) <= 2):
					variants.append(head)  # "Woodpeckers: The Hole Story" -> "Woodpeckers"
				if len(head.split()) == 1 and len(tail.split()) >= 2:
					variants.append(tail)  # "Remember: Living with Alzheimer's Disease" -> "Living with Alzheimer's Disease"
					if len(head) > 5:
						variants.append(head)  # and, last, "Woodpeckers"
	variants += alts
	m = re.match(r"^(.*?)\s+([IVX]{1,4})$", main)
	if m and roman_numeral(m.group(2)):
		variants.append("%s %d" % (m.group(1), roman_numeral(m.group(2))))
	queries = []
	seen = set()
	for vi, v in enumerate(variants):
		n = norm(v)
		if vi and len(re.findall(r"[^\W\d_]", n)) < 2:  # "13 ½" alone is not a usable alternative
			continue
		if n and n not in seen and len(n) > 1:
			seen.add(n)
			queries.append(v.strip())
	sites = ()
	group = None
	known = False
	nch = norm(ch)
	for name, doms in CHANNEL_SITES:
		if re.search(r"(?:^|\s)" + re.escape(name), nch) or nch.replace(" ", "").startswith(name.replace(" ", "")):
			sites = doms
			group = name
			known = True
			break
	if not group and nch:
		group = re.sub(r"\s+\d+$", "", nch).strip() or nch
	generic = bool(_RE_GENERIC.search(main)) and len(main.split()) <= 8
	# The file name depends only on the title and the channel group, never on the description, so that the
	# same programme always gets the same file (Now/Next and EPG descriptions differ).
	# Programmes of the Greek channels and generic programmes (news, weather...) belong to their channel:
	# the "Δελτίο Ειδήσεων" of ALPHA is not the one of ERT.
	base_key = make_key(main)
	key = base_key
	if group and (known or generic):
		key = "%s @%s" % (base_key, norm(group))
	# talk / game / news shows (not fiction): their channel is the best reference for the current artwork
	head = "%s %s" % (short[:120], longd[:160])
	show = bool(kind != "movie" and not re.search(r"σειρ[αάέ]|series|sitcom|τηλενουβ|κινουμ[εέ]νων", head, re.I)
		and re.search(r"εκπομπ|τηλεπαιχν|τηλεοπτικ[αάό] παιχν|show|ενημερωτικ|ψυχαγωγικ|μαγκαζ|ειδ[ηή]σ|δελτ[ιί]ο|talk|reality|αθλητικ|διαγωνισμ", main + " " + head, re.I))
	info = EventInfo2(title=main, raw=title, ev=(title, shortdesc or "", fulldesc or "", channel or ""), queries=queries, original=original or latin_original, alts=alts,
		year=year, season=season, episode=episode, kind=kind, kind_strong=kind_strong, countries=countries, local=local,
		channel=ch, group=group, generic=generic, show=show,
		people=_presenters("%s %s" % (short, longd)), sites=sites, dubbed=bool(re.search(r"μεταγλωττισμ[εέ]ν|dubbed|synchronisiert", low)), greek=greek_ctx, key=key, base_key=base_key,
		short=short[:300], desc=longd[:600], director=_director("%s %s" % (short, longd)))
	with _parse_lock:
		if len(_parse_cache) > 3000:
			_parse_cache.clear()
		_parse_cache[ck] = info
	return info

def convtext(text, fulldesc=""):  # backwards compatibility (old file names)
	return clean_title(text)[0].lower()

# ================================================================ NETWORK: IPv4 fallback
# Many receivers have an IPv6 address but no working IPv6 route: every connection then waits for the
# IPv6 addresses of the server to time out before trying IPv4 (80s for TMDB). GlamPosters threads use
# IPv4 only unless a quick test shows that IPv6 really works. Other plugins are not affected.
_net = {"ipv6": False, "tested": False}

def _install_ipv4_filter():
	try:
		import socket
		import urllib3.util.connection as u3c
		if getattr(u3c, "_glam_patched", False):
			return
		orig = u3c.allowed_gai_family
		def allowed_gai_family():
			if not _net["ipv6"] and threading.current_thread().name.startswith("Glam"):
				return socket.AF_INET
			return orig()
		u3c.allowed_gai_family = allowed_gai_family
		u3c._glam_patched = True
	except Exception as e:
		log("[NET] IPv4 filter not installed: %s" % e)

def test_ipv6():
	"""IPv6 is used only if a real connection succeeds within 2 seconds"""
	import socket
	ok = False
	try:
		for af, st, pr, cn, sa in socket.getaddrinfo("api.themoviedb.org", 443, socket.AF_INET6, socket.SOCK_STREAM)[:2]:
			sk = socket.socket(af, st, pr)
			sk.settimeout(2)
			try:
				sk.connect(sa)
				ok = True
				break
			except Exception:
				pass
			finally:
				sk.close()
	except Exception:
		pass
	_net.update(ipv6=ok, tested=True)
	return ok

_install_ipv4_filter()

# ================================================================ HTTP
_tls = threading.local()
_host_lock = threading.Lock()
_host_next = {}
_host_block = {}
_host_refused = {}
HOST_INTERVAL = {"www.bing.com": 1.0, "duckduckgo.com": 2.0, "html.duckduckgo.com": 2.0, "www.omdbapi.com": 0.3,
	"api.themoviedb.org": 0.05, "webservice.fanart.tv": 0.2, "www.greekdubdb.com": 0.8, "www.filmy.gr": 0.8,
	"el.wikipedia.org": 0.2, "en.wikipedia.org": 0.2, "api.app.ertflix.gr": 0.2, "www.antenna.gr": 0.4, "caching.graphql.imdb.com": 0.3, "www.imdb.com": 0.5, "m.imdb.com": 0.5, "www.skai.gr": 0.4,
	"www.star.gr": 0.4, "www.ishow.gr": 3.0, "tvsimera.gr": 0.5, "www.alphatv.gr": 0.4, "www.tvopen.gr": 0.4, "www.megatv.com": 0.4}

def _session():
	s = getattr(_tls, "s", None)
	if s is None:
		s = requests.Session()
		s.headers.update({"User-Agent": UA, "Accept-Language": "%s,%s;q=0.9,en;q=0.7" % (lng.replace("_", "-") if lng else "en-US", UI_LANG)})
		try:
			from requests.adapters import HTTPAdapter
			s.mount("https://", HTTPAdapter(pool_connections=8, pool_maxsize=8, max_retries=0))
			s.mount("http://", HTTPAdapter(pool_connections=4, pool_maxsize=4, max_retries=0))
		except Exception:
			pass
		_tls.s = s
	return s

def _throttle(host):
	with _host_lock:
		if _host_block.get(host, 0) > time.time():
			return False
		now = time.time()
		nxt = _host_next.get(host, 0)
		wait_s = max(0.0, nxt - now)
		_host_next[host] = max(now, nxt) + HOST_INTERVAL.get(host, 0.15)
	if wait_s:
		time.sleep(min(wait_s, 10))
	return True

def http_get(url, params=None, headers=None, as_json=False, method="GET", data=None, json_body=None, timeout=HTTP_TIMEOUT, stream=False):
	_heavy()
	if requests is None:
		return None
	host = urlparse(url).netloc
	if not _throttle(host):
		return None
	t0 = time.time()
	for verify in (True, False):
		try:
			r = _session().request(method, url, params=params, headers=headers, data=data, json=json_body,
				timeout=(CONNECT_TIMEOUT, timeout), verify=verify, stream=stream, allow_redirects=True)
			if (r.status_code in (403, 429, 503) or (r.status_code == 202 and "duckduckgo" in host)) and host in ("www.bing.com", "duckduckgo.com", "html.duckduckgo.com"):
				with _host_lock:
					_host_block[host] = time.time() + 1800
				log("[HTTP] %s blocked us (HTTP %d), paused for 30'" % (host, r.status_code))
				return None
			if r.status_code in (403, 429):
				# a site that refuses us: after a few refusals it is left alone for 30' (asking more only prolongs a ban)
				with _host_lock:
					n = [t for t in _host_refused.get(host, []) if time.time() - t < 300] + [time.time()]
					_host_refused[host] = n
					if len(n) >= 3:
						_host_block[host] = time.time() + 1800
						_host_refused[host] = []
				if len(n) >= 3:
					log("[HTTP] %s refuses us (HTTP %d): paused for 30'" % (host, r.status_code))
				else:
					log("[HTTP] %s -> %d" % (url[:160], r.status_code), 2)
				return None
			if r.status_code != 200:
				log("[HTTP] %s -> %d" % (url[:160], r.status_code), 2)
				return None
			if stream:
				return r
			return r.json() if as_json else r.text
		except requests.exceptions.SSLError:
			if verify:
				try:
					import urllib3
					urllib3.disable_warnings()
				except Exception:
					pass
				continue
			return None
		except Exception as e:
			log("[HTTP] %s : %s (%.1fs)" % (url[:120], e.__class__.__name__ + ": " + str(e)[:120], time.time() - t0))
			return None
		finally:
			if time.time() - t0 > 8:
				log("[HTTP] slow %.1fs %s" % (time.time() - t0, url[:120]))
	return None

def _meta(htmltxt, prop):
	for rx in (r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]*content=["\']([^"\']+)' % re.escape(prop),
			r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\']%s["\']' % re.escape(prop)):
		m = re.search(rx, htmltxt, re.I)
		if m:
			return html.unescape(m.group(1)).strip()
	return None

# ================================================================ CANDIDATES
_RE_WITH_HOST = re.compile(r"^(.{3,}?)\s+(?:[-–:]\s*)?(?:με|Με)\s+(?:τον|την|τη|τους|τις|το)\s+[Α-ΩΆ-Ώ][^\s]+(?:\s+[Α-ΩΆ-Ώ][^\s]+)?\s*$")

def title_variants(titles):
	"""'Εικόνες με τον Τάσο Δούση' is also 'Εικόνες'"""
	out = [t for t in titles if t]
	for t in list(out):
		m = _RE_WITH_HOST.match(t.strip())
		if m and m.group(1) not in out:
			out.append(m.group(1))
	return out

def cand(source, typ, url, titles, year=None, kind=None, origin=None, lang=None, w=None, h=None, votes=0, rank=0, bonus=0.0, web=False):
	return {"source": source, "type": typ, "url": url, "titles": title_variants(titles), "year": str(year)[:4] if year else None,
		"kind": kind, "origin": origin or [], "lang": lang, "w": w, "h": h, "votes": votes or 0, "rank": rank, "bonus": bonus, "web": web, "tt": None, "genres": None, "networks": None, "last": None}

def _lang_of(code):
	if code in (None, "", "00", "xx", "null", "zxx"):
		return "none"
	code = str(code).lower()
	for k, v in LANG3.items():
		if code == v:
			return k
	return code[:2]

def title_match(info, c):
	qs = tuple(info["queries"])
	if c["web"] or c["source"] == "channel":
		return max([containment(q, " ".join(c["titles"])) for q in qs] or [0])
	return max([similarity(q, ct) for q in qs for ct in c["titles"]] or [0])

@lru_cache(maxsize=4096)
def _mentions_cached(text, group, strong):
	words = (CHANNEL_STRONG if strong else CHANNEL_WORDS).get(group) or ((group,) if not strong else ())
	t = strip_accents(text.lower())
	for w in words:
		w = strip_accents(w.lower())
		if "." in w:
			if w in t:
				return True
		elif re.search(r"(?<![^\W_])" + re.escape(w) + r"(?:tv|gr|news|hd|channel)?(?![^\W_])", t):
			return True
	return False

def _mentions(text, group, strong=False):
	return _mentions_cached(text[:2000], group, strong)

_FNAME_COMMON = set("""alphatv alpha star startv megatv mega skai skaitv opentv tvopen open antenna ant1 ertflix ert channel tv gr com
	series serie seires show shows ekpompi ekpompes cover vertical horizontal horozontal portrait landscape poster posters image images img photo
	new final temp test carousel hero header banner main large original scaled featured thumb thumbnail web site fb og share social hp wide
	programmes programme program minisite news season seasons epeisodio episode official promo key art keyart jpg jpeg png webp the and kai""".split())

def _coarse(s):
	"""very coarse consonant skeleton: Greek titles vs. URL slugs written in any greeklish ('Νύχτα Αποκαλύψεων' ~ 'nyxtaapokalypseon')"""
	s = re.sub(r"(?i)c(?=[ei])", "ts", s)  # Italian "ce"/"ci" in slugs: "dolce" ~ "Ντόλτσε"
	s = _lat_skeleton(s).replace(" ", "")
	s = re.sub(r"(?<=[ae])[vu](?=[^aeiou]|$)", "", s)  # αυ/ευ: "mavra" ~ "maura"
	for a, b in (("ks", "x"), ("x", "h"), ("mp", "b"), ("nt", "d"), ("gk", "g"), ("ng", "g"), ("v", "b"), ("ps", "ps"), ("ts", "c"), ("tz", "c")):
		s = s.replace(a, b)  # "ts"/"tz": "Ντόλτσε Βίτα" ~ "dolce_vita"
	s = re.sub(r"[aeiou\W_]", "", s)
	return re.sub(r"(.)\1+", r"\1", s)

def _fname_words(url):
	f = unquote(urlparse(url).path.split("/")[-1])
	f = re.sub(r"\.[a-z0-9]{2,4}$", "", f, flags=re.I)
	f = re.sub(r"\d+[xX]\d+|\b[0-9a-f]{8,}\b|\d+", " ", f)
	words = [w for w in re.split(r"[\W_]+", f.lower()) if len(w) > 2 and w not in _FNAME_COMMON]
	return words

def _fname_conflict(info, url):
	"""True when the file name clearly names ANOTHER programme"""
	fn = unquote(urlparse(url).path.split("/")[-1])
	if re.match(r"(?i)poster[_-]", fn) and _fname_words(url):
		# "Poster_<programme>_850X1090" (MEGA): the name IS the programme, even when short ("Poster_KOM")
		return not _fname_named(info, url)
	if info["generic"]:
		return False  # news pages: pictures of the presenters
	words = _fname_words(url)
	if not words or not any(len(w) >= 4 for w in words):
		return False  # hashed / meaningless name: cannot tell
	f = _coarse(" ".join(words))
	fws = [_coarse(w) for w in words]
	def fits(cq):
		# cq: coarse form of the title (or of one of its words) against every word of the file name;
		# a short title must be (almost) a whole word: "chase" ~ "theChase", but not inside "NaMeProsexeis"
		for cf in fws + [f]:
			if not cf:
				continue
			if cf == cq:
				return True
			if len(cq) >= 4 and cq in cf:
				return True
			if len(cf) >= 4 and cf in cq:
				return True
			if len(cq) >= 2 and (cf.endswith(cq) or cf.startswith(cq)) and len(cf) <= len(cq) + 2:
				return True
		return False
	for q in info["queries"][:3] + ([info["original"]] if info.get("original") else []):
		qw = [w for w in _tokens(norm(q)) if w not in _STOP]
		cq = _coarse(" ".join(qw))
		if len(cq) < 2:
			return False
		if fits(cq):
			return False
		ini = "".join(greeklish_plain(w)[:1] for w in norm(q).split())
		if len(ini) >= 3 and any(w == ini or w.startswith(ini) for w in words):
			return False  # "tvog_landscape" = "The Voice of Greece"
		for w in qw:
			cw = _coarse(w)
			if len(w) > 3 and len(cw) >= 3 and fits(cw):
				return False
	if info["people"] and _mentions_person(" ".join(words), info["people"]):
		return False
	return True

def score(info, c):
	"""Scoring of one candidate image for one event. ~0..1 (higher is better), None = rejected.
	Every rule has a name: c["_why"] keeps the rules that changed the score (or the one that rejected it),
	shown by the CLI and the debug log."""
	why = []
	c["_why"] = why
	def reject(rule):
		why.append(rule)
		return None
	if c["source"] in ("channel", "bing", "ddg") and _RE_SITE_GENERIC.search(c["url"]):
		return reject("x:site-generic")  # the generic share picture / logo / badge of a site
	if "/missing/" in c["url"] or "/placeholder" in c["url"]:
		return reject("x:placeholder")  # TheTVDB "missing" placeholder
	api = not c["web"] and c["source"] not in ("channel", "ertflix", "greekdubdb", "filmy", "ishow", "tvsimera")
	if info["generic"] and api:
		return reject("x:news-not-in-databases")  # news / weather of a channel: never a film or a series of a database
	if c["source"] == "channel" and _fname_conflict(info, c["url"]):
		return reject("x:other-programme-in-file-name")  # "Tracker" on the page of "Οικογενειακές Ιστορίες"
	if "_t" not in c:
		c["_t"] = title_match(info, c)
	t = c["_t"]
	if c["web"] or c["source"] == "channel":
		if t < 0.75:
			return reject("x:title %.2f" % t)
		s = (0.55 if c["source"] == "channel" else 0.50) * t
	else:
		if t < 0.62:
			return reject("x:title %.2f" % t)
		s = 0.55 * t
	def add(rule, v):
		if v:
			why.append("%s %+.2f" % (rule, v))
		return v
	# year
	if info["year"] and c["year"]:
		try:
			d = abs(int(info["year"]) - int(c["year"]))
		except Exception:
			d = None
		if d is not None:
			if info["kind"] == "movie":
				s += add("year", 0.13 if d == 0 else 0.07 if d == 1 else -0.06 if d > 3 else 0)
			else:
				s += add("year", 0.05 if d == 0 else 0)
	# type
	if info["kind"] and c["kind"]:
		s += add("kind", 0.05 if info["kind"] == c["kind"] else (-(0.18 if info["local"] else 0.10) if info["kind_strong"] else -0.03))
	# web results of local / generic programmes must belong to the right channel (and presenter)
	if (c["web"] or c["source"] == "channel") and (info["local"] or info["generic"]):
		txt = " ".join(c["titles"] + [c["url"]])
		mine = bool(info["group"]) and (c["source"] == "channel" or _mentions(txt, info["group"]))
		person = _mentions_person(txt, info["people"])
		other = bool(info["group"]) and any(_mentions(txt, g, True) for g in CHANNEL_STRONG if g != info["group"] and CHANNEL_STRONG[g] != CHANNEL_STRONG.get(info["group"]))
		if c["web"]:
			if other and not mine:
				return reject("x:other-channel")
			if info["generic"] and not mine:
				return reject("x:news-of-another-channel")
			distinctive = len([w for w in _tokens(norm(info["title"])) if len(w) > 3]) >= 3
			if not (mine or person or distinctive):
				return reject("x:common-title-unconfirmed")  # "For You", "5x5": names neither the channel nor the presenter
			if mine:
				s += add("channel-named", 0.08)
		if person:
			s += add("presenter-named", 0.08)
		# recent artwork is preferred for running shows ("5x5" with its current presenter)
		ys = [int(y) for y in re.findall(r"/(20\d\d)(?:/|-\d\d/)", c["url"])]
		if ys:
			age = time.localtime().tm_year - max(ys)
			s += add("recent-upload", 0.05 if age <= 1 else 0.0 if age <= 3 else -0.06)
	# a talk / news / game show is not a sitcom or a drama with the same name ("Αταίριαστοι" of SKAI vs the old MEGA series)
	g = c.get("genres")
	if g and info["show"]:
		nonfiction = {10767, 10763, 10764, 99, 10762}  # talk, news, reality, documentary, kids
		fiction = {35, 18, 80, 9648, 10765, 10759, 10766, 37, 10768}
		if not (set(g) & nonfiction) and set(g) & fiction:
			return reject("x:fiction-for-a-show")
	# a running local show and an old database entry far from the year of the event
	if api and info["local"] and info["show"] and info["year"] and c["year"]:
		try:
			if int(info["year"]) - int(c["year"]) > 4:
				s += add("old-entry", -0.12)
		except Exception:
			pass
	# the network of a database entry: the old ANT1 "Τροχός της Τύχης" is not the one of STAR
	net_ok = False
	nets = c.get("networks")
	if api and nets and info["local"] and info["group"]:
		if any(_mentions(n, info["group"]) for n in nets):
			net_ok = True
			s += add("same-network", 0.06)
		else:
			s += add("other-network", -0.15)
	if api and info["local"] and info["show"] and info["people"] and c["year"] and not info["year"]:
		try:
			if time.localtime().tm_year - int(c["year"]) > 6:
				s += add("old-presenter-era", -0.08)  # "5x5" of 2016 with another presenter
		except Exception:
			pass
	if api and info["local"] and info["show"] and c.get("last"):
		try:
			if time.localtime().tm_year - int(c["last"]) > 2:
				s += add("ended-long-ago", -0.10)  # an old version of a running show
		except Exception:
			pass
	if info["local"] and api:
		distinctive = len([w for w in _tokens(norm(info["title"])) if len(w) > 3]) >= 3
		if not distinctive and "GR" not in c["origin"]:
			return reject("x:foreign-same-name")  # "For You", "5x5": a foreign (or unknown) programme with the same common name
		if info["show"]:
			# local talk/game/news shows: databases are often outdated (old presenter...)
			s += add("database-for-a-show", -(0.12 if info["people"] else 0.08) * (0.5 if net_ok or (not nets and "GR" in c["origin"]) else 1.0))
	# Wikipedia: the infobox picture of an old local series is its official poster / DVD cover
	wiki_cover = c["source"] == "wikipedia" and info["local"] and not info["show"] and "GR" in c["origin"] and t >= 0.9 and not (info["kind"] and c["kind"] and info["kind"] != c["kind"])
	if wiki_cover:
		s += add("wikipedia-cover", 0.20)
	if info["show"] and info["local"] and c["source"] in ("channel", "ertflix"):
		s += add("channel-for-a-show", 0.10)
	if c.get("dir") and not c.get("crop"):
		# found through the channel's own directory: the official artwork of this very programme
		s += add("channel-directory", 0.15 if info["generic"] else 0.12)
		if _fname_named(info, c["url"]):
			s += add("file-names-programme", 0.06)  # "Poster_Livenews" rather than the other posters of the page
		elif info["generic"] and c["type"] == "poster" and _fname_words(c["url"]) and not _mentions_person(" ".join(_fname_words(c["url"])), info["people"]):
			s += add("news-page-other-poster", -0.12)  # "Poster_megastories" on the page of "Live News"
	# origin / local productions (Greek "Cash or Trash", "The Chase" ...)
	if info["local"]:
		if c["origin"]:
			s += add("origin", 0.12 if "GR" in c["origin"] else -0.22)
		if c["source"] in ("channel", "greekdubdb", "filmy", "tvsimera"):
			s += add("local-source", 0.10)
		elif c["source"] == "ishow":
			s += add("local-source", 0.04)  # its "poster" is sometimes a photo of the programme
		elif c["source"] == "ertflix":
			s += add("local-source", 0.12)
	elif info["countries"] and c["origin"]:
		s += add("origin", 0.05 if set(info["countries"]) & set(c["origin"]) else -0.03)
	# language of the artwork
	lang = c["lang"]
	if info.get("dubbed") and c["type"] == "poster" and lang == UI_LANG:
		s += add("dubbed-ui-language", 0.10)  # the poster in the language of the menus ("Oddbods" of STAR)
	if lang:
		if c["type"] == "poster":
			s += add("language", 0.12 if lang == UI_LANG else 0.05 if lang == "en" else 0.02 if lang == "none" else -0.04)
		else:
			s += add("language", 0.12 if lang == "none" else 0.04 if lang == UI_LANG else 0.01 if lang == "en" else -0.05)
	# geometry
	if c["w"] and c["h"]:
		try:
			ratio = float(c["w"]) / float(c["h"])
			target = 2.0 / 3.0 if c["type"] == "poster" else 16.0 / 9.0
			dev = abs(ratio - target) / target
			if dev > 0.45:
				return reject("x:shape")
			s += add("shape", -min(0.15, dev * 0.35))
			minw = 300 if c["type"] == "poster" else 900
			if int(c["w"]) < minw:
				s += add("small", -0.08)
		except Exception:
			pass
	if re.search(r"snapshot|screenshot|screencap|frame[-_]?\d|still\d|_eps?_\d|_e\d{2,3}_|\bep\d", c["url"], re.I):
		s += add("episode-frame", -0.08)  # a frame of an episode, not artwork
	s += add("votes", min(0.03, float(c["votes"]) * 0.003))
	s += add("rank", -0.02 * c["rank"])
	s += add("source-bonus", c["bonus"])
	w = SOURCE_WEIGHT.get(c["source"], 0.6)
	if wiki_cover:
		w = 1.0
	if c["web"] and info["local"] and info["people"] and _mentions_person(" ".join(c["titles"] + [c["url"]]), info["people"]):
		w = max(w, 0.90)  # title + presenter confirmed
	why.append("title %.2f x weight %.2f" % (t, w))
	return round(s * w, 4)


# ================================================================ SMART SELECTION: art tiers
# The kind of picture decides first, the score only decides among pictures of the same kind:
#   posters   0 = official key art (with the title / logo of the programme)
#             1 = a tall picture of uncertain content (may be a photo of the actors)
#             2 = a cut of an official wide picture       3 = a cut of any other wide picture
#             4 = web image search
#   backdrops 0 = official artwork (databases, the channel itself)   1 = other pictures of the channel / encyclopaedias
#             4 = web image search
TIER_NAMES = {0: "A", 1: "B", 2: "C", 3: "C2", 4: "D"}
REPLACE_SAME_TIER = 0.10     # inside the same tier, a stored picture is replaced only by a clearly better one
_RE_KEYART = re.compile(r"(?i)(?:^|[/_-])poster[_-]|cover-vertical|with_logo|[-_]logo\b|960x1440|new_programmes|_vertical|_poster\.|_portrait")

def _is_official(c):
	return bool(c.get("dir") or c.get("official") or c["source"] == "ertflix")

DB_POSTER_SOURCES = ("tmdb", "tvdb", "fanart", "tvmaze", "imdb", "omdb")

def art_tier(info, c):
	src = c["source"]
	if c["type"] == "poster":
		if c.get("crop"):
			return 2 if (_is_official(c) or src in ("tmdb", "tvdb", "fanart", "tvmaze")) else 3
		if c["web"]:
			return 4
		if src in ("tmdb", "tvdb", "fanart", "tvmaze", "greekdubdb", "filmy", "impawards"):
			return 0
		if src == "ertflix":
			return 0
		if src == "tvsimera":
			# a TV guide: its picture is found by the title alone and can be of another programme with the same name
			# ("Φιλοδοξίες" of MEGA): one tier below the databases and the channels
			return 1
		if src in ("imdb", "omdb"):
			return 0 if c.get("kind") == "movie" or info["kind"] == "movie" else 1
		if src == "wikipedia":
			# the infobox picture of an old Greek series is its official poster / DVD cover
			return 0 if info["local"] and not info["show"] and "GR" in c["origin"] and c.get("_t", 0) >= 0.9 else 1
		if src == "channel":
			fn = unquote(urlparse(c["url"]).path.split("/")[-1])
			if _RE_KEYART.search(fn) and (_is_official(c) or not _fname_conflict(info, c["url"])):
				return 0
			return 3 if info["generic"] else 1  # news: a tall photo is a presenter, the cut of the official picture is better
		return 1  # ishow and others
	# backdrops
	if c["web"]:
		return 4
	if src in ("tmdb", "tvdb", "fanart", "tvmaze", "ertflix") or _is_official(c):
		return 0
	return 1

def rank_candidates(info, cands, typ):
	"""[(tier, score, cand)] best first, rejected ones left out"""
	ranked = []
	seen = set()
	for c in cands:
		if c["type"] != typ or not c["url"] or c["url"] in seen:
			continue
		memo = c.get("_sc")
		if memo is not None and memo[0] == info["key"]:
			s = memo[1]
		else:
			s = score(info, c)
			c["_sc"] = (info["key"], s)
		if s is None:
			continue
		if s < (MIN_SCORE_WEB if c["web"] else MIN_SCORE):
			continue
		seen.add(c["url"])
		ranked.append((art_tier(info, c), s, c))
	if typ == "poster" and info["local"] and info["kind"] != "movie" and any(
			t == 0 and not c.get("crop") and (c["source"] == "channel" or _is_official(c)) for t, s, c in ranked):
		# a local series / show whose own channel has key art (logo, current season): that comes first.
		# Database posters of local programmes are often uploaded by users or of an older season
		# ("Ντόλτσε Βίτα", "Μυστικά της Εδέμ"): one tier lower, so the choice no longer swings between the two.
		ranked = [(1 if t == 0 and c["source"] in DB_POSTER_SOURCES else t, s, c) for t, s, c in ranked]
	ranked.sort(key=lambda x: (x[0], -x[1]))
	return ranked

RATING_MIN_VOTES = 5

def pick_rating(info, cands):
	"""[rating 0-10, votes] of the programme, from the database entry that matches it best (None: unknown)"""
	best = None
	for c in cands:
		r = c.get("rating")
		if not r or r[0] <= 0 or r[1] < RATING_MIN_VOTES or c.get("crop"):
			continue
		s = score(info, c)
		if s is None or s < MIN_SCORE:
			continue
		k = (round(s, 2), r[1])
		if best is None or k > best[0]:
			best = (k, r, "IMDb" if c["source"] in ("omdb", "imdb") else c["source"].upper())
	return [round(best[1][0], 1), best[1][1], best[2]] if best else None

def better_than_stored(new, cur_tier, cur_s, cur_valid):
	"""True when the new (tier, score) should replace the stored picture"""
	t, s = new[0], new[1]
	if not cur_valid:
		return True
	if t < cur_tier:
		return True
	if t == cur_tier and s >= cur_s + REPLACE_SAME_TIER:
		return True
	return False

# ================================================================ SOURCES
# every source receives the parsed event and returns a list of candidates (posters and backdrops)

def _tmdb_lang():
	return "%s-%s" % (UI_LANG, UI_REGION) if UI_REGION else UI_LANG

def _tmdb(path, params):
	"""TMDB request with the v4 read access token (header) or the v3 api key (parameter)"""
	params = dict(params)
	if tmdb_token:
		return http_get("https://api.themoviedb.org/3" + path, params=params, headers={"Authorization": "Bearer " + tmdb_token}, as_json=True)
	params["api_key"] = tmdb_api
	return http_get("https://api.themoviedb.org/3" + path, params=params, as_json=True)

def _int_year(r):
	try:
		return int((r.get("release_date") or r.get("first_air_date") or "0")[:4] or 0)
	except (TypeError, ValueError):
		return 0

def _tmdb_by_director(name, year):
	"""[(media type, id, result)] films directed by <name> in <year> (+-1)"""
	out = []
	js = _tmdb("/search/person", {"query": name, "include_adult": "false"})
	for p in ((js or {}).get("results") or [])[:2]:
		if similarity(name, p.get("name") or "") < 0.85:
			continue
		cr = _tmdb("/person/%d/movie_credits" % p["id"], {"language": _tmdb_lang()}) or {}
		for c in cr.get("crew") or []:
			if c.get("job") == "Director" and abs(_int_year(c) - year) <= 1 and c.get("id"):
				out.append(("movie", c["id"], c))
		if out:
			break
	return out[:2]

def src_tmdb(info):
	out = []
	if not info["kind_strong"]:
		kinds = ["multi"]
	else:
		kinds = ["movie"] if info["kind"] == "movie" else ["tv"]
	ents = {}
	for q in info["queries"][:4]:
		for k in kinds:
			js = _tmdb("/search/%s" % k, {"query": q, "language": _tmdb_lang(), "include_adult": "false"})
			for i, r in enumerate((js or {}).get("results", [])[:8]):
				mt = r.get("media_type") or k
				if mt not in ("movie", "tv"):
					continue
				titles = title_variants([r.get("title"), r.get("name"), r.get("original_title"), r.get("original_name")])
				sim = max([similarity(x, t) for x in info["queries"] for t in titles if t] or [0])
				verify = False
				y = (r.get("release_date") or r.get("first_air_date") or "")[:4]
				if sim < 0.62:
					# TMDB also finds a programme by its title in a third language ("Klub rváčů" of a Czech channel
					# = "Fight Club"), but returns the title in the menu language: its first results (and those of the
					# year of the EPG) are checked against all its translations below
					if (i > 1 and not (info["year"] and y == info["year"])) or _is_greek_text(q) or q != info["queries"][0]:
						continue  # only for the whole title: "Kékek" (from "Kékek: Az OTP Bank-Pick Szeged...") is not "Women in Blue"
					verify, sim = True, 0.55
				e = 0.6 * sim + min(0.1, (r.get("popularity") or 0) / 500.0)
				if info["year"] and y == info["year"]:
					e += 0.2
				if info["local"] and ("GR" in (r.get("origin_country") or []) or r.get("original_language") == "el"):
					e += 0.25
				key = (mt, r["id"])
				if e > ents.get(key, (0,))[0]:
					ents[key] = (e, r, verify, False)
	if info.get("director") and info["year"] and not _is_greek_text(info["queries"][0]) and not any(
			abs(_int_year(r) - int(info["year"])) <= 1 for e, r, v, d in ents.values() if not v):
		# a foreign title that TMDB does not know in this language ("Pánská jízda" = "The Groomsmen"): the film of the
		# director of the EPG from that year
		for mt, tid, r in _tmdb_by_director(info["director"], int(info["year"])):
			ents[(mt, tid)] = (0.9, r, False, True)
	best = sorted(ents.items(), key=lambda x: -x[1][0])[:3]
	langs = ",".join(dict.fromkeys([UI_LANG, "en", "null"]))
	for rank, ((mt, tid), (e, r, verify, by_director)) in enumerate(best):
		d = _tmdb("/%s/%d" % (mt, tid), {"language": _tmdb_lang(),
			"append_to_response": "images,external_ids,alternative_titles,translations", "include_image_language": langs})
		if not d:
			continue
		titles = [d.get("title"), d.get("name"), d.get("original_title"), d.get("original_name")]
		for at in ((d.get("alternative_titles") or {}).get("titles") or (d.get("alternative_titles") or {}).get("results") or [])[:15]:
			titles.append(at.get("title"))
		for tr in ((d.get("translations") or {}).get("translations") or []):
			dd = tr.get("data") or {}
			for tt in (dd.get("title"), dd.get("name")):
				# the menu language and English always; another language when it is the title of the EPG
				if tt and (tr.get("iso_639_1") in (UI_LANG, "en") or similarity(info["queries"][0], tt) >= 0.8):
					titles.append(tt)
		if verify and max([similarity(info["queries"][0], t) for t in title_variants(titles) if t] or [0]) < 0.8:
			continue  # not this programme
		if by_director:
			titles.append(info["queries"][0])  # director + year of the EPG: this is the film, under its local title
		y = (d.get("release_date") or d.get("first_air_date") or "")[:4]
		origin = list(d.get("origin_country") or []) + [c.get("iso_3166_1") for c in (d.get("production_countries") or [])]
		if d.get("original_language") == "el" and "GR" not in origin:
			origin.append("GR")
		kind = "movie" if mt == "movie" else "tv"
		genres = [g.get("id") for g in (d.get("genres") or [])]
		networks = [n.get("name") for n in (d.get("networks") or []) if n.get("name")]
		last = (d.get("last_air_date") or "")[:4] if not d.get("in_production") else str(time.localtime().tm_year)
		n0 = len(out)
		imgs = d.get("images") or {}
		for p in (imgs.get("posters") or [])[:12]:
			out.append(cand("tmdb", "poster", "https://image.tmdb.org/t/p/w780" + p["file_path"], titles, y, kind, origin,
				_lang_of(p.get("iso_639_1")), p.get("width"), p.get("height"), p.get("vote_count"), rank))
		for b in (imgs.get("backdrops") or [])[:12]:
			out.append(cand("tmdb", "backdrop", "https://image.tmdb.org/t/p/w1280" + b["file_path"], titles, y, kind, origin,
				_lang_of(b.get("iso_639_1")), b.get("width"), b.get("height"), b.get("vote_count"), rank))
		if not imgs.get("posters") and d.get("poster_path"):
			out.append(cand("tmdb", "poster", "https://image.tmdb.org/t/p/w780" + d["poster_path"], titles, y, kind, origin, None, rank=rank))
		if not imgs.get("backdrops") and d.get("backdrop_path"):
			out.append(cand("tmdb", "backdrop", "https://image.tmdb.org/t/p/w1280" + d["backdrop_path"], titles, y, kind, origin, None, rank=rank))
		rating = (float(d.get("vote_average") or 0), int(d.get("vote_count") or 0))
		for c in out[n0:]:
			c["genres"] = genres
			c["networks"] = networks
			c["last"] = last
			c["rating"] = rating
		# fanart.tv with the ids found by TMDB
		ext = d.get("external_ids") or {}
		try:
			out += _fanart(mt, tid, ext.get("tvdb_id"), titles, y, kind, origin, rank)
		except Exception as ex:
			log("[fanart] %s" % ex, 2)
	return out

def _fanart(mt, tmdb_id, tvdb_id, titles, y, kind, origin, rank):
	out = []
	if mt == "movie":
		js = http_get("https://webservice.fanart.tv/v3/movies/%s" % tmdb_id, params={"api_key": fanart_api}, as_json=True)
		pk, bk = ("movieposter",), ("moviebackground",)
	elif tvdb_id:
		js = http_get("https://webservice.fanart.tv/v3/tv/%s" % tvdb_id, params={"api_key": fanart_api}, as_json=True)
		pk, bk = ("tvposter",), ("showbackground",)
	else:
		return out
	if not js:
		return out
	for k in pk:
		for it in (js.get(k) or [])[:10]:
			out.append(cand("fanart", "poster", it.get("url"), titles, y, kind, origin, _lang_of(it.get("lang")), 1000, 1426, int(it.get("likes") or 0), rank))
	for k in bk:
		for it in (js.get(k) or [])[:10]:
			out.append(cand("fanart", "backdrop", it.get("url"), titles, y, kind, origin, _lang_of(it.get("lang")), 1920, 1080, int(it.get("likes") or 0), rank))
	return out

_tvdb_state = {"token": None, "until": 0, "dead_until": 0}
_tvdb_lock = threading.Lock()

def _tvdb_token():
	with _tvdb_lock:
		now = time.time()
		if _tvdb_state["token"] and now < _tvdb_state["until"]:
			return _tvdb_state["token"]
		if now < _tvdb_state["dead_until"] or not tvdb_api:
			return None  # no personal key in GlamPosters.conf: TheTVDB is skipped
		body = {"apikey": tvdb_api}
		if tvdb_pin:
			body["pin"] = tvdb_pin
		js = http_get("https://api4.thetvdb.com/v4/login", method="POST", json_body=body, as_json=True)
		tok = ((js or {}).get("data") or {}).get("token")
		if tok:
			_tvdb_state.update(token=tok, until=now + 20 * 86400)
			return tok
		_tvdb_state["dead_until"] = now + 6 * 3600
		log("[tvdb] login failed: the key is not a valid TheTVDB v4 key (source paused for 6h)")
		return None

def src_tvdb(info):
	tok = _tvdb_token()
	if not tok:
		return []
	hd = {"Authorization": "Bearer %s" % tok}
	out = []
	typ = "movie" if info["kind"] == "movie" else "series"
	seen = set()
	for q in info["queries"][:3]:
		js = http_get("https://api4.thetvdb.com/v4/search", params={"query": q, "type": typ, "limit": 6}, headers=hd, as_json=True)
		for rank, r in enumerate(((js or {}).get("data") or [])[:5]):
			tid = r.get("tvdb_id") or r.get("id")
			if not tid or tid in seen:
				continue
			titles = [r.get("name"), r.get("title")] + list((r.get("translations") or {}).values()) + list(r.get("aliases") or [])
			if max([similarity(x, t) for x in info["queries"] for t in titles if t] or [0]) < 0.62:
				continue
			seen.add(tid)
			y = r.get("year")
			c = r.get("country")
			origin = ["GR"] if c in ("grc", "gr") else ([c.upper()[:2]] if c else [])
			kind = "movie" if typ == "movie" else "tv"
			if r.get("image_url"):
				out.append(cand("tvdb", "poster", r["image_url"], titles, y, kind, origin, None, rank=rank))
			path = "movies/%s/extended" % tid if typ == "movie" else "series/%s/artworks" % tid
			a = http_get("https://api4.thetvdb.com/v4/" + path, headers=hd, as_json=True)
			arts = ((a or {}).get("data") or {}).get("artworks") or []
			for art in arts[:60]:
				t = art.get("type")
				lang = _lang_of(art.get("language"))
				if lang not in (UI_LANG, "en", "none"):
					continue
				if t in (2, 14):
					out.append(cand("tvdb", "poster", art.get("image"), titles, y, kind, origin, lang, art.get("width"), art.get("height"), (art.get("score") or 0) / 10000.0, rank))
				elif t in (3, 15):
					out.append(cand("tvdb", "backdrop", art.get("image"), titles, y, kind, origin, lang, art.get("width"), art.get("height"), (art.get("score") or 0) / 10000.0, rank))
			if len(seen) >= 2:
				break
	return [c for c in out if c["url"]]

def src_tvmaze(info):
	if info["kind"] == "movie":
		return []
	out = []
	seen = set()
	for q in info["queries"][:3]:
		js = http_get("https://api.tvmaze.com/search/shows", params={"q": q}, as_json=True)
		for rank, r in enumerate((js or [])[:4]):
			sh = r.get("show") or {}
			if not sh.get("id") or sh["id"] in seen:
				continue
			titles = [sh.get("name")]
			if similarity(q, sh.get("name") or "") < 0.62:
				continue
			seen.add(sh["id"])
			y = (sh.get("premiered") or "")[:4]
			net = (sh.get("network") or sh.get("webChannel") or {}) or {}
			cc = ((net.get("country") or {}) or {}).get("code")
			origin = [cc] if cc else []
			lang = "el" if sh.get("language") == "Greek" else "en" if sh.get("language") == "English" else None
			imgs = http_get("https://api.tvmaze.com/shows/%d/images" % sh["id"], as_json=True) or []
			for im in imgs[:30]:
				res = ((im.get("resolutions") or {}).get("original") or {})
				if not res.get("url"):
					continue
				if im.get("type") == "poster":
					out.append(cand("tvmaze", "poster", res["url"], titles, y, "tv", origin, lang, res.get("width"), res.get("height"), 3 if im.get("main") else 0, rank))
				elif im.get("type") == "background":
					out.append(cand("tvmaze", "backdrop", res["url"], titles, y, "tv", origin, "none", res.get("width"), res.get("height"), 3 if im.get("main") else 0, rank))
			if not imgs and (sh.get("image") or {}).get("original"):
				out.append(cand("tvmaze", "poster", sh["image"]["original"], titles, y, "tv", origin, lang, rank=rank))
	return out

def src_omdb(info):
	out = []
	typ = "movie" if info["kind"] == "movie" else "series" if info["kind"] == "tv" else None
	for q in [x for x in info["queries"] if not _is_greek_text(x)][:2]:
		p = {"apikey": omdb_api, "t": q}
		if typ:
			p["type"] = typ
		if info["year"] and info["kind"] == "movie":
			p["y"] = info["year"]
		js = http_get("https://www.omdbapi.com/", params=p, as_json=True)
		if js and js.get("Response") == "True" and js.get("Poster", "N/A").startswith("http"):
			url = re.sub(r"_SX\d+(?=\.jpg)", "_SX1000", js["Poster"])
			c = cand("omdb", "poster", url, [js.get("Title")], (js.get("Year") or "")[:4],
				"movie" if js.get("Type") == "movie" else "tv", [], None)
			try:
				c["rating"] = (float(js.get("imdbRating")), int((js.get("imdbVotes") or "0").replace(",", "")))  # IMDb rating
			except (TypeError, ValueError):
				pass
			out.append(c)
	return out

def src_imdb(info):
	out = []
	qs = list(info["queries"][:3])
	gl = set()
	for q in info["queries"][:2]:
		if _is_greek_text(q):
			gl.add(greeklish_plain(q))  # IMDb lists many Greek productions in greeklish
			qs.append(greeklish_plain(q))
	for q in list(dict.fromkeys(qs))[:4]:
		qq = norm(q)
		if not qq:
			continue
		first = qq[0] if qq[0].isalnum() and qq[0].isascii() else "x"
		js = http_get("https://v3.sg.media-imdb.com/suggestion/%s/%s.json" % (first, quote(qq)), as_json=True)
		for rank, d in enumerate(((js or {}).get("d") or [])[:6]):
			im = d.get("i") or {}
			if not im.get("imageUrl") or not str(d.get("id", "")).startswith("tt"):
				continue
			qid = d.get("qid") or ""
			kind = "movie" if qid in ("movie", "tvMovie", "video") else "tv" if qid.startswith("tv") else None
			url = re.sub(r"\._V1_.*?\.jpg$", "._V1_UX700_.jpg", im["imageUrl"])
			if _RE_SITE_GENERIC.search(url):
				continue
			# found with the greeklish form of a Greek title: a Greek production ("Constantinou kai Elenis")
			gr = ["GR"] if q in gl and similarity(info["title"], d.get("l") or "") >= 0.8 else []
			if not gr and info["people"] and _mentions_person(d.get("s") or "", info["people"]):
				gr = ["GR"]  # the presenter of the description is in the IMDb cast
			c = cand("imdb", "poster", url, [d.get("l")], d.get("y"), kind, gr, None, im.get("width"), im.get("height"), rank=rank)
			c["tt"] = d["id"]
			out.append(c)
	# Greek programmes: the suggestions have no country -> ask IMDb for the country of the best matches
	if info["local"]:
		asked = {}
		for c in out:
			if c["origin"] or c["tt"] in asked and asked[c["tt"]] is None:
				continue
			if c["tt"] not in asked:
				if len(asked) >= 2 or max(similarity(q, c["titles"][0] or "") for q in info["queries"][:2]) < 0.85:
					continue
				asked[c["tt"]] = _imdb_countries(c["tt"])
			c["origin"] = asked[c["tt"]] or []
	return out

_imdb_cc = {}

def _imdb_countries(tt):
	"""countries of origin of an IMDb title (IMDb GraphQL, cached)"""
	if tt in _imdb_cc:
		return _imdb_cc[tt]
	cc = None
	why = []
	js = http_get("https://caching.graphql.imdb.com/", method="POST",
		headers={"Content-Type": "application/json", "Origin": "https://www.imdb.com", "Referer": "https://www.imdb.com/",
			"x-imdb-client-name": "imdb-web-next-localized", "Accept": "application/json"},
		json_body={"query": "query($id: ID!){ title(id: $id){ countriesOfOrigin{ countries{ id } } } }", "variables": {"id": tt}}, as_json=True)
	try:
		cc = [x["id"] for x in js["data"]["title"]["countriesOfOrigin"]["countries"]]
	except Exception:
		why.append("graphql: %s" % (str(js)[:80] if js else "no answer"))
	if cc is None:
		# the title page: "Country of origin" links are ...?country_of_origin=GR
		for page in ("https://www.imdb.com/title/%s/" % tt, "https://m.imdb.com/title/%s/" % tt):
			txt = http_get(page, headers={"Accept": "text/html", "Accept-Language": "en-US,en;q=0.9"})
			if not txt:
				why.append("%s: no answer" % page.split("/")[2])
				continue
			found = re.findall(r"country_of_origin=([A-Za-z]{2})", txt)
			if not found:
				m = re.search(r'"countriesOfOrigin"\s*:\s*\{\s*"countries"\s*:\s*\[(.*?)\]', txt, re.S)
				if m:
					found = re.findall(r'"id"\s*:\s*"([A-Z]{2})"', m.group(1))
			if found:
				cc = list(dict.fromkeys(x.upper() for x in found))
				break
			why.append("%s: %d bytes, no country" % (page.split("/")[2], len(txt)))
	if cc is None:
		# fallback: TMDB knows the IMDb ids of the programmes it has
		f = _tmdb("/find/%s" % tt, {"external_source": "imdb_id"}) or {}
		for r in (f.get("tv_results") or []) + (f.get("movie_results") or []):
			cc = list(r.get("origin_country") or []) or (["GR"] if r.get("original_language") == "el" else [])
			break
	_imdb_cc[tt] = cc
	log("[imdb] %s countries: %s%s" % (tt, cc, "" if cc else " (%s)" % "; ".join(why)), 1 if not cc else 2)
	return cc

def src_greekdubdb(info):
	out = []
	for q in info["queries"][:3]:
		txt = http_get("https://www.greekdubdb.com/search", params={"q": q})
		if not txt:
			continue
		parts = re.split(r'(?=<a[^>]+href="[^"]*title\?id=\d+)', txt)
		rank = 0
		for p in parts[1:40]:
			m = re.search(r'title\?id=(\d+)', p)
			im = re.search(r'<img[^>]+src="([^"]+)"', p)
			if not m or not im:
				continue
			label = re.sub(r"<[^>]+>", " ", p.split("</a>")[0] if "</a>" in p else p[:600])
			label = html.unescape(re.sub(r"\s+", " ", label)).strip()
			alt = re.search(r'alt="([^"]+)"', p)
			names = [label, html.unescape(alt.group(1)) if alt else None]
			for n in list(names):
				if n:
					names += re.split(r"\s+/\s+|\s*\(|\)", n)
			names = [n.strip() for n in names if n and n.strip()]
			url = html.unescape(im.group(1))
			if url.startswith("/"):
				url = "https://www.greekdubdb.com" + url
			if "logo" in url.lower():
				continue
			out.append(cand("greekdubdb", "poster", url, names, None, None, [], UI_LANG if UI_LANG == "el" else None, rank=rank))
			rank += 1
	return out

def _slug(s):
	s = strip_accents(prep(s)).lower().replace("&", "and")
	return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

def src_filmy(info):
	if info["kind"] == "tv":
		return []
	names = [x for x in info["queries"] if not _is_greek_text(x)]
	out = []
	for n in names[:2]:
		for slug in ([_slug(n)] + (["%s-%s" % (_slug(n), info["year"])] if info["year"] else [])):
			if not slug:
				continue
			txt = http_get("https://www.filmy.gr/movies-database/%s/" % slug)
			if not txt:
				continue
			img = _meta(txt, "og:image")
			ttl = _meta(txt, "og:title") or ""
			h1 = re.search(r"<h1[^>]*>(.*?)</h1>", txt, re.S)
			titles = [re.sub(r"\s*[-|–]\s*filmy.*$", "", ttl, flags=re.I), n]
			if h1:
				titles.append(html.unescape(re.sub(r"<[^>]+>", "", h1.group(1))).strip())
			y = re.search(r"\b(19\d\d|20\d\d)\b", ttl + " " + (h1.group(1) if h1 else ""))
			if img and "logo" not in img.lower():
				out.append(cand("filmy", "poster", img, titles, y.group(1) if y else None, "movie", [], "el", rank=0))
			break
	return out

def src_wikipedia(info):
	out = []
	pairs = []
	hint_el = " ταινία" if info["kind"] == "movie" else " τηλεοπτική σειρά" if info["kind"] == "tv" else ""
	hint_en = " film" if info["kind"] == "movie" else " TV series" if info["kind"] == "tv" else ""
	for q in info["queries"][:2]:
		if _is_greek_text(q):
			pairs.append(("el", q + hint_el))
		else:
			pairs.append(("en", q + hint_en))
			if info["greek"]:
				pairs.append(("el", q))
	for lang, q in pairs[:3]:
		js = http_get("https://%s.wikipedia.org/w/api.php" % lang, params={"action": "query", "format": "json", "generator": "search",
			"gsrsearch": q, "gsrlimit": 4, "prop": "pageimages", "piprop": "original", "pilicense": "any", "redirects": 1}, as_json=True)
		pages = (((js or {}).get("query") or {}).get("pages") or {}).values()
		for p in sorted(pages, key=lambda x: x.get("index", 9)):
			o = p.get("original") or {}
			if not o.get("source") or o["source"].lower().endswith((".svg", ".gif")) or "logo" in o["source"].lower():
				continue
			full = p.get("title", "")
			t = re.sub(r"\s*\(.*?\)\s*$", "", full)
			pk = re.search(r"\(([^)]*)\)\s*$", full)
			pk = pk.group(1).lower() if pk else ""
			wkind = "movie" if re.search(r"ταιν[ιί]α|film|movie", pk) else "tv" if re.search(r"σειρ[αά]|series|εκπομπ|show", pk) else None
			wyear = re.search(r"(?:19|20)\d\d", pk)
			w, h = o.get("width"), o.get("height")
			typ = "poster" if (w and h and h > w) else "backdrop"
			out.append(cand("wikipedia", typ, o["source"], [t], wyear.group(0) if wyear else None, wkind, ["GR"] if lang == "el" and info["local"] else [], None, w, h, rank=p.get("index", 1) - 1))
	return out

ERTFLIX_API = "https://api.app.ertflix.gr"

def _ertflix_images(tile):
	imgs = tile.get("Images") or tile.get("Image") or []
	if isinstance(imgs, dict):
		imgs = [imgs]
	return [(i.get("Role") or "", i.get("Url")) for i in imgs if i.get("Url")]

def _ertflix_tiles(js):
	"""all tiles of a Tile/Search answer, whatever the name of their group"""
	out = []
	def walk(o, depth=0):
		if depth > 4:
			return
		if isinstance(o, dict):
			tid = o.get("Id") or o.get("id")
			if isinstance(tid, str) and re.match(r"^(?:ser|vod|mov|prg)\.\d+", tid):
				out.append(o)
				return
			for v in o.values():
				walk(v, depth + 1)
		elif isinstance(o, list):
			for v in o:
				walk(v, depth + 1)
	walk(js)
	return out

def src_ertflix(info):
	"""ERTFLIX (ERT's own platform): official posters (500x750) and clean backgrounds (1900x950) of ERT programmes"""
	if info["group"] not in (None, "ert") and not (info["local"] and info["kind"] == "movie"):
		return []
	if info["group"] is None and not info["greek"] and not _is_greek_text(info["title"]):
		return []
	out = []
	seen = set()
	for q in info["queries"][:2]:
		js = http_get(ERTFLIX_API + "/v1/Tile/Search", params={"platformCodename": "www", "query": q}, as_json=True)
		tiles = _ertflix_tiles(js)
		if js is None:
			log("[ertflix] no answer for %s" % q)
		elif not tiles:
			log("[ertflix] %s -> 0 tiles, answer keys: %s" % (q, list(js.keys())[:8] if isinstance(js, dict) else type(js).__name__))
		else:
			log("[ertflix] %s -> %d tiles %s" % (q, len(tiles), [t.get("Id") for t in tiles[:6]]), 2)
		ids = []
		for t in tiles:
			tid = t.get("Id") or t.get("id")
			if tid in seen:
				continue
			if tid.startswith("vod.") and info["kind"] == "tv" and any((x.get("Id") or "").startswith("ser.") for x in tiles):
				continue  # an episode: the series tile is better
			seen.add(tid)
			tt = [t.get("Title"), t.get("Subtitle"), (t.get("Codename") or "").replace("-", " ")]
			sim = max([similarity(x, y) for x in info["queries"][:3] for y in tt if y] or [0.5])
			if sim < 0.6 and any(y for y in tt):
				continue  # one of the 100 tiles of a broad search: not this programme
			ids.append((tid, t, sim))
		ids.sort(key=lambda x: (-round(x[2], 1), 0 if x[0].startswith("ser.") else 1))
		ids = [(a_, b_) for a_, b_, c_ in ids]
		for rank, (tid, t) in enumerate(ids[:4]):
			tile = t if (t.get("Images") or t.get("Image")) and t.get("Title") else None
			if tile is None and tid.startswith("ser."):
				d = http_get(ERTFLIX_API + "/v1/Tile/GetSeriesDetails", params={"platformCodename": "www", "id": tid}, as_json=True)
				tile = (d or {}).get("Series")
			if tile is None:
				hp = json.dumps({"X-Api-Date-Format": "iso", "X-Api-Camel-Case": False, "Content-Type": "application/json;charset=utf-8"})
				r = http_get(ERTFLIX_API + "/v2/Tile/GetTiles", method="POST", params={"$headers": hp},
					json_body={"platformCodename": "www", "RequestedTiles": [{"Id": tid}]}, as_json=True)
				tile = next((x for x in ((r or {}).get("Tiles") or []) if x.get("Id") == tid), None)
			if not tile:
				continue
			titles = [tile.get("Title"), tile.get("Subtitle"), (tile.get("Codename") or t.get("Codename") or "").replace("-", " ")]
			y = re.search(r"(19|20)\d\d", str(tile.get("ProductionYears") or tile.get("Year") or ""))
			y = y.group(0) if y else None
			kind = "tv" if tid.startswith("ser.") else "movie"
			has_poster = False
			wide = []
			for role, url in _ertflix_images(tile):
				role = role.lower()
				if role == "poster":
					has_poster = True
					out.append(cand("ertflix", "poster", url, titles, y, kind, ["GR"], "el", 500, 750, rank=rank))
				elif role in ("photo-details", "background"):
					wide.append(url)
					out.append(cand("ertflix", "backdrop", url, titles, y, kind, ["GR"], "none", 1900, 950, rank=rank))
				elif role == "hbbtv-background":
					wide.append(url)
					out.append(cand("ertflix", "backdrop", url, titles, y, kind, ["GR"], "none", 1280, 720, rank=rank, bonus=-0.12))  # often fades to black on one side
				elif role == "photo":
					out.append(cand("ertflix", "backdrop", url, titles, y, kind, ["GR"], None, 1280, 720, rank=rank, bonus=-0.08))
			if not has_poster and wide:  # no poster: a cropped background is still better than nothing
				out.append(cand("ertflix", "poster", wide[0], titles, y, kind, ["GR"], "none", None, None, rank=rank, bonus=-0.15))
		if out:
			break
	return out

def _web_links(query, max_links=3):
	links = []
	rss = http_get("https://www.bing.com/search", params={"q": query, "format": "rss", "count": 10})
	if rss:
		for m in re.finditer(r"<item>.*?<link>(.*?)</link>", rss, re.S):
			links.append(html.unescape(m.group(1)).strip())
	if not links:
		txt = http_get("https://html.duckduckgo.com/html/", params={"q": query})
		if txt:
			for m in re.finditer(r'class="result__a"[^>]+href="([^"]+)"', txt):
				u = html.unescape(m.group(1))
				mm = re.search(r"uddg=([^&]+)", u)
				links.append(unquote(mm.group(1)) if mm else u)
	return links[:max_links]

def _bing_images(query, qft=""):
	txt = http_get("https://www.bing.com/images/async", params={"q": query, "first": 0, "count": 35, "qft": qft, "mmasync": 1})
	out = []
	for m in re.finditer(r'\bm="(\{.*?\})"', txt or ""):
		try:
			d = json.loads(html.unescape(m.group(1)))
		except Exception:
			continue
		if d.get("murl"):
			out.append(d)
	return out

def _page_kind_bonus(url):
	"""the main page of a show has its official artwork; galleries and episode pages have random photos"""
	path = urlparse(url or "").path.lower()
	if re.search(r"gallery|photos?|φωτογραφ|/watch/|/video|/episode|/epeisod|/article|/news/|/eidhseis", path):
		return -0.08
	if path.strip("/").count("/") == 0 and path.strip("/"):
		return 0.06  # antenna.gr/5X5/, alphatv.gr/show/ ...
	return 0.0

def _page_images(link, q, titles, rank, info):
	"""og:image and vertical covers of a show page of the channel"""
	out = []
	txt = http_get(link)
	if not txt:
		return out
	img = _meta(txt, "og:image") or _meta(txt, "twitter:image")
	ttl = _meta(txt, "og:title") or ""
	pt = re.search(r"<title[^>]*>(.*?)</title>", txt, re.S)
	titles = titles + [ttl, html.unescape(pt.group(1)) if pt else ""] + re.split(r"\s+[|\-–:]\s+", ttl)
	if img and not _RE_SITE_GENERIC.search(img):
		if img.startswith("/"):
			img = "https://%s%s" % (urlparse(link).netloc, img)
		try:
			w, h = int(_meta(txt, "og:image:width")), int(_meta(txt, "og:image:height"))
		except Exception:
			w = h = None
		out.append(cand("channel", "poster" if (w and h and h > w) else "backdrop", img, titles, None, info["kind"], ["GR"], None, w, h, rank=rank,
			bonus=_page_kind_bonus(link) + 0.04))  # og:image = the picture the channel itself chose for the page
	seen = set()
	for m in re.finditer(r'(?:src|data-src|data-lazy-src|srcset|href|content)=["\']([^"\' ]+?\.(?:jpe?g|png|webp))', txt, re.I):
		u = html.unescape(m.group(1))
		if u in seen or not re.search(r"vertical|portrait|poster|afisa|αφίσα|cover-v", u, re.I) or _RE_NOT_ARTWORK.search(u.split("/")[-1]):
			continue
		seen.add(u)
		if u.startswith("//"):
			u = "https:" + u
		elif u.startswith("/"):
			u = "https://%s%s" % (urlparse(link).netloc, u)
		fname = unquote(u.split("/")[-1])
		if containment(q, fname) >= 0.75 or containment(q, " ".join(titles)) >= 0.75:
			out.append(cand("channel", "poster", u, titles + [fname], None, info["kind"], ["GR"], None, rank=rank + len(seen), bonus=0.06))
		if len(seen) >= 4:
			break
	return out

def src_channel(info):
	"""Official channel site: images hosted on it (Bing images 'site:') and the show page itself (og:image, covers)"""
	if not info["sites"]:
		return []
	out = []
	q = info["queries"][0]
	for dom in info["sites"][:2]:
		pages = []
		raw = _bing_images("%s %s" % (q, dom))
		n_raw = len(raw)
		for rank, d in enumerate(raw[:20]):
			u, purl = d.get("murl"), d.get("purl") or ""
			fname = unquote(u.split("/")[-1])
			if _RE_NOT_ARTWORK.search(fname) or _RE_SITE_GENERIC.search(u) or not any(x in urlparse(u).netloc + " " + urlparse(purl).netloc for x in info["sites"]):
				continue
			titles = [d.get("t") or "", fname, purl]
			if containment(q, " ".join(titles)) < 0.75:
				continue
			if re.search(r"vertical|portrait|poster|afisa|cover-v", u, re.I):
				out.append(cand("channel", "poster", u, titles, None, info["kind"], ["GR"], None, rank=rank, bonus=0.04 + _page_kind_bonus(purl)))
			else:
				out.append(cand("channel", "backdrop", u, titles, None, info["kind"], ["GR"], None, rank=rank, bonus=_page_kind_bonus(purl)))
			if purl and any(x in urlparse(purl).netloc for x in info["sites"]) and purl not in pages:
				pages.append(purl)
		pages.sort(key=lambda u: -_page_kind_bonus(u))  # main page of the show first
		for rank, link in enumerate(pages[:2]):
			out += _page_images(link, q, [], rank, info)
		log("[channel] %s %s -> %d images, %d kept, pages %s" % (q, dom, n_raw, len(out), pages[:2]))
		if n_raw and not out:
			for d in raw[:3]:
				log("    sample: %s | %s | %s" % ((d.get("murl") or "")[:100], (d.get("purl") or "")[:80], (d.get("t") or "")[:60]))
		if out:
			break
	return out

# ---- ANT1: the site has a directory of its shows (antenna.gr/shows) and every show page has an official
#      header banner (Header_1920x780_...). Vertical 960x1440 posters of the shows are promoted on its pages.
_ant1 = {"t": 0, "shows": [], "promos": {}, "lock": threading.Lock()}

# Posters seen on the channel sites are remembered on disk for 3 weeks: a site may show a poster only on some days
# or pages (promos of ANT1, posters of other shows on MEGA), and a restart must not forget them.
MEMORY_FILE = path_folder + "poster/GlamPosters.sites.json"
_memory = {"lock": threading.Lock(), "dirty": False, "t": 0}

def _memory_load():
	try:
		with open(MEMORY_FILE) as f:
			d = json.load(f)
		now = time.time()
		for f_, v in (d.get("ant1") or {}).items():
			if now - v[2] < 21 * 86400:
				_ant1["promos"].setdefault(f_, (v[0], v[1]))
				_ant1.setdefault("seen", {})[f_] = v[2]
		for g, pool in (d.get("pool") or {}).items():
			for f_, v in pool.items():
				if now - v[3] < 21 * 86400:
					_site_pool.setdefault(g, {}).setdefault(f_, (v[0], v[1], v[2]))
					_site_seen.setdefault(g, {})[f_] = v[3]
	except Exception:
		pass

def _memory_save(force=False):
	with _memory["lock"]:
		if not _memory["dirty"] or (not force and time.time() - _memory["t"] < 60):
			return
		_memory["dirty"] = False
		_memory["t"] = time.time()
	now = time.time()
	try:
		seen = _ant1.setdefault("seen", {})
		d = {"ant1": dict((f_, (u, alt, seen.get(f_, now))) for f_, (u, alt) in list(_ant1["promos"].items())),
			"pool": dict((g, dict((f_, (u, w, h, _site_seen.get(g, {}).get(f_, now))) for f_, (u, w, h) in list(pool.items()))) for g, pool in list(_site_pool.items()))}
		tmp = MEMORY_FILE + ".tmp"
		with open(tmp, "w") as f:
			json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
		os.replace(tmp, MEMORY_FILE)
	except Exception as e:
		log("[MEMORY] %s" % e, 2)

def _memory_touch():
	_memory["dirty"] = True
_RE_ANT1_IMG = re.compile(r"https?://(?:www\.)?antenna\.gr/imgHandler/\d+/([^\"'\s)?]+\.(?:jpe?g|png|webp))", re.I)

def _ant1_imgs(txt):
	"""(file, alt, width in the url) of every antenna.gr picture of a page"""
	out = []
	for tag in re.findall(r"<img\b[^>]*>", txt or "", re.I):
		src = re.search(r'(?:data-src|src)=["\']([^"\']+)', tag)
		if not src:
			continue
		m = re.search(r"antenna\.gr/imgHandler/(\d+)/([^\"'\s)?]+\.(?:jpe?g|png|webp))", src.group(1), re.I)
		if not m:
			continue
		alt = re.search(r'alt=["\']([^"\']*)', tag)
		out.append((m.group(2), html.unescape(alt.group(1)).strip() if alt else "", int(m.group(1))))
	return out

def _ant1_collect_promos(txt):
	for m in _RE_ANT1_IMG.finditer(txt or ""):
		f = m.group(1)
		if re.search(r"960x1440|1440x960|vertical|poster", f, re.I):
			_ant1["promos"][f] = ("https://www.antenna.gr/imgHandler/960/" + f, "")
			_ant1.setdefault("seen", {})[f] = time.time()
			_memory_touch()
	for f, alt, w in _ant1_imgs(txt):
		if w <= 600 and alt and not re.search(r"\s[hH]$", alt) and not _RE_SITE_GENERIC.search(f):
			_ant1["promos"][f] = ("https://www.antenna.gr/imgHandler/960/" + f, alt)  # thumbnail of a show, named by its alt text
			_ant1.setdefault("seen", {})[f] = time.time()
			_memory_touch()

def _ant1_directory():
	with _ant1["lock"]:
		if time.time() - _ant1["t"] < 12 * 3600 and _ant1["shows"]:
			return _ant1["shows"]
		shows = []
		for page in ("https://www.antenna.gr/shows", "https://www.antenna.gr/"):
			txt = http_get(page)
			if not txt:
				continue
			_ant1_collect_promos(txt)
			for m in re.finditer(r'<a[^>]+href="(?:https?://www\.antenna\.gr)?/([A-Za-z0-9_-]{2,40})/?"[^>]*>(.*?)</a>', txt, re.S):
				label = _dir_label(m.group(2))  # "Ενημέρωση TV Shows ΝΥΧΤΑ ΑΠΟΚΑΛΥΨΕΩΝ", "ROUK ZOUK (Με την Ζέτα Μακρυπούλια.)"
				if 1 < len(label) < 80 and (label, m.group(1)) not in shows:
					shows.append((label, m.group(1)))
		_ant1["shows"] = shows
		# a page that did not load (no promos at all): try again in an hour instead of 12
		_ant1["t"] = time.time() - (11 * 3600 if not shows or not _ant1["promos"] else 0)
		log("[ant1] directory: %d links, %d posters" % (len(shows), len(_ant1["promos"])))
		return shows

def src_ant1(info):
	"""ANT1 shows: official header banner of the show page and the vertical posters promoted on antenna.gr"""
	if info["group"] not in ("ant1", "antenna") and not (info["group"] is None and info["greek"]):
		return []
	shows = _ant1_directory()
	slugs = []
	for label, slug in shows:
		sim = _dir_score(info, label, "https://www.antenna.gr/" + slug)  # also "nyxtaapokalypseon" ~ "Νύχτα Αποκαλύψεων"
		if sim >= 0.8:
			slugs.append((sim, slug, label))
	slugs.sort(reverse=True)
	if not slugs and info["group"] in ("ant1", "antenna"):
		g = greeklish_plain(info["title"]).replace(" ", "")
		if len(g) >= 3:
			slugs.append((0.8, g, info["title"]))  # antenna.gr/<title written together>, e.g. /superballshow
			if g.upper() != g:
				slugs.append((0.79, g.upper(), info["title"]))  # antenna.gr/5X5
	out = []
	def news_section():
		sec = "https://www.antenna.gr/news/" + greeklish_plain(info["title"]).replace(" ", "-")
		txt = http_get(sec)
		if txt:
			for m in _RE_ANT1_IMG.finditer(txt):
				f = m.group(1)
				if not _RE_SITE_GENERIC.search(f):
					out.append(cand("channel", "backdrop", "https://www.antenna.gr/imgHandler/1900/" + f, [info["title"], sec], None, info["kind"], ["GR"], None, bonus=-0.30))  # last resort
					break
	for sim, slug, label in slugs[:2]:
		url = "https://www.antenna.gr/" + slug
		txt = http_get(url)
		if not txt:
			continue
		_ant1_collect_promos(txt)
		titles = [label, info["title"], slug]
		header = None
		for f, alt, w in _ant1_imgs(txt):
			if _RE_SITE_GENERIC.search(f) or re.match(r"Site_GFX|NEW_PROGRAMMES|New_Programmes", f, re.I):
				continue  # the generic header of the site / promos of other shows
			if re.match(r"Header_", f, re.I) or (w >= 1200 and re.search(r"\s[hH]$", alt)):
				header = f
				break
			if header is None and w >= 1200:
				header = f
		if header:
			out.append(cand("channel", "backdrop", "https://www.antenna.gr/imgHandler/1920/" + header, titles, None, info["kind"], ["GR"], "none", 1920, 780, bonus=0.10))
		img = _meta(txt, "og:image")
		if img and not _RE_SITE_GENERIC.search(img):
			out.append(cand("channel", "backdrop", img, titles, None, info["kind"], ["GR"], None, bonus=0.04))
		break  # the first page that exists is the show page
	if info["group"] in ("ant1", "antenna") and not any(c["type"] == "backdrop" for c in out):
		news_section()  # "Smart Future" is a section of the news site, not a show: antenna.gr/news/smart-future
	# vertical posters promoted on the site pages
	q0 = info["queries"][0]
	for f, (u, alt) in list(_ant1["promos"].items()):
		if alt:
			if max(similarity(q, alt) for q in info["queries"][:2]) >= 0.85:
				out.append(cand("channel", "poster", u, [info["title"], alt], None, info["kind"], ["GR"], "el", rank=1, bonus=0.08))
			continue
		name = re.sub(r"(?i)new_programmes|antenna_gr|antenna|960x1440|1440x960|_[0-9a-f]{8,}|\.(?:jpe?g|png|webp)$", " ", f)
		flat_q, flat_n = norm(q0).replace(" ", ""), norm(name).replace(" ", "")
		qt = norm(q0).split()
		abbr = [("".join(qt[:k]) + "".join(w[0] for w in qt[k:])) for k in range(1, len(qt))]  # "Extreme Makeover HE"
		same = flat_q == flat_n or flat_n in abbr or greeklish_plain(q0).replace(" ", "") == flat_n or _lat_skeleton(q0).replace(" ", "") == _lat_skeleton(name).replace(" ", "")
		if same or (containment(q0, name) >= 0.99 and len(norm(name).split()) <= len(norm(q0).split()) + 2):
			out.append(cand("channel", "poster", u, [info["title"], name], None, info["kind"], ["GR"], "el", 960, 1440, bonus=0.12))
	for c in out:
		c["official"] = True
	return out

# ---- SKAI: directory on skai.gr/tv, show pages /tv/show/<category>/<slug>/<season> with an official og:image
#      (media.skaitv.gr/images/1280/0/files/<show>/<season>/<name>_landscape.jpg)
_skai = {"t": 0, "shows": [], "lock": threading.Lock()}

def _skai_directory():
	with _skai["lock"]:
		if time.time() - _skai["t"] < 12 * 3600 and _skai["shows"]:
			return _skai["shows"]
		shows = []
		for page in ("https://www.skai.gr/tv", "https://www.skai.gr/tv/shows/psuchagogia", "https://www.skai.gr/tv/shows/enimerosi",
				"https://www.skai.gr/tv/shows/seires", "https://www.skai.gr/tv/shows/ntokimanter", "https://www.skai.gr/tv/shows/athlitika"):
			txt = http_get(page)
			for m in re.finditer(r'<a[^>]+href="((?:https?://www\.skai\.gr)?/tv/show/[a-z0-9-]+/[a-z0-9-]+/[a-z0-9-]+)"[^>]*>(.*?)</a>', txt or "", re.S):
				label = html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))
				label = re.sub(r"\s+", " ", label).strip()
				label = re.sub(r"^image\s+", "", label, flags=re.I)
				label = re.sub(r"\s*(?:Σεζ[οό]ν|Season)\s*\d{4}.*$", "", label, flags=re.I).strip()
				href = m.group(1) if m.group(1).startswith("http") else "https://www.skai.gr" + m.group(1)
				slug = href.split("/")[-2]
				for lab in (label, slug.replace("-", " ")):
					if lab and (lab, href) not in shows:
						shows.append((lab, href))
		_skai["shows"] = shows
		_skai["t"] = time.time()
		log("[skai] directory: %d entries" % len(shows))
		return shows

def src_skai(info):
	if info["group"] != "skai" and not (info["group"] is None and info["greek"]):
		return []
	best = []
	for label, href in _skai_directory():
		sim = _dir_score(info, label, href.rstrip("/").rsplit("/", 1)[0])  # .../<slug>/<season>
		if sim >= 0.8:
			best.append((sim, href, label))
	best.sort(reverse=True)
	out = []
	for sim, href, label in best[:1]:
		txt = http_get(href)
		img = _meta(txt or "", "og:image") or _meta(txt or "", "twitter:image:src")
		if not img or _RE_SITE_GENERIC.search(img):
			continue
		titles = [label, info["title"], href]
		out.append(cand("channel", "backdrop", img, titles, None, info["kind"], ["GR"], "none", 1280, 720, bonus=0.12))
		log("[skai] %s -> %s" % (info["queries"][0], href))
		# a vertical version is often published next to the landscape one
		for alt in ("_portrait", "_vertical", "_poster"):
			if "_landscape" in img:
				out.append(cand("channel", "poster", img.replace("_landscape", alt), titles, None, info["kind"], ["GR"], "el", 500, 750, bonus=0.10))
	for c in out:
		c["official"] = True
	return out



# ---- tvsimera.gr: Greek TV guide with the artwork of the Cosmote TV guide for the programmes of the Greek channels
#      (/<category>/<greeklish slug>, images "<slug>_poster.webp" / "_backdrop.webp")
_ELOT = {"α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th", "ι": "i", "κ": "k", "λ": "l", "μ": "m",
	"ν": "n", "ξ": "x", "ο": "o", "π": "p", "ρ": "r", "σ": "s", "ς": "s", "τ": "t", "υ": "y", "φ": "f", "χ": "ch", "ψ": "ps", "ω": "o"}

def _elot_slug(title):
	s = strip_accents(prep(title)).lower().replace("ου", "ou")
	s = "".join(_ELOT.get(c, c) for c in s)
	s = re.sub(r"['’]", "", s)
	return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

def src_tvsimera(info):
	if not (info["greek"] or info["local"]) or info["generic"]:
		return []
	t = info["title"]
	if not _is_greek_text(t):
		return []
	slugs = [_elot_slug(t)]
	bare = re.sub(r"^(?:Ο|Η|Το|Οι|Τα)\s+", "", t)
	if bare != t:
		slugs.append(_elot_slug(bare))
	if info["kind"] == "movie":
		cats = ("tainies",)
	elif info["show"]:
		cats = ("ekpompes", "seires")
	else:
		cats = ("seires", "ekpompes")
	out = []
	for slug in slugs[:2]:
		for cat in cats:
			url = "https://tvsimera.gr/%s/%s" % (cat, slug)
			txt = http_get(url)
			if not txt:
				continue
			titles = [re.sub(r"\s*[—|-]\s*(?:Πού να|Πρόγραμμα).*$", "", _meta(txt, "og:title") or ""), t]
			if max(similarity(q, titles[0]) for q in info["queries"][:2]) < 0.8:
				continue
			for m in re.finditer(r'<img\b[^>]*>', txt):
				tag = m.group(0)
				src = re.search(r'src="([^"]+)"', tag)
				alt = re.search(r'alt="([^"]*)"', tag)
				if not src:
					continue
				u = _abs(src.group(1), "https://tvsimera.gr")
				a = alt.group(1) if alt else ""
				if re.search(r"_poster\.\w+$|- Poster$", u + " " + a):
					out.append(cand("tvsimera", "poster", u, titles, None, info["kind"], ["GR"] if info["local"] else [], "el", None, None))
				elif re.search(r"_backdrop\.\w+$|- Cover$", u + " " + a):
					out.append(cand("tvsimera", "backdrop", u, titles, None, info["kind"], ["GR"] if info["local"] else [], None, 1280, 720))
			if out:
				log("[tvsimera] %s -> %s" % (t, url))
				return out
	return out

# ---- iShow.gr: Greek TV guide with the Greek poster (and the presenters) of Greek and foreign programmes.
#      The site blocks automated clients that load many pages: few, slow and cached requests only.
_ishow = {"cache": {}, "lock": threading.Lock()}

def _ishow_get(url):
	with _ishow["lock"]:
		hit = _ishow["cache"].get(url)
		if hit and time.time() - hit[0] < 24 * 3600:
			return hit[1]
	txt = http_get(url, headers={"Accept": "text/html", "Accept-Language": "el-GR,el;q=0.9"})
	with _ishow["lock"]:
		if len(_ishow["cache"]) > 500:
			_ishow["cache"].clear()
		_ishow["cache"][url] = (time.time(), txt or "")
	return txt or ""

def src_ishow(info):
	if not (info["greek"] or info["local"] or _is_greek_text(info["title"])):
		return []
	if info["generic"]:
		return []
	q = info["queries"][0]
	txt = _ishow_get("https://www.ishow.gr/search?q=" + quote(q))
	links = []
	for m in re.finditer(r'<a\b[^>]*href="(?:https?://www\.ishow\.gr)?(/production/(\d+)/([a-z0-9-]+))"[^>]*>(.*?)</a>', txt, re.S):
		label = _dir_label(m.group(4))
		slug = re.sub(r"-s\d{2}e\d{2,3}$", "", m.group(3))  # an episode link: the production of the show
		if not label:
			continue
		label = re.sub(r"\s+Κ\d{1,2}$", "", label)  # "Το σόι σου Κ3"
		sc = max(similarity(x, label) for x in info["queries"][:3])
		if sc >= 0.85 or _dir_score(info, label, "https://www.ishow.gr/" + slug) >= 0.85:
			links.append((sc, "https://www.ishow.gr" + m.group(1)))
	links.sort(key=lambda x: -x[0])
	out = []
	for sc, url in links[:2]:
		page = _ishow_get(url)
		if not page:
			continue
		name = _meta(page, "og:title") or ""
		ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
		kind, people, year = None, [], None
		try:
			for g in json.loads(ld.group(1)).get("@graph", []):
				if g.get("@type") in ("TVSeries", "Movie", "TVEpisode"):
					kind = "movie" if g["@type"] == "Movie" else "tv"
					people = [a.get("name") for a in (g.get("actor") or []) if a.get("name")]
					name = g.get("name") or name
					year = (g.get("dateCreated") or g.get("datePublished") or "")[:4] or None
		except Exception:
			pass
		if info["people"] and people and not any(_mentions_person(p, info["people"]) for p in people):
			continue  # same name, other presenters: another programme
		m = re.search(r'title="Η αφίσα σε μεγάλο μέγεθος">\s*<img src="([^"]+)"', page)
		if not m:
			continue
		poster = _abs(m.group(1), "https://www.ishow.gr")
		if _RE_SITE_GENERIC.search(poster) or poster.endswith((".gif", "movie_poster.jpg")):
			continue
		origin = ["GR"] if info["local"] else []
		bonus = 0.08 if info["people"] and people else 0.0  # confirmed by the presenter
		c = cand("ishow", "poster", poster, [name, info["title"]], year, kind, origin, "el", None, None, rank=0, bonus=bonus)
		c["tall"] = True  # iShow sometimes has a wide photo in the place of the poster: never cut it into one
		out.append(c)
		log("[ishow] %s -> %s" % (q, url))
		break
	return out

# ---- Official sites with a directory of their shows (STAR, ALPHA, OPEN, MEGA): the directory gives the show page,
#      the show page gives the official artwork (og:image, covers). Generic news titles map to the channel's newscast page.
_sites = {"lock": threading.Lock()}
_site_seen = {}
_site_pool = {}  # group -> {file name: (url, w, h)}: vertical posters of ANY show seen on the site's pages
_RE_POOL = {"mega": re.compile(r"(?:https?://www\.megatv\.com)?/wp-content/uploads/\d{4}/\d{2}/(Poster_[^\"'\s)?]+?\.(?:jpe?g|png|webp))", re.I),
	"alpha": re.compile(r"(?:https?://www\.alphatv\.gr)?/wp-content/uploads/\d{4}/\d{2}/([^\"'\s)?]+?cover-vertical[^\"'\s)?]*?\.(?:jpe?g|png|webp))", re.I),
	"star": re.compile(r"(?:https?://www\.star\.gr)?/tv/images/\d+x\d+/\w+/files/[^\"'\s)]+?/([^/\"'\s)]+?-640x877[^/\"'\s)]*?\.(?:jpe?g|png))", re.I)}

def _pool_collect(group, txt):
	rx = _RE_POOL.get(group)
	if not rx or not txt:
		return
	pool = _site_pool.setdefault(group, {})
	base = SITE_DIRS[group]["base"]
	for m in rx.finditer(txt):
		u = _abs(m.group(0), base)
		if group == "alpha":
			u = re.sub(r"-\d{2,4}x\d{2,4}(?=\.\w+$)", "", u)
		if group == "star":
			u = re.sub(r"/tv/images/\d+x\d+/", "/tv/images/640x877/", u)
		w, h = _size_of(u)
		if len(pool) < 2000:
			pool[m.group(1)] = (u, w, h)
			_site_seen.setdefault(group, {})[m.group(1)] = time.time()
			_memory_touch()

def _fname_named(info, url):
	"""the file name names this programme ('Poster_ekselikseistwra_850X1090' for 'Εξελίξεις Τώρα')"""
	words = _fname_words(url)
	if not words:
		return False
	f = _coarse(" ".join(words))
	for q in info["queries"][:3]:
		toks = [w for w in _tokens(norm(q)) if w not in _STOP]
		cq = _coarse(" ".join(toks))
		if len(cq) >= 3 and (f == cq or (len(cq) >= 4 and cq in f and len(f) <= len(cq) + 4)):
			return True
		if len(cq) == 2 and f == cq and len(norm(q).replace(" ", "")) >= 4:
			return True  # "epafi" for "Επαφή"
		if len(f) >= 4 and cq.startswith(f) and len(f) >= 0.5 * len(cq):
			return True  # "xamogela" for "Χαμογέλα και Πάλι!"
		ini = "".join(greeklish_plain(w)[:1] for w in norm(q).split())
		if len(ini) >= 3 and "".join(words) == ini:
			return True  # "KOM" = "Κοινωνία Ώρα Mega"
	return False
_RE_NEWS = re.compile(r"ειδ[ηή]σ|δελτ[ιί]ο|\bnews\b|γεγον[οό]τα|newscast", re.I)
_RE_DIR_LABEL_JUNK = re.compile(r"^(?:.*\bTV\s+Shows\s+)|^\s*image\s+|\s*\((?:Με|με)\s+[^)]*\)\s*$|\s*(?:Σεζ[οό]ν|Season)\s*\d{4}.*$", re.I)

def _dir_label(raw):
	label = html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))
	label = re.sub(r"\s+", " ", label).strip()
	label = _RE_DIR_LABEL_JUNK.sub("", label).strip(" -|")
	return "" if label.lower() in ("alt text", "image", "photo", "εικόνα", "more", "δες περισσότερα") else label

def _site_directory(group):
	"""[(label, absolute url, directory image or None)] of a channel site, cached for 12 hours"""
	cfg = SITE_DIRS[group]
	with _sites["lock"]:
		st = _sites.setdefault(group, {"t": 0, "shows": [], "lock": threading.Lock()})
	with st["lock"]:
		if time.time() - st["t"] < 12 * 3600 and st["shows"]:
			return st["shows"]
		host = urlparse(cfg["base"]).netloc
		rx = re.compile(r'<a\b[^>]*href=["\'](?:https?://(?:www\.)?%s)?(%s)["\'][^>]*>(.*?)</a>' % (re.escape(host.replace("www.", "")), cfg["link"]), re.S | re.I)
		shows = []
		seen = set()
		for page in cfg["pages"]:
			txt = http_get(cfg["base"] + page)
			_pool_collect(group, txt)
			for m in rx.finditer(txt or ""):
				path = m.group(1)
				if cfg.get("skip") and re.match(cfg["skip"], path.rstrip("/") or "/"):
					continue
				inner = m.group(2)
				label = _dir_label(inner)
				if not label:
					am = re.search(r'(?:alt|title)=["\']([^"\']{2,80})', inner) or re.search(r'title=["\']([^"\']{2,80})', m.group(0))
					label = _dir_label(am.group(1)) if am else ""
				im = re.search(r'(?:data-src|src)=["\']([^"\']+\.(?:jpe?g|png|webp)[^"\']*)', inner, re.I)
				img = html.unescape(im.group(1)) if im else None
				url = cfg["base"] + path
				slug = path.rstrip("/").split("/")[-1]
				for lab in (label, slug.replace("-", " ")):
					if lab and len(lab) < 90 and (lab, url) not in seen:
						seen.add((lab, url))
						shows.append((lab, url, img))
		if shows:
			st["shows"] = shows
			st["t"] = time.time()
		else:
			st["t"] = time.time() - 11 * 3600  # site down: try again in an hour
		log("[%s] directory: %d entries" % (group, len(shows)))
		return shows

def _label_variants(label):
	out = [label]
	c = clean_title(label)[0]
	if c:
		out.append(c)
	for rx in (r"\s+(?:με|Με)\s+(?:τον|την|τη|τους|τις|το)\s+.+$", r"\s+στον?\s+\S+$", r"\s*[:–|]\s+.+$", r",\s+.+$"):
		v = re.sub(rx, "", c or label).strip()
		if v and len(v) > 1 and v not in out:
			out.append(v)
	return out

_DIR_EXTRA = set("of greece gr ελλαδα ελλαδοσ ελλαδασ live show powered by the season new νεο νεα κυκλοσ".split())

def _dir_score(info, label, url):
	best = 0.0
	qs = info["queries"][:3]
	for v in _label_variants(label):
		for q in qs:
			best = max(best, similarity(q, v))
			# "The Voice" in the directory, "The Voice of Greece" in the EPG
			lt, qt = set(_tokens(norm(v))), set(norm(q).split())
			if lt and len(norm(v)) >= 5 and lt <= qt and (qt - lt) <= _DIR_EXTRA:
				best = max(best, 0.85)
	if best < 0.8:
		slug = url.rstrip("/").split("/")[-1]
		cs = _coarse(slug.replace("-", " "))
		for q in qs:
			cq = _coarse(q)
			if len(cq) >= 2 and cs == cq:
				best = max(best, 0.9)
			elif len(cq) >= 5 and cs.startswith(cq):
				best = max(best, 0.85)  # "eikonesmetontasodoysh" for "Εικόνες με τον Τάσο Δούση"... and "Chef στην κουζίνα σας"
	return best

def _size_of(u):
	m = re.findall(r"(?<![\d])(\d{3,4})[xX](\d{3,4})(?![\d])", unquote(u.split("/")[-1]))
	return (int(m[-1][0]), int(m[-1][1])) if m else (None, None)

try:
	from urllib.parse import urljoin
except ImportError:
	from urlparse import urljoin

def _abs(u, base):
	u = html.unescape(u.strip())
	if u.startswith("//"):
		return "https:" + u
	return urljoin(base + "/", u)

def _site_page_images(group, url, txt):
	"""[(type, url, w, h, bonus)] official artwork of a show page"""
	cfg = SITE_DIRS[group]
	base = cfg["base"]
	out = []
	og = _meta(txt, "og:image") or _meta(txt, "twitter:image") or _meta(txt, "twitter:image:src")
	og = _abs(og, base) if og and og.startswith(("http", "/")) else None
	if og and _RE_SITE_GENERIC.search(og):
		og = None
	if group == "star":
		# /tv/images/<WxH>/<ext>/files/<show folder>/<name>-<WxH>.png: the same picture in several cuts; ask for the original size
		folders = set()
		for u in (_meta(txt, "og:image"), _meta(txt, "twitter:image"), _meta(txt, "twitter:image:src")):
			m = re.search(r"/tv/images/\d+x\d+/(?:\d+/)?\w+/(files/.+)/[^/]+$", u or "")
			if m:
				folders.add(m.group(1))  # the folder of the current season ("stars_system-2027/final")
		seen = set()
		for m in re.finditer(r"(?:https?://www\.star\.gr)?/tv/images/(\d+)x(\d+)/(\w+)/(files/[^\"'\s)]+?)/([^/\"'\s)]+\.(?:jpe?g|png|webp))", txt, re.I):
			fol, name = m.group(4), m.group(5)
			if not folders or fol not in folders:
				continue
			fw, fh = _size_of(name)
			w, h = (fw, fh) if fw else (int(m.group(1)), int(m.group(2)))
			u = "https://www.star.gr/tv/images/%dx%d/%s/%s/%s" % (w, h, m.group(3), fol, name)
			if u in seen or _RE_SITE_GENERIC.search(u):
				continue
			seen.add(u)
			r = float(w) / h
			if r < 0.95:
				# STAR puts the title on some cuts only ("...-with_logo"): the others are plain photos of the presenters
				out.append(("poster", u, w, h, 0.10 if "logo" in name.lower() else 0.02))
			elif 1.5 <= r <= 2.3:
				out.append(("backdrop", u, w, h, 0.12))
		if not out and og:
			w, h = _size_of(og)
			if w:
				og = re.sub(r"/tv/images/\d+x\d+/", "/tv/images/%dx%d/" % (w, h), og)
			out.append(("backdrop", og, w or 1280, h or 720, 0.10))
		return out
	if group == "alpha":
		slug = url.rstrip("/").split("/")[-1]
		toks = [t for t in slug.split("-") if len(t) >= 3]
		seen = set()
		for m in re.finditer(r"(?:https?://www\.alphatv\.gr)?/wp-content/uploads/\d{4}/\d{2}/([^\"'\s)?]+?\.(?:jpe?g|png|webp))", txt, re.I):
			name = m.group(1)
			low = name.lower()
			kind = "poster" if "vertical" in low else "backdrop" if re.search(r"horizontal|horozontal", low) else None
			if not kind:
				continue
			if "/newscast/" in url:
				if "newscast" not in low:
					continue
			else:
				cl = _coarse(low.replace("-", " ").replace("_", " "))
				hits = sum(1 for t in toks if len(_coarse(t)) >= 2 and _coarse(t) in cl)
				if hits < max(1, (len(toks) + 1) // 2):
					continue  # a cover of another programme (sidebar "ΠΑΙΖΕΙ ΤΩΡΑ")
			full = re.sub(r"-\d{2,4}x\d{2,4}(?=\.\w+$)", "", m.group(0))
			full = _abs(full, base)
			if full in seen:
				continue
			seen.add(full)
			out.append((kind, full, 1000 if kind == "poster" else 1920, 1500 if kind == "poster" else 1080, 0.12 if kind == "poster" else 0.10))
		if og and og not in seen:
			out.append(("backdrop", og, 1920, 1080, 0.08))
		return out
	if group == "open":
		if og:
			out.append(("backdrop", re.sub(r"/imgHandler/\d+/", "/imgHandler/1920/", og), 1920, 1080, 0.12))
		for m in re.finditer(r"https?://opentv-static\.siliconweb\.com/imgHandler/\d+/[0-9a-f-]{20,}\.(?:jpe?g|png|webp)", txt, re.I):
			pass  # episode thumbnails: not artwork of the show
		return out
	if group == "mega":
		if og:
			w, h = _size_of(og)
			out.append(("backdrop", og, w or 960, h or 600, 0.10))
		for m in re.finditer(r'<img\b[^>]*>', txt, re.I):
			tag = m.group(0)
			sm = re.search(r'(?:data-src|src)=["\']([^"\']*/wp-content/uploads/[^"\']+\.(?:jpe?g|png|webp))', tag, re.I)
			if not sm:
				continue
			u = _abs(sm.group(1), base)
			w, h = _size_of(u)
			if u == og or _RE_SITE_GENERIC.search(u) or _RE_NOT_ARTWORK.search(u.split("/")[-1]):
				continue
			if (w and h and h > w) or re.search(r"vertical|portrait|poster|afisa", u, re.I):
				out.append(("poster", u, w, h, 0.10))
		return out
	if og:
		out.append(("backdrop", og, None, None, 0.08))
	return out

def _site_news_path(info, cfg):
	if not info["generic"] or not _RE_NEWS.search(info["title"]) or re.search(r"καιρ|weather|αθλητικ|sport", info["title"], re.I):
		return None
	text = "%s %s %s" % (info["title"], info.get("short", "")[:120], info.get("desc", "")[:200])
	low = text.lower()
	title_low = info["title"].lower()
	for kw, path in cfg.get("news", ()):
		if not kw:
			return path
		if re.search(kw, title_low if kw == "νοηματικ" else low):
			return path
	return None

def src_sites(info):
	"""STAR / ALPHA / OPEN / MEGA: official artwork from the show page found in the site's directory"""
	group = info["group"]
	if group not in SITE_DIRS:
		return []
	cfg = SITE_DIRS[group]
	pages = []
	news = _site_news_path(info, cfg)
	shows = _site_directory(group)
	best = []
	for label, url, img in shows:
		sc = _dir_score(info, label, url)
		if sc >= 0.8:
			best.append((sc, url, label, img))
	best.sort(key=lambda x: -x[0])
	for sc, url, label, img in best:
		if url not in [p[0] for p in pages]:
			pages.append((url, label, img))
	if not pages and news:
		pages.append((cfg["base"] + news, info["title"], None))
	if not pages and not info["generic"]:
		# not in the directory (older or seasonal programmes): the web search finds the page of the show
		dom = urlparse(cfg["base"]).netloc.replace("www.", "")
		for link in _web_links('%s site:%s' % (info["queries"][0], dom), 6):
			if dom in link and re.search(cfg["link"] + r"$", urlparse(link).path) and not re.match(cfg.get("skip") or "$^", urlparse(link).path):
				lab = link.rstrip("/").split("/")[-1].replace("-", " ")
				if _dir_score(info, lab, link) >= 0.8 or containment(info["queries"][0], lab) >= 0.75:
					pages.append((link, info["title"], None))
					break
	out = []
	for url, label, img in pages[:1]:
		txt = http_get(url)
		if not txt:
			continue
		_pool_collect(group, txt)
		titles = [label, info["title"], url]
		if img:
			img = _abs(img, cfg["base"])
			if group == "alpha":
				img = re.sub(r"-\d{2,4}x\d{2,4}(?=\.\w+$)", "", img)
			if not _RE_SITE_GENERIC.search(img) and "LoadingBG" not in img:
				w, h = _size_of(img)
				typ = "poster" if (w and h and h > w) or re.search(r"vertical|portrait", img, re.I) else "backdrop"
				c = cand("channel", typ, img, titles, None, info["kind"], ["GR"], None if typ == "backdrop" else "el", w, h, bonus=0.06)
				c["dir"] = True
				out.append(c)
		for typ, u, w, h, bonus in _site_page_images(group, url, txt):
			c = cand("channel", typ, u, titles, None, info["kind"], ["GR"], "el" if typ == "poster" else None, w, h, bonus=bonus)
			c["dir"] = True
			out.append(c)
	# the vertical poster of the show seen on any page of the site (MEGA shows its posters on the pages of other shows)
	have = set(c["url"] for c in out)
	for fn, (u, w, h) in list(_site_pool.get(group, {}).items()):
		if u not in have and _fname_named(info, u):
			c = cand("channel", "poster", u, [info["title"], fn], None, info["kind"], ["GR"], "el", w, h, bonus=0.12)
			c["dir"] = True
			out.append(c)
			have.add(u)
	log("[%s] %s -> %s, %d images" % (group, info["queries"][0], pages[0][0] if pages else "no page", len(out)))
	return out

def _web_query(info, typ):
	q = info["queries"][0]
	parts = [q]
	if info["local"] and info["channel"]:
		parts.append(info["channel"])
		if info["people"] and len([w for w in _tokens(norm(q)) if len(w) > 3]) < 3:
			parts.append(info["people"][0].split()[-1])  # "5x5", "For You": the presenter makes the search specific
	elif info["year"] and info["kind"] == "movie":
		parts.append(info["year"])
	if typ == "poster":
		parts.append("αφίσα" if UI_LANG == "el" and info["greek"] else "poster")
	return " ".join(parts)

def src_bing(info):
	out = []
	for typ, flt in (("poster", "+filterui:aspect-tall+filterui:imagesize-large"), ("backdrop", "+filterui:aspect-wide+filterui:imagesize-large")):
		txt = http_get("https://www.bing.com/images/async", params={"q": _web_query(info, typ), "first": 0, "count": 30, "qft": flt, "mmasync": 1})
		if not txt:
			continue
		rank = 0
		for m in re.finditer(r'\bm="(\{.*?\})"', txt):
			try:
				d = json.loads(html.unescape(m.group(1)))
			except Exception:
				continue
			u = d.get("murl")
			if not u or _RE_NOT_ARTWORK.search(u.split("/")[-1]):
				continue
			if typ == "poster" and re.search(r"horizontal|landscape|wide|banner", u, re.I) or typ == "backdrop" and re.search(r"vertical|portrait|poster", u, re.I):
				continue
			titles = [d.get("t") or "", d.get("desc") or "", d.get("purl") or "", unquote(u.split("/")[-1])]
			hosts = urlparse(u).netloc + " " + urlparse(d.get("purl") or "").netloc
			if any(dom in hosts for dom in info["sites"]):  # hosted on the official channel site
				if _RE_SITE_GENERIC.search(u):
					continue
				out.append(cand("channel", typ, u, titles, None, info["kind"], ["GR"], None, rank=rank, bonus=_page_kind_bonus(d.get("purl"))))
			else:
				out.append(cand("bing", typ, u, titles, None, None, [], None, web=True, rank=rank))
			rank += 1
			if rank >= 8:
				break
	return out

def src_ddg(info):
	if not USE_DDG:
		return []
	out = []
	for typ in ("poster", "backdrop"):
		q = _web_query(info, typ)
		page = http_get("https://duckduckgo.com/", params={"q": q, "iax": "images", "ia": "images"})
		m = re.search(r"vqd=[\"']?([\d-]+)", page or "")
		if not m:
			continue
		js = http_get("https://duckduckgo.com/i.js", params={"l": "wt-wt", "o": "json", "q": q, "vqd": m.group(1), "f": ",,,,,", "p": "1"},
			headers={"Referer": "https://duckduckgo.com/"}, as_json=True)
		rank = 0
		for r in ((js or {}).get("results") or [])[:40]:
			u = r.get("image")
			w, h = r.get("width"), r.get("height")
			if not u or not w or not h or _RE_NOT_ARTWORK.search(u.split("/")[-1]):
				continue
			if (typ == "poster") != (h > w):
				continue
			hosts = urlparse(u).netloc + " " + urlparse(r.get("url") or "").netloc
			if any(dom in hosts for dom in info["sites"]):
				if _RE_SITE_GENERIC.search(u):
					continue
				out.append(cand("channel", typ, u, [r.get("title") or "", r.get("url") or "", unquote(u.split("/")[-1])], None, info["kind"], ["GR"], None, w, h, rank=rank))
			else:
				out.append(cand("ddg", typ, u, [r.get("title") or "", r.get("url") or ""], None, None, [], None, w, h, web=True, rank=rank))
			rank += 1
			if rank >= 8:
				break
	return out

def src_impawards(info):
	if not USE_IMPAWARDS or info["kind"] != "movie" or not info["year"]:
		return []
	names = [x for x in info["queries"] if not _is_greek_text(x)]
	out = []
	for n in names[:1]:
		slug = re.sub(r"[^a-z0-9]+", "_", strip_accents(n).lower()).strip("_")
		for suffix in ("", "_ver2"):
			base = "http://www.impawards.com/%s/" % info["year"]
			txt = http_get("%s%s%s.html" % (base, slug, suffix))
			m = re.search(r'src="(posters/[^"]+?\.jpg)"', txt or "")
			if m:
				out.append(cand("impawards", "poster", base + m.group(1), [n], info["year"], "movie", [], "en"))
				break
	return out

# Google image search needs JavaScript since January 2025 (SearchGuard): plain HTTP requests only get a
# JavaScript challenge, so Google was replaced by Bing and DuckDuckGo images. Molotov (France only) was
# based on Google and was removed for the same reason.
FAST_SOURCES = (src_tmdb, src_tvdb, src_tvmaze, src_omdb, src_imdb, src_greekdubdb, src_filmy, src_wikipedia, src_ertflix, src_ant1, src_skai, src_sites, src_ishow, src_tvsimera)
SLOW_SOURCES = (src_channel, src_impawards, src_bing, src_ddg)
FAST_NAMES = set(f.__name__ for f in FAST_SOURCES)
SOURCES = FAST_SOURCES + SLOW_SOURCES

# ================================================================ IMAGE PROCESSING
def _trim_borders(img):
	"""removes the black (or white) frame / letterbox bars that some pictures have (ERTFLIX backgrounds...).
	Done with PIL's C code (point + getbbox): no pixel loops in Python."""
	try:
		w, h = img.size
		g = img.convert("L")
		if max(w, h) > 800:
			g = g.resize((max(1, w * 800 // max(w, h)), max(1, h * 800 // max(w, h))))
		gw, gh = g.size
		fx, fy = float(w) / gw, float(h) / gh
		best = None
		for dark in (True, False):
			# pixels that are NOT frame colour; a few stray pixels (JPEG noise) are ignored by the 2px threshold below
			mask = g.point(lambda v: 255 if v > 40 else 0) if dark else g.point(lambda v: 255 if v < 215 else 0)
			box = mask.getbbox()
			if not box:
				continue
			cut = [box[0], box[1], gw - box[2], gh - box[3]]
			b = list(box)
			if not (cut[1] >= 2 and cut[3] >= 2):  # a frame has bars on both opposite sides (a dark sky on top is not one)
				b[1], b[3], cut[1], cut[3] = 0, gh, 0, 0
			if not (cut[0] >= 2 and cut[2] >= 2):
				b[0], b[2], cut[0], cut[2] = 0, gw, 0, 0
			if max(cut) < 2 or (b[2] - b[0]) * (b[3] - b[1]) < 0.45 * gw * gh:
				continue
			if best is None or (b[2] - b[0]) * (b[3] - b[1]) < (best[2] - best[0]) * (best[3] - best[1]):
				best = b
		if not best:
			return img
		crop = (int(best[0] * fx) + (1 if best[0] else 0), int(best[1] * fy) + (1 if best[1] else 0),
			int(best[2] * fx) - (1 if best[2] < gw else 0), int(best[3] * fy) - (1 if best[3] < gh else 0))
		log("[IMG] frame removed %s -> %s" % ((w, h), crop), 2)
		return img.crop(crop)
	except Exception as e:
		log("[IMG] trim: %s" % e, 2)
		return img

def _dark_side(img):
	"""True for the ERTFLIX/HbbTV backgrounds that fade to black on one side (room for the text of a TV app):
	on the screen they look like a big black frame"""
	try:
		g = img.convert("L").resize((64, 36))
		px = g.load()
		def dark(xs, ys):
			vals = [px[x, y] for x in xs for y in ys]
			return sum(1 for v in vals if v < 30) >= 0.95 * len(vals)
		W, H = range(64), range(36)
		return (dark(range(0, 22), H) or dark(range(42, 64), H) or dark(W, range(0, 12)) or dark(W, range(24, 36)))
	except Exception:
		return False

def process_image(tmp_path, typ, allow_dark=True, tall=False):
	"""validates, crops to the target aspect, resizes and saves as JPEG. Returns (w,h) of the original or None"""
	_heavy()
	if Image is None:
		return None
	tw, th = [int(x) for x in (isz_poster if typ == "poster" else isz_backdrop).split(",")]
	try:
		with Image.open(tmp_path) as img:
			ow, oh = img.size
			if ow < 120 or oh < 120:
				return None
			target = float(tw) / th
			if img.format == "JPEG":
				img.draft("RGB", (tw, th))
			img = img.convert("RGB")
			img = _trim_borders(img)  # black frame / letterbox bars (ERTFLIX...)
			if tall and typ == "poster" and float(img.size[0]) / img.size[1] > 0.9:
				return None  # announced as a poster, but it is a wide photo
			if not allow_dark and _dark_side(img):
				log("[IMG] %s: one side is black (TV app background), kept only if nothing else exists" % typ, 2)
				return None
			w, h = img.size
			ratio = float(w) / h
			if ratio < target and (target - ratio) / target > 0.6:
				return None  # a tall picture cut into a wide strip looks bad
			if ratio > target and oh < th * 0.6:
				return None  # too small for a crop
			if abs(ratio - target) / target > 0.01:
				if ratio > target:
					nw = int(h * target)
					x = (w - nw) // 2
					img = img.crop((x, 0, x + nw, h))
				else:
					nh = int(w / target)
					y = int((h - nh) * (0.15 if typ == "poster" else 0.35))
					img = img.crop((0, y, w, y + nh))
			if img.size[0] > tw:
				try:
					img = img.resize((tw, th), Image.BICUBIC, reducing_gap=2.0)
				except TypeError:
					img = img.resize((tw, th), Image.BICUBIC)
			img.save(tmp_path + ".jpg", "JPEG", quality=JPEG_QUALITY, optimize=False)
		os.replace(tmp_path + ".jpg", tmp_path)
		return (ow, oh)
	except Exception as e:
		log("[IMG] %s : %s" % (tmp_path, e), 2)
		return None

def download(url, dest, typ, allow_dark=True, tall=False):
	tmp = "%s.%d.tmp" % (dest, threading.get_ident())
	try:
		r = http_get(url, stream=True, timeout=15)
		if r is None:
			return None
		size = 0
		with open(tmp, "wb") as f:
			for chunk in r.iter_content(65536):
				size += len(chunk)
				if size > MAX_IMAGE_BYTES:
					raise ValueError("too big")
				f.write(chunk)
		r.close()
		dims = process_image(tmp, typ, allow_dark, tall)
		if not dims:
			return None
		os.replace(tmp, dest)  # atomic: the GUI never sees half files
		return dims
	except Exception as e:
		log("[DL] %s : %s" % (url[:150], e), 2)
		return None
	finally:
		for p in (tmp, tmp + ".jpg"):
			try:
				if os.path.exists(p):
					os.remove(p)
			except Exception:
				pass

def with_crops(cands):
	"""every wide picture is also a possible (cropped) poster, with a lower score"""
	extra = []
	for c in cands:
		if c["type"] == "backdrop" and c["url"] and not c.get("crop"):
			c2 = dict(c)
			c2.update(type="poster", w=None, h=None, crop=True, bonus=c["bonus"] - (0.12 if c["web"] or c["source"] in ("channel", "ertflix") else 0.15))
			c2.pop("_t", None)
			extra.append(c2)
	return cands + extra

# ================================================================ INDEX (what we have, from where, how good)
class Index(object):
	def __init__(self, path):
		self.path = path
		self.lock = threading.RLock()
		self.data = {}
		self.dirty = False
		self.last_save = 0
		try:
			with open(path, "r") as f:
				self.data = json.load(f)
		except Exception:
			self.data = {}
		self._new_rules()

	def _new_rules(self):
		"""new search rules: what was not found (or found weak) is searched again now, not after the back-off of the old misses"""
		mark = os.path.join(os.path.dirname(self.path), ".glam_rules")
		old = 0
		try:
			with open(mark) as f:
				old = int(f.read().strip() or 0)
		except Exception:
			pass
		if old == RULES_VERSION:
			return
		n = 0
		for k, e in self.data.items():
			if old < 11 and (e.get("poster") or {}).get("src") == "ishow":
				# iShow posters stored by v8 may be cut from wide photos: get them again
				try:
					os.remove(image_path(k, "poster"))
				except Exception:
					pass
				e.pop("poster", None)
			if old < 11:  # v11: new selection with art tiers, every programme is chosen again once
				e["chk"] = 0
				e["miss"] = 0
				n += 1
			elif old < 13 and (e.get("poster") or {}).get("src") == "tvsimera":
				# v13: tvsimera pictures are no longer official (one tier lower): chosen again
				e["poster"]["k"] = 1
				e["chk"] = 0
				n += 1
			elif old < 12 and " @" in k and (e.get("poster") or {}).get("src") in DB_POSTER_SOURCES:
				# v12: a local programme with a database poster: chosen again (its channel's key art comes first now)
				e["poster"]["k"] = 1
				e["chk"] = 0
				n += 1
		self.dirty = bool(n)
		try:
			with open(mark, "w") as f:
				f.write(str(RULES_VERSION))
		except Exception:
			pass
		log("[INDEX] new search rules (v%d): %d programme(s) will be searched again" % (RULES_VERSION, n))

	def get(self, key):
		with self.lock:
			return self.data.get(key)

	def update(self, key, **kw):
		with self.lock:
			e = self.data.setdefault(key, {})
			e.update(kw)
			self.dirty = True
			return e

	def alias(self, base_key):
		"""key of an already found image of this title on some channel (for screens that do not know the channel)"""
		now = time.time()
		c = getattr(self, "_alias", None)
		if c is None:
			c = self._alias = {}
		hit = c.get(base_key)
		if hit and now - hit[1] < 120:
			return hit[0]
		best = None
		with self.lock:
			if base_key in self.data and (self.data[base_key].get("poster") or self.data[base_key].get("backdrop")):
				best = (self.data[base_key].get("seen", 0), base_key)
			pre = base_key + " @"
			for k, e in self.data.items():
				if k.startswith(pre) and (e.get("poster") or e.get("backdrop")):
					if best is None or e.get("seen", 0) > best[0]:
						best = (e.get("seen", 0), k)
		c[base_key] = (best[1] if best else None, now)
		return best[1] if best else None

	def seen(self, key):
		with self.lock:
			e = self.data.get(key)
			if e is not None:
				now = int(time.time())
				if now - e.get("seen", 0) > 600:
					e["seen"] = now
					self.dirty = True

	def save(self, force=False):
		with self.lock:
			if not self.dirty or (not force and time.time() - self.last_save < 30):
				return
			tmp = self.path + ".tmp"
			try:
				with open(tmp, "w") as f:
					json.dump(self.data, f, ensure_ascii=False, separators=(",", ":"))
				os.replace(tmp, self.path)
				self.dirty = False
				self.last_save = time.time()
			except Exception as e:
				log("[INDEX] save failed: %s" % e)

	def due(self, key, now=None):
		"""True if this event should be (re)searched now"""
		now = now or time.time()
		e = self.get(key)
		if not e:
			return True
		chk = e.get("chk", 0)
		waits = []
		for t in ("poster", "backdrop"):
			it = e.get(t)
			if not it or not os.path.exists(image_path(key, t)):
				waits.append(min(RECHECK_MISSING_MAX, RECHECK_MISSING * (2 ** min(6, e.get("miss", 0)))))
			elif it.get("s", 0) < GOOD_SCORE:
				waits.append(RECHECK_WEAK)
			else:
				waits.append(RECHECK_GOOD)
		return now - chk >= min(waits)

# ================================================================ AutoDB (programmes of the next hours, read from the EPG)
def _bouquet_services():
	out = []
	for fn in ("/etc/enigma2/userbouquet.favourites.tv",):
		try:
			with open(fn, "r", errors="ignore") as f:
				for line in f:
					if line.startswith("#SERVICE "):
						ref = line[9:].strip()
						if ref.startswith("1:64:") or ref.startswith("1:320:") or ":0:0:0:0:0:0:0:0:" in ref[:30]:
							continue
						out.append(ref)
		except Exception:
			pass
	return out[:AUTODB_MAX_SERVICES]

def autodb_run(eng):
	"""eng: the Engine or the Frontend (request / services / backlog)"""
	if not IN_ENIGMA:
		return
	epg = eEPGCache.getInstance()
	refs = list(dict.fromkeys(_bouquet_services() + list(eng.services.keys())))
	n = 0
	for ref in refs:
		try:
			name = eng.services.get(ref) or ServiceReference(ref).getServiceName()
			events = epg.lookupEvent(["IBDCTESX", (ref, 0, -1, AUTODB_HOURS_AHEAD * 60)]) or []
		except Exception:
			continue
		for ev in events:
			if not ev or not ev[4]:
				continue
			info = parse_event(ev[4], ev[6] or "", ev[5] or "", name)
			if eng.request(info, prio=2):
				n += 1
		while eng.backlog() > 40:  # do not flood: wait for the workers
			time.sleep(5)
		time.sleep(0.2)
	log("[AutoDB] %d services, %d events queued" % (len(refs), n))

def _release_memory():
	"""gives the memory of the decoded pictures / pages back to the system (small boxes swap otherwise)"""
	try:
		import gc
		gc.collect()
		if _libc:
			_libc[0].malloc_trim(0)
	except Exception:
		pass

try:
	import ctypes
	_libc = [ctypes.CDLL("libc.so.6")]
except Exception:
	_libc = []

# ================================================================ ENGINE
class Engine(object):
	def __init__(self):
		_heavy()
		self.q = queue.PriorityQueue()
		self.pending = {}
		self.lock = threading.Lock()
		self.updates = deque()
		self.index = Index(INDEX_FILE)
		self.started = False
		self.seq = 0
		self.pool = None
		self.services = {}
		self.active = 0
		self.net_ready = threading.Event()
		self.bg = threading.Semaphore(1)

	def start(self):
		with self.lock:
			if self.started:
				return
			self.started = True
		self.pool = SourcePool(SOURCE_WORKERS)
		_memory_load()
		for i in range(JOB_WORKERS):
			t = threading.Thread(target=self._worker, name="GlamJob%d" % i)
			t.daemon = True
			t.start()
		t = threading.Thread(target=self._autodb, name="GlamAutoDB")
		t.daemon = True
		t.start()
		t = threading.Thread(target=self.selftest, name="GlamTest")
		t.daemon = True
		t.start()
		log("[ENGINE] started: folder=%s, UI language=%s" % (path_folder, UI_LANG))

	def selftest(self):
		"""one-time network check from inside enigma2 (written to the log)"""
		import socket
		try:
			t0 = time.time()
			v6 = test_ipv6()
			log("[NET] IPv6 %s (%.1fs) -> %s" % ("works" if v6 else "not working", time.time() - t0, "IPv4 + IPv6" if v6 else "IPv4 only"))
			self.net_ready.set()
			t0 = time.time()
			socket.getaddrinfo("api.themoviedb.org", 443)
			dns = time.time() - t0
			t0 = time.time()
			ok = self.pool.submit(_tmdb, "/configuration", {})
			done, _ = wait([ok], timeout=30)
			res = "ok" if (done and ok.result()) else ("timeout" if not done else "no answer")
			log("[TEST] dns %.2fs, tmdb %s in %.2fs (requests %s, socket default timeout %s, threads %d)" % (dns, res, time.time() - t0,
				getattr(requests, "__version__", None), socket.getdefaulttimeout(), threading.active_count()))
		except Exception as e:
			log("[TEST] failed: %s" % e)
		finally:
			self.net_ready.set()

	def busy(self):
		return bool(self.pending) or self.active > 0

	def backlog(self):
		return self.q.qsize()

	def request(self, info, prio=1, force=False):
		"""prio: 0 = shown and missing, 1 = shown (refresh), 2 = prefetch / AutoDB"""
		key = info["key"]
		if not force and not self.index.due(key):
			return False
		self.start()
		with self.lock:
			old = self.pending.get(key)
			if old is not None and old <= prio:
				return False
			self.pending[key] = prio
			self.seq += 1
			self.q.put((prio, -self.seq, key, info))  # newest first inside the same priority
		return True

	def _worker(self):
		_nice_thread()
		self.net_ready.wait(5)
		while True:
			prio, _s, key, info = self.q.get()
			with self.lock:
				p = self.pending.get(key)
				if p is None or p < prio:  # a newer request with a higher priority exists
					continue
				self.active += 1
			gated = prio >= 1  # refreshes and prefetch: one at a time, with a pause, so that the GUI keeps the CPU
			if gated:
				self.bg.acquire()
			try:
				log("[JOB] %s (prio %d, queue %d)" % (key, prio, self.q.qsize()))
				self.process(info)
			except Exception as e:
				import traceback
				log("[ENGINE] %s : %s\n%s" % (key, e, traceback.format_exc()))
			finally:
				with self.lock:
					self.pending.pop(key, None)
					self.active -= 1
				self.index.save()
				_memory_save()
				_release_memory()
				if gated:
					time.sleep(BG_PAUSE)
					self.bg.release()

	def _collect(self, futs, done, cands, stats):
		for f in done:
			if f in futs:
				name = futs.pop(f)
				try:
					r = f.result() or []
					cands += r
					stats.append("%s:%d" % (name[4:], len(r)))
				except Exception as e:
					stats.append("%s:ERR" % name[4:])
					log("[%s] %s" % (name, e))

	def gather(self, info, on_fast=None):
		"""runs all sources in parallel. on_fast(cands) is called as soon as the fast API sources have answered,
		so that an image can be shown in a few seconds; the slower web sources may replace it afterwards."""
		futs = {}
		for fn in FAST_SOURCES + SLOW_SOURCES:  # fast ones are submitted first
			futs[self.pool.submit(fn, info)] = fn.__name__
		fast = [f for f, n in futs.items() if n in FAST_NAMES]
		cands, stats = [], []
		done, _ = wait(fast, timeout=30)
		self._collect(futs, done, cands, stats)
		if on_fast is not None:
			try:
				on_fast(list(cands))
			except Exception as e:
				log("[ENGINE] phase 1: %s" % e)
		done, _ = wait(list(futs), timeout=90)
		self._collect(futs, done, cands, stats)
		for name in futs.values():
			stats.append("%s:TIMEOUT" % name[4:])
		return cands, stats

	def _select(self, info, cands, res_log):
		"""chooses with the art tiers (the kind of picture first, then the score) and keeps what is shown
		unless something clearly better comes: no flip-flopping between similar pictures"""
		key = info["key"]
		entry = self.index.get(key) or {}
		found_any = False
		cands = with_crops(cands)
		for typ in ("poster", "backdrop"):
			ranked = rank_candidates(info, cands, typ)
			cur = entry.get(typ) or {}
			dest = image_path(key, typ)
			have = os.path.exists(dest)
			cur_tier, cur_s, cur_valid = cur.get("k", 1 if not cur.get("c") else 2), cur.get("s", 0), have
			if have and cur.get("u"):
				now = next(((t, sc) for t, sc, c in ranked if c["url"] == cur["u"]), None)
				present = any(c["url"] == cur["u"] for c in cands if c["type"] == typ)
				if now is not None:
					cur_tier, cur_s = now  # the stored picture with the current rules
				elif present:
					cur_valid = False  # rejected (or too weak) under the current rules: replace it
				# not found at all this time (a source did not answer): keep it as it is
			official = cur.get("o", 1 if cur.get("src") == "channel" and cur.get("k") == 0 else 0)
			if have and cur_valid and official and typ == "poster" and info["local"] and info["kind"] != "movie":
				# the official poster of its channel is shown: only another official poster replaces it, never a database /
				# Wikipedia / web picture, even when the channel's site did not answer this time ("Παρθένα Ζωή": antenna.gr 403)
				ranked = sorted([(t if (t == 0 and not c.get("crop") and (c["source"] == "channel" or _is_official(c))) else max(t, 1), sc, c)
					for t, sc, c in ranked], key=lambda x: (x[0], -x[1]))
			if have and cur.get("u") and ranked and ranked[0][2]["url"] == cur["u"]:
				cur.update(s=ranked[0][1], k=ranked[0][0])
				self.index.update(key, **{typ: cur})
				found_any = True
				res_log[typ] = "keep(%s %s %.2f)" % (cur.get("src"), TIER_NAMES.get(cur_tier), cur_s)
				continue
			tries = [(t, sc, c, False) for t, sc, c in ranked[:4]]
			if not have or not cur_valid:
				tries += [(t, sc, c, True) for t, sc, c in ranked[:2]]  # pictures with a black half: only when there is nothing else
			done = False
			for t, sc, c, dark_ok in tries:
				if have and not better_than_stored((t, sc), cur_tier, cur_s, cur_valid):
					break
				if download(c["url"], dest, typ, allow_dark=dark_ok, tall=bool(c.get("tall")) and not c.get("crop")):
					self.index.update(key, **{typ: {"u": c["url"], "s": sc, "k": t, "src": c["source"], "l": c["lang"], "ts": int(time.time()), "c": 1 if c.get("crop") else 0,
						"o": 1 if t == 0 and not c.get("crop") and (c["source"] == "channel" or _is_official(c)) else 0}})
					self.updates.append(key)
					res_log[typ] = "%s %s %.2f%s" % (c["source"], TIER_NAMES.get(t), sc, " (replaced %s %s %.2f)" % (cur.get("src"), TIER_NAMES.get(cur_tier), cur_s) if have else "")
					done = have = True
					break
			if have:
				found_any = True
				if not done and typ not in res_log:
					res_log[typ] = "keep(%s %s %.2f)" % (cur.get("src"), TIER_NAMES.get(cur_tier), cur_s)
			elif typ not in res_log:
				res_log[typ] = "none"
		return found_any

	def process(self, info):
		key = info["key"]
		t0 = time.time()
		res_log = {}
		t1 = []
		def phase1(cands):
			self._select(info, cands, res_log)
			t1.append(time.time() - t0)
		cands, stats = self.gather(info, on_fast=phase1)
		found_any = self._select(info, cands, res_log)
		e = self.index.get(key) or {}
		miss = 0 if (e.get("poster") and e.get("backdrop")) else e.get("miss", 0) + 1
		rating = pick_rating(info, cands)
		if rating and rating != e.get("r"):
			self.index.update(key, r=rating)
			self.updates.append(key)  # rating widgets
		self.index.update(key, chk=int(time.time()), miss=miss, t=info["title"], seen=int(time.time()))
		log("[SEARCH] %s | q=%s | %s | poster=%s backdrop=%s | first %.1fs, total %.1fs" % (key, info["queries"][:3], " ".join(sorted(stats)),
			res_log.get("poster"), res_log.get("backdrop"), t1[0] if t1 else 0, time.time() - t0))
		if LOG_LEVEL >= 2:
			for typ in ("poster", "backdrop"):
				top = sorted([(score(info, c), c["source"], c["lang"], c["url"]) for c in cands if c["type"] == typ and score(info, c) is not None], reverse=True)[:5]
				for t in top:
					log("    %s %.3f %s %s %s" % (typ, t[0], t[1], t[2], t[3][:110]), 2)
		return found_any

	# --------------------------------------------------- AutoDB (prefetch of the next hours) + housekeeping
	def add_service(self, sref, name=None):
		if sref and sref not in self.services and len(self.services) < 200:
			self.services[sref] = name

	def _autodb(self):
		_nice_thread()
		time.sleep(AUTODB_FIRST_RUN)
		while True:
			try:
				autodb_run(self)
			except Exception as e:
				log("[AutoDB] %s" % e)
			try:
				self.housekeeping()
			except Exception as e:
				log("[CLEAN] %s" % e)
			time.sleep(AUTODB_INTERVAL)

	def _retrim_once(self):
		"""one-time pass: removes the black frame of pictures stored by older versions"""
		mark = poster_folder + ".glam_trim1"
		if os.path.exists(mark) or Image is None:
			return
		n = 0
		for folder, typ in ((backdrop_folder, "backdrop"), (poster_folder, "poster")):
			for fn in os.listdir(folder):
				if not fn.endswith(".jpg"):
					continue
				p = folder + fn
				try:
					with Image.open(p) as im:
						im.load()
						framed = _trim_borders(im.convert("RGB")).size != im.size
					if framed and process_image(p, typ):
						n += 1
				except Exception:
					pass
				time.sleep(0.01)
		try:
			open(mark, "w").close()
		except Exception:
			pass
		log("[CLEAN] frame removed from %d stored picture(s)" % n)

	def _undark_once(self):
		"""one-time pass: pictures with a black half stored by older versions are removed and searched again"""
		mark = poster_folder + ".glam_dark1"
		if os.path.exists(mark) or Image is None:
			return
		n = 0
		for folder, typ in ((backdrop_folder, "backdrop"), (poster_folder, "poster")):
			for fn in os.listdir(folder):
				if not fn.endswith(".jpg"):
					continue
				p = folder + fn
				try:
					with Image.open(p) as im:
						im.load()
						bad = _dark_side(im.convert("RGB"))
					if bad:
						os.remove(p)
						key = fn[:-4]
						with self.index.lock:
							e = self.index.data.get(key)
							if e is not None:
								e.pop(typ, None)
								e["chk"] = 0
								self.index.dirty = True
						n += 1
				except Exception:
					pass
				time.sleep(0.01)
		try:
			open(mark, "w").close()
		except Exception:
			pass
		log("[CLEAN] %d picture(s) with a black half removed (searched again)" % n)

	def housekeeping(self):
		try:
			self._undark_once()
		except Exception as e:
			log("[CLEAN] undark: %s" % e)
		try:
			self._retrim_once()
		except Exception as e:
			log("[CLEAN] retrim: %s" % e)
		now = time.time()
		limit = now - CLEAN_DAYS * 86400
		removed = 0
		with self.index.lock:
			for key in list(self.index.data.keys()):
				e = self.index.data[key]
				if max(e.get("seen", 0), e.get("chk", 0)) < limit:
					for t in ("poster", "backdrop"):
						try:
							os.remove(image_path(key, t))
							removed += 1
						except Exception:
							pass
					del self.index.data[key]
					self.index.dirty = True
		for folder in (poster_folder, backdrop_folder):
			files = []
			for fn in os.listdir(folder):
				p = folder + fn
				if not os.path.isfile(p) or not (fn.endswith(".jpg") or fn.endswith(".tmp")):
					continue
				st = os.stat(p)
				key = fn[:-4]
				if fn.endswith(".tmp") and st.st_mtime < now - 600:
					os.remove(p)
					continue
				if fn.endswith(".jpg") and key not in self.index.data and st.st_mtime < limit:
					os.remove(p)  # old renderer files / orphans
					removed += 1
					continue
				if fn.endswith(".jpg"):
					e = self.index.data.get(key, {})
					files.append((e.get("seen", st.st_mtime), st.st_size, p))
			total = sum(f[1] for f in files)
			files.sort()
			while files and total > MAX_FOLDER_MB * 1024 * 1024:
				_s, size, p = files.pop(0)
				try:
					os.remove(p)
					total -= size
					removed += 1
				except Exception:
					pass
		self.index.save(force=True)
		_memory_save(force=True)
		log("[CLEAN] %d file(s) removed" % removed)

# ================================================================ SEARCH PROCESS (daemon) + GUI FRONT-END
# The searches (network, JSON, image decoding / resizing) run in a separate low-priority process, so that they
# never take the Python lock of enigma2: the GUI only sends small requests over a UNIX socket and shows the files.
#   enigma2 (GUI)  --{"r": [title, short, long, channel], "p": prio} / {"s": key}-->  daemon
#   enigma2 (GUI)  <--{"u": key} (new picture) / {"b": busy, "q": queued}----------   daemon
# The daemon owns the index and the memory files, exits with enigma2 and runs only once. If it cannot be started
# (no python3, crashes...) the same engine runs inside enigma2, as before.
SOCK_PATH = "/tmp/GlamPosters.sock"
LOCK_PATH = "/tmp/GlamPosters.lock"
DAEMON_NICE = 10
DAEMON_MAX_FAILS = 3          # daemon failures within DAEMON_FAIL_WINDOW -> the engine runs inside enigma2
DAEMON_FAIL_WINDOW = 600

def _send_line(sock, obj):
	sock.sendall((json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))

def _read_lines(sock):
	buf = b""
	while True:
		data = sock.recv(65536)
		if not data:
			return
		buf += data
		while b"\n" in buf:
			line, buf = buf.split(b"\n", 1)
			if line.strip():
				try:
					yield json.loads(line.decode("utf-8"))
				except Exception:
					pass

def _python3():
	for p in (sys.executable, "/usr/bin/python3", "/usr/local/bin/python3", "/bin/python3"):
		if p and os.path.basename(p).startswith("python3") and os.access(p, os.X_OK):
			return p
	return None

def _daemon_main(ppid):
	import socket
	import signal
	try:
		import fcntl
		lockf = open(LOCK_PATH, "w")
		fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)  # one daemon only
	except Exception:
		return
	try:
		os.nice(DAEMON_NICE)
	except Exception:
		pass
	try:
		threading.stack_size(512 * 1024)  # ~15 threads: the default 8 MB stacks are not needed
	except Exception:
		pass
	try:
		import subprocess
		subprocess.call(["ionice", "-c", "3", "-p", str(os.getpid())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
	except Exception:
		pass
	try:
		os.unlink(SOCK_PATH)
	except Exception:
		pass
	srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
	srv.bind(SOCK_PATH)
	srv.listen(4)
	eng = Engine()
	eng.start()
	clients = []
	clock = threading.Lock()

	def bye(*a):
		try:
			eng.index.save(force=True)
			_memory_save(force=True)
		except Exception:
			pass
		try:
			os.unlink(SOCK_PATH)
		except Exception:
			pass
		log("[DAEMON] stopped")
		os._exit(0)
	try:
		signal.signal(signal.SIGTERM, bye)
	except Exception:
		pass

	def serve(conn):
		try:
			for m in _read_lines(conn):
				if "r" in m:
					t, sh, ln, ch = (list(m["r"]) + ["", "", "", ""])[:4]
					eng.request(parse_event(t, sh, ln, ch or None), prio=int(m.get("p", 1)))
				elif "s" in m:
					eng.index.seen(m["s"])
				elif "x" in m:
					bye()  # the GUI searches by itself now: never two engines at the same time
		except Exception:
			pass
		with clock:
			if conn in clients:
				clients.remove(conn)
		try:
			conn.close()
		except Exception:
			pass

	def notify():
		last = None
		tick = 0
		while True:
			time.sleep(0.3)
			msgs = []
			while eng.updates:
				k = eng.updates.popleft()
				msgs.append({"u": k, "r": (eng.index.get(k) or {}).get("r")})
			st = (eng.busy(), eng.backlog())
			tick += 1
			if st != last or tick >= 15:
				msgs.append({"b": st[0], "q": st[1]})
				last = st
				tick = 0
			if not msgs:
				continue
			with clock:
				cl = list(clients)
			for c in cl:
				try:
					for m in msgs:
						_send_line(c, m)
				except Exception:
					with clock:
						if c in clients:
							clients.remove(c)
					try:
						c.close()
					except Exception:
						pass

	def watchdog():
		while True:
			time.sleep(5)
			try:
				os.kill(ppid, 0)
				alive = os.getppid() == ppid
			except Exception:
				alive = False
			if not alive:
				bye()

	for fn, nm in ((notify, "GlamNotify"), (watchdog, "GlamWatch")):
		t = threading.Thread(target=fn, name=nm)
		t.daemon = True
		t.start()
	log("[DAEMON] started (pid %d, enigma2 %d)" % (os.getpid(), ppid))
	while True:
		conn, _ = srv.accept()  # blocking: an idle GUI (nothing to ask for minutes) is normal
		with clock:
			clients.append(conn)
		t = threading.Thread(target=serve, args=(conn,), name="GlamClient")
		t.daemon = True
		t.start()

class _IndexView(Index):
	"""read-only copy of the daemon's index (only for alias look-ups), reloaded in the background when it changes"""
	def __init__(self, path):
		self.path = path
		self.lock = threading.RLock()
		self.data = {}
		self.dirty = False
		self.mtime = 0
		self.checked = 0
		self.loading = False

	def refresh(self):
		now = time.time()
		if self.loading or now - self.checked < 30:
			return
		self.checked = now
		try:
			mt = os.path.getmtime(self.path)
		except Exception:
			return
		if mt == self.mtime:
			return
		self.loading = True

		def load():
			try:
				with open(self.path) as f:
					d = json.load(f)
				with self.lock:
					self.data = d
					self.mtime = mt
					self._alias = {}
			except Exception:
				pass
			self.loading = False
		t = threading.Thread(target=load, name="GlamIdxView")
		t.daemon = True
		t.start()

	def alias(self, base_key):
		self.refresh()
		return Index.alias(self, base_key)

class Frontend(object):
	"""what the GUI talks to: the daemon (default) or, as a fallback, the engine inside enigma2"""
	def __init__(self):
		self.updates = deque()
		self.services = {}
		self.local = None
		self.sock = None
		self.started = False
		self.lock = threading.Lock()
		self.outq = queue.Queue(1000)
		self.connected = threading.Event()
		self.fails = []
		self._busy = False
		self._queued = 0
		self.view = None
		self.proc = None
		self.ratings = {}

	# ---- the API used by the GUI and AutoDB
	def request(self, info, prio=1, force=False):
		self.start()
		if self.local is not None:
			return self.local.request(info, prio, force)
		ev = info.get("ev")
		if not ev:
			return False
		try:
			self.outq.put_nowait({"r": list(ev), "p": prio})
		except queue.Full:
			return False
		return True

	def seen(self, key):
		if self.local is not None:
			self.local.index.seen(key)
		elif self.started:
			try:
				self.outq.put_nowait({"s": key})
			except queue.Full:
				pass

	def alias(self, base_key):
		if self.local is not None:
			return self.local.index.alias(base_key)
		if self.view is None:
			self.view = _IndexView(INDEX_FILE)
		return self.view.alias(base_key)

	def add_service(self, sref, name=None):
		if sref and sref not in self.services and len(self.services) < 200:
			self.services[sref] = name

	def rating(self, key):
		"""[rating 0-10, votes] of a programme, or None"""
		if self.local is not None:
			return (self.local.index.get(key) or {}).get("r")
		if key in self.ratings:
			return self.ratings[key]
		if self.view is None:
			self.view = _IndexView(INDEX_FILE)
		self.view.refresh()
		return (self.view.get(key) or {}).get("r")

	def busy(self):
		if self.local is not None:
			return self.local.busy()
		return self._busy or not self.outq.empty()

	def backlog(self):
		if self.local is not None:
			return self.local.backlog()
		return self._queued + self.outq.qsize()

	# ---- start: daemon, or the engine inside enigma2
	def start(self):
		with self.lock:
			if self.started:
				return
			self.started = True
		if not (USE_DAEMON and IN_ENIGMA and _python3()):
			self._go_local("daemon %s" % ("disabled" if not USE_DAEMON else "not possible here"))
			return
		for fn, nm in ((self._reader, "GlamIPC"), (self._writer, "GlamIPCw"), (self._autodb, "GlamAutoDB")):
			t = threading.Thread(target=fn, name=nm)
			t.daemon = True
			t.start()

	def _go_local(self, why):
		s = self.sock or self._connect()
		if s is not None:
			try:
				_send_line(s, {"x": 1})  # stop the daemon: one engine only
				s.close()
			except Exception:
				pass
		if self.proc is not None:
			try:
				self.proc.terminate()
			except Exception:
				pass
		eng = Engine()
		eng.updates = self.updates
		eng.services = self.services
		self.local = eng
		eng.start()
		self.connected.set()  # releases the writer, which now hands the requests to the local engine
		log("[ENGINE] searching inside enigma2 (%s)" % why)

	def _spawn(self):
		import subprocess
		me = os.path.abspath(__file__)
		if me.endswith((".pyc", ".pyo")) and os.path.exists(me[:-1]):
			me = me[:-1]
		env = dict(os.environ)
		env.update({"GLAM_LANG": UI_LANG, "GLAM_REGION": UI_REGION, "GLAM_FOLDER": path_folder, "GLAM_LOCALE": lng or ""})
		self.proc = subprocess.Popen([_python3(), me, "daemon", str(os.getpid())], stdin=subprocess.DEVNULL,
			stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, cwd="/", env=env)
		p = self.proc
		t = threading.Thread(target=p.wait, name="GlamReap")  # no zombie when it exits
		t.daemon = True
		t.start()

	def _connect(self):
		import socket
		s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
		try:
			s.connect(SOCK_PATH)
			return s
		except Exception:
			s.close()
			return None

	def _failed(self, why):
		now = time.time()
		self.fails = [t for t in self.fails if now - t < DAEMON_FAIL_WINDOW] + [now]
		log("[DAEMON] %s" % why)
		return len(self.fails) >= DAEMON_MAX_FAILS

	def _reader(self):
		_nice_thread()
		while self.local is None:
			s = self._connect()
			if s is None:
				try:
					self._spawn()
				except Exception as e:
					if self._failed("cannot start: %s" % e):
						break
					time.sleep(10)
					continue
				for i in range(40):  # up to 10 s for the daemon to listen
					time.sleep(0.25)
					s = self._connect()
					if s is not None:
						break
				if s is None:
					if self._failed("did not start"):
						break
					continue
			self.sock = s
			self.connected.set()
			log("[DAEMON] connected", 2)
			try:
				for m in _read_lines(s):
					if "u" in m:
						if m.get("r"):
							self.ratings[m["u"]] = m["r"]
						self.updates.append(m["u"])
					if "b" in m:
						self._busy = bool(m["b"])
						self._queued = int(m.get("q", 0))
			except Exception:
				pass
			self.connected.clear()
			self.sock = None
			self._busy = False
			try:
				s.close()
			except Exception:
				pass
			if self._failed("connection lost"):
				break
			time.sleep(2)
		if self.local is None:
			self._go_local("the search process failed %d times" % len(self.fails))

	def _writer(self):
		_nice_thread()
		while True:
			m = self.outq.get()
			while True:
				if self.local is not None:
					if "r" in m:
						t, sh, ln, ch = (list(m["r"]) + ["", "", "", ""])[:4]
						self.local.request(parse_event(t, sh, ln, ch or None), prio=m.get("p", 1))
					else:
						self.local.index.seen(m["s"])
					break
				s = self.sock
				if s is None:
					self.connected.wait(5)
					continue
				try:
					_send_line(s, m)
					break
				except Exception:
					try:
						s.shutdown(2)  # the reader notices and reconnects
					except Exception:
						pass
					time.sleep(1)

	def _autodb(self):
		"""the EPG is read inside enigma2; the daemon gets the events as normal requests"""
		_nice_thread()
		time.sleep(AUTODB_FIRST_RUN)
		while self.local is None:
			try:
				autodb_run(self)
			except Exception as e:
				log("[AutoDB] %s" % e)
			time.sleep(AUTODB_INTERVAL)

engine = Frontend()

# ================================================================ GUI SIDE (main thread only)
_watchers = {}     # key -> set of renderers showing it
_pump = {"timer": None}

def _pump_tick():
	try:
		while engine.updates:
			key = engine.updates.popleft()
			for r in list(_watchers.get(key, ())):
				try:
					r.onImageUpdated(key)
				except Exception as e:
					log("[GUI] %s" % e, 2)
	finally:
		t = _pump["timer"]
		if t is not None:
			if engine.busy() or engine.updates:
				t.start(400, True)
			elif _watchers:
				t.start(3000, True)

def _pump_start():
	if not IN_ENIGMA:
		return
	if _pump["timer"] is None:
		_pump["timer"] = eTimer()
		try:
			_pump["timer"].callback.append(_pump_tick)
		except AttributeError:
			_pump["conn"] = _pump["timer"].timeout.connect(_pump_tick)
	if not _pump["timer"].isActive():
		_pump["timer"].start(400, True)

def _clean_name(name):
	return (name or "").replace("\xc2\x86", "").replace("\xc2\x87", "").replace("\x86", "").replace("\x87", "")

def _transparent(widget):
	"""a widget that paints no background of its own (only its picture / its children)"""
	try:
		widget.setTransparent(1)
	except Exception:
		pass

class GlamPosters(Renderer):
	def __init__(self):
		Renderer.__init__(self)
		self.nxts = 0
		self.usedImage = "poster"
		self.key = None
		self.loaded = None
		self.picload = None
		self.decoding = None
		self.queued = None
		self.last_event = None
		self.wanted = False
		self.canal = [None, None, None, None, None, None]  # kept for skins/converters that read it
		self.skin_scale = False
		self.ratingImages = RATING_IMAGES
		self.ratingBar = None
		self.ratingShown = None
		self.ratingFormat = "{rating}"
		self.alphatest = 0

	GUI_WIDGET = ePixmap

	def createWidget(self, parent):
		# usedText="...": the widget is a real eLabel, so every Label attribute of the skin
		# (font, colours, backgroundColor with its transparency, transparent, halign, borders...) works as on any Label.
		# usedImage (poster, backdrop, rating stars) is a picture widget, with the picture attributes of the skin
		a = dict(self.skinAttributes or [])
		if "usedText" in a or a.get("usedImage") == "ratingtext":
			return eLabel(parent)
		return ePixmap(parent)

	def applySkin(self, desktop, parent):
		attribs = []
		for (attrib, value) in self.skinAttributes:
			if attrib == "nexts":
				self.nxts = int(value)
			elif attrib == "usedImage":
				value = {"stars": "rating"}.get(value, value)
				self.usedImage = value if value in ("backdrop", "rating", "ratingtext") else "poster"
			elif attrib == "usedText":
				self.usedImage = "ratingtext"  # a Label with the rating: usedText="{source}: {rating}/10"
				self.ratingFormat = value or "{rating}"
			elif attrib == "ratingImages":
				self.ratingImages = value if value.startswith("/") else "/usr/share/enigma2/" + value
			elif attrib == "ratingFormat":
				self.ratingFormat = value
			elif attrib == "alphatest":
				self.alphatest = {"on": 1, "blend": 2}.get(value, 0)  # also for the star bars
				attribs.append((attrib, value))
			else:
				if attrib in ("scale", "scaleFlags"):
					self.skin_scale = True  # the skin decides how the picture fills the widget
				attribs.append((attrib, value))
		if self.usedImage == "ratingtext":
			# an eLabel: picture attributes do not apply to it
			attribs = [(a, v) for a, v in attribs if a not in ("alphatest", "scale", "scaleFlags", "pixmap")]
		self.skinAttributes = attribs
		self.isz = isz_poster if self.usedImage == "poster" else isz_backdrop
		return Renderer.applySkin(self, desktop, parent)

	# ---------------------------------------------- event of the widget
	def _get_event(self):
		src = self.source
		sref = None
		name = None
		ev = None
		if isinstance(src, ServiceEvent):
			sref = src.getCurrentService()
			if not self.nxts:
				ev = src.event
		elif isinstance(src, CurrentService):
			sref = src.getCurrentServiceRef() if hasattr(src, "getCurrentServiceRef") else NavigationInstance.instance.getCurrentlyPlayingServiceReference()
		elif isinstance(src, EventInfo):
			sref = NavigationInstance.instance.getCurrentlyPlayingServiceReference()
			if not self.nxts:
				ev = getattr(src, "event", None) or (src.getEvent() if hasattr(src, "getEvent") else None)
		else:  # Event and anything that has .event
			ev = getattr(src, "event", None)
			if self.nxts:
				ev = None
				sref = NavigationInstance.instance.getCurrentlyPlayingServiceReference()
			# else: the channel of an EPG event is unknown here (the playing service is NOT the event's channel)
		if sref is not None and not (isinstance(src, Event) and not isinstance(src, (ServiceEvent, EventInfo)) and not self.nxts):
			try:
				name = _clean_name(ServiceReference(sref).getServiceName())
			except Exception:
				name = None
		if ev is not None:
			try:
				return (ev.getEventName() or "", ev.getShortDescription() or "", ev.getExtendedDescription() or "", ev.getBeginTime(), name, sref)
			except Exception:
				pass
		if sref is None:
			return None
		try:
			events = eEPGCache.getInstance().lookupEvent(["IBDCTESX", (sref.toString(), 0, -1, -1)])
		except Exception:
			events = None
		if not events or len(events) <= self.nxts:
			return None
		e = events[self.nxts]
		return (e[4] or "", e[6] or "", e[5] or "", e[1], name, sref)

	def changed(self, what):
		if not self.instance:
			return
		if what[0] == self.CHANGED_CLEAR:
			self._hide()
			return
		try:
			ev = self._get_event()
		except Exception as e:
			log("[GUI] event: %s" % e, 2)
			ev = None
		if not ev or not ev[0]:
			self._hide()
			return
		title, short, ext, begin, name, sref = ev
		self.canal = [name, begin, title, ext, short, None]
		info = parse_event(title, short, ext, name)
		search = True
		if not info["group"]:  # the channel is unknown here (e.g. some EPG screens): reuse what was found on a channel
			k = engine.alias(info["base_key"])
			if k and k != info["key"]:
				info = EventInfo2(info, key=k)
				search = False
		self.canal[5] = info["key"]
		if sref is not None:
			try:
				engine.add_service(sref.toString(), name)
			except Exception:
				pass
		self._watch(info["key"])
		if self.usedImage in ("rating", "ratingtext"):
			exists = self._show_rating(info["key"])
			if exists:
				engine.seen(info["key"])
		else:
			path = image_path(info["key"], self.usedImage)
			exists = os.path.exists(path)
			if exists:
				self._show_file(path)
				engine.seen(info["key"])
			else:
				self._hide(keep_key=True)
		if search:
			prio = (1 if exists else 0) + (1 if self.nxts else 0)
			engine.request(info, prio=prio)
		_pump_start()

	def _watch(self, key):
		if self.key == key:
			return
		if self.key is not None:
			ws = _watchers.get(self.key)
			if ws is not None:
				ws.discard(self)
				if not ws:
					_watchers.pop(self.key, None)
		self.key = key
		if key is not None:
			_watchers.setdefault(key, set()).add(self)

	def onImageUpdated(self, key):
		if key == self.key and self.usedImage in ("rating", "ratingtext"):
			self._show_rating(key)
		elif key == self.key:
			path = image_path(key, self.usedImage)
			if os.path.exists(path):
				self._show_file(path)

	# ---------------------------------------------- rating: the skin's star bar, filled up to the rating
	def _show_rating(self, key):
		"""True when the rating of the programme is known (and shown)"""
		r = engine.rating(key)
		if not r or not self.instance:
			self._hide(keep_key=True)
			return False
		value = max(0.0, min(10.0, float(r[0])))
		shown = (value, tuple(r))
		if self.ratingShown != shown:
			if self.usedImage == "ratingtext":
				self._rating_text(r)
			else:
				self._rating_stars(value)
			self.ratingShown = shown
		self.wanted = True
		self.instance.show()
		return True

	def _rating_stars(self, value):
		"""the widget shows the empty bar (with the skin's alphatest / transparent / scale); the filled bar (same size)
		is a child seen through a frame cut to the rating, blended like the widget"""
		size = self.instance.size()
		w, h = size.width(), size.height()
		if self.ratingBar is None:
			try:
				alpha = self.alphatest or 2  # star bars have transparency: blended when the skin does not say otherwise
				if not self.alphatest:
					self.instance.setAlphatest(alpha)
				if not self.skin_scale:
					self.instance.setScale(1)  # the bar fills the widget
				self.instance.setPixmapFromFile(self.ratingImages + "_empty.png")
				frame = eWidget(self.instance)
				frame.move(ePoint(0, 0))
				_transparent(frame)  # paints nothing of its own: only cuts the filled bar
				bar = ePixmap(frame)
				bar.move(ePoint(0, 0))
				bar.resize(eSize(w, h))
				_transparent(bar)
				bar.setAlphatest(alpha)
				bar.setScale(1)
				bar.setPixmapFromFile(self.ratingImages + "_filled.png")
				bar.show()
				self.ratingBar = (frame, bar)
			except Exception as e:
				log("[GUI] rating images %s: %s" % (self.ratingImages, e))
				self.ratingBar = False
		if self.ratingBar:
			frame = self.ratingBar[0]
			frame.resize(eSize(max(0, int(round(w * value / 10.0))), h))
			frame.show()

	def _rating_text(self, r):
		votes = int(r[1]) if len(r) > 1 else 0
		try:
			text = self.ratingFormat.format(rating="%.1f" % float(r[0]), votes="{:,}".format(votes).replace(",", "."),
				source=r[2] if len(r) > 2 else "", stars="★" * int(round(float(r[0]) / 2.0)))
		except Exception:
			text = "%.1f" % float(r[0])
		self.instance.setText(text)  # the widget itself is the label

	def _hide(self, keep_key=False):
		self.wanted = False
		if self.instance:
			self.instance.hide()
		self.loaded = None
		if not keep_key:
			self._watch(None)

	# ---------------------------------------------- display (async decoding, no flicker, never stays hidden)
	def _show_file(self, path):
		try:
			mt = os.path.getmtime(path)
		except Exception:
			return
		sig = (path, mt)
		self.wanted = True
		if self.loaded == sig:
			self.instance.show()
			return
		if self.picload is None and ePicLoad is not None:
			try:
				self.picload = ePicLoad()
				try:
					self.picload.PictureData.get().append(self._decoded)
				except AttributeError:
					self._pl_conn = self.picload.PictureData.connect(self._decoded)
				# decode at the stored size (no letterbox bars): the widget then stretches it to its own size,
				# like loadJPG + scale always did, unless the skin sets its own "scale"
				iw, ih = [int(x) for x in self.isz.split(",")]
				self.picload.setPara((iw, ih, 1, 1, False, 1, "#00000000"))
			except Exception as e:
				log("[GUI] ePicLoad unavailable: %s" % e, 2)
				self.picload = False
		if self.picload:
			if self.decoding:
				self.queued = sig
				return
			self.decoding = sig
			try:
				busy = self.picload.startDecode(path)
			except TypeError:
				busy = self.picload.startDecode(path, True)
			except Exception:
				busy = 1
			if busy:  # decoder busy or failed: plain synchronous loading
				self.decoding = None
				self._set_pixmap(loadJPG(path), sig)
		else:
			self._set_pixmap(loadJPG(path), sig)

	def _decoded(self, picInfo=None):
		sig = self.decoding
		self.decoding = None
		try:
			ptr = self.picload.getData()
		except Exception:
			ptr = None
		if self.queued and self.queued != sig:
			nxt = self.queued
			self.queued = None
			self._show_file(nxt[0])
			return
		self.queued = None
		if ptr is not None and sig and self.wanted and self.key and sig[0] == image_path(self.key, self.usedImage):
			self._set_pixmap(ptr, sig)

	def _set_pixmap(self, ptr, sig):
		if ptr is None or not self.instance:
			return
		if not self.skin_scale:
			try:
				self.instance.setScale(1)  # fill the whole widget (stretched), as the skin's size asks
			except Exception:
				pass
		self.instance.setPixmap(ptr)
		self.instance.show()
		self.loaded = sig

	def onHide(self):
		pass

	def destroy(self):
		self._watch(None)
		self.picload = None
		try:
			Renderer.destroy(self)
		except Exception:
			pass

# ================================================================ CLI TEST
def _cli():
	global LOG_LEVEL, LOG_FILE
	if len(sys.argv) < 3:
		print(__doc__ or "usage: GlamPosters.py parse|search title [short] [long] [channel]")
		return
	cmd = sys.argv[1]
	a = sys.argv[2:] + ["", "", "", ""]
	if cmd == "epg":
		# real EPG data of the receiver (OpenWebif): python3 GlamPosters.py epg "The Chase" [channel]
		words = sorted([w for w in re.split(r"\W+", a[0]) if len(w) > 3], key=len, reverse=True)
		found = {}
		for term in [a[0], strip_accents(a[0])] + words[:2] + [strip_accents(w) for w in words[:2]]:
			try:
				_heavy()
				js = requests.get("http://127.0.0.1/api/epgsearch", params={"search": term, "full": 1}, timeout=10).json()
			except Exception as e:
				print("OpenWebif not reachable: %s" % e)
				return
			for e in js.get("events") or []:
				if a[1] and norm(a[1]) not in norm(e.get("sname") or ""):
					continue  # another channel
				sim = similarity(norm(a[0]), norm(e.get("title") or ""))
				if norm(a[0]) and norm(a[0]) in norm(e.get("title") or ""):
					sim = max(sim, 0.9)
				found[(e.get("sname"), e.get("title"), e.get("begin_timestamp"))] = (sim, e)
			if any(v[0] >= 0.9 for v in found.values()):
				break
		evs = [e for sim, e in sorted(found.values(), key=lambda x: -x[0]) if sim >= 0.6]
		if not evs:
			print("no EPG event found for %s%s" % (a[0], " on %s" % a[1] if a[1] else ""))
			for sim, e in sorted(found.values(), key=lambda x: -x[0])[:5]:
				print("   similar: %s | %s (%.2f)" % (e.get("sname"), e.get("title"), sim))
			return
		e = evs[0]
		a = [e.get("title") or "", e.get("shortdesc") or "", e.get("longdesc") or "", e.get("sname") or ""]
		print("EPG: %s | %s | %s" % (a[3], a[0], (a[2] or a[1])[:150].replace("\n", " ")))
		print("EPG short: %s" % a[1][:200].replace("\n", " "))
		cmd = "search"
	info = parse_event(a[0], a[1], a[2], a[3] or None)
	print(json.dumps(info, ensure_ascii=False, indent=1))
	if cmd == "search":
		LOG_LEVEL = 2
		LOG_FILE = "/dev/stdout"
		eng = Engine()
		eng.pool = SourcePool(SOURCE_WORKERS)
		cands, stats = eng.gather(info)
		print("sources:", " ".join(sorted(stats)))
		cands = with_crops(cands)
		if "--dump" in sys.argv:
			# a test case for the selection: real candidates of this event (tests/golden)
			fn = "/tmp/gp_case_%s.json" % re.sub(r"\W+", "_", info["key"])[:60]
			with open(fn, "w") as f:
				json.dump({"info": dict(info), "cands": [dict((k, v) for k, v in c.items() if not k.startswith("_")) for c in cands], "expect": {"poster": "", "backdrop": ""}}, f, ensure_ascii=False, indent=0)
			print("case written: %s" % fn)
		for typ in ("poster", "backdrop"):
			ranked = rank_candidates(info, cands, typ)
			print("\n%s:" % typ.upper())
			for t, sc, c in ranked[:8]:
				print("  %-2s %.3f %-14s %-5s %s" % (TIER_NAMES.get(t), sc, c["source"] + ("/crop" if c.get("crop") else ""), c["lang"], c["url"]))
				score(info, c)
				print("        " + ", ".join(c.get("_why", [])))
			for c in cands:
				if c["type"] == typ and c["source"] == "channel" and not c.get("crop") and score(info, c) is None:
					print("  rejected channel image: %s" % c["url"])

if __name__ == "__main__":
	if len(sys.argv) > 2 and sys.argv[1] == "daemon":
		_daemon_main(int(sys.argv[2]))
	else:
		_cli()
