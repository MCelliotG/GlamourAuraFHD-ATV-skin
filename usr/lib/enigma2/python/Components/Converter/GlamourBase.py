# GlamourBase converter (Python 3)
# Modded and recoded by MCelliotG for use in Glamour skins or standalone
# If you use this Converter for other skins and rename it, please keep the lines above adding your credits below

from Components.Converter.Converter import Converter
from Components.Element import cached
from Components.Converter.Poll import Poll
from ServiceReference import ServiceReference
from enigma import eAVControl, iServiceInformation, iPlayableService, eServiceReference, iRdsDecoder
from Tools.Transponder import ConvertToHumanReadable
try:
	from Tools.DAB import dabMetadata
except ImportError:
	dabMetadata = None
from Components.config import config
import json
import os
import re
import socket
import threading
import time
import unicodedata
from time import monotonic
from urllib.parse import unquote, urlsplit

# /proc/stb/vmpeg values read by all the GlamourBase widgets of a moment (the infobars have ~25 of them)
_VALUE_TTL = 0.3
_values = {}

# -------------------------------------------------------------------
# ICY metadata of internet radios (for players that do not pass the stream tags, e.g. ServiceApp)
# -------------------------------------------------------------------
# The current "Artist - Song" is read from the station itself in a background thread: a short second
# connection that reads only up to the first metadata block (a few KB) and closes, at most every
# ICY_REFRESH seconds, and only while a widget that shows it is on screen.
ICY_REFRESH = 15
ICY_RETRY = 60            # after a failure / a station without ICY metadata
ICY_TIMEOUT = 6
ICY_MAX_METAINT = 256 * 1024
_icy = {"lock": threading.Lock(), "data": {}, "busy": False, "bitrate": {}}


_GREEK_LETTER = re.compile("[\u0370-\u03ff\u1f00-\u1fff]")


def fixMojibake(text):
	"""Greek (or any UTF-8) text that a station sent in one encoding and the player read in another:
	'ÌÇÔÑÏÐÁÍÏÓ' (Windows-1253 read as Latin-1) -> 'ΜΗΤΡΟΠΑΝΟΣ', 'ÎÎ·ÏÏÎ¿' (UTF-8 read as Latin-1) -> 'Μητρο'.
	Text that is already right, or Latin text with a few accents (Café, Grönemeyer), stays as it is."""
	if not text or all(ord(c) < 128 for c in text) or _GREEK_LETTER.search(text):
		return text
	raw = None
	for codec in ("cp1252", "latin-1"):
		try:
			raw = text.encode(codec)
			break
		except UnicodeEncodeError:
			continue
	if raw is None:
		return text
	try:
		fixed = raw.decode("utf-8")  # UTF-8 read as Latin-1: the bytes tell for sure
		if fixed != text:
			return fixed
	except UnicodeDecodeError:
		pass
	greek = raw.decode("cp1253", "replace")
	if "\ufffd" in greek:
		return text
	letters = [c for c in greek if c.isalpha()]
	count = sum(1 for c in letters if _GREEK_LETTER.match(c))
	# Windows-1253 read as Latin-1: only when the result is mostly Greek letters
	if count >= 3 and count >= 0.5 * len(letters):
		return greek
	return text


def _icyDecode(raw):
	try:
		return raw.decode("utf-8")
	except UnicodeDecodeError:
		# not UTF-8: Windows-1253 when that gives Greek, else Latin-1 (whatever the language of the menus)
		return fixMojibake(raw.decode("latin-1"))


def _icySplitUrl(url):
	"""enigma2 stream references may carry extra headers after '#' (e.g. #User-Agent=...)"""
	url, _, extra = url.partition("#")
	headers = {}
	for part in extra.split("&"):
		key, sep, value = part.partition("=")
		if sep and key.strip():
			headers[key.strip()] = unquote(value.strip())
	return url.strip(), headers


def _icyRequest(url, headers, deadline, redirects=3):
	"""(status headers dict, socket file) of an HTTP/ICY response; ICY 200 OK is accepted"""
	parts = urlsplit(url)
	host = parts.hostname
	port = parts.port or (443 if parts.scheme == "https" else 80)
	path = (parts.path or "/") + ("?" + parts.query if parts.query else "")
	sock = socket.create_connection((host, port), timeout=ICY_TIMEOUT)
	try:
		if parts.scheme == "https":
			import ssl
			context = ssl.create_default_context()
			context.check_hostname = False
			context.verify_mode = ssl.CERT_NONE  # public metadata only: old boxes often lack current CA certificates
			sock = context.wrap_socket(sock, server_hostname=host)
		lines = ["GET %s HTTP/1.0" % path, "Host: %s" % (parts.netloc.split("@")[-1]), "Icy-MetaData: 1",
			"User-Agent: %s" % headers.get("User-Agent", "VLC/3.0.20 LibVLC/3.0.20"), "Accept: */*", "Connection: close"]
		for key, value in headers.items():
			if key.lower() not in ("user-agent", "icy-metadata", "host", "connection"):
				lines.append("%s: %s" % (key, value))
		sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("utf-8", "ignore"))
		f = sock.makefile("rb")
		status = f.readline(1024).decode("latin-1", "replace").split()
		code = int(status[1]) if len(status) > 1 and status[1].isdigit() else 0
		hdr = {}
		while time.time() < deadline:
			line = f.readline(4096)
			if not line or line in (b"\r\n", b"\n"):
				break
			key, sep, value = line.decode("latin-1", "replace").partition(":")
			if sep:
				hdr[key.strip().lower()] = value.strip()
		if code in (301, 302, 303, 307, 308) and hdr.get("location") and redirects > 0:
			f.close()
			sock.close()
			return _icyRequest(hdr["location"], headers, deadline, redirects - 1)
		if code != 200:
			raise IOError("HTTP %s" % code)
		return hdr, f, sock
	except Exception:
		sock.close()
		raise


def _icyHeaderBitrate(hdr):
	"""the nominal bitrate (kbit/s) a Shoutcast/Icecast server announces: icy-br, else ice-audio-info; 0 if none"""
	for value in (hdr.get("icy-br", ""), (re.search(r"(?:^|;)\s*(?:ice-)?bitrate=([^;]+)", hdr.get("ice-audio-info", ""), re.I) or [None, ""])[1]):
		match = re.match(r"\s*(\d+(?:\.\d+)?)", value or "")
		if match:
			rate = float(match.group(1))
			if rate > 2000:  # a few servers give bit/s
				rate /= 1000.0
			if 0 < rate <= 2000:
				return int(round(rate))
	return 0


def _icyFetch(url):
	title = genre = ""
	try:
		deadline = time.time() + ICY_TIMEOUT * 2
		address, headers = _icySplitUrl(url)
		hdr, f, sock = _icyRequest(address, headers, deadline)
		try:
			bitrate = _icyHeaderBitrate(hdr)
			if bitrate:
				with _icy["lock"]:
					_icy["bitrate"][url] = bitrate
			genre = _icyDecode(hdr.get("icy-genre", "").encode("latin-1", "replace"))
			metaint = int(hdr.get("icy-metaint") or 0)
			if 0 < metaint <= ICY_MAX_METAINT:
				left = metaint
				while left > 0 and time.time() < deadline:
					chunk = f.read(min(left, 16384))
					if not chunk:
						break
					left -= len(chunk)
				size = f.read(1)
				if left == 0 and size:
					meta = f.read(size[0] * 16)
					match = re.search(rb"StreamTitle='(.*?)';", meta, re.S)
					if match:
						title = " ".join(_icyDecode(match.group(1)).split())
		finally:
			f.close()
			sock.close()
	except Exception:
		pass
	with _icy["lock"]:
		_icy["data"][url] = (time.time(), title, genre)
		_icy["busy"] = False


def icyMetadata(url):
	"""(title, genre) of an internet radio from its ICY metadata; read in the background, never blocks"""
	if not url:
		return "", ""
	now = time.time()
	with _icy["lock"]:
		hit = _icy["data"].get(url)
		due = hit is None or now - hit[0] > (ICY_REFRESH if (hit[1] or hit[2]) else ICY_RETRY)
		if due and not _icy["busy"]:
			_icy["busy"] = True
			if len(_icy["data"]) > 8:
				_icy["data"] = {k: v for k, v in _icy["data"].items() if k == url}
			_icy["data"][url] = (now, hit[1] if hit else "", hit[2] if hit else "")
			thread = threading.Thread(target=_icyFetch, args=(url,), name="GlamICY")
			thread.daemon = True
			thread.start()
	return (hit[1], hit[2]) if hit else ("", "")

def icyBitrate(url):
	"""bitrate (kbit/s) the server of an internet radio announces in its ICY/Icecast headers; 0 when unknown.
	Read with the ICY metadata in the background (for players such as ServiceApp that report no bitrate tag)."""
	if not url:
		return 0
	icyMetadata(url)
	with _icy["lock"]:
		return _icy["bitrate"].get(url, 0)


# -------------------------------------------------------------------
# Cover art of internet radios (RadioPicture)
# -------------------------------------------------------------------
# The picture for the song that is playing, saved under RADIOPICTURE_DIR; the converter returns its path.
# Works for internet radios (ICY/stream tags), DVB radios (RDS RadioText, RT+) and DAB (DLS). In order:
#   1. when the text names a song (Artist - Title, "Sie hören: X mit Y", RT+ ...): a search on Apple Music
#      (Greek store), Deezer and MusicBrainz (Cover Art Archive); the matching follows MCelliotG's
#      radiotext-coverart plugin for fm-dx-webserver, extended for Greek titles
#   2. internet radios: the station's own panel, SonicPanel (/cp/get_info.php?p=<port>) or AzuraCast
#      (/api/nowplaying/<station>); many panels give only the station logo, so they come second
#   3. DAB: the MOT slideshow picture, then the station logo the ensemble sends
#   4. the station logo: internet radios from the radio-browser.info directory (by the stream address,
#      then by name); DVB/DAB the picon of the service
# The network work runs in background threads; the widgets never wait for it.
RADIOPICTURE_DIR = "/tmp/glamradiopicture"
RADIOPICTURE_TIMEOUT = 5
RADIOPICTURE_RETRY = 60       # how often a station without a song title and without a picture is tried again
RADIOPICTURE_SONG_RETRY = 3600  # how often a song text without a picture is searched again
RADIOPICTURE_ARTIST = True    # a song in no catalogue: an album cover of its artist (before the station's picture)
RADIOPICTURE_FILES = 30       # pictures kept on disk
RADIOPICTURE_LOGOS = 100      # station logos kept on disk
RADIOPICTURE_LOGO_RETRY = 6 * 3600  # how often a station without a logo is looked up again
RADIOBROWSER_SERVERS = ("de1", "de2", "fi1", "at1", "nl1")
RADIOBROWSER_API = "https://%s.api.radio-browser.info/json/stations/%s"
PICON_PATHS = ("/media/usb/%s/", "/media/usb2/%s/", "/media/hdd/%s/", "/usr/share/enigma2/%s/", "/%s/", "/media/hdd/XPicons/%s/",
	"/media/usb/XPicons/%s/", "/usr/share/enigma2/XPicons/%s/", "/media/ba/%s/", "/media/cf/%s/")
RADIOPICTURE_USER_AGENT = "GlamourBase-RadioPicture/1.1 ( https://github.com/MCelliotG/GlamourAuraFHD-ATV-skin )"
# a line in the enigma2 log for every search (what was searched, what each catalogue answered): off by default.
# On with True here, or without editing: touch /etc/enigma2/glamour_radiopicture_debug (rm it to turn it off)
RADIOPICTURE_DEBUG = False
RADIOPICTURE_DEBUG_FLAG = "/etc/enigma2/glamour_radiopicture_debug"
MUSICBRAINZ_INTERVAL = 1.1  # seconds between MusicBrainz requests (its rule: at most one a second)
MUSICBRAINZ_PAUSE = 120  # seconds without MusicBrainz after it answers 503 (too many requests)
ITUNES_SEARCH = "https://itunes.apple.com/search"
DEEZER_SEARCH = "https://api.deezer.com/search"
MUSICBRAINZ_SEARCH = "https://musicbrainz.org/ws/2/recording"
COVERARTARCHIVE = "https://coverartarchive.org/release-group/%s/front-250"
_cover = {"lock": threading.Lock(), "data": {}, "last": {}, "panels": {}, "busy": False, "errors": [], "trace": [], "mbNext": 0.0,
	"logos": {}, "logoBusy": False, "picons": {}}
# placeholder pictures of the panels: not a cover
_COVER_PLACEHOLDERS = re.compile(r"(?:nocover|nodj|generic_song|default|placeholder|noimage|no_image)[^/]*$", re.I)

_GREEK = {
	"α": "a", "β": "v", "γ": "g", "δ": "d", "ε": "e", "ζ": "z", "η": "i", "θ": "th", "ι": "i", "κ": "k",
	"λ": "l", "μ": "m", "ν": "n", "ξ": "x", "ο": "o", "π": "p", "ρ": "r", "σ": "s", "ς": "s", "τ": "t",
	"υ": "y", "φ": "f", "χ": "h", "ψ": "ps", "ω": "o"
}
_GREEK_PAIRS = (("ου", "ou"), ("αι", "ai"), ("ει", "ei"), ("οι", "oi"), ("γγ", "ng"), ("γκ", "gk"))
_GREEK_WORD_START = (("μπ", "b"), ("ντ", "d"))


def _stripAccents(text):
	return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def greeklish(text):
	"""Greek letters in Latin, the way the Greek catalogue of Deezer writes them (Peggy Zina - Hanomaste)"""
	text = _stripAccents((text or "").lower())
	if not re.search("[α-ω]", text):
		return text
	for greek, latin in _GREEK_WORD_START:
		text = re.sub(r"(?<![α-ω])" + greek, latin, text)
	for greek, latin in _GREEK_PAIRS:
		text = text.replace(greek, latin)
	return "".join(_GREEK.get(c, c) for c in text)


def _matchKey(text):
	"""Text for comparing names whatever their script or spelling (ΝΤΑΛΑΡΑΣ, Ntalaras and Dalaras compare equal)"""
	text = greeklish(text).replace("'", "").replace("’", "").replace("!", "i").replace("$", "s")  # P!nk, Ke$ha
	text = text.replace("ı", "i").replace("ø", "o").replace("æ", "ae").replace("ß", "ss")  # letters without accents to strip
	text = re.sub(r"[^a-z0-9]+", " ", text)
	for spelled, sound in (("ch", "h"), ("kh", "h"), ("ph", "f"), ("ks", "x"), ("y", "i"), ("ou", "u"),
			("ei", "i"), ("oi", "i"), ("ai", "e"), ("mp", "b"), ("nt", "d"), ("gk", "g"), ("gg", "g"), ("w", "o")):
		text = text.replace(spelled, sound)
	text = re.sub(r"(.)\1+", r"\1", text)  # double letters: Kotsiras/Kotsirras, Gianni/Giani
	return " ".join(text.split())


def greeklishH(text):
	"""old-style Greeklish writes η as H (NOTHS SFAKIANAKHS = Νότης Σφακιανάκης): the same text with I for it, or ''
	when the text does not look like that (only for texts in capitals, where the catalogues cannot tell)"""
	if not text or re.search("[a-zα-ωά-ώ]", text) or not re.search(r"(?<=[A-Z])H", text):
		return ""
	# H after a letter is η (NH, KH, TH ...); at the start of a word it stays (HARIS: χ), and so do CH, PH and a TH
	# that starts a word (THE, THEODORIDOU: θ)
	return re.sub(r"(?<=[ABD-OQ-Z])H", lambda m: "H" if re.search(r"(?:^|[^A-Z])TH$", text[:m.end()]) else "I", text)


def _cleanTitle(text):
	cleaned = re.sub(r"\s*[\(\[].*$", "", text or "")
	cleaned = re.sub(r"\s+[-–—]\s.*$", "", cleaned)
	cleaned = re.sub(r"\s+(?:feat\.?|ft\.?|featuring|avec|με)\s.*$", "", cleaned, flags=re.I)
	return cleaned.strip() or (text or "")


def _leadArtist(artist):
	# the first of several artists: "A feat. B", "A x B", "A avec B", "A mit B", "A con B", "A με B" ...
	first = re.split(r"\s*(?:/|;|,|&|\+|\bfeat\.?|\bft\.?|\bfeaturing\b|\bvs\.?|\bx\b|\bavec\b|\bmit\b|\bcon\b|\bcom\b|"
		r"\bmet\b|\bμε\b|\bwith\b)\s*", artist, flags=re.I)[0].strip()
	return first or artist


def _fieldScore(candidate, wanted):
	if not candidate or not wanted:
		return 0
	if candidate == wanted:
		return 3
	if candidate in wanted or wanted in candidate:
		return 2 if min(len(candidate), len(wanted)) / float(max(len(candidate), len(wanted))) >= 0.5 else 1
	return 0


def _artistMatches(candidate, wanted):
	c, w = _matchKey(candidate), _matchKey(wanted)
	if not c or not w:
		return False
	if c in w or w in c:
		return True
	words = set(x for x in c.split() if len(x) >= 3)
	return any(x in words for x in w.split() if len(x) >= 3)


def _bestMatch(tracks, artist, title):
	best, bestTotal = None, -1
	wantArtist, wantTitle = _matchKey(artist), _matchKey(_cleanTitle(title))
	for track in tracks:
		titleScore = _fieldScore(_matchKey(_cleanTitle(track["title"])), wantTitle)
		if titleScore < 2 or not _artistMatches(track["artist"], artist):
			continue
		total = titleScore + _fieldScore(_matchKey(track["artist"]), wantArtist)
		if total > bestTotal:
			best, bestTotal = track, total
	return best


def splitArtistTitle(text):
	"""(artist, title) of a now-playing text, or None when it does not look like 'Artist - Title'"""
	text = " ".join((text or "").split()).split("|")[0].strip()
	prefix = re.match(r"^([^:]{1,15}):\s*(.+)$", text)  # Now On Air: ..., Τώρα: ...
	if prefix and re.search(r"\s[-–—]\s", prefix.group(2)):
		text = prefix.group(2).strip()
	repeat = re.match(r"^(.+?)(?:\s*[-–—,;|]?\s*\1)+$", text, re.I)
	if repeat:
		text = repeat.group(1).strip()
	text = re.sub(r"^\d{1,3}[.)]\s+", "", text)  # "21. BILLY PAUL - ..."
	match = re.search(r"\s[-–—]\s", text)
	if not match:
		return None
	artist, title = text[:match.start()].strip(), text[match.end():].strip()
	if not (2 <= len(artist) <= 60 and 2 <= len(title) <= 60):
		return None
	return artist, title


# what stations put before the song: "Now playing:", "Sie hören:", "En ce moment :", "Τώρα παίζει:" ...
# Phrases are removed with or without a colon; single words only with one ("Now: X - Y", not "Now United - Y").
_SONG_PREFIX = re.compile(r"^(?:(?:"
	r"now playing|now on air|on air now|on air|now on|playing now|current song|current track|you are listening to|"
	r"you're listening to|listening to|"  # English
	r"jetzt läuft|jetzt im radio|gerade läuft|läuft gerade|im moment|sie hören|sie hoeren|ihr hört|du hörst|"  # German
	r"en ce moment|à l'antenne|a l'antenne|vous écoutez|vous ecoutez|tu écoutes|en direct|"  # French
	r"ora in onda|in onda ora|in onda|stai ascoltando|state ascoltando|"  # Italian
	r"ahora suena|sonando ahora|estás escuchando|estas escuchando|en el aire|"  # Spanish
	r"agora a tocar|a tocar|tocando agora|"  # Portuguese
	r"nu op|nu speelt|teraz gramy|şimdi çalıyor|"  # Dutch, Polish, Turkish
	r"τώρα παίζει|παίζει τώρα|τώρα ακούτε|τώρα ακούς|στον αέρα"  # Greek
	r")\s*[:.\-–—]?\s+|(?:"
	r"now|playing|jetzt|nun|aktuell|maintenant|actuellement|adesso|ora|ahora|sonando|agora|tocando|nu|teraz|şimdi|"
	r"τώρα|ακούτε|ακούς|παίζει"
	r")\s*[:\-–—]\s*)", re.I)
# the word between artist and song in RDS texts that have no ' - ': "Pink mit So What", "So What von Pink",
# "Balance ton quoi par Angèle", "Title van Artist" ... Words that are frequent inside titles (de, di, con, and)
# are left out.
_SONG_WITH = re.compile(r"^(.+?)\s+(?:mit|avec|med)\s+(.+)$", re.I)  # Artist mit Title
_SONG_BY = re.compile(r"^(.+?)\s+(?:von|by|par|van|door|por|του|της|των|από|απο)\s+(.+)$", re.I)  # Title von Artist


def _unquote(text):
	return text.strip().strip("\"'„“”‚‘’«»").strip()


def songCandidates(text):
	"""(artist, title) pairs a now-playing text may mean, likeliest first (at most two).
	Handles 'Artist - Title', 'Station - Artist - Title', a 'Now playing:' prefix in many languages,
	'Artist mit/avec Title', 'Title von/by/par/van Artist', 'Title (Artist)' (RT+), 'Artist / Title';
	the search tries every pair in both orders."""
	text = " ".join((text or "").split()).split("|")[0].strip()
	if not text or len(text) > 120:
		return []
	pairs = []

	def add(artist, title):
		artist, title = _unquote(artist), _unquote(title)
		if 2 <= len(artist) <= 60 and 2 <= len(title) <= 60 and (artist, title) not in pairs:
			pairs.append((artist, title))

	stripped = _SONG_PREFIX.sub("", text, count=1).strip()
	parts = [p for p in re.split(r"\s[-–—]\s", stripped) if p.strip()]
	if len(parts) >= 3:  # 'NDR 2 - Artist - Title'
		add(parts[-2], parts[-1])
	song = splitArtistTitle(stripped) or splitArtistTitle(text)
	if song:
		add(*song)
	if not pairs:
		if len(stripped) <= 90:
			match = _SONG_WITH.match(stripped)  # Pink mit So What
			if match:
				add(match.group(1), match.group(2))
			match = _SONG_BY.match(stripped)  # So What von Pink
			if match:
				add(match.group(2), match.group(1))
		match = re.match(r"^(.+?)\s*\(([^()]+)\)$", stripped)  # RT+: Title (Artist)
		if match:
			add(match.group(2), match.group(1))
		match = re.match(r"^(.+?)\s+/\s+(.+)$", stripped)  # Artist / Title
		if match:
			add(match.group(1), match.group(2))
	return pairs[:2]


def _httpGet(url, binary=False, limit=2 * 1024 * 1024):
	import ssl
	from urllib.request import Request, urlopen
	context = ssl.create_default_context()
	context.check_hostname = False
	context.verify_mode = ssl.CERT_NONE  # public data only: old boxes often lack current CA certificates
	request = Request(url, headers={"User-Agent": RADIOPICTURE_USER_AGENT, "Accept": "*/*"})
	response = urlopen(request, timeout=RADIOPICTURE_TIMEOUT, context=context)
	try:
		data = response.read(limit + 1)
	finally:
		response.close()
	if len(data) > limit:
		raise IOError("response too large")
	return data if binary else json.loads(data.decode("utf-8", "replace"))


def _itunesTracks(params):
	from urllib.parse import urlencode
	params = dict(params, entity="song", country="GR")
	data = _httpGet(ITUNES_SEARCH + "?" + urlencode(params))
	return [{"artist": t.get("artistName") or "", "title": t.get("trackName") or "",
		"art": (t.get("artworkUrl100") or "").replace("100x100bb", "300x300bb")} for t in (data or {}).get("results") or []]


def _deezerTracks(query, limit):
	from urllib.parse import urlencode
	data = _httpGet(DEEZER_SEARCH + "?" + urlencode({"q": query, "limit": limit}))
	return [{"artist": (t.get("artist") or {}).get("name") or "", "title": t.get("title") or "",
		"art": (t.get("album") or {}).get("cover_medium") or ""} for t in (data or {}).get("data") or []]


def _luceneTerm(text):
	return '"%s"' % re.sub(r'[\\"]', " ", text).strip()


def _musicbrainzTracks(artist, title):
	from urllib.parse import urlencode
	# MusicBrainz allows one request a second and answers 503 to more: wait for the turn, pause after a 503
	now = time.time()
	if now < _cover["mbNext"] - MUSICBRAINZ_INTERVAL:
		raise IOError("paused after HTTP 503")
	if now < _cover["mbNext"]:
		time.sleep(_cover["mbNext"] - now)
	_cover["mbNext"] = time.time() + MUSICBRAINZ_INTERVAL
	# the artist's words in any order (ΚΑΜΠΑΚΑΚΗΣ ΗΛΙΑΣ = Ηλίας Καμπακάκης), the title as a phrase
	words = [_luceneTerm(w) for w in re.findall(r"\w+", artist, re.U) if len(w) > 1] or [_luceneTerm(artist)]
	query = "artist:(%s) AND recording:%s" % (" AND ".join(words), _luceneTerm(_cleanTitle(title)))
	try:
		data = _httpGet(MUSICBRAINZ_SEARCH + "?" + urlencode({"query": query, "fmt": "json", "limit": 10}))
	except Exception as err:
		if "503" in str(err):
			_cover["mbNext"] = time.time() + MUSICBRAINZ_PAUSE
		raise
	tracks = []
	for recording in (data or {}).get("recordings") or []:
		credit = " ".join(c.get("name", "") + c.get("joinphrase", "") for c in recording.get("artist-credit") or [])
		for release in recording.get("releases") or []:
			group = (release.get("release-group") or {}).get("id")
			if group:
				# the Cover Art Archive answers 404 when the album has no cover: then the next source is tried
				tracks.append({"artist": credit, "title": recording.get("title") or "", "art": COVERARTARCHIVE % group})
				break
	return tracks


def _swapped(name):
	"""ΚΑΜΠΑΚΑΚΗΣ ΗΛΙΑΣ -> ΗΛΙΑΣ ΚΑΜΠΑΚΑΚΗΣ: Greek stations often write the surname first; '' for other names"""
	words = name.split()
	return " ".join(words[::-1]) if len(words) == 2 else ""


def _searchProviders(artist, title):
	"""(name, search by artist, general search) of each catalogue, in order"""
	greek = bool(re.search("[Ͱ-Ͽἀ-῿]", artist + title))
	a, t = (greeklish(artist), greeklish(title)) if greek else (artist, title)

	def itunesSearch(term, **extra):
		# Apple's search interface finds nothing for most Greek names in capitals (ΑΝΤΩΝΗΣ ΡΕΜΟΣ): many Greek
		# artists are written in Latin there (Antonis Remos); then the same search in Latin letters
		params = dict({"term": term}, **extra)
		tracks = _itunesTracks(params)
		if not tracks and greek:
			params["term"] = greeklish(term)
			tracks = _itunesTracks(params)
		return tracks

	def deezerArtist():
		tracks = _deezerTracks('artist:"%s"' % a, 25)
		if not tracks and _swapped(a):  # 'artist:' wants the name in its order: dimos anastasiadis
			tracks = _deezerTracks('artist:"%s"' % _swapped(a), 25)
		return tracks
	itunes = ("itunes",
		lambda: itunesSearch(artist, attribute="artistTerm", limit=25),
		lambda: itunesSearch("%s %s" % (artist, _cleanTitle(title)), limit=10))
	# Deezer finds nothing in Greek letters: its Greek catalogue is written in Latin
	deezer = ("deezer",
		deezerArtist,
		lambda: _deezerTracks("%s %s" % (a, _cleanTitle(t)), 10))
	musicbrainz = ("musicbrainz", lambda: _musicbrainzTracks(artist, title), None)
	return itunes, deezer, musicbrainz


def _sameArtist(candidate, wanted):
	"""stricter than _artistMatches: the whole name (Pitsa Papadopoulou = ΠΙΤΣΑ ΠΑΠΑΔΟΠΟΥΛΟΥ), not one word of it"""
	c, w = _matchKey(candidate), _matchKey(wanted)
	return len(w) >= 5 and (c == w or (c.startswith(w + " ") or w.startswith(c + " ")) and len(c) >= 5)


def _searchCovers(artist, title):
	"""cover URLs of a song, best first: one per catalogue that knows it.
	On the way, an album cover of the artist is kept in _cover["artistArt"], for a song that no catalogue has."""
	interpretations = [(artist, title)]
	variant = (greeklishH(artist) or artist, greeklishH(title) or title)
	if variant != (artist, title):
		interpretations.append(variant)  # NOTHS SFAKIANAKHS -> NOTIS SFAKIANAKIS
	interpretations += [(t, a) for a, t in interpretations]  # some stations send 'Title - Artist'
	for interpretation in interpretations:
		wantArtist, wantTitle = _leadArtist(interpretation[0]), interpretation[1]
		for name, byArtist, general in _searchProviders(wantArtist, wantTitle):
			for search in (byArtist, general):
				if search is None:
					continue
				try:
					tracks = search()
					track = _bestMatch(tracks, wantArtist, wantTitle)
					if search is byArtist and not _cover.get("artistArt"):
						for t in tracks:
							if t["art"] and _sameArtist(t["artist"], wantArtist):
								_cover["artistArt"] = [t["art"]]
								break
					# what each catalogue answered, for the log: itunes:25 (results), deezer:5+ (a match)
					_cover["trace"].append("%s:%d%s" % (name, len(tracks), "+" if track and track["art"] else ""))
				except Exception as err:
					track = None
					_cover["errors"].append("%s: %s" % (name, str(err)[:80] or type(err).__name__))
				if track and track["art"]:
					yield track["art"]
					break


def _freeTextCovers(text):
	"""cover URLs for a text without a separator ('Προτιμώ Βίσση Άννα'): a free search on Apple Music and Deezer, and
	a result is taken only when its artist and its title together make up the text"""
	words = _matchKey(text).split()
	if not 2 <= len(words) <= 10:
		return
	greek = bool(re.search("[Ͱ-Ͽἀ-῿]", text))
	searches = (("itunes", lambda: _itunesTracks({"term": text, "limit": 10})),
		("deezer", lambda: _deezerTracks(greeklish(text) if greek else text, 10)))
	for name, search in searches:
		try:
			tracks = search()
		except Exception as err:
			_cover["errors"].append("%s: %s" % (name, str(err)[:80] or type(err).__name__))
			continue
		_cover["trace"].append("%s:%d" % (name, len(tracks)))
		for track in tracks:
			title = _matchKey(_cleanTitle(track["title"])).split()
			artist = set(_matchKey(track["artist"]).split())
			used = set(title) | artist
			if title and artist and set(title) <= set(words) and artist & set(words) and \
					len([w for w in words if w in used]) >= 0.75 * len(words) and track["art"]:
				yield track["art"]
				break


def _searchCover(artist, title):
	"""cover URL of a song, or ''"""
	return next(_searchCovers(artist, title), "")


def _panelCover(url):
	"""cover URL from the station's own panel; (found, url): found is False when the host has no known panel"""
	parts = urlsplit(url)
	host = (parts.hostname or "").lower()
	base = "https://" + parts.netloc.split("@")[-1].split(":")[0]
	segments = [s for s in parts.path.split("/") if s]
	with _cover["lock"]:
		known = _cover["panels"].get(host)
	tries = []
	# SonicPanel: https://host/<port>/stream or http://host:<port>/stream
	port = parts.port or (int(segments[0]) if segments and segments[0].isdigit() else 0)
	if port and known in (None, "sonicpanel"):
		tries.append(("sonicpanel", "%s/cp/get_info.php?p=%d" % (base, port)))
	# AzuraCast: https://host/listen/<station>/radio.mp3
	if len(segments) >= 2 and segments[0] == "listen" and known in (None, "azuracast"):
		tries.append(("azuracast", "%s/api/nowplaying/%s" % (base, segments[1])))
	for kind, api in tries:
		try:
			data = _httpGet(api)
		except Exception:
			continue
		if kind == "sonicpanel" and isinstance(data, dict) and "art" in data:
			art = data.get("art") or ""
		elif kind == "azuracast" and isinstance(data, dict) and "now_playing" in data:
			art = ((data.get("now_playing") or {}).get("song") or {}).get("art") or ""
		else:
			continue
		with _cover["lock"]:
			_cover["panels"][host] = kind
		if art and not _COVER_PLACEHOLDERS.search(urlsplit(art).path):
			return True, art
		return True, ""
	if tries and known is None:
		with _cover["lock"]:
			_cover["panels"][host] = "none"
	return False, ""


def _saveImage(art, folder, keep, svg=False):
	"""the picture at art saved in folder (the newest keep files are kept); its path"""
	import hashlib
	if not os.path.isdir(folder):
		os.makedirs(folder)
	path = os.path.join(folder, hashlib.md5(art.encode("utf-8")).hexdigest())
	for ext in (".jpg", ".png", ".svg"):
		if os.path.isfile(path + ext):
			return path + ext
	data = _httpGet(art, binary=True)
	head = data[:256].lstrip()
	if data.startswith(b"\x89PNG"):
		ext = ".png"
	elif data.startswith(b"\xff\xd8"):
		ext = ".jpg"
	elif svg and (head.startswith(b"<svg") or (head.startswith(b"<?xml") and b"<svg" in data[:2048])):
		ext = ".svg"
	else:
		raise IOError("not a PNG/JPEG picture")
	with open(path + ".tmp", "wb") as f:
		f.write(data)
	os.rename(path + ".tmp", path + ext)
	files = sorted((os.path.join(folder, n) for n in os.listdir(folder) if os.path.isfile(os.path.join(folder, n))),
		key=os.path.getmtime)
	for old in files[:-keep]:
		try:
			os.remove(old)
		except OSError:
			pass
	return path + ext


def _saveCover(art):
	return _saveImage(art, RADIOPICTURE_DIR, RADIOPICTURE_FILES)


def _tryCovers(arts):
	for art in arts:
		try:
			return _saveCover(art)
		except Exception:
			continue  # no such picture (Cover Art Archive 404) or a network error: next source
	return ""


def _isStationName(text, url):
	"""a text that is only the station's name or address (no song to look for)"""
	words = re.findall(r"[a-z0-9]+", greeklish(text))  # Greek letters too: ΡΟΖΑ ΔΗΜΗΤΡΗΣ ΜΗΤΡΟΠΑΝΟΣ is no station name
	host = (urlsplit(url).hostname or "") if url else ""
	return not words or len(words) <= 3 and any(len(w) >= 4 and w in host for w in words)


def _coverFetch(key, text, url):
	path, retry, songs, source = "", RADIOPICTURE_RETRY, [], "none"
	_cover["errors"], _cover["trace"], _cover["artistArt"] = [], [], []
	try:
		songs = songCandidates(text)
		if songs:
			retry = RADIOPICTURE_SONG_RETRY
		for song in songs:
			path = _tryCovers(_searchCovers(*song))
			if path:
				source = "catalogue"
				break
		free = " ".join(text.split())
		repeat = re.match(r"^(.+?)(?:\s*[-–—,;|]?\s*\1)+$", free, re.I)  # 'EDIP AKBAYRAM HAVA ... - EDIP AKBAYRAM HAVA ...'
		free = repeat.group(1).strip() if repeat else free
		if not songs and free and len(free) <= 60 and not _isStationName(free, url):
			retry = RADIOPICTURE_SONG_RETRY  # a text searched in the catalogues: not again for a while
			path = _tryCovers(_freeTextCovers(free))
			if path:
				source = "catalogue (free text)"
		if not path and url:
			found, art = _panelCover(url)
			if art:
				path = _tryCovers([art])
				source = "panel" if path else source
				if path and songs:
					retry = RADIOPICTURE_RETRY  # a panel picture: look again for the song's own cover
		if not path and RADIOPICTURE_ARTIST and _cover["artistArt"]:
			path = _tryCovers(_cover["artistArt"])  # the song is in no catalogue: an album of the artist (after the station's own panel)
			if path:
				source = "artist"
	except Exception as err:
		path = ""
		_cover["errors"].append("fetch: %s" % err)
	if (text or path) and (RADIOPICTURE_DEBUG or os.path.exists(RADIOPICTURE_DEBUG_FLAG)):
		print("[GlamourBase] RadioPicture: %r -> songs %s -> %s [%s]%s" % (text[:80], songs, source, " ".join(_cover["trace"]),
			" (errors: %s)" % "; ".join(_cover["errors"][:4]) if _cover["errors"] else ""))
	with _cover["lock"]:
		_cover["data"][(key, text)] = (time.time(), path, retry)
		_cover["last"][key] = path
		_cover["busy"] = False


def radioPicture(key, text, url=""):
	"""path of the picture of the song now playing on a station (key: its stream address or service
	reference; url: the stream address of an internet radio); fetched in the background, never blocks"""
	if not key or not text and not url:
		return ""  # no song and no panel to ask: nothing to look for
	now = time.time()
	with _cover["lock"]:
		hit = _cover["data"].get((key, text))
		due = hit is None or (hit[1] and not os.path.isfile(hit[1])) or now - hit[0] > hit[2] and (
			not hit[1] or not text)  # no picture yet, or a panel picture without a song title to tell a new song
		if due and not _cover["busy"]:
			_cover["busy"] = True
			_cover["inflight"] = (key, text)
			if len(_cover["data"]) > 64:
				_cover["data"] = {k: v for k, v in _cover["data"].items() if k[0] == key}
			_cover["data"][(key, text)] = (now, hit[1] if hit else "", hit[2] if hit else RADIOPICTURE_RETRY)
			thread = threading.Thread(target=_coverFetch, args=(key, text, url), name="GlamRadioPicture")
			thread.daemon = True
			thread.start()
		if hit and hit[1]:
			return hit[1]
		if _cover["busy"] and _cover.get("inflight") == (key, text):
			# the previous song's picture stays until the new one is known
			return _cover["last"].get(key, "")
		return ""


def _radioBrowser(query):
	"""an answer of the radio-browser.info directory, trying its servers in turn; None when none answers"""
	for server in RADIOBROWSER_SERVERS:
		try:
			return _httpGet(RADIOBROWSER_API % (server, query))
		except Exception:
			continue
	return None


def _logoCandidates(url, name):
	"""favicon addresses of the station, best first: found by its stream address, then by its name"""
	from urllib.parse import quote, urlencode
	variants = []
	for variant in (url, url.rstrip(";/"), re.sub(r"/;.*$", "/", url), re.sub(r"/;.*$", "", url)):
		if variant and variant not in variants:
			variants.append(variant)
	for variant in variants:
		stations = _radioBrowser("byurl?" + urlencode({"url": variant}))
		if stations is None:
			return  # the directory does not answer: try again later
		for station in stations:
			if station.get("favicon"):
				yield station["favicon"]
	clean = re.sub(r"\s*-\s*\d+\s*kbit/s.*$", "", name or "", flags=re.I).strip()
	if len(clean) < 3:
		return
	stations = _radioBrowser("byname/%s?%s" % (quote(clean), urlencode({"hidebroken": "true", "order": "clickcount",
		"reverse": "true", "limit": 20}))) or []
	want = _matchKey(clean)
	ranked = sorted((s for s in stations if s.get("favicon")), key=lambda s: (_matchKey(s.get("name", "")) != want,
		(s.get("countrycode") or "") not in ("GR", "CY")))
	for station in ranked[:3]:
		if _matchKey(station.get("name", "")) == want or want in _matchKey(station.get("name", "")):
			yield station["favicon"]


def _logoFetch(url, name):
	path = ""
	try:
		for art in _logoCandidates(url, name):
			try:
				path = _saveImage(art, os.path.join(RADIOPICTURE_DIR, "logos"), RADIOPICTURE_LOGOS, svg=True)
				break
			except Exception:
				continue
	except Exception:
		path = ""
	with _cover["lock"]:
		_cover["logos"][url] = (time.time(), path)
		_cover["logoBusy"] = False


def stationLogo(url, name):
	"""path of the logo of an internet radio, from the radio-browser.info directory; looked up in the background"""
	if not url:
		return ""
	now = time.time()
	with _cover["lock"]:
		hit = _cover["logos"].get(url)
		path = hit[1] if hit else ""
		if path and not os.path.isfile(path):
			path, hit = "", None
		due = hit is None or not path and now - hit[0] > RADIOPICTURE_LOGO_RETRY
		if due and not _cover["logoBusy"]:
			_cover["logoBusy"] = True
			_cover["logos"][url] = (now, "")
			thread = threading.Thread(target=_logoFetch, args=(url, name), name="GlamRadioLogo")
			thread.daemon = True
			thread.start()
		return path


def piconFile(ref, name, folder="picon"):
	"""the picon of a service: by its reference (the same names as the picons of the skin), then by its name"""
	if not ref:
		return ""
	key = (ref, folder)
	with _cover["lock"]:
		hit = _cover["picons"].get(key)
	if hit is not None and (not hit or os.path.isfile(hit)):
		return hit
	fields = ref.upper().split(":")[:10]
	names = []
	if len(fields) >= 10:
		names.append("_".join(fields).rstrip("_"))
		alt = list(fields)
		if alt[2] != "2":
			alt[2] = "1"
		if alt[0] in ("4097", "5001", "5002", "5003"):
			alt[0] = "1"
		names.append("_".join(alt).rstrip("_"))
	plain = _stripAccents(name or "").replace("&", "and").replace("+", "plus").replace("*", "star").lower()
	plain = re.sub("[^a-z0-9]", "", plain)
	if plain:
		names.append(plain)
	found = ""
	for candidate in names:
		for path in PICON_PATHS:
			picture = (path % folder) + candidate + ".png"
			if os.path.isfile(picture):
				found = picture
				break
		if found:
			break
	with _cover["lock"]:
		if len(_cover["picons"]) > 200:
			_cover["picons"].clear()
		_cover["picons"][key] = found
	return found


# -------------------------------------------------------------------
# Helpers / globals
# -------------------------------------------------------------------

def sp(text):
	if text:
		return text + " "
	return ""


# codec map
codecs = {
	-1: "N/A",
	0: "MPEG2",
	1: "AVC",
	2: "H263",
	3: "VC1",
	4: "MPEG4-VC",
	5: "VC1-SM",
	6: "MPEG1",
	7: "HEVC",
	8: "VP8",
	9: "VP9",
	10: "XVID",
	11: "N/A 11",
	12: "N/A 12",
	13: "DIVX 3.11",
	14: "DIVX 4",
	15: "DIVX 5",
	16: "AVS",
	17: "VCC",
	18: "VP6",
	19: "SPARK",
	20: "VCC",
}

satnames = (
	(179.7, 180.3, "Intelsat 18"),
	(177.7, 178.3, "Intelsat 10"),
	(175.5, 176.5, "NSS 11"),
	(173.5, 174.5, "Eutelsat 174A"),
	(171.7, 172.3, "Eutelsat 172B"),
	(168.7, 169.3, "Horizons 3e"),
	(166.7, 167.5, "Luch 5A"),
	(165.7, 166.3, "Intelsat 19"),
	(163.7, 164.3, "Optus 10"),
	(162.7, 163.4, "ChinaSat 19"),
	(161.7, 162.3, "Superbird B3"),
	(159.7, 160.3, "Optus D2"),
	(158.7, 159.3, "ABS 6"),
	(156.7, 157.5, "Intelsat 1R"),
	(155.7, 156.3, "Optus D3/10"),
	(153.7, 154.4, "JCSat 2B"),
	(151.7, 152.3, "Optus D1"),
	(150.4, 150.8, "BRIsat"),
	(149.7, 150.3, "JCSat 1C"),
	(145.7, 146.3, "Nusantara Satu"),
	(144.7, 145.4, "Express AMU7"),
	(142.7, 143.3, "Inmarsat-4F1"),
	(141.7, 142.3, "Apstar 9"),
	(139.7, 140.4, "Express AM5/AT2"),
	(137.7, 138.3, "Telstar 18 Vantage"),
	(135.7, 136.4, "JCSAT-16 & JSAT-136E"),
	(133.7, 134.3, "Apstar 6C"),
	(131.7, 132.3, "Vinasat 1/2 & JCSat 5A"),
	(130.4, 130.8, "ChinaSat 6C"),
	(129.7, 130.3, "ChinaSat 2D"),
	(128.4, 128.8, "LaoSat 1"),
	(127.7, 128.3, "JCSat 3A"),
	(124.7, 125.3, "ChinaSat 6D"),
	(123.7, 124.3, "JCSat 4B"),
	(120.7, 122.5, "AsiaSat 9"),
	(119.8, 120.3, "AsiaSat 6 & Thaicom 7"),
	(118.8, 119.7, "Thaicom & 4Bangabandhu 1"),
	(117.8, 118.3, "Telkom 3S"),
	(115.8, 116.3, "KoreaSat 6/7"),
	(115.3, 115.7, "ChinaSat 6E"),
	(112.7, 113.3, "KoreaSat 5/5A"),
	(110.3, 110.8, "ChinaSat 10"),
	(109.7, 110.2, "BSat 3A/3C/4A & JCSat 110A"),
	(107.5, 108.5, "SES 7/9 & Telkom 4"),
	(105.3, 105.8, "AsiaSat 7"),
	(104.8, 105.1, "Asiastar 1"),
	(103.4, 103.7, "ChinaSat 2C"),
	(102.7, 103.3, "Express AMU3"),
	(101.1, 101.7, "Chinasat 9B"),
	(100.0, 100.7, "AsiaSat 5"),
	(98.5, 98.8, "Thuraya 3"),
	(97.8, 98.4, "Chinasat 11"),
	(96.8, 97.7, "GSat 9"),
	(96.2, 96.7, "Express 103"),
	(94.7, 95.3, "SES 8/12"),
	(93.0, 93.8, "GSat 15/17"),
	(92.0, 92.5, "ChinaSat 9"),
	(91.3, 91.8, "Measat 3B/3D"),
	(88.8, 90.3, "Yamal 401"),
	(87.8, 88.3, "ST 2"),
	(87.2, 87.7, "ChinaSat 12"),
	(86.2, 86.8, "Kazsat 2"),
	(84.8, 85.5, "Intelsat 15"),
	(82.8, 83.3, "GSat 10/24/30"),
	(79.8, 80.4, "Express 80"),
	(78.3, 78.8, "Thaicom 6/8"),
	(76.3, 76.8, "Apstar 7"),
	(74.7, 75.4, "ABS 2/2A"),
	(73.7, 74.4, "GSat 18"),
	(71.7, 72.4, "Intelsat 22"),
	(70.3, 70.8, "Eutelsat 70B"),
	(69.8, 70.2, "Blagovest 3 & Raduga 1M-2"),
	(68.3, 68.8, "Intelsat 20"),
	(65.8, 66.3, "Intelsat 17"),
	(64.8, 65.3, "Amos 4"),
	(63.8, 64.4, "Intelsat 906 & Inmarsat-4F2"),
	(63.2, 63.6, "Astra 1G"),
	(62.8, 63.1, "G-Sat 7A"),
	(62.4, 62.7, "Inmarsat GX1"),
	(61.7, 62.3, "Intelsat 39"),
	(60.8, 61.2, "ABS 4"),
	(60.2, 60.4, "WGS 2"),
	(59.4, 59.8, "Ovzon 3"),
	(58.3, 58.7, "KazSat 3"),
	(56.8, 57.3, "NSS 12"),
	(56.4, 56.7, "Inmarsat GX4"),
	(55.0, 55.4, "Yamal 402 & GSat 8"),
	(54.6, 54.9, "Yamal 402"),
	(52.9, 53.3, "Express AM6 & Eutelsat 53A"),
	(52.7, 52.8, "Skynet 5D"),
	(52.3, 52.6, "Al Yah 1"),
	(51.8, 52.2, "TurkmenÄlem/MonacoSat"),
	(51.2, 51.7, "Belintersat 1"),
	(50.3, 50.7, "Eutelsat 50A"),
	(49.7, 50.2, "Türksat 4B"),
	(48.7, 49.3, "Yamal 601"),
	(47.8, 48.3, "GSat 19/31 & Eutelsat Quantum"),
	(47.6, 47.7, "Al Yah 2"),
	(45.7, 46.3, "AzerSpace 1"),
	(44.7, 45.3, "AzerSpace 2, Intelsat 38 & Cosmos 2520"),
	(43.7, 44.3, "Thuraya 2"),
	(42.4, 42.7, "Nigcomsat 1R"),
	(41.7, 42.3, "Türksat 3A/4A/5B/6A"),
	(39.8, 40.3, "Express AM7"),
	(38.7, 39.3, "HellasSat 3/4"),
	(37.9, 38.5, "Paksat MM1/1R"),
	(37.6, 37.8, "Athena Fidus"),
	(36.8, 37.3, "Sicral 2"),
	(35.7, 36.3, "Eutelsat 36C/36D & Express AMU1"),
	(32.9, 33.3, "Eutelsat 33F"),
	(31.4, 31.8, "Astra 5B"),
	(31.1, 31.3, "Hylas 2/3"),
	(30.7, 31.0, "Türksat 5A"),
	(30.2, 30.6, "Arabsat 5A/6A"),
	(28.0, 28.8, "Astra 2E/2F/2G"),
	(25.2, 26.3, "Badr 4/5/7/8 & Es'hail 1/2"),
	(24.3, 24.8, "Skynet 5B"),
	(22.5, 23.2, "Angosat 2"),
	(23.3, 23.8, "Astra 3B/3C"),
	(21.4, 21.8, "Eutelsat 21B & GovSat-1"),
	(19.8, 20.5, "Arabsat 5C"),
	(18.8, 19.5, "Astra 1M/1N/1P"),
	(16.6, 17.3, "Amos 17"),
	(15.6, 16.3, "Eutelsat 16D"),
	(12.7, 13.5, "HotBird 13F/13G"),
	(11.5, 11.9, "Sicral 1B"),
	(9.7, 10.3, "Eutelsat 10B"),
	(8.7, 9.3, "Eutelsat 9B & Ka-Sat 9A"),
	(6.7, 7.3, "Eutelsat 7C & Eutelsat Konnect"),
	(5.7, 6.3, "WGS 1"),
	(4.5, 5.4, "Astra 4A & SES 5"),
	(3.0, 3.6, "Eutelsat 3B"),
	(2.5, 2.9, "Rascom QAF 1R"),
	(1.4, 2.4, "BulgariaSat 1"),
	(-0.5, -1.2, "Thor 5/6/7 & Intelsat 10-02"),
	(-2.7, -3.3, "ABS 3A"),
	(-3.5, -4.5, "Dror 1 & Amos 7"),
	(-4.7, -5.4, "Eutelsat 5WB"),
	(-6.7, -7.2, "Nilesat 201/301 & Eutelsat 7WA"),
	(-7.3, -7.4, "Eutelsat 7 West A"),
	(-7.5, -7.7, "Eutelsat 7WA/8WB"),
	(-7.8, -8.3, "Eutelsat 8 West B"),
	(-10.7, -11.3, "Express AM44"),
	(-11.8, -12.2, "WGS 9"),
	(-12.3, -12.8, "Eutelsat 12 West G"),
	(-13.8, -14.3, "Express AM8"),
	(-14.8, -15.3, "Telstar 12 Vantage"),
	(-15.8, -16.3, "Luch 5B"),
	(-17.8, -18.3, "Intelsat 37e"),
	(-19.8, -20.3, "NSS 7"),
	(-21.8, -22.4, "SES 4"),
	(-24.2, -24.6, "Intelsat 905"),
	(-24.7, -25.2, "AlcomSat 1"),
	(-27.2, -27.8, "Intelsat 901"),
	(-29.3, -29.7, "Intelsat 904"),
	(-29.8, -30.5, "Hispasat 30W-5/30W-6"),
	(-31.2, -31.8, "Intelsat 25 & Intelsat 28"),
	(-33.3, -33.7, "Hylas 4"),
	(-34.2, -34.8, "Intelsat 35e"),
	(-35.7, -36.3, "Hispasat 36W-1"),
	(-37.2, -37.7, "Telstar 11N & NSS 10"),
	(-40.2, -40.8, "SES 6"),
	(-42.7, -43.5, "Sky Brasil 1"),
	(-44.7, -45.3, "Intelsat 14"),
	(-47.2, -47.8, "SES 14"),
	(-49.7, -50.4, "Intelsat 9/902"),
	(-52.7, -53.3, "Intelsat 23"),
	(-53.7, -54.3, "Inmarsat 3F5"),
	(-54.7, -55.2, "Inmarsat GX2"),
	(-55.3, -55.8, "Intelsat 34"),
	(-57.7, -58.3, "Intelsat 21"),
	(-59.7, -61.3, "Amazonas 2/3/5"),
	(-61.4, -61.7, "EchoStar 16"),
	(-62.8, -63.2, "Telstar 14R"),
	(-64.7, -65.3, "Eutelsat 65WA & Star One C2"),
	(-66.7, -67.5, "SES 10"),
	(-67.7, -68.3, "Echostar 23"),
	(-69.7, -70.3, "Star One C4/D2"),
	(-71.5, -72.3, "Arsat 1"),
	(-72.4, -72.8, "Nimiq 5"),
	(-73.7, -74.3, "Hispasat 74W-1"),
	(-74.7, -75.3, "Star One C3"),
	(-76.0, -76.5, "Intelsat 16"),
	(-76.7, -77.3, "QuetzSat 1"),
	(-78.5, -79.2, "Sky Mexico 1"),
	(-80.7, -81.3, "Arsat 2"),
	(-81.7, -82.3, "Nimiq 4"),
	(-82.7, -83.3, "AMC 18"),
	(-83.7, -84.3, "Star One D1"),
	(-84.7, -85.5, "Galaxy 17"),
	(-86.0, -86.4, "Sirius FM-5"),
	(-86.7, -87.5, "SES 2 & TKSat 1"),
	(-88.7, -89.3, "Galaxy 28/36"),
	(-90.7, -91.3, "Nimiq 6 & Galaxy 32"),
	(-92.7, -93.4, "Galaxy 35"),
	(-94.7, -95.4, "Galaxy 3C & Intelsat 30/31"),
	(-96.7, -97.4, "Galaxy 19"),
	(-97.5, -97.9, "Inmarsat 4F3"),
	(-98.8, -99.5, "Galaxy 16 & T11/T14"),
	(-100.7, -101.4, "SES 1 & T9S/T16"),
	(-102.9, -103.4, "SES 3/18 & T10/T12"),
	(-104.7, -105.4, "AMC 15, SES 11 & Echostar 105"),
	(-107.2, -107.6, "Anik F1R/G1"),
	(-109.7, -110.4, "Echostar 10/11"),
	(-110.8, -111.5, "Anik F2"),
	(-112.7, -113.4, "Eutelsat 113 West A"),
	(-114.6, -115.4, "Eutelsat 115 West B"),
	(-115.8, -116.3, "Sirius FM-6"),
	(-116.6, -117.4, "Eutelsat 117 West A/B"),
	(-118.7, -119.4, "Anik F3, T8 & Echostar 14"),
	(-120.7, -121.4, "Galaxy 31"),
	(-122.7, -123.4, "Galaxy 18"),
	(-124.7, -125.4, "Galaxy 30"),
	(-126.7, -127.4, "Galaxy 37 & Horizons 4"),
	(-128.7, -129.4, "SES 15"),
	(-130.7, -131.4, "SES 21"),
	(-132.7, -133.4, "Galaxy 33"),
	(-134.7, -135.4, "SES 19"),
	(-138.7, -139.4, "SES 22"),
	(-168.7, -169.4, "NSS 6"),
	(-176.7, -177.4, "NSS 9")
)

_SAT_XML_CACHE = None
_SAT_XML_RE = re.compile(r'<sat name="(.*?)" position="(-?\d+)"')
_SAT_XML_PATH = "/etc/tuxbox/satellites.xml"


def _load_satellite_xml():
	global _SAT_XML_CACHE
	if _SAT_XML_CACHE is not None:
		return
	cache = {}
	try:
		with open(_SAT_XML_PATH, "r", encoding="utf-8") as f:
			for line in f:
				m = _SAT_XML_RE.search(line)
				if m:
					try:
						pos = int(m.group(2))
						cache[pos] = m.group(1)
					except ValueError:
						continue
	except Exception:
		cache = {}
	_SAT_XML_CACHE = cache


# -------------------------------------------------------------------
# GlamourBase Converter
# -------------------------------------------------------------------

class GlamourBase(Poll, Converter, object):
	TYPE_MAP = {
		"FreqInfo": 0, "Orbital": 1, "ResCodec": 2,
		"PidInfoDec": 3, "PidInfoHex": 4, "PidInfoDecHex": 5,
		"HDRInfo": 6, "VideoCodec": 7, "Fps": 8, "VideoSize": 9,
		"Is2160": 10, "Is1440": 11, "Is1080": 12, "Is720": 13,
		"Is576": 14, "Is480": 15, "Is360": 16, "Is288": 17,
		"Is240": 18, "Is144": 19, "IsProgressive": 20, "IsInterlaced": 21,
		"StreamUrl": 22, "StreamType": 23, "IsStreaming": 24,
		"HasMPEG2": 25, "HasAVC": 26, "HasH263": 27, "HasVC1": 28,
		"HasMPEG4VC": 29, "HasHEVC": 30, "HasMPEG1": 31, "HasVP8": 32,
		"HasVP9": 33, "HasVP6": 34, "HasDIVX": 35, "HasXVID": 36,
		"HasSPARK": 37, "HasAVS": 38, "HasVCC": 39, "IsSDR": 40,
		"IsHDR": 41, "IsHDR10": 42, "IsHLG": 43,
		"IsDAB": 44, "IsDABPlus": 45, "DABSid": 46, "DABEid": 47,
		"DABProtection": 48, "DABEnsemble": 49,
		"DABGenre": 50, "DABLanguage": 51, "DABReceiver": 52,
		"DABPayloadPID": 53, "DABMot": 54, "HasMOT": 54, "hasMOT": 54,
		# Legacy aliases retained for existing skin XML.
		"DABSID": 46, "DABEID": 47, "DABMOT": 54,
		"RadioTextIfNoEvent": 55, "RtpTextIfNoEvent": 56,
		"DABSidHex": 57, "DABPTY": 58,
		"RadioTextOrEvent": 59, "RtpTextOrEventDescription": 60,
		"IsRadioTextRDS": 61, "IsRadioTextDLS": 62, "IsRadioTextEPG": 63,
		"IsRadioTextMETA": 70,
		"IsRadioService": 64, "DABSampleRate": 65, "DABChannelMode": 66,
		"DABStereo": 67, "IsStereo": 68, "IsJointStereo": 69, "RadioOrbital": 1,
		"RadioPicture": 71, "HasRadioPicture": 72, "DABSlide": 73, "RadioDisplayRotate": 74
	}
	for key, value in TYPE_MAP.items():
		locals()[key.upper()] = value

	def __init__(self, type):
		Converter.__init__(self, type)
		Poll.__init__(self)
		self._lastRadioText = None
		self._lastDisplayText = None
		self.poll_interval = 1000
		self.poll_enabled = True
		self.tp = None
		self.tpinfo = None
		self.tpDataUpdate = None
		self.converterName = type
		self.type = self.TYPE_MAP.get(type, 0)
		if type == "RadioDisplayRotate" or type.startswith("RadioDisplayRotate:"):
			self.type = self.RADIODISPLAYROTATE
			self._radioDisplayReference = None
			self._radioDisplayStarted = 0.0
			self._radioDisplayFields = self.parseRadioDisplayFields(type.partition(":")[2])
		textTokens = [name for name, value in self.TYPE_MAP.items() if value in (46, 47, 48, 49, 50, 51, 52, 53, 57, 58, 65, 66)]
		self.dabTemplatePattern = re.compile(r"\b(?:" + "|".join(re.escape(token) for token in sorted(textTokens, key=len, reverse=True)) + r")\b")
		self.isDABTemplate = bool(self.dabTemplatePattern.search(type))
		self.isRdsText = self.type in (self.RADIOTEXTIFNOEVENT, self.RTPTEXTIFNOEVENT, self.RADIOTEXTOREVENT, self.RTPTEXTOREVENTDESCRIPTION, self.ISRADIOTEXTRDS, self.ISRADIOTEXTDLS, self.ISRADIOTEXTEPG, self.ISRADIOTEXTMETA)
		if self.type in (self.RADIOTEXTIFNOEVENT, self.RTPTEXTIFNOEVENT):
			self.poll_enabled = False
		self.isRadioPicture = self.type in (self.RADIOPICTURE, self.HASRADIOPICTURE, self.DABSLIDE)

	# ------- COMMON VARIABLES / HELPERS -------

	def _read_value(self, path, base=16):
		now = monotonic()
		hit = _values.get((path, base))
		if hit is not None and now - hit[0] <= _VALUE_TTL:
			return hit[1]
		try:
			with open(path, "r") as f:
				value = int(f.read().strip(), base)
		except (OSError, ValueError):
			value = None
		_values[(path, base)] = (now, value)
		return value

	def _textProperty(self):
		self._readsText = True
		return self.getText()

	def _booleanProperty(self):
		self._readsBoolean = True
		return self.getBoolean()

	def _pollUnchanged(self):
		"""True when a poll would not change what the widgets show (they are then not redrawn)"""
		if not (getattr(self, "_readsText", False) or getattr(self, "_readsBoolean", False)):
			return False
		try:
			signature = (self.getText() if getattr(self, "_readsText", False) else None,
				self.getBoolean() if getattr(self, "_readsBoolean", False) else None)
		except Exception:
			return False
		if signature == getattr(self, "_lastSignature", None):
			return True
		self._lastSignature = signature
		return False

	def videowidth(self, info):
		width = self._read_value("/proc/stb/vmpeg/0/xres")
		if width is None or width in (-1, 4294967295):
			width = eAVControl.getInstance().getResolutionX(0)
		return width if width not in (-1, 4294967295) else ""

	def videoheight(self, info):
		height = self._read_value("/proc/stb/vmpeg/0/yres")
		if height is None or height in (-1, 4294967295):
			height = eAVControl.getInstance().getResolutionY(0)
		return height if height not in (-1, 4294967295) else ""

	def proginfo(self, info):
		progrs = self._read_value("/proc/stb/vmpeg/0/progressive")
		if progrs is None or progrs == -1:
			progrs = eAVControl.getInstance().getProgressive()
		if progrs == 1:
			return "p"
		if progrs == 0:
			return "i"
		return ""

	def videosize(self, info):
		xres = self.videowidth(info)
		yres = self.videoheight(info)
		prog = self.proginfo(info)
		if xres and yres and prog:
			return f"{xres}x{yres}{prog}"
		return ""

	def framerate(self, info):
		fps = self._read_value("/proc/stb/vmpeg/0/framerate", base=10)
		if fps is None or fps <= 0 or fps == -1:
			fps = eAVControl.getInstance().getFrameRate(0)
		if fps and fps != -1:
			val = f"{fps / 1000:.3f}".rstrip("0").rstrip(".")
			return f"{val} fps"
		return ""

	def videocodec(self, info):
		return codecs.get(info.getInfo(iServiceInformation.sVideoType), "N/A")

	def hdr(self, info):
		gamma_map = {0: "SDR", 1: "HDR", 2: "HDR10", 3: "HLG"}
		return gamma_map.get(info.getInfo(iServiceInformation.sGamma), "")

	def frequency(self, tp):
		freq = (tp.get("frequency") or 0) + 500
		return str(freq // 1000) if freq else ""

	def terrafreq(self, tp):
		if not tp:
			return ""
		return str(((tp.get("frequency") or 0) + 1) // 1000000)

	def channel(self, tpinfo):
		return str(tpinfo.get("channel", ""))

	def symbolrate(self, tp):
		if not tp:
			return ""
		return str((tp.get("symbol_rate") or 0) // 1000)

	def polarization(self, tpinfo):
		return str(tpinfo.get("polarization_abbreviation", ""))

	def fecinfo(self, tpinfo):
		return str(tpinfo.get("fec_inner", ""))

	def tunernumber(self, tpinfo):
		return str(tpinfo.get("tuner_number", ""))

	def system(self, tpinfo):
		return str(tpinfo.get("system", ""))

	def modulation(self, tpinfo):
		return str(tpinfo.get("modulation", ""))

	def constellation(self, tpinfo):
		return str(tpinfo.get("constellation", ""))

	def tunertype(self, tp):
		return str(tp.get("tuner_type", "")) if tp else ""

	def terrafec(self, tpinfo):
		return (
			f"LP:{tpinfo.get('code_rate_lp', '')} "
			f"HP:{tpinfo.get('code_rate_hp', '')} "
			f"GI:{tpinfo.get('guard_interval', '')}"
		)

	def plpid(self, tpinfo):
		plpid = tpinfo.get("plp_id", 0)
		if plpid in (None, -1):
			return ""
		return f"PLP ID:{plpid}"

	def t2mi_info(self, tpinfo):
		t2mi_id = tpinfo.get("t2mi_plp_id")
		t2mi_pid = tpinfo.get("t2mi_pid")
		if t2mi_id in (None, -1) or t2mi_pid == 0:
			return ""
		id_str = f"T2MI PLP {t2mi_id}" if t2mi_id is not None else ""
		pid_str = f"PID {t2mi_pid}" if t2mi_pid not in (None, "None") else ""
		return sp(id_str) + sp(pid_str)

	def multistream(self, tpinfo):
		isid = str(tpinfo.get("is_id", 0))
		plscode = str(tpinfo.get("pls_code", 0))
		plsmode = str(tpinfo.get("pls_mode", "None"))

		if plsmode in ("None", "Unknown"):
			plsmode = ""
		if plsmode in ("Gold", "Root", "Combo") and plscode == "0":
			plsmode = ""

		isid = "" if isid in ("None", "-1", "0") else f"IS:{isid}"
		plscode = "" if plscode in ("None", "-1", "0") else plscode

		if not (isid or plscode or plsmode):
			return ""

		return sp(isid) + sp(plsmode) + sp(plscode)

	def satname(self, tp):
		sat = "Satellite:"
		orb = int(tp.get("orbital_position") or 0)
		if not orb:
			return sat

		orbe = orb / 10.0
		orbw = (orb - 3600) / 10.0

		for min_pos, max_pos, name in satnames:
			if min_pos <= orbe <= max_pos or max_pos <= orbw <= min_pos:
				return name

		# satellites.xml fallback (cached)
		_load_satellite_xml()
		if _SAT_XML_CACHE:
			return _SAT_XML_CACHE.get(orb, sat)
		return sat

	def orbital(self, tp):
		orbp = tp.get("orbital_position", 0) or 0
		if orbp > 1800:
			return f"{(3600 - orbp) / 10:.1f}°W"
		return f"{orbp / 10:.1f}°E"

	def serviceReference(self, info):
		try:
			ref = info.getInfoString(iServiceInformation.sServiceref)
			return eServiceReference(ref) if ref else None
		except (AttributeError, TypeError, ValueError):
			return None

	def isRadioService(self, info):
		if self.isDABService(info):
			return True
		try:
			ref = self.serviceReference(info)
			return bool(ref is not None and ref.valid() and ref.getUnsignedData(0) in (0x02, 0x0A))
		except (AttributeError, TypeError, ValueError, RuntimeError):
			return False

	def isDABService(self, info):
		if info is None:
			return False
		try:
			raw = (info.getInfoString(iServiceInformation.sServiceref) or "").lower()
			if raw.startswith("dab://"):
				return True
			try:
				# OpenATV DAB-over-DVB services use service type 4115.
				if int(raw.split(":", 1)[0]) == 4115:
					return True
			except (IndexError, TypeError, ValueError):
				pass
			ref = self.serviceReference(info)
			dabType = getattr(eServiceReference, "idServiceDAB", None)
			return bool(dabType is not None and ref is not None and ref.type == dabType)
		except (AttributeError, TypeError, ValueError):
			return False

	def isDABOverDVB(self, info):
		try:
			raw = info.getInfoString(iServiceInformation.sServiceref) or ""
			return int(raw.split(":", 1)[0]) == 4115
		except (AttributeError, IndexError, TypeError, ValueError):
			return False

	def isDABUSBService(self, info):
		if not self.isDABOverDVB(info):
			return False
		try:
			raw = (info.getInfoString(iServiceInformation.sServiceref) or "").lower()
			ref = self.serviceReference(info)
			path = (ref.getPath() if ref is not None else "") or ""
			return "rtlsdr/" in path.lower() or "rtlsdr/" in raw
		except (AttributeError, TypeError, ValueError):
			return False

	def dabOverDVBTransponder(self, service, info):
		try:
			frontend = service.frontendInfo()
			if frontend:
				data = frontend.getAll(config.usage.infobar_frontend_source.value == "settings")
				if data:
					return data, ConvertToHumanReadable(data) or {}
		except (AttributeError, TypeError, ValueError):
			pass
		try:
			data = info.getInfoObject(iServiceInformation.sTransponderData)
			if data:
				return data, ConvertToHumanReadable(data) or {}
		except (AttributeError, TypeError, ValueError):
			pass
		return None, {}

	def dabChannel(self, info):
		field = getattr(iServiceInformation, "sDABChannel", None)
		if field is not None:
			try:
				channel = (info.getInfoString(field) or "").strip().upper()
				if channel:
					return channel
			except (AttributeError, TypeError):
				pass

		# Direct RTL-SDR DAB references use dab://rtlsdr/<channel>/....
		# For the OpenATV 4115 wrapper, the same target is embedded in the
		# service reference instead of being the complete reference path.
		try:
			ref = self.serviceReference(info)
			path = ref.getPath() if ref is not None else ""
			match = re.match(r"(?i)^dab://(?:rtlsdr/)?([^/:]+)", path or "")
			if match:
				return match.group(1).upper()
			raw = info.getInfoString(iServiceInformation.sServiceref) or ""
			match = re.search(r"(?i)dab(?:%3a|:)//rtlsdr/([^/:]+)", raw)
			return match.group(1).upper() if match else ""
		except (AttributeError, TypeError, ValueError):
			return ""

	def dabFrequency(self, info):
		channel = self.dabChannel(info)
		if not channel:
			return ""
		# DAB Band III channel centre frequencies in kHz.
		frequencies = {
			"5A": 174928, "5B": 176640, "5C": 178352, "5D": 180064,
			"6A": 181936, "6B": 183648, "6C": 185360, "6D": 187072,
			"7A": 188928, "7B": 190640, "7C": 192352, "7D": 194064,
			"8A": 195936, "8B": 197648, "8C": 199360, "8D": 201072,
			"9A": 202928, "9B": 204640, "9C": 206352, "9D": 208064,
			"10A": 209936, "10B": 211648, "10C": 213360, "10D": 215072,
			"11A": 216928, "11B": 218640, "11C": 220352, "11D": 222064,
			"12A": 223936, "12B": 225648, "12C": 227360, "12D": 229072,
			"13A": 230784, "13B": 232496, "13C": 234208, "13D": 235776,
			"13E": 237488, "13F": 239200,
		}
		frequency = frequencies.get(channel)
		return f"{channel} {frequency / 1000.0:.3f} MHz" if frequency else channel

	def dabSatelliteName(self, info, tp=None):
		if tp and "DVB-S" in self.tunertype(tp):
			return f"{self.satname(tp)} ({self.orbital(tp)})"
		try:
			ref = self.serviceReference(info)
			namespace = ref.getUnsignedData(4) if ref is not None else 0
			orbital = (namespace >> 16) & 0xFFFF
			return f"{self.satname({'orbital_position': orbital})} ({self.orbital({'orbital_position': orbital})})" if orbital else ""
		except (AttributeError, TypeError, ValueError):
			return ""

	def dabInfoValue(self, info, fieldName):
		field = getattr(iServiceInformation, fieldName, None)
		if field is None or info is None:
			return ""
		try:
			value = info.getInfo(field)
			if value not in (-1, -2, None):
				return value
		except (AttributeError, TypeError, ValueError):
			pass
		try:
			value = info.getInfoString(field)
			if value not in (None, "", "N/A"):
				return value.strip()
		except (AttributeError, TypeError, ValueError):
			pass
		return ""

	def dabNumber(self, value):
		try:
			value = int(value)
			return str(value) if value >= 0 else ""
		except (TypeError, ValueError):
			return str(value).strip() if value else ""

	def dabSidHex(self, info):
		try:
			value = int(self.dabInfoValue(info, "sSID"))
		except (TypeError, ValueError):
			return ""
		return f"{value:04X}" if value >= 0 else ""

	def isDABPlusService(self, info):
		if not self.isDABService(info):
			return False
		codec = str(self.dabInfoValue(info, "sTagCodec") or "").upper()
		return any(token in codec for token in ("DAB+", "HE-AAC", "HEAAC", "AAC"))

	def dabHasMOT(self, info):
		if not self.isDABService(info):
			return False
		field = getattr(iServiceInformation, "sTagPreviewImage", None)
		if field is None:
			return False
		try:
			path = info.getInfoString(field)
			return isinstance(path, str) and bool(path.strip()) and path.strip().lower() not in ("unknown", "n/a", "none")
		except (AttributeError, TypeError, ValueError, RuntimeError):
			return False

	def dabLanguage(self, info):
		value = self.dabInfoValue(info, "sTagLanguageCode")
		text = str(value).strip() if value is not None else ""
		if not text or text.lower() in ("unknown", "n/a", "none", "-1", "-2"):
			return ""
		try:
			code = int(text)
		except (TypeError, ValueError):
			return text
		if dabMetadata is None:
			return ""
		return dabMetadata.languageName(code) or ""

	def dabPTY(self, info):
		formatter = getattr(dabMetadata, "programmeTypeName", None)
		ptyField = getattr(iServiceInformation, "sDABPTY", None)
		tableField = getattr(iServiceInformation, "sDABPTYTable", None)
		if not callable(formatter) or ptyField is None or tableField is None:
			return ""
		try:
			return formatter(info.getInfo(ptyField), info.getInfo(tableField)) or ""
		except (AttributeError, TypeError, ValueError, RuntimeError):
			return ""

	def dabSampleRate(self, info):
		field = getattr(iServiceInformation, "sDABSampleRate", None)
		if field is None:
			return ""
		try:
			rate = info.getInfo(field)
			return f"{rate / 1000:g} kHz" if rate > 0 else ""
		except (AttributeError, TypeError, ValueError, RuntimeError):
			return ""

	def dabChannelMode(self, info):
		field = getattr(iServiceInformation, "sTagChannelMode", None)
		if field is None:
			return ""
		try:
			return (info.getInfoString(field) or "").strip().lower()
		except (AttributeError, TypeError, ValueError, RuntimeError):
			return ""

	def dabChannelModeText(self, info):
		modes = {"mono": _("Mono"), "stereo": _("Stereo"), "joint-stereo": _("Joint stereo"), "dual-channel": _("Dual channel"), "surround-5.1": _("Surround 5.1"), "surround-7.1": _("Surround 7.1"), "surround": _("Surround")}
		return modes.get(self.dabChannelMode(info), "")

	def dabTemplate(self, info):
		values = {
			"DABSid": self.dabNumber(self.dabInfoValue(info, "sSID")),
			"DABSidHex": self.dabSidHex(info),
			"DABEid": self.dabNumber(self.dabInfoValue(info, "sDABEnsembleId")),
			"DABProtection": str(self.dabInfoValue(info, "sDABProtection") or ""),
			"DABEnsemble": str(self.dabInfoValue(info, "sDABEnsembleLabel") or ""),
			"DABGenre": str(self.dabInfoValue(info, "sTagGenre") or ""),
			"DABLanguage": self.dabLanguage(info),
			"DABPTY": self.dabPTY(info),
			"DABSampleRate": self.dabSampleRate(info),
			"DABChannelMode": self.dabChannelModeText(info),
			"DABReceiver": str(self.dabInfoValue(info, "sDABReceiverName") or ""),
			"DABPayloadPID": self.dabPayloadPID(info),
		}
		# Keep the legacy spellings usable in templates too.
		values["DABSID"] = values["DABSid"]
		values["DABEID"] = values["DABEid"]
		pattern = self.dabTemplatePattern
		if not pattern.search(self.converterName):
			return None

		# A pipe separates optional sections. Preserve the author's spacing
		# and other literal text, but omit sections with no metadata value.
		sections = re.split(r"(\s*\|\s*)", self.converterName)
		parts = []
		for index in range(0, len(sections), 2):
			section = sections[index]
			tokens = pattern.findall(section)
			if tokens and not any(str(values[token]).strip() for token in tokens):
				continue
			text = pattern.sub(lambda match: str(values[match.group(0)]), section)
			if not text.strip():
				continue
			if parts:
				parts.append(sections[index - 1])
			parts.append(text)
		if not any(str(values[token]).strip() for token in pattern.findall(self.converterName)):
			return ""
		return "".join(parts).strip()

	def dabPayloadPID(self, info):
		if not self.isDABOverDVB(info):
			return ""
		try:
			ref = self.serviceReference(info)
			pid = ref.getUnsignedData(5) & 0x1FFF if ref is not None else 0
			return self.format_pid(pid, "PID", "DecHex") if pid else ""
		except (AttributeError, TypeError, ValueError):
			return ""

	def _stream_url(self, info):
		raw = info.getInfoString(iServiceInformation.sServiceref) or ""
		parts = raw.split(":", 10)
		candidates = []
		if len(parts) > 10:
			candidates.append(parts[10])
		try:
			ref = self.serviceReference(info)
			path = ref.getPath() if ref is not None else ""
			if path:
				candidates.insert(0, path)
		except (AttributeError, TypeError, ValueError):
			pass
		for candidate in candidates:
			candidate = unquote(candidate or "").strip()
			if urlsplit(candidate).scheme.lower() in {
				"http", "https", "rtsp", "rtmp", "udp", "rtp", "mms", "srt", "tcp"
			}:
				return candidate
		return ""

	def reference(self, info):
		return self._stream_url(info) or None

	def streamtype(self, info):
		raw = info.getInfoString(iServiceInformation.sServiceref) or ""
		if self.isDABService(info):
			return ""
		ref = self.reference(info)
		if not ref:
			return ""
		lowerRaw = raw.lower()
		if lowerRaw.startswith("1:134:"):
			return "Alternative"
		try:
			serviceType = int(raw.split(":", 1)[0])
		except (TypeError, ValueError):
			serviceType = -1
		try:
			host = (urlsplit(ref).hostname or "").lower()
		except ValueError:
			host = ""
		if host in ("0.0.0.0", "127.0.0.1", "localhost"):
			return "Stream Relay"
		if serviceType == 1 and lowerRaw.startswith("1:0:"):
			# A normal 1:0 DVB reference is not automatically IPTV.  The
			# original converter deliberately required the encoded stream marker.
			if "%3a/" in lowerRaw or "%3a%2f" in lowerRaw:
				return "IPTV/TS Stream"
			return ""
		if serviceType in (4097, 5001, 5002, 5003):
			return "IPTV/Non-TS Stream"
		return "IPTV/Non-TS Stream"

	def streamurl(self, info):
		return self._stream_url(info)

	def format_pid(self, pid, prefix, mode):
		if pid < 0 or mode is None:
			return ""
		decval = f"{pid:04d}"
		hexval = f"{pid:04X}"
		if mode == "Dec":
			return f"{prefix}:{decval}"
		if mode == "Hex":
			return f"{prefix}:{hexval}"
		if mode == "DecHex":
			return f"{prefix}:{decval}({hexval})"
		return ""

	def rdsTextIfNoEvent(self):
		try:
			service = self.source.navcore.getCurrentService()
			if service is None:
				return ""
			info = service.info()
			# Fail closed if EPG availability cannot be checked reliably.
			if info is None or info.getEvent(0):
				return ""
			decoder = self.source.decoder
			if decoder is None:
				return ""
			field = iRdsDecoder.RadioText if self.type == self.RADIOTEXTIFNOEVENT else iRdsDecoder.RtpText
			return decoder.getText(field) or ""
		except (AttributeError, TypeError, ValueError, RuntimeError):
			return ""

	# INTERNET_RADIO_METADATA_FALLBACK v1
	def internetRadioMetadata(self, info, description=False):
		"""Return stream tags only when the service is an actual URL stream.

		Never synthesize an upcoming event: title and artist belong to the
		currently playing track. Real RDS/DLS and EPG always take priority.
		"""
		try:
			url = self._stream_url(info)
			if not url:
				return "", ""

			def tag(field):
				value = info.getInfoString(field)
				return " ".join(fixMojibake(value or "").split())

			title = tag(iServiceInformation.sTagTitle)
			artist = tag(iServiceInformation.sTagArtist)
			icyGenre = ""
			noTags = not title and not artist
			if noTags:
				# the player passes no tags (ServiceApp): read them from the station itself
				title, icyGenre = icyMetadata(url)
			if description:
				# Optional second line, but no duplicated track/artist text.
				album = tag(iServiceInformation.sTagAlbum)
				genre = tag(iServiceInformation.sTagGenre)
				if noTags and not album and not genre:
					genre = icyGenre
				parts = [part for part in (album, genre) if part]
				if len(parts) == 2 and parts[0].casefold() == parts[1].casefold():
					parts.pop()
				text = " - ".join(parts)
			else:
				text = title or artist
				if title and artist:
					# ICY/GStreamer may already include both in sTagTitle.
					# Do not print 'Artist - Song - Artist'.
					segments = [part.strip().casefold() for part in re.split(r"\s+[-–—]\s+", title)]
					if artist.casefold() not in segments and artist.casefold() not in title.casefold():
						text = "%s - %s" % (title, artist)
			return text, "STREAM" if text else ""
		except (AttributeError, TypeError, ValueError, RuntimeError):
			return "", ""

	def radioTextData(self, description=False):
		try:
			service = self.source.service
		except (AttributeError, TypeError, RuntimeError):
			return "", ""
		if service is None:
			return "", ""
		try:
			info = service.info()
			if info is None:
				return "", ""
			# IPTV audio sources can carry a 4097/500x service reference instead
			# of the usual DVB-radio (0x02/0x0A) type. Accept URL streams
			# here, without changing the global isRadioService() behaviour.
			if not self.isRadioService(info) and not self._stream_url(info):
				return "", ""
		except (AttributeError, TypeError, ValueError, RuntimeError):
			return "", ""
		try:
			decoder = service.rdsDecoder()
			field = iRdsDecoder.RtpText if description else iRdsDecoder.RadioText
			text = decoder.getText(field) if decoder is not None else ""
			if text and text.strip():
				try:
					kind = "DLS" if self.isDABService(info) else "RDS"
				except (AttributeError, TypeError, ValueError, RuntimeError):
					kind = "RDS"
				return text, kind
		except (AttributeError, TypeError, ValueError, RuntimeError):
			pass
		try:
			event = info.getEvent(0)
			if event is not None:
				text = event.getShortDescription() if description else event.getEventName()
				text = " ".join((text or "").split())
				if text:
					return text, "EPG"
		except (AttributeError, TypeError, ValueError, RuntimeError):
			pass
		return self.internetRadioMetadata(info, description)
	def rdsTextOrEvent(self):
		return self.radioTextData(self.type == self.RTPTEXTOREVENTDESCRIPTION)[0]

	def dabSlideFile(self, info):
		"""path of the MOT slideshow picture of a DAB service, when the slideshow is on; or ''"""
		field = getattr(iServiceInformation, "sTagPreviewImage", None)
		if field is None or info is None or not self.isDABService(info):
			return ""
		slideshow = getattr(getattr(config, "dab", None), "slideshow", None)
		if slideshow is not None and not slideshow.value:
			return ""
		path = info.getInfoString(field) or ""
		return path if isinstance(path, str) and path.startswith("/") and os.path.isfile(path) else ""

	def rdsSongText(self, service):
		"""the RDS/DLS text that names the song: RT+ when it does, else RadioText"""
		try:
			decoder = service.rdsDecoder()
		except (AttributeError, TypeError, RuntimeError):
			decoder = None
		if decoder is None:
			return ""
		texts = []
		for field in (iRdsDecoder.RtpText, iRdsDecoder.RadioText):
			try:
				texts.append(" ".join((decoder.getText(field) or "").split()))
			except (AttributeError, TypeError, ValueError, RuntimeError):
				texts.append("")
		rtp, rt = texts
		return rtp if rtp and songCandidates(rtp) else rt or rtp

	def radioPictureFile(self):
		"""picture for the radio now playing (RadioPicture): the song's cover, else the station's picture; or ''"""
		try:
			service = self.source.service
			info = service.info() if service is not None else None
			if info is None:
				return ""
			url = self._stream_url(info)
			dab = self.isDABService(info)
			if not url and not self.isRadioService(info):
				return ""
			ref = info.getInfoString(iServiceInformation.sServiceref) or ""
			if url:
				title = " ".join(fixMojibake(info.getInfoString(iServiceInformation.sTagTitle) or "").split())
				artist = " ".join(fixMojibake(info.getInfoString(iServiceInformation.sTagArtist) or "").split())
				if not title and not artist:
					title = icyMetadata(url)[0]
				elif title and artist and not re.search(r"\s[-\u2013\u2014]\s", title):
					title = "%s - %s" % (artist, title)
				picture = radioPicture(url, title or artist, url)
			else:
				key = ":".join(ref.split(":")[:10])
				picture = radioPicture(key, self.rdsSongText(service))
			if picture:
				return picture
			# no cover: the station's own picture
			if dab:
				picture = self.dabSlideFile(info)
				imageField = getattr(iServiceInformation, "sTagImage", None)
				if not picture and imageField is not None:
					image = info.getInfoString(imageField) or ""
					picture = image if isinstance(image, str) and image.startswith("/") and os.path.isfile(image) else ""
				if picture:
					return picture
			name = info.getName() or ""
			if url:
				width = info.getInfo(iServiceInformation.sVideoWidth)
				if self.isRadioService(info) or width is None or width <= 0:
					return stationLogo(url, name) or piconFile(ref, name)
				return ""
			return piconFile(ref, name)
		except (AttributeError, TypeError, ValueError, RuntimeError):
			return ""

	@staticmethod
	def parseRadioDisplayFields(options):
		defaults = {"name": 4, "radiotextorevent": 12, "rtptextoreventdescription": 12}
		fields = []
		for option in options.replace("|", ",").split(","):
			name, _, duration = option.strip().partition("@")
			name = name.strip().casefold()
			if name == "radiotext":  # Compatibility with the initial parameter syntax.
				name = "radiotextorevent"
			if name in defaults:
				duration = duration.strip()
				seconds = int(duration) if re.fullmatch(r"[1-9][0-9]{0,2}", duration) else defaults[name]
				fields.append((name, seconds))
		return fields or [("name", defaults["name"]), ("radiotextorevent", defaults["radiotextorevent"])]

	def radioDisplayRotate(self):
		service = self.source.service
		info = service.info() if service is not None else None
		if info is None:
			self._radioDisplayReference = None
			return ""

		station = (info.getName() or "").replace("\x86", "").replace("\x87", "").strip()
		reference = info.getInfoString(iServiceInformation.sServiceref) or station
		now = monotonic()
		if reference != self._radioDisplayReference:
			self._radioDisplayReference = reference
			self._radioDisplayStarted = now

		values = {"name": station}
		entries = []
		seen = set()
		for field, seconds in self._radioDisplayFields:
			if field not in values:
				text = self.radioTextData(description=field == "rtptextoreventdescription")[0]
				values[field] = text.strip()
			text = values[field]
			if text and text not in seen:
				entries.append((text, seconds))
				seen.add(text)
		if not entries:
			return station
		offset = (now - self._radioDisplayStarted) % sum(seconds for _, seconds in entries)
		for text, seconds in entries:
			if offset < seconds:
				return text
			offset -= seconds
		return entries[-1][0]

	@cached
	def getText(self):
		if self.type == self.RADIODISPLAYROTATE:
			return self.radioDisplayRotate()
		if self.type == self.DABSLIDE:
			try:
				service = self.source.service
				return self.dabSlideFile(service.info() if service is not None else None)
			except (AttributeError, TypeError, ValueError, RuntimeError):
				return ""
		if self.isRadioPicture:
			return self.radioPictureFile()
		if self.isRdsText:
			if self.type in (self.RADIOTEXTOREVENT, self.RTPTEXTOREVENTDESCRIPTION):
				return self.rdsTextOrEvent()
			return self.rdsTextIfNoEvent()
		service = self.source.service
		if service is None:
			return ""
		info = service.info()
		if not info:
			return ""

		if self.converterName == "RadioOrbital" and not self.isRadioService(info):
			return ""

		# DAB metadata is exposed as regular text converters, so it can be
		# placed in either a Label or a String widget by the skin.  A type such
		# as "SID: DABSid" is also accepted as a template.
		if self.isDABTemplate:
			return self.dabTemplate(info) if self.isDABService(info) else ""

		# Direct RTL-SDR DAB has no DVB transponder object.  Handle it before
		# the normal frontend/transponder path; DAB-over-DVB continues through
		# the normal path so its satellite frequency and orbital name remain
		# available.
		serviceRef = info.getInfoString(iServiceInformation.sServiceref) or ""
		if self.isDABService(info) and (serviceRef.lower().startswith("dab://") or self.isDABUSBService(info)):
			if self.type == self.FREQINFO:
				return self.dabFrequency(info)
			if self.type == self.ORBITAL:
				return "DAB+"
			if self.type == self.STREAMTYPE:
				return ""

		if self.isDABOverDVB(info):
			dabTp, dabTpInfo = self.dabOverDVBTransponder(service, info)
			if dabTp:
				self.tp = dabTp
				self.tpinfo = dabTpInfo

		if self.tpDataUpdate:
			feinfo = service.frontendInfo()
			if feinfo:
				self.tp = feinfo.getAll(config.usage.infobar_frontend_source.value == "settings")
				if self.tp:
					self.tpinfo = ConvertToHumanReadable(self.tp)

		tp = self.tp
		if not tp:
			tp = info.getInfoObject(iServiceInformation.sTransponderData)
			if tp is None:
				return ""
			tpinfo = ConvertToHumanReadable(tp)
		else:
			tpinfo = self.tpinfo

		vpid = info.getInfo(iServiceInformation.sVideoPID)
		apid = info.getInfo(iServiceInformation.sAudioPID)
		sid = info.getInfo(iServiceInformation.sSID)
		pcr = info.getInfo(iServiceInformation.sPCRPID)
		pmt = info.getInfo(iServiceInformation.sPMTPID)
		tsid = info.getInfo(iServiceInformation.sTSID)
		onid = info.getInfo(iServiceInformation.sONID)

		if self.type == self.FREQINFO:
			ref = self.reference(info)
			if ref and not self.isDABService(info):
				return self.streamurl(info)
			tunertype = self.tunertype(tp)
			# A 4115 service can expose the parent frequency/namespace without
			# exposing tuner_type through sTransponderData.  Its parent is a
			# DVB-S feed, so do not discard the usable frequency in that case.
			if self.isDABOverDVB(info) and not tunertype and tp.get("frequency"):
				tunertype = "DVB-S"
			if "DVB-S" in tunertype:
				satf = (
					f"{self.frequency(tp)} "
					f"{self.polarization(tpinfo)} "
					f"{self.system(tpinfo)} "
					f"{self.modulation(tpinfo)} "
					f"{self.symbolrate(tp)} "
					f"{self.fecinfo(tpinfo)}"
				)
				if any(k in tpinfo for k in ("is_id", "pls_code", "pls_mode", "t2mi_plp_id")):
					return sp(satf) + self.multistream(tpinfo) + self.t2mi_info(tpinfo)
				return satf
			if "DVB-C" in tunertype:
				return (
					f"{self.frequency(tp)} MHz "
					f"{self.modulation(tpinfo)} "
					f"SR: {self.symbolrate(tp)} "
					f"FEC: {self.fecinfo(tpinfo)}"
				)
			if "DVB-T" in tunertype:
				terf = (
					f"{self.channel(tpinfo)} "
					f"({self.terrafreq(tp)} MHz)  "
					f"{self.constellation(tpinfo)}  "
					f"{self.terrafec(tpinfo)}"
				)
				if "DVB-T2" in tunertype:
					return sp(terf) + self.plpid(tpinfo)
				return terf
			if "ATSC" in tunertype:
				return f"{self.terrafreq(tp)} MHz {self.modulation(tpinfo)}"
			return ""

		if self.type == self.ORBITAL:
			if self.isDABOverDVB(info):
				parentName = self.dabSatelliteName(info, tp)
				if parentName:
					return parentName
			ref = self.reference(info)
			if ref and not self.isDABService(info):
				return self.streamtype(info)
			tunertype = self.tunertype(tp)
			if "DVB-S" in tunertype:
				return f"{self.satname(tp)} ({self.orbital(tp)})"
			if any(t in tunertype for t in ("DVB-C", "DVB-T", "ATSC")):
				return self.system(tpinfo)
			return ""

		if self.type == self.VIDEOCODEC:
			return self.videocodec(info)

		if self.type == self.HDRINFO:
			return self.hdr(info)

		if self.type == self.FPS:
			return self.framerate(info)

		if self.type == self.VIDEOSIZE:
			return self.videosize(info)

		if self.type == self.RESCODEC:
			vidsize = self.videosize(info)
			fps = self.framerate(info)
			vidcodec = self.videocodec(info)
			return f"{vidsize}   {fps}   {vidcodec}"

		if self.type == self.STREAMURL:
			return self.streamurl(info)

		if self.type == self.STREAMTYPE:
			return self.streamtype(info)

		pidtypes_mapping = {
			self.PIDINFODEC: "Dec",
			self.PIDINFOHEX: "Hex",
			self.PIDINFODECHEX: "DecHex",
		}

		if self.type in pidtypes_mapping:
			pid_type = pidtypes_mapping[self.type]
			parts = [
				self.format_pid(vpid, "VPID", pid_type),
				self.format_pid(apid, "APID", pid_type),
				self.format_pid(sid, "SID", pid_type),
				self.format_pid(pcr, "PCR", pid_type),
				self.format_pid(pmt, "PMT", pid_type),
				self.format_pid(tsid, "TSID", pid_type),
				self.format_pid(onid, "ONID", pid_type),
			]
			return " ".join(p for p in parts if p)

		return ""

	text = property(_textProperty)

	@cached
	def getBoolean(self):
		if self.isDABTemplate or self.converterName == "RadioOrbital":
			return bool(self.text)
		if self.isRadioPicture:
			return bool(self.getText())
		if self.type == self.ISRADIOSERVICE:
			try:
				service = self.source.service
				return bool(service and self.isRadioService(service.info()))
			except (AttributeError, TypeError, ValueError, RuntimeError):
				return False
		if self.type in (self.ISRADIOTEXTRDS, self.ISRADIOTEXTDLS, self.ISRADIOTEXTEPG, self.ISRADIOTEXTMETA):
			kind = {self.ISRADIOTEXTRDS: "RDS", self.ISRADIOTEXTDLS: "DLS", self.ISRADIOTEXTEPG: "EPG", self.ISRADIOTEXTMETA: "STREAM"}[self.type]
			return self.radioTextData()[1] == kind
		if self.isRdsText:
			return bool(self.getText())
		service = self.source.service
		info = service and service.info()
		if not info:
			return False

		if self.type in (self.ISSTEREO, self.ISJOINTSTEREO):
			if self.isDABService(info):
				return self.dabChannelMode(info) == ("stereo" if self.type == self.ISSTEREO else "joint-stereo")
			if self.type == self.ISJOINTSTEREO:
				return False
			try:
				audio = service.audioTracks()
				if not audio or not audio.getNumberOfTracks():
					return False
				track = audio.getCurrentTrack()
				if track < 0:
					return False
				description = audio.getTrackInfo(track).getDescription()
				return not bool(description and description.split()[0] in ("AC3", "AC3+", "DTS", "DTS-HD", "AC4", "LPCM", "Dolby", "HE-AAC", "AAC+", "WMA"))
			except (AttributeError, TypeError, ValueError, RuntimeError, IndexError):
				return False

		if self.type == self.DABSTEREO:
			return self.isDABService(info) and self.dabChannelMode(info) in ("stereo", "joint-stereo")

		if self.type == self.ISDAB:
			return self.isDABService(info) and not self.isDABPlusService(info)
		if self.type == self.ISDABPLUS:
			return self.isDABPlusService(info)
		if self.type == self.HASMOT:
			return self.dabHasMOT(info)

		xresol = info.getInfo(iServiceInformation.sVideoWidth)
		if xresol == -1:
			xresol = eAVControl.getInstance().getResolutionX(0)

		yresol = info.getInfo(iServiceInformation.sVideoHeight)
		if yresol == -1:
			yresol = eAVControl.getInstance().getResolutionY(0)

		progrs = self.proginfo(info)
		vcodec = self.videocodec(info)
		streamurl = self.streamurl(info)
		gamma = self.hdr(info)

		resolutions = {
			self.IS2160: (2160 <= xresol <= 5150) and (1570 <= yresol <= 2170),
			self.IS1440: 1430 <= yresol <= 1450,
			self.IS1080: (1320 <= xresol <= 3840) and (780 <= yresol <= 1090),
			self.IS720: 601 <= yresol <= 740,
			self.IS576: 501 <= yresol <= 600,
			self.IS480: 380 <= yresol <= 500,
			self.IS360: 300 <= yresol <= 379,
			self.IS288: 261 <= yresol <= 299,
			self.IS240: 181 <= yresol <= 260,
			self.IS144: 120 <= yresol <= 180,
		}
		videoinfos = {
			self.ISPROGRESSIVE: progrs == "p",
			self.ISINTERLACED: progrs == "i",
			self.ISSTREAMING: bool(streamurl),
			self.HASMPEG2: vcodec == "MPEG2",
			self.HASAVC: vcodec in ("AVC", "MPEG4"),
			self.HASH263: vcodec == "H263",
			self.HASVC1: "VC1" in vcodec,
			self.HASMPEG4VC: vcodec == "MPEG4-VC",
			self.HASHEVC: vcodec in ("HEVC", "H265"),
			self.HASMPEG1: vcodec == "MPEG1",
			self.HASVP8: vcodec in ("VB8", "VP8"),
			self.HASVP9: vcodec in ("VB9", "VP9"),
			self.HASVP6: vcodec in ("VB6", "VP6"),
			self.HASDIVX: "DIVX" in vcodec,
			self.HASXVID: "XVID" in vcodec,
			self.HASSPARK: vcodec == "SPARK",
			self.HASAVS: "AVS" in vcodec,
			self.HASVCC: "VCC" in vcodec,
			self.ISSDR: gamma == "SDR",
			self.ISHDR: gamma == "HDR",
			self.ISHDR10: gamma == "HDR10",
			self.ISHLG: gamma == "HLG",
		}
		if self.type in resolutions:
			return resolutions[self.type]
		return videoinfos.get(self.type, False)

	boolean = property(_booleanProperty)

	def changed(self, what):
		if self.type == self.RADIODISPLAYROTATE:
			if what[0] == self.CHANGED_CLEAR or (what[0] == self.CHANGED_SPECIFIC and what[1] in (iPlayableService.evStart, iPlayableService.evEnd)):
				self._radioDisplayReference = None
			text = "" if what[0] == self.CHANGED_CLEAR else self.radioDisplayRotate()
			if text != self._lastRadioText:
				self._lastRadioText = text
				Converter.changed(self, what)
			return
		if self.isDABTemplate or self.type in (self.FREQINFO, self.ORBITAL, self.RESCODEC, self.PIDINFODEC, self.PIDINFOHEX, self.PIDINFODECHEX, self.HDRINFO, self.VIDEOCODEC, self.FPS, self.VIDEOSIZE, self.STREAMURL, self.STREAMTYPE):
			if what[0] == self.CHANGED_CLEAR:
				self._lastDisplayText = None
				self.tp = None
				self.tpinfo = None
				self.tpDataUpdate = None
				Converter.changed(self, what)
				return
			if what[0] == self.CHANGED_SPECIFIC:
				self.tpDataUpdate = what[1] == iPlayableService.evNewProgramInfo
				if what[1] in (iPlayableService.evStart, iPlayableService.evEnd):
					self.tp = None
					self.tpinfo = None
					self._lastDisplayText = None
			elif what[0] == self.CHANGED_POLL:
				if self.tpDataUpdate is None:
					return
				self.tpDataUpdate = False
			elif what[0] != self.CHANGED_DEFAULT:
				Converter.changed(self, what)
				return
			text = self.getText()
			if text != self._lastDisplayText:
				self._lastDisplayText = text
				Converter.changed(self, what)
			return
		if self.type in (self.RADIOTEXTOREVENT, self.RTPTEXTOREVENTDESCRIPTION):
			if what[0] == self.CHANGED_CLEAR:
				self._lastRadioText = None
			else:
				text = self.rdsTextOrEvent()
				if text == self._lastRadioText:
					return
				self._lastRadioText = text
			Converter.changed(self, what)
			return
		if self.isRdsText or self.isRadioPicture:
			# Forward RDS, EPG, start/end and clear notifications to invalidate
			# cached text. A poll is forwarded only when what the widgets show changed.
			if what[0] == self.CHANGED_POLL:
				if self._pollUnchanged():
					return
			else:
				self._lastSignature = None
			Converter.changed(self, what)
			return
		if what[0] == self.CHANGED_SPECIFIC:
			self.tpDataUpdate = False
			if what[1] == iPlayableService.evNewProgramInfo:
				self.tpDataUpdate = True
			if what[1] == iPlayableService.evEnd:
				self.tp = None
				self.tpinfo = None
			self._lastSignature = None
			Converter.changed(self, what)
		elif what[0] == self.CHANGED_POLL and self.tpDataUpdate is not None:
			self.tpDataUpdate = False
			if self._pollUnchanged():
				return
			Converter.changed(self, what)

