# -*- coding: utf-8 -*-
# GlamourAura colour presets.
# "colors": the values of the colours that change from variant to variant (AURA_COLOR_CHANGES.docx),
#           written into the <colors> of the variant's skin.xml; every other colour stays as in the master.
# "gradient": the colours of the PNG gradient, left to right (up to 5 in the plugin).
# "paint": "hue" = vivid, the brightness of every pixel kept (Mango, Lime, Rose);
#          "luminance" = soft, the luminance kept (Berry).
# "brightness": multiplies the brightness in "hue" painting (Lime was painted at about 80 %).

# the colours of the master (Sky); the templates (TemplatedMultiContent) hold three of them as hex
ACCENTS = ("accent", "accent1", "accent2", "accent3", "accentdeep", "accentlight", "secondary", "clearaccent", "clearsecondary")
TEMPLATE_HEX = {"0x90e6": "accent", "0xdeff": "accent1", "0xc8eaff": "accentlight"}

PRESETS = {
	"Sky": {
		"colors": {"accent": "#000090e6", "accent1": "#0000deff", "accent2": "#0000d2ff", "accent3": "#00149baf",
			"accentdeep": "#000064c7", "accentlight": "#00c8eaff", "secondary": "#0018b9ce",
			"clearaccent": "#300090e6", "clearsecondary": "#3018b9ce"},
		"gradient": None,  # the master pictures as they are
	},
	"Mango": {
		"colors": {"accent": "#00ff6f20", "accent1": "#00ffb400", "accent2": "#00ffcc00", "accent3": "#00ff6f20",
			"accentdeep": "#00f47d19", "accentlight": "#00face8d", "secondary": "#00ff5a00",
			"clearaccent": "#30ff6f20", "clearsecondary": "#30ff5a00"},
		"gradient": ["#ff3c00", "#ff8000", "#ffc800"], "paint": "hue",
	},
	"Lime": {
		"colors": {"accent": "#0018ce18", "accent1": "#00a2bd3a", "accent2": "#00bada40", "accent3": "#0018ce18",
			"accentdeep": "#00389416", "accentlight": "#00c8ffc8", "secondary": "#000cac5c",
			"clearaccent": "#3018ce18", "clearsecondary": "#300cac5c"},
		"gradient": ["#c2ff00", "#50ff00", "#00ff69"], "paint": "hue", "brightness": 0.8,
	},
	"Rose": {
		"colors": {"accent": "#00ce0020", "accent1": "#00e94457", "accent2": "#00eb8b88", "accent3": "#00ce0020",
			"accentdeep": "#00ff0000", "accentlight": "#00f388ac", "secondary": "#00e1107c",
			"clearaccent": "#30ce0020", "clearsecondary": "#30e1107c"},
		"gradient": ["#ff0059", "#ff0038"], "paint": "hue",
	},
	"Berry": {
		"colors": {"accent": "#00b670ff", "accent1": "#0000deff", "accent2": "#00706dff", "accent3": "#00b670ff",
			"accentdeep": "#006c0aab", "accentlight": "#00c9b9fe", "secondary": "#008373fe",
			"clearaccent": "#30b670ff", "clearsecondary": "#308373fe"},
		"gradient": ["#9f51ff", "#8352ff", "#5755ff", "#2f84ff", "#02eaff"], "paint": "luminance",
	},
}


# ---------------- colours of the XMLs from a gradient (for new variants) ----------------
# Each colour keeps the role it has in the master (Sky): its saturation and brightness stay,
# so a pale text colour stays pale and a dark line stays dark; only its hue comes from the gradient.
# ROLES says where on the gradient (0 = first colour, 1 = last) each colour takes its hue;
# with 3 or more colours this decides which accents become which colour.
ROLES = {"accent": 0.0, "accent3": 0.0, "accentdeep": 0.0, "clearaccent": 0.0,
	"accent2": 0.5, "accentlight": 0.0, "secondary": 0.5, "clearsecondary": 0.5, "accent1": 1.0}


def deriveColors(gradient, roles=None, preset=None):
	"""the XML colours for a gradient: the lightness of Sky's roles, the hue of the gradient, readable (GlamContrast)"""
	import GlamContrast
	where = dict(ROLES)
	where.update(roles or {})
	return GlamContrast.deriveColors(PRESETS["Sky"]["colors"], gradient, where, preset)


def makePreset(gradient, paint="hue", brightness=1.0, roles=None, colors=None, transition="normal", stops=None):
	"""a preset for any gradient; colors: own values for some of the XML colours (the rest derived)"""
	preset = {"gradient": list(gradient), "paint": paint, "brightness": brightness, "roles": dict(ROLES, **(roles or {}))}
	if transition != "normal":
		preset["transition"] = transition
	if stops:
		preset["stops"] = list(stops)
	derived = deriveColors(gradient, roles, preset)
	derived.update(colors or {})
	preset["colors"] = derived
	return preset


# a test of a 3-colour gradient: red -> gold -> green; red for the main accents, gold for the
# second accent and the selected text, green for the highlights and the secondary colour
PRESETS["Xmas"] = makePreset(["#ff0000", "#ffd000", "#00c000"], roles={
	"accent": 0.0, "accent3": 0.0, "accentdeep": 0.0, "clearaccent": 0.0,
	"accent2": 0.5, "accentlight": 0.5,
	"accent1": 1.0, "secondary": 1.0, "clearsecondary": 1.0})


# ---------------- more presets (English names) ----------------
PRESETS["Pastel"] = makePreset(["#aec6cf", "#c3b1e1", "#ffd1dc", "#fdfd96"], paint="hue", transition="softer")
PRESETS["Vintage"] = makePreset(["#e0c9a6", "#b07d48", "#7a4e2d"], paint="hue", brightness=0.9, transition="soft")
PRESETS["Galaxy"] = makePreset(["#1f3a93", "#5755ff", "#9f51ff", "#ff00aa"])
PRESETS["Pearl"] = makePreset(["#eae0c8", "#ffffff", "#d8e6f0", "#f3d9e4"], paint="hue", transition="softer")
PRESETS["Aurora"] = makePreset(["#00ff69", "#00deff", "#9f51ff"], transition="soft")
PRESETS["Ocean"] = makePreset(["#003cff", "#00deff", "#30d5c8"])
PRESETS["Sunset"] = makePreset(["#ff0059", "#ff6f20", "#ffd000"])
PRESETS["Forest"] = makePreset(["#2e6b3f", "#00a86b", "#b4e000"], brightness=0.95)
PRESETS["Coffee"] = makePreset(["#5c3a21", "#c19a6b", "#e8d5b0"], paint="luminance", transition="soft")
PRESETS["Copper"] = makePreset(["#b87333", "#d4af37"])
PRESETS["Ruby"] = makePreset(["#9b111e", "#ff0059"])
PRESETS["Graphite"] = makePreset(["#4a4a4a", "#c0c0c0"], paint="luminance")
PRESETS["Candy"] = makePreset(["#ff5fa8", "#c58cff", "#6fd6ff"], transition="soft")
PRESETS["Teal"] = makePreset(["#006d6f", "#149baf", "#30d5c8"])
PRESETS["Garden"] = makePreset(["#833ab4", "#c13584", "#e1306c", "#f77737", "#fcaf45"], transition="softer")  # the colours of the Instagram logo
