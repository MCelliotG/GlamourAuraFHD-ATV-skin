# -*- coding: utf-8 -*-
# The screens of the plugin, in the look of GlamourAura but defined here, not in the skin's XMLs:
# they look the same whichever skin is chosen in the skin selector.
# Pictures and colours come from the active GlamourAura variant (or the master when another skin is active),
# so the plugin wears the colours the user chose. Every font is Regular (it exists in every skin).
# No enigma imports: the skins can be built and checked on a PC.
import os
import re
from string import Template

import GlamSkinMaker

FALLBACK = {  # the master's values, if a colour is missing in the folder's skin.xml
	"background20": "#20000000", "white": "#00ffffff", "secondary": "#0018b9ce", "accent1": "#0000deff",
	"accent": "#000090e6", "deepgrey": "#00202020", "amarillo": "#00ffc000", "grey": "#00bbbbbb", "black": "#00000000",
}
COLOR = re.compile(r'<color\s+name="([^"]+)"\s+value="(#[0-9a-fA-F]{6,8})"')

# the pictures of the frame that take the colours of a variant (the live preview repaints these)
FRAME_PICTURES = ("menu/menuhalo.png", "menu/accentglowtl.png", "menu/accentglowt810.png", "menu/accentglowb810.png",
	"menu/title_aura.png", "menu/clock_back.png", "menu/clockglowtl.png", "menu/timesep.png")
COLORIZER_SELECTION = "selections/row_XS2.png"
COLORIZER_WIDE = "selections/row_L1.png"  # 1320 x 45: the full-width list of the colorizer
LIST_SELECTION = "selections/row_L1.png"
OLD_NAMES = {COLORIZER_SELECTION: "selections/wlansel.png", COLORIZER_WIDE: "selections/setupsel.png"}  # in skins from before the new names
HEIGHTS = dict((r["size"][1], name) for name, r in GlamSkinMaker.RESOLUTIONS.items())


def skinFolder(primary):
	"""the folder whose pictures and colours the plugin wears: the active variant, else the master"""
	folder = (primary or "").split("/")[0]
	enigma = GlamSkinMaker.ENIGMA
	if folder.startswith("GlamourAura") and os.path.isfile(os.path.join(enigma, folder, "skin.xml")) \
		and (folder in [r["master"] for r in GlamSkinMaker.RESOLUTIONS.values()] or os.path.isfile(os.path.join(enigma, folder, "colorizer.json"))):
		return folder
	return GlamSkinMaker.MASTER


def pictures(primary, height=1080):
	"""(folder, resolution): the skin with the pictures of the plugin's screens, in the size of the screen if there is one"""
	folder = skinFolder(primary)
	want, has = HEIGHTS.get(height, "fhd"), GlamSkinMaker.resolutionOf(folder) or "fhd"
	if want != has:
		master = GlamSkinMaker.RESOLUTIONS[want]["master"]
		if os.path.isfile(os.path.join(GlamSkinMaker.ENIGMA, master, "skin.xml")):
			return master, want
	return folder, has


def pictureFolder(primary, height=1080):
	return pictures(primary, height)[0]


def isWide(height, primary=""):
	"""the screen is 1440 lines high and the pictures for it are here"""
	return height > 1080 and pictures(primary, height)[1] == "wqhd"


def selectionPicture(folder, name):
	old = OLD_NAMES[name]
	base = os.path.join(GlamSkinMaker.ENIGMA, folder)
	return old if not os.path.isfile(os.path.join(base, name)) and os.path.isfile(os.path.join(base, old)) else name


def skinColors(folder):
	colors = dict(FALLBACK)
	try:
		with open(os.path.join(GlamSkinMaker.ENIGMA, folder, "skin.xml")) as fd:
			for name, value in COLOR.findall(fd.read()):
				colors[name] = value.lower()
	except (IOError, OSError):
		pass
	return colors


FRAME = """
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="294,60" size="235,900" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="525,0" size="300,270" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="525,0" size="1305,1005" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="1830,0" size="75,1080" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="525,1005" size="1305,75" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,45" size="50,105" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="50,0" size="225,195" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,45" size="65,60" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="155,40" size="6,120" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="60,35" size="90,80" font="Regular;62" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="60,105" size="60,60" font="Regular;44" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="115,105" size="35,60" font="Regular;28" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="160,105" size="105,45" font="Regular;27" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="160,60" size="105,45" font="Regular;30" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,945" size="1920,135" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="200,945" size="1660,100" font="Regular;70" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="580,30" size="225,75" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="910,30" size="225,75" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1230,30" size="225,75" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="1555,30" size="225,75" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="535,15" size="320,90" font="Regular;32" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="860,15" size="320,90" font="Regular;32" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1185,15" size="320,90" font="Regular;32" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="1510,15" size="320,90" font="Regular;32" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />"""

# the description area with its two glows, as SetupCommon
DESCRIPTION = """
		<widget name="frameGlowT" position="540,780" size="810,45" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1040,915" size="810,45" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />"""

SCREENS = {
	# the list of variants
	"GlamourAuraSetup": """
	<screen name="GlamourAuraSetup" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="GlamourAura Setup">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/skins.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="list" position="540,105" size="650,650" font="Regular;30" itemHeight="50" scrollbarMode="showOnDemand" enableWrapAround="1" selectionPixmap="${F}/${colorizerSelection}" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<!-- separator: a line with the corner glows at its ends -->
		<ePixmap position="1199,105" size="3,650" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<ePixmap position="900,105" size="300,270" pixmap="${F}/menu/accentglowtr.png" alphatest="blend" transparent="1" zPosition="4" />
		<ePixmap position="1201,485" size="300,270" pixmap="${F}/menu/accentglowbl.png" alphatest="blend" transparent="1" zPosition="4" />
		<widget name="preview" position="1365,115" size="300,300" alphatest="blend" scale="1" transparent="1" zPosition="6" />
		<widget name="info" position="1225,430" size="595,330" font="Regular;24" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="status" position="540,790" size="1320,72" font="Regular;26" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<!-- what OK, MENU and INFO do -->
		<ePixmap position="542,865" size="68,45" pixmap="${F}/buttons/key_ok_medium.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget name="barOk" position="622,865" size="210,45" font="Regular;28" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<ePixmap position="840,865" size="90,45" pixmap="${F}/buttons/key_menu_medium.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget name="barMenu" position="942,865" size="480,45" font="Regular;28" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<ePixmap position="1440,865" size="90,45" pixmap="${F}/buttons/key_info_medium.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget name="barInfo" position="1542,865" size="310,45" font="Regular;28" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="hint" position="50,730" size="470,200" font="Regular;28" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
	</screen>""",
	# the colorizer
	"GlamColorizerScreen": """
	<screen name="GlamColorizerScreen" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="GlamourAura colorizer">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/makeup.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="config" position="540,105" size="1320,360" font="Regular;30" itemHeight="45" scrollbarMode="showOnDemand" enableWrapAround="1" selectionPixmap="${F}/${colorizerWide}" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<widget name="preview" position="540,472" size="1320,270" zPosition="6" />
		<widget name="previewStatus" position="540,744" size="1320,34" font="Regular;24" valign="center" foregroundColor="${grey}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="description" position="540,782" size="1320,74" font="Regular;30" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="HelpWindow" position="540,850" size="1320,65" zPosition="11" transparent="1" />
		<widget name="hint" position="50,730" size="470,200" font="Regular;24" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
	</screen>""",
	# one colour
	"GlamSwatchBook": """
	<screen name="GlamSwatchBook" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="Swatch book">""" + FRAME + DESCRIPTION + """
		<widget name="sample" position="80,320" size="340,260" backgroundColor="#000000" zPosition="6" />
		<widget name="sampleName" position="50,590" size="400,90" font="Regular;30" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="hint" position="50,730" size="470,200" font="Regular;24" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="family" position="540,105" size="1000,50" font="Regular;34" halign="left" valign="center" foregroundColor="${accent1}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="page" position="1560,105" size="300,50" font="Regular;26" halign="right" valign="center" foregroundColor="${grey}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frame" position="534,164" size="187,100" backgroundColor="${white}" zPosition="7" />
		<widget name="swatch0" position="540,170" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name0" position="540,262" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch1" position="729,170" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name1" position="729,262" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch2" position="918,170" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name2" position="918,262" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch3" position="1107,170" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name3" position="1107,262" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch4" position="1296,170" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name4" position="1296,262" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch5" position="1485,170" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name5" position="1485,262" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch6" position="1674,170" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name6" position="1674,262" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch7" position="540,320" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name7" position="540,412" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch8" position="729,320" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name8" position="729,412" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch9" position="918,320" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name9" position="918,412" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch10" position="1107,320" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name10" position="1107,412" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch11" position="1296,320" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name11" position="1296,412" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch12" position="1485,320" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name12" position="1485,412" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch13" position="1674,320" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name13" position="1674,412" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch14" position="540,470" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name14" position="540,562" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch15" position="729,470" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name15" position="729,562" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch16" position="918,470" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name16" position="918,562" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch17" position="1107,470" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name17" position="1107,562" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch18" position="1296,470" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name18" position="1296,562" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch19" position="1485,470" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name19" position="1485,562" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch20" position="1674,470" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name20" position="1674,562" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch21" position="540,620" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name21" position="540,712" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch22" position="729,620" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name22" position="729,712" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch23" position="918,620" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name23" position="918,712" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch24" position="1107,620" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name24" position="1107,712" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch25" position="1296,620" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name25" position="1296,712" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch26" position="1485,620" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name26" position="1485,712" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch27" position="1674,620" size="175,88" backgroundColor="#000000" zPosition="8" />
		<widget name="name27" position="1674,712" size="175,48" font="Regular;20" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="description" position="540,782" size="1320,74" font="Regular;30" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamColorPicker": """
	<screen name="GlamColorPicker" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="Colour">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/makeup.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="config" position="540,105" size="650,150" font="Regular;30" itemHeight="50" scrollbarMode="showNever" selectionPixmap="${F}/${colorizerSelection}" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<eLabel position="1206,101" size="618,347" backgroundColor="${grey}" zPosition="5" />
		<widget name="swatch" position="1210,105" size="610,339" backgroundColor="${black}" zPosition="6" />
		<widget name="hex" position="1210,460" size="610,60" font="Regular;44" halign="center" valign="center" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="help" position="540,790" size="1320,160" font="Regular;30" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	# making the variants
	"GlamBuildScreen": """
	<screen name="GlamBuildScreen" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="GlamourAura">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/skins.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="variant" position="560,160" size="1280,70" font="Regular;44" halign="center" valign="center" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<!-- as TaskView: the bar on its background, the percentage under it -->
		<ePixmap position="605,265" size="1155,30" pixmap="${C}/pointers/scanpointer_back.png" alphatest="blend" transparent="1" zPosition="4" />
		<widget name="progress" position="607,267" size="1155,25" pixmap="${F}/pointers/slider_main.png" alphatest="blend" transparent="1" zPosition="7" />
		<widget name="percent" position="605,300" size="1155,50" font="Regular;40" halign="center" valign="center" foregroundColor="${accent1}" backgroundColor="${background20}" transparent="1" zPosition="7" />
		<widget name="step" position="605,370" size="1155,50" font="Regular;34" halign="center" valign="center" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="details" position="605,440" size="1155,300" font="Regular;30" halign="center" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="footnote" position="540,790" size="1320,160" font="Regular;28" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	# the scrolling texts of the skin, one by one
	"GlamScrollList": """
	<screen name="GlamScrollList" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="Text scrolling">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/osdmenu.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="list" position="540,105" size="650,650" font="Regular;26" itemHeight="50" scrollbarMode="showOnDemand" enableWrapAround="1" selectionPixmap="${F}/${colorizerSelection}" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<ePixmap position="1199,105" size="3,650" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<ePixmap position="900,105" size="300,270" pixmap="${F}/menu/accentglowtr.png" alphatest="blend" transparent="1" zPosition="4" />
		<ePixmap position="1201,485" size="300,270" pixmap="${F}/menu/accentglowbl.png" alphatest="blend" transparent="1" zPosition="4" />
		<widget name="details" position="1225,115" size="595,330" font="Regular;26" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="sampleH" render="GlamRun" position="1225,470" size="595,45" font="Regular;32" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=left,speed=80,repeat=0,startdelay=500,nowrap" />
		<widget source="sampleV" render="GlamRun" position="1225,470" size="595,250" font="Regular;28" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=top,speed=40,repeat=0,startdelay=1500,wrap" />
		<widget name="description" position="540,782" size="1320,150" font="Regular;28" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="hint" position="50,730" size="470,200" font="Regular;24" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
	</screen>""",
	# one scrolling text
	"GlamScrollEdit": """
	<screen name="GlamScrollEdit" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="Text scrolling">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/osdmenu.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="config" position="540,105" size="650,300" font="Regular;30" itemHeight="50" scrollbarMode="showNever" selectionPixmap="${F}/${colorizerSelection}" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<widget name="details" position="1225,115" size="595,330" font="Regular;26" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="sampleH" render="GlamRun" position="1225,470" size="595,45" font="Regular;32" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=left,speed=80,repeat=0,startdelay=500,nowrap" />
		<widget source="sampleV" render="GlamRun" position="1225,470" size="595,250" font="Regular;28" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=top,speed=40,repeat=0,startdelay=1500,wrap" />
		<widget name="description" position="540,782" size="1320,74" font="Regular;30" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",

	"GlamScrollSettings": """
	<screen name="GlamScrollSettings" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="Text scrolling">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/osdmenu.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="hint" position="50,730" size="470,200" font="Regular;26" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="config" position="540,105" size="650,350" font="Regular;30" itemHeight="50" scrollbarMode="showNever" selectionPixmap="${F}/${colorizerSelection}" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<ePixmap position="1199,105" size="3,650" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<widget name="details" position="1225,115" size="595,330" font="Regular;26" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="sampleH" render="GlamRun" position="1225,470" size="595,45" font="Regular;32" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=left,speed=80,repeat=0,startdelay=500,nowrap" />
		<widget source="sampleV" render="GlamRun" position="1225,470" size="595,250" font="Regular;28" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=top,speed=40,repeat=0,startdelay=1500,wrap" />
		<widget name="description" position="540,782" size="1320,74" font="Regular;30" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	# the style of the selection bars
	"GlamSelection": """
	<screen name="GlamSelection" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="Selection style">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/makeup.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="config" position="540,105" size="1320,360" font="Regular;30" itemHeight="45" scrollbarMode="showOnDemand" enableWrapAround="1" selectionPixmap="${F}/${colorizerWide}" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<widget name="preview" position="540,472" size="1320,270" zPosition="6" />
		<widget name="previewStatus" position="540,744" size="1320,34" font="Regular;24" valign="center" foregroundColor="${grey}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="description" position="540,782" size="1320,74" font="Regular;30" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="hint" position="50,730" size="470,200" font="Regular;24" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamParts": """
	<screen name="GlamParts" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="Parts of the skin">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/setup.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="hint" position="50,730" size="470,200" font="Regular;26" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="config" position="540,105" size="650,350" font="Regular;30" itemHeight="50" scrollbarMode="showNever" selectionPixmap="${F}/${colorizerSelection}" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<ePixmap position="1199,105" size="3,650" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<widget name="preview" position="1225,115" size="640,360" alphatest="blend" scale="1" transparent="1" zPosition="6" />
		<widget name="details" position="1225,115" size="595,330" font="Regular;26" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="description" position="540,782" size="1320,74" font="Regular;30" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamAbout": """
	<screen name="GlamAbout" position="0,0" size="1920,1080" resolution="1920,1080" flags="wfNoBorder" backgroundColor="#ff000000" title="About">""" + FRAME + DESCRIPTION + """
		<ePixmap position="50,315" size="400,400" pixmap="${C}/images/info.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="hint" position="50,730" size="470,200" font="Regular;26" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="about" position="540,115" size="650,640" font="Regular;30" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<ePixmap position="1199,105" size="3,650" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<widget name="qr" position="1365,135" size="300,300" alphatest="blend" scale="1" transparent="1" zPosition="6" />
		<widget name="qrlabel" position="1225,450" size="595,45" font="Regular;30" halign="center" foregroundColor="${accent1}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="details" position="1225,500" size="595,250" font="Regular;22" halign="center" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="description" position="540,782" size="1320,74" font="Regular;30" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
}


def screenSkin(name, primary, height=1080):
	"""the skin of one screen of the plugin, in the pictures and colours of the active variant"""
	folder, resolution = pictures(primary, height)
	values = dict(skinColors(folder))
	values.update({
		"F": os.path.join(GlamSkinMaker.ENIGMA, folder), "C": os.path.join(GlamSkinMaker.ENIGMA, GlamSkinMaker.RESOLUTIONS[resolution]["common"]),
		"listSelection": selectionPicture(folder, LIST_SELECTION), "colorizerSelection": selectionPicture(folder, COLORIZER_SELECTION),
		"colorizerWide": selectionPicture(folder, COLORIZER_WIDE),
	})
	text = SCREENS[name]
	if resolution == "wqhd":
		from GlamSkinWQHD import SCREENS as wide
		text = wide[name]
	elif resolution == "hd":
		from GlamScale import scaleXml
		text = scaleXml(text, 2, 3)
	return Template(text).substitute(values)
