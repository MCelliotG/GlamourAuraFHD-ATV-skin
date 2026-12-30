#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Runs outside enigma2 (the plugin starts it with eConsoleAppContainer), so the GUI never stops.
#   python3 GlamBuild.py job.json
# job.json: {"variants": [{"name": "Mango", "preset": {...}, "full": false}, ...]}
# Writes one line per event on stdout, for the plugin:
#   VARIANT <i> <count> <name>          a variant starts
#   P <step> <done> <total>             progress, step = recolor | pngquant | xml | done
#   DONE <name> <json stats>            a variant is in place
#   CHECK <name> <n>                    problems found by the check of the XMLs
#   ERR <name> <message>
#   END <ok> <failed>
#   HANDS <i> <count> <folder>          the hands of the clock of a skin are made again (job: "hands")
#   HANDSERR <folder> <message>
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def say(*parts):
	sys.stdout.write(" ".join(str(p) for p in parts) + "\n")
	sys.stdout.flush()


def main(jobfile):
	try:
		os.nice(5)  # the workers go down to 15 themselves
	except OSError:
		pass
	with open(jobfile) as fd:
		job = json.load(fd)
	import GlamSkinMaker
	todo = job.get("variants", [])
	ok = failed = 0
	hands = job.get("hands")
	if hands and hands.get("resolution"):  # the skin in another resolution (GlamRes.switch); lines: R <step> <steps> <what> <done> <total>
		import GlamRes
		try:
			GlamRes.switch(hands["resolution"], say)
			ok += 1
		except Exception as e:
			say("HANDSERR", hands["resolution"]["to"].upper(), str(e).replace("\n", " "))
			failed += 1
	elif hands and hands.get("selection"):  # only the selection bars, in another style: {"selection": {...}, "skins": [...]}
		import GlamSelect
		for i, folder in enumerate(hands["skins"]):
			say("HANDS", i + 1, len(hands["skins"]), folder)

			def painted(done, total):
				if done % 5 == 0 or done == total:
					say("P", "hands", done, total)
			try:
				GlamSelect.make(os.path.join(GlamSkinMaker.ENIGMA, folder), GlamSelect.clean(hands["selection"]), painted)
				ok += 1
			except Exception as e:
				say("HANDSERR", folder, str(e).replace("\n", " "))
				failed += 1
	elif hands:  # only the hands of the clock, with another glow: {"glow": "subtle", "skins": ["GlamourAuraFHD-ATV", ...]}
		import GlamColorizer
		for i, folder in enumerate(hands["skins"]):
			say("HANDS", i + 1, len(hands["skins"]), folder)

			def turned(done, total):
				if done % 10 == 0:
					say("P", "hands", done, total)
			try:
				GlamColorizer.remakeHands(os.path.join(GlamSkinMaker.ENIGMA, folder), hands["glow"], turned)
				ok += 1
			except Exception as e:
				say("HANDSERR", folder, str(e).replace("\n", " "))
				failed += 1
	for i, item in enumerate(todo):
		name = item["name"]
		say("VARIANT", i + 1, len(todo), name)
		last = [None, 0.0]

		def progress(step, done, total):
			now = time.time()
			# not more than about 4 lines a second, but every step change and the end
			if step != last[0] or done == total or now - last[1] > 0.25:
				last[0], last[1] = step, now
				say("P", step, done, total)
		try:
			if not GlamSkinMaker.validName(name):
				raise ValueError("invalid name %r" % name)
			import GlamRes
			GlamRes.checkRoom(GlamRes.variantNeed(GlamSkinMaker.RESOLUTION), margin=GlamRes.MARGIN // 4)
			stats = GlamSkinMaker.makeVariant(name, item["preset"], progress=progress, full=bool(item.get("full")))
			problems = GlamSkinMaker.check(name)
			say("CHECK", name, len(problems))
			for p in problems[:10]:
				sys.stderr.write("check %s: %s\n" % (name, p))
			say("DONE", name, json.dumps(stats, sort_keys=True))
			ok += 1
		except Exception as e:  # one failed variant does not stop the others
			GlamSkinMaker.cleanUnfinished(name)
			say("ERR", name, str(e).replace("\n", " "))
			failed += 1
	say("END", ok, failed)
	return 0 if not failed else 1


if __name__ == "__main__":
	if len(sys.argv) != 2:
		sys.stderr.write("usage: GlamBuild.py job.json\n")
		sys.exit(2)
	sys.exit(main(sys.argv[1]))
