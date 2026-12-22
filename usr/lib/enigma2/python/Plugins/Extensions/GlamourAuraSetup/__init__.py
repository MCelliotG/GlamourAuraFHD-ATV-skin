# -*- coding: utf-8 -*-
from gettext import bindtextdomain, dgettext, gettext

from Components.Language import language
from Tools.Directories import SCOPE_PLUGINS, resolveFilename

PluginLanguageDomain = "GlamourAuraSetup"
PluginLanguagePath = "Extensions/GlamourAuraSetup/locale"


def localeInit():
	bindtextdomain(PluginLanguageDomain, resolveFilename(SCOPE_PLUGINS, PluginLanguagePath))


def _(txt):
	translated = dgettext(PluginLanguageDomain, txt)
	return translated if translated != txt else gettext(txt)


localeInit()
language.addCallback(localeInit)
