#!/usr/bin/env python3
"""
hold_council.py — "Holding council": one parse, one dossier, every advisor.

Finds the newest readable save (or takes a path), parses it ONCE, then writes:
  <date>_holding_council_DOSSIER.md   facts for every seat + household + finances
  <date>_holding_council_REPORTS.md   the five evaluator reports + five advisor briefs
  <date>_holding_council_LOG.md       machine-written run log (what was read, timings, warnings)
  <date>_holding_council_dossier.json structured dossier (with --json)

The advisor (Claude) then writes the in-voice briefs from these files.

    python hold_council.py                       # newest save, print dossier to stdout
    python hold_council.py --out assessments/playtest6/council
    python hold_council.py path/to/save.ck3 --char 19160 --out DIR --json
    python hold_council.py --skip-autosaves
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Gather everything for a council session from one parse.")
    ap.add_argument("save", nargs="?", type=Path, help=".ck3 / .txt / .gz (default: newest readable save)")
    ap.add_argument("--char", type=int, help="character id (default: played character)")
    ap.add_argument("--saves-dir", type=Path, help="override save-game folder")
    ap.add_argument("--skip-autosaves", action="store_true")
    ap.add_argument("--out", type=Path, help="write files here instead of printing the dossier")
    ap.add_argument("--json", action="store_true", help="also write the dossier as JSON (needs --out)")
    ap.add_argument("--no-reports", action="store_true", help="skip the evaluator/advisor appendix")
    args = ap.parse_args()

    from parse_gamestate import parse
    from ck3.gamestate import GameState
    from ck3 import savefile
    from ck3.council_dossier import build_dossier

    log: list[str] = []
    t0 = time.time()

    def note(msg: str):
        stamp = f"[{time.time() - t0:5.1f}s] "
        log.append(stamp + msg)
        print(stamp + msg, file=sys.stderr)

    path = args.save
    try:
        if path is None:
            kw = {"skip_autosaves": args.skip_autosaves}
            path = savefile.find_latest_save(args.saves_dir, **kw) if args.saves_dir else savefile.find_latest_save(**kw)
            note(f"newest readable save: {path.name}")
        else:
            note(f"save given: {path}")
        text = savefile.read_gamestate_text(path)
    except savefile.SaveError as e:
        sys.exit(str(e))
    note(f"gamestate text: {len(text) / 1e6:.1f} MB")

    gs = GameState(parse(text))
    del text
    gs.build_indices()
    note(f"parsed + indexed (game date {gs.date})")

    char_id = args.char or gs.played_character_id
    if char_id is None:
        sys.exit("Cannot determine played character; pass --char")
    others = gs.raw.get("currently_played_characters")
    note(f"character {char_id}; currently_played_characters = {others}")
    if isinstance(others, list) and len(others) > 1:
        log.append(f"WARNING multiplayer save: {others}; briefing {char_id} only")

    dossier = build_dossier(gs, char_id)
    note("dossier built")
    for s in dossier.council:
        if s.vacant:
            log.append(f"WARNING vacant council seat: {s.seat}")
    if not dossier.intrigue.control_ok:
        log.append("WARNING intrigue sweep control failed")

    reports_md = ""
    if not args.no_reports:
        from ck3.advisors import Council
        council = Council(gs, char_id)
        parts = ["# Evaluator reports\n"]
        for mod in ("military", "culture", "religion", "consort", "relationships", "terrain", "market"):
            try:
                parts.append("```\n" + getattr(council, f"{mod}_report").summary() + "\n```\n")
                note(f"{mod} report ok")
            except Exception as e:             # keep going: a broken evaluator shouldn't sink the session
                parts.append(f"## {mod}: FAILED — {e!r}\n")
                log.append(f"ERROR {mod} evaluator: {e!r}")
        parts.append("# Advisor briefs\n")
        for adv in ("marshal", "chancellor", "steward", "councilor", "spymaster", "consort"):
            try:
                parts.append("```\n" + getattr(council, adv).advise().summary() + "\n```\n")
                note(f"{adv} brief ok")
            except Exception as e:
                parts.append(f"## {adv}: FAILED — {e!r}\n")
                log.append(f"ERROR {adv} advisor: {e!r}")
        reports_md = "\n".join(parts)

    md = dossier.to_markdown()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        y, m, dd = (str(gs.date).split(".") + ["1", "1"])[:3]
        stamp = f"{int(y):03d}-{int(m):02d}-{int(dd):02d}"
        base = args.out / f"{stamp}_holding_council"
        (Path(f"{base}_DOSSIER.md")).write_text(md, encoding="utf-8")
        if reports_md:
            Path(f"{base}_REPORTS.md").write_text(reports_md, encoding="utf-8")
        if args.json:
            Path(f"{base}_dossier.json").write_text(
                json.dumps(dossier.to_dict(), ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        note(f"done in {time.time() - t0:.0f}s")
        Path(f"{base}_RUNLOG.md").write_text(
            f"# Holding council run log — {path.name} @ {gs.date}\n\n" + "\n".join(f"- {l}" for l in log) + "\n",
            encoding="utf-8")
        print(f"Wrote {base}_*.md", file=sys.stderr)
    else:
        print(md)
        if reports_md:
            print(reports_md)


if __name__ == "__main__":
    main()
