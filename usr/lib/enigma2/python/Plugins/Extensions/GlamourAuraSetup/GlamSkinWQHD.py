# -*- coding: utf-8 -*-
# The screens of the plugin for 2560 x 1440. Made by tools/make_plugin_skin.py from GlamSkin.SCREENS: change them there.

SCREENS = {
	"GlamourAuraSetup": """
	<screen name="GlamourAuraSetup" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="GlamourAura Setup">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/skins.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="list" position="720,140" size="865,845" font="Regular;40" itemHeight="65" scrollbarMode="showOnDemand" enableWrapAround="1" selectionPixmap="${F}/selections/row_XS2.png" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<!-- separator: a line with the corner glows at its ends -->
		<ePixmap position="1600,140" size="4,865" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<ePixmap position="1200,140" size="400,360" pixmap="${F}/menu/accentglowtr.png" alphatest="blend" transparent="1" zPosition="4" />
		<ePixmap position="1600,645" size="400,360" pixmap="${F}/menu/accentglowbl.png" alphatest="blend" transparent="1" zPosition="4" />
		<widget name="preview" position="1820,155" size="400,400" alphatest="blend" scale="1" transparent="1" zPosition="6" />
		<widget name="info" position="1635,575" size="790,440" font="Regular;32" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="status" position="720,1055" size="1760,95" font="Regular;35" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<!-- what OK, MENU and INFO do -->
		<ePixmap position="723,1155" size="91,60" pixmap="${F}/buttons/key_ok_medium.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget name="barOk" position="830,1155" size="280,60" font="Regular;37" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<ePixmap position="1120,1155" size="120,60" pixmap="${F}/buttons/key_menu_medium.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget name="barMenu" position="1255,1155" size="640,60" font="Regular;37" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<ePixmap position="1920,1155" size="120,60" pixmap="${F}/buttons/key_info_medium.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget name="barInfo" position="2055,1155" size="415,60" font="Regular;37" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="hint" position="65,975" size="630,265" font="Regular;37" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamColorizerScreen": """
	<screen name="GlamColorizerScreen" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="GlamourAura colorizer">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/makeup.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="config" position="720,140" size="1760,480" font="Regular;40" itemHeight="60" scrollbarMode="showOnDemand" enableWrapAround="1" selectionPixmap="${F}/selections/row_L1.png" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<widget name="preview" position="720,630" size="1760,360" zPosition="6" />
		<widget name="previewStatus" position="720,990" size="1760,45" font="Regular;32" valign="center" foregroundColor="${grey}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="description" position="720,1045" size="1760,100" font="Regular;40" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="HelpWindow" position="720,1135" size="1760,85" zPosition="11" transparent="1" />
		<widget name="hint" position="65,975" size="630,265" font="Regular;32" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamSwatchBook": """
	<screen name="GlamSwatchBook" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="Swatch book">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="sample" position="105,425" size="455,350" backgroundColor="#000000" zPosition="6" />
		<widget name="sampleName" position="65,785" size="535,120" font="Regular;40" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="hint" position="65,975" size="630,265" font="Regular;32" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="family" position="720,140" size="1335,65" font="Regular;45" halign="left" valign="center" foregroundColor="${accent1}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="page" position="2080,140" size="400,65" font="Regular;35" halign="right" valign="center" foregroundColor="${grey}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frame" position="710,220" size="250,130" backgroundColor="${white}" zPosition="7" />
		<widget name="swatch0" position="720,225" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name0" position="720,350" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch1" position="970,225" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name1" position="970,350" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch2" position="1225,225" size="230,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name2" position="1225,350" size="230,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch3" position="1475,225" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name3" position="1475,350" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch4" position="1730,225" size="230,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name4" position="1730,350" size="230,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch5" position="1980,225" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name5" position="1980,350" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch6" position="2230,225" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name6" position="2230,350" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch7" position="720,425" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name7" position="720,550" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch8" position="970,425" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name8" position="970,550" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch9" position="1225,425" size="230,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name9" position="1225,550" size="230,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch10" position="1475,425" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name10" position="1475,550" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch11" position="1730,425" size="230,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name11" position="1730,550" size="230,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch12" position="1980,425" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name12" position="1980,550" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch13" position="2230,425" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name13" position="2230,550" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch14" position="720,625" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name14" position="720,750" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch15" position="970,625" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name15" position="970,750" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch16" position="1225,625" size="230,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name16" position="1225,750" size="230,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch17" position="1475,625" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name17" position="1475,750" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch18" position="1730,625" size="230,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name18" position="1730,750" size="230,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch19" position="1980,625" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name19" position="1980,750" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch20" position="2230,625" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name20" position="2230,750" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch21" position="720,825" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name21" position="720,950" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch22" position="970,825" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name22" position="970,950" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch23" position="1225,825" size="230,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name23" position="1225,950" size="230,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch24" position="1475,825" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name24" position="1475,950" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch25" position="1730,825" size="230,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name25" position="1730,950" size="230,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch26" position="1980,825" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name26" position="1980,950" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="swatch27" position="2230,825" size="235,115" backgroundColor="#000000" zPosition="8" />
		<widget name="name27" position="2230,950" size="235,65" font="Regular;27" halign="center" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="8" />
		<widget name="description" position="720,1045" size="1760,100" font="Regular;40" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamColorPicker": """
	<screen name="GlamColorPicker" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="Colour">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/makeup.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="config" position="720,140" size="865,195" font="Regular;40" itemHeight="65" scrollbarMode="showNever" selectionPixmap="${F}/selections/row_XS2.png" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<eLabel position="1610,135" size="820,460" backgroundColor="${grey}" zPosition="5" />
		<widget name="swatch" position="1615,140" size="810,450" backgroundColor="${black}" zPosition="6" />
		<widget name="hex" position="1615,615" size="810,80" font="Regular;59" halign="center" valign="center" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="help" position="720,1055" size="1760,210" font="Regular;40" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamBuildScreen": """
	<screen name="GlamBuildScreen" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="GlamourAura">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/skins.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="variant" position="745,210" size="1710,100" font="Regular;59" halign="center" valign="center" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<!-- as TaskView: the bar on its background, the percentage under it -->
		<ePixmap position="805,355" size="1540,40" pixmap="${C}/pointers/scanpointer_back.png" alphatest="blend" transparent="1" zPosition="4" />
		<widget name="progress" position="810,355" size="1540,35" pixmap="${F}/pointers/slider_main.png" alphatest="blend" transparent="1" zPosition="7" />
		<widget name="percent" position="805,400" size="1540,65" font="Regular;53" halign="center" valign="center" foregroundColor="${accent1}" backgroundColor="${background20}" transparent="1" zPosition="7" />
		<widget name="step" position="805,495" size="1540,65" font="Regular;45" halign="center" valign="center" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="details" position="805,585" size="1540,400" font="Regular;40" halign="center" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="footnote" position="720,1055" size="1760,210" font="Regular;37" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamScrollList": """
	<screen name="GlamScrollList" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="Text scrolling">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/osdmenu.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="list" position="720,140" size="865,845" font="Regular;35" itemHeight="65" scrollbarMode="showOnDemand" enableWrapAround="1" selectionPixmap="${F}/selections/row_XS2.png" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<ePixmap position="1600,140" size="4,865" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<ePixmap position="1200,140" size="400,360" pixmap="${F}/menu/accentglowtr.png" alphatest="blend" transparent="1" zPosition="4" />
		<ePixmap position="1600,645" size="400,360" pixmap="${F}/menu/accentglowbl.png" alphatest="blend" transparent="1" zPosition="4" />
		<widget name="details" position="1635,155" size="790,440" font="Regular;35" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="sampleH" render="GlamRun" position="1635,625" size="790,60" font="Regular;43" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=left,speed=107,repeat=0,startdelay=500,nowrap" />
		<widget source="sampleV" render="GlamRun" position="1635,625" size="790,335" font="Regular;37" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=top,speed=53,repeat=0,startdelay=1500,wrap" />
		<widget name="description" position="720,1045" size="1760,200" font="Regular;37" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="hint" position="65,975" size="630,265" font="Regular;32" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamScrollEdit": """
	<screen name="GlamScrollEdit" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="Text scrolling">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/osdmenu.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="config" position="720,140" size="865,390" font="Regular;40" itemHeight="65" scrollbarMode="showNever" selectionPixmap="${F}/selections/row_XS2.png" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<widget name="details" position="1635,155" size="790,440" font="Regular;35" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="sampleH" render="GlamRun" position="1635,625" size="790,60" font="Regular;43" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=left,speed=107,repeat=0,startdelay=500,nowrap" />
		<widget source="sampleV" render="GlamRun" position="1635,625" size="790,335" font="Regular;37" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=top,speed=53,repeat=0,startdelay=1500,wrap" />
		<widget name="description" position="720,1045" size="1760,100" font="Regular;40" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamScrollSettings": """
	<screen name="GlamScrollSettings" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="Text scrolling">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/osdmenu.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="hint" position="65,975" size="630,265" font="Regular;35" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="config" position="720,140" size="865,455" font="Regular;40" itemHeight="65" scrollbarMode="showNever" selectionPixmap="${F}/selections/row_XS2.png" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<ePixmap position="1600,140" size="4,865" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<widget name="details" position="1635,155" size="790,440" font="Regular;35" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="sampleH" render="GlamRun" position="1635,625" size="790,60" font="Regular;43" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=left,speed=107,repeat=0,startdelay=500,nowrap" />
		<widget source="sampleV" render="GlamRun" position="1635,625" size="790,335" font="Regular;37" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" options="movetype=running,direction=top,speed=53,repeat=0,startdelay=1500,wrap" />
		<widget name="description" position="720,1045" size="1760,100" font="Regular;40" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamSelection": """
	<screen name="GlamSelection" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="Selection style">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/makeup.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="config" position="720,140" size="1760,480" font="Regular;40" itemHeight="60" scrollbarMode="showOnDemand" enableWrapAround="1" selectionPixmap="${F}/selections/row_L1.png" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<widget name="preview" position="720,630" size="1760,360" zPosition="6" />
		<widget name="previewStatus" position="720,990" size="1760,45" font="Regular;32" valign="center" foregroundColor="${grey}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="description" position="720,1045" size="1760,100" font="Regular;40" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="hint" position="65,975" size="630,265" font="Regular;32" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamParts": """
	<screen name="GlamParts" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="Parts of the skin">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/setup.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="hint" position="65,975" size="630,265" font="Regular;35" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="config" position="720,140" size="865,455" font="Regular;40" itemHeight="65" scrollbarMode="showNever" selectionPixmap="${F}/selections/row_XS2.png" foregroundColor="${white}" foregroundColorSelected="${accent1}" backgroundColor="${background20}" backgroundColorSelected="${background20}" transparent="1" zPosition="9" />
		<ePixmap position="1600,140" size="4,865" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<widget name="preview" position="1635,155" size="850,480" alphatest="blend" scale="1" transparent="1" zPosition="6" />
		<widget name="details" position="1635,155" size="790,440" font="Regular;35" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="description" position="720,1045" size="1760,100" font="Regular;40" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
	"GlamAbout": """
	<screen name="GlamAbout" position="0,0" size="2560,1440" resolution="2560,1440" flags="wfNoBorder" backgroundColor="#ff000000" title="About">
		<!-- background, as MainBackground2 -->
		<widget name="frameHalo" position="390,80" size="315,1200" pixmap="${F}/menu/menuhalo.png" alphatest="off" transparent="1" zPosition="-12" />
		<widget name="frameGlowTL" position="700,0" size="400,360" pixmap="${F}/menu/accentglowtl.png" alphatest="blend" transparent="1" zPosition="-9" />
		<eLabel position="700,0" size="1740,1340" backgroundColor="${background20}" zPosition="-11" />
		<ePixmap position="2440,0" size="100,1440" pixmap="${C}/menu/menufaderight.png" alphatest="off" transparent="1" zPosition="-11" />
		<ePixmap position="700,1340" size="1740,100" pixmap="${C}/menu/menufadebottom.png" alphatest="off" transparent="1" zPosition="-11" />
		<!-- clock, as ClockLabel1 (Regular) -->
		<eLabel position="0,60" size="65,140" backgroundColor="${background20}" zPosition="-11" />
		<widget name="frameClock" position="65,0" size="300,260" pixmap="${F}/menu/clock_back.png" alphatest="off" zPosition="1" />
		<widget name="frameClockGlow" position="0,60" size="87,80" pixmap="${F}/menu/clockglowtl.png" alphatest="blend" transparent="1" zPosition="-8" />
		<widget name="frameTimeSep" position="205,55" size="8,160" pixmap="${F}/menu/timesep.png" alphatest="blend" transparent="1" zPosition="6" />
		<widget source="global.CurrentTime" render="Label" position="80,45" size="120,110" font="Regular;83" halign="left" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="6">
			<convert type="ClockToText">Format:%H</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="80,140" size="80,80" font="Regular;59" halign="right" valign="top" noWrap="1" foregroundColor="${secondary}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%M</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="155,140" size="45,80" font="Regular;37" halign="right" valign="top" noWrap="1" foregroundColor="${amarillo}" backgroundColor="${deepgrey}" transparent="1" zPosition="7">
			<convert type="ClockToText">Format:%S</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,140" size="140,60" font="Regular;36" halign="center" valign="top" noWrap="1" foregroundColor="${white}" backgroundColor="${deepgrey}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%e %b.</convert>
		</widget>
		<widget source="global.CurrentTime" render="Label" position="215,80" size="140,60" font="Regular;40" halign="center" valign="bottom" noWrap="1" foregroundColor="${white}" backgroundColor="${secondary}" transparent="1" zPosition="2">
			<convert type="ClockToText">Format:%a</convert>
		</widget>
		<!-- title, as Title2 -->
		<widget name="frameTitle" position="0,1260" size="2560,180" pixmap="${F}/menu/title_aura.png" alphatest="on" transparent="1" zPosition="6" />
		<widget source="Title" render="Label" position="265,1260" size="2215,135" font="Regular;93" valign="center" noWrap="1" foregroundColor="${white}" backgroundColor="${black}" transparent="1" zPosition="7" />
		<!-- colour keys, as SetupKeys -->
		<widget source="key_red" render="Pixmap" pixmap="${C}/buttons/aura_red.png" position="775,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_green" render="Pixmap" pixmap="${C}/buttons/aura_green.png" position="1215,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_yellow" render="Pixmap" pixmap="${C}/buttons/aura_yellow.png" position="1640,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_blue" render="Pixmap" pixmap="${C}/buttons/aura_blue.png" position="2075,40" size="300,100" alphatest="blend" transparent="1" zPosition="5">
			<convert type="ConditionalShowHide" />
		</widget>
		<widget source="key_red" render="Label" position="715,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_green" render="Label" position="1145,20" size="430,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_yellow" render="Label" position="1580,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget source="key_blue" render="Label" position="2015,20" size="425,120" font="Regular;43" halign="center" valign="bottom" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="frameGlowT" position="720,1040" size="1080,60" pixmap="${F}/menu/accentglowt810.png" alphatest="blend" transparent="1" zPosition="5" />
		<widget name="frameGlowB" position="1385,1220" size="1080,60" pixmap="${F}/menu/accentglowb810.png" alphatest="blend" transparent="1" zPosition="5" />
		<ePixmap position="80,435" size="510,510" pixmap="${C}/images/info.png" alphatest="on" scale="1" transparent="1" zPosition="5" />
		<widget name="hint" position="65,975" size="630,265" font="Regular;35" halign="center" valign="top" foregroundColor="${grey}" backgroundColor="${black}" transparent="1" zPosition="6" />
		<widget name="about" position="720,155" size="865,850" font="Regular;40" valign="top" foregroundColor="${white}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<ePixmap position="1600,140" size="4,865" pixmap="${F}/menu/timeline.png" alphatest="blend" scale="1" transparent="1" zPosition="5" />
		<widget name="qr" position="1820,180" size="400,400" alphatest="blend" scale="1" transparent="1" zPosition="6" />
		<widget name="qrlabel" position="1635,600" size="790,60" font="Regular;40" halign="center" foregroundColor="${accent1}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="details" position="1635,665" size="790,335" font="Regular;29" halign="center" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
		<widget name="description" position="720,1045" size="1760,100" font="Regular;40" valign="top" foregroundColor="${secondary}" backgroundColor="${background20}" transparent="1" zPosition="6" />
	</screen>""",
}
