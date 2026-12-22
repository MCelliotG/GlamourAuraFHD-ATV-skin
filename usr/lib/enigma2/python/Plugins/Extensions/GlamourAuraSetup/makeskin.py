#!/usr/bin/env python3
# Makes a GlamourAura colour variant in /usr/share/enigma2/GlamourAura<Name>.
#   python3 makeskin.py Mango                                   a preset (Sky, Mango, Lime, Rose, Berry, Xmas)
#   python3 makeskin.py Mango Test                              a preset under another name
#   python3 makeskin.py Candy "#ff00aa,#8800ff"                 any gradient (2 to 5 colours)
#   python3 makeskin.py Ocean "#003cff,#00c8ff" --paint luminance
# the direction of the gradient, for all pictures or per kind of picture:
#   --direction vertical
#   --direction "selections=horizontal,panels=vertical,icons=diagonal,pointers=horizontal,spinner=horizontal"
#   directions: horizontal, vertical, diagonal (top left -> bottom right), diagonal_up (bottom left -> top right)
#   what can be named, from the strongest: a path or pattern (icons/audio, menu/accentglow*, buttons/key_ok_big.png),
#   a category (title, selections, glows, menu, infobar, epg, window, buttons, ecm, weather, mediaicons, infobaricons,
#   othericons, pointers, spinner, other), a group (selections, panels, icons, pointers, spinner), default
#   python3 makeskin.py --list      shows the categories with their pictures and the colours of the XMLs
# the colours of the XMLs (texts, lines, backgrounds): automatic from the gradient, or your own:
#   --color accent=#ff0000 --color secondary=#00aa00       (#rrggbb keeps the transparency of clear* colours)
#   --role secondary=1.0      where on the gradient an automatic colour takes its hue (0 = first, 1 = last)
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import GlamColorizer
import GlamSkinMaker
from GlamPresets import PRESETS, makePreset

parser = argparse.ArgumentParser(description="GlamourAura colour variant")
parser.add_argument("--color", action="append", default=[], help="NAME=#rrggbb, own colour for the XMLs (repeatable, or comma separated)")
parser.add_argument("--role", action="append", default=[], help="NAME=0..1, where an automatic colour takes its hue")
parser.add_argument("--list", action="store_true", help="show the categories and the colours")
parser.add_argument("name", nargs="?", help="a preset (%s) or the name of a new variant" % ", ".join(sorted(PRESETS)))
parser.add_argument("second", nargs="?", help="another name for a preset, or the gradient \"#rrggbb,#rrggbb,...\"")
parser.add_argument("--paint", choices=("hue", "luminance"), help="hue = vivid (default), luminance = soft")
parser.add_argument("--brightness", type=float, help="brightness of the vivid painting, e.g. 0.8")
parser.add_argument("--direction", help="one direction, or kind=direction,...")
args = parser.parse_args()


def pairs(values):
	out = {}
	for v in values:
		for part in v.split(","):
			if "=" in part:
				k, val = part.split("=", 1)
				out[k.strip()] = val.strip()
	return out


if args.list:
	import collections
	src = os.path.join(GlamSkinMaker.ENIGMA, GlamSkinMaker.MASTER)
	cats = collections.OrderedDict((c, []) for c in GlamColorizer.CATEGORY_NAMES)
	for root, dirs, files in os.walk(src):
		for f in sorted(files):
			if f.endswith(".png"):
				rel = os.path.relpath(os.path.join(root, f), src)
				cats[GlamColorizer.category(rel)[0]].append(rel)
	groups = dict((c, g) for c, g, r in GlamColorizer.CATEGORY_RULES)
	print("κατηγορία        ομάδα       png   π.χ.")
	for c, files in cats.items():
		print("%-16s %-11s %4d   %s" % (c, groups[c], len(files), ", ".join(files[:3])))
	from GlamPresets import ACCENTS
	print("\nχρώματα που αλλάζουν ανά παραλλαγή: %s" % ", ".join(ACCENTS))
	print("όλα τα χρώματα του κύριου skin: %s" % ", ".join(sorted(GlamSkinMaker.masterColors())))
	sys.exit(0)
if not args.name:
	parser.print_help()
	sys.exit(1)
roles = dict((k, float(v)) for k, v in pairs(args.role).items())

if args.second and args.second.startswith("#"):
	name = args.name
	chosen = makePreset([c.strip() for c in args.second.split(",") if c.strip()][:5], paint=args.paint or "hue", roles=roles)
elif args.name in PRESETS:
	name = args.second or args.name
	chosen = dict(PRESETS[args.name])
	if roles and chosen.get("gradient"):  # moving a role: the automatic colours from the preset's gradient
		chosen["colors"] = dict(chosen["colors"], **makePreset(chosen["gradient"], roles=roles)["colors"])
else:
	parser.print_help()
	sys.exit(1)
own = pairs(args.color)
if own:
	master = GlamSkinMaker.masterColors()
	chosen["colors"] = dict(chosen["colors"])
	for k, v in own.items():
		if k not in master:
			print("το %r δεν είναι χρώμα του κύριου skin (python3 makeskin.py --list)" % k)
			sys.exit(1)
		try:
			chosen["colors"][k] = GlamSkinMaker.colorFor(k, v, master)
		except ValueError as e:
			print(e)
			sys.exit(1)
	# a clear colour follows its own colour, unless it is given too
	for solid, clear in (("accent", "clearaccent"), ("secondary", "clearsecondary")):
		if solid in own and clear not in own:
			chosen["colors"][clear] = GlamSkinMaker.colorFor(clear, chosen["colors"][solid][3:], master)
	chosen["own"] = sorted(own)
if args.paint:
	chosen["paint"] = args.paint
if args.brightness:
	chosen["brightness"] = args.brightness
if args.direction:
	if "=" in args.direction:
		chosen["direction"] = dict(p.strip().split("=", 1) for p in args.direction.split(",") if "=" in p)
	else:
		chosen["direction"] = args.direction.strip()
	ds = chosen["direction"].values() if isinstance(chosen["direction"], dict) else [chosen["direction"]]
	for d in ds:
		if d not in GlamColorizer.DIRECTIONS:
			print("unknown direction %r: %s" % (d, ", ".join(GlamColorizer.DIRECTIONS)))
			sys.exit(1)

STEP = {"recolor": "Χρωματισμός", "pngquant": "8bit (pngquant)", "done": "Τέλος"}
t = time.time()
last = [None]


def progress(step, done, total):
	pct = 100 * done // max(total, 1)
	if (step, pct) != last[0]:
		last[0] = (step, pct)
		sys.stdout.write("\r%-16s %3d%%  (%d/%d)  %ds   " % (STEP[step], pct, done, total, time.time() - t))
		sys.stdout.flush()
		if step == "done":
			sys.stdout.write("\n")


print("GlamourAura%s από %s, %d πυρήνες, %d MB ελεύθερη μνήμη -> %d διεργασίες ..." % (name, GlamSkinMaker.MASTER, GlamColorizer.cpuCount(), GlamColorizer.memAvailableMB(), GlamColorizer.defaultWorkers()))
print("gradient %s, %s, κατεύθυνση %s" % (" -> ".join(chosen.get("gradient") or ["(τα png του κύριου skin)"]), chosen.get("paint", "hue"), chosen.get("direction", "horizontal")))
try:
	stats = GlamSkinMaker.makeVariant(name, chosen, progress=progress)
except IOError as e:
	print("\nΣφάλμα: %s" % e)
	print("Χρειάζεται το GlamourAuraFHD-ATV με τα ουδέτερα ονόματα χρωμάτων (accent, secondary ...).")
	sys.exit(1)
for k in sorted(chosen["colors"]):
	print("  %-15s %s%s" % (k, chosen["colors"][k], "  (δικό σου)" if k in chosen.get("own", ()) else ""))
print(stats)
problems = GlamSkinMaker.check(name)
print("έλεγχος xml: %s" % ("εντάξει" if not problems else "%d προβλήματα" % len(problems)))
for p in problems[:20]:
	print("  " + p)
os.system("du -sh %s/GlamourAura%s" % (GlamSkinMaker.ENIGMA, name))
