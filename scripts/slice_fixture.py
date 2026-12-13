#!/usr/bin/env python3
"""
slice_fixture.py — cut a full CK3 save down to a small, parseable test fixture.

A 100-150 MB gamestate takes ~30 s to parse and cannot travel with the repo.
This tool keeps what the evaluators actually read for one *focus character*
and drops (or filters) the rest, producing a plaintext gamestate of a few
tens of MB that `run_report.py` / `run_council.py` accept unchanged.

What is kept
  * every character who holds a title ("rulers") — needed for nearby-ruler,
    vassal, culture/faith and alliance views;
  * the focus character's circle: family (spouses, children, parents, to
    --family-depth generations), their whole dynasty house, liege chain,
    heirs, courtiers/council/knights, personal-relation partners, and
    anyone listed in their succession/pretender lists;
  * all world tables the code reads that are small (titles, provinces,
    dynasties, cultures, faiths, wars, armies, vassal contracts, trade ...).

What is filtered or dropped
  * `living` / `dead_unprunable` / `characters.dead_prunable` -> kept set only
  * `opinions`, `relations`            -> both endpoints in kept set
  * `character_memory_manager`         -> memories referenced by kept chars
  * `character_lookup`                 -> kept ids only
  * `triggered_event`, `ai`, `coat_of_arms`, `house_relations` -> emptied
    (not read by any evaluator)

IMPORTANT: a slice is NOT a loadable save.  It exists to test *our* parser and
evaluators; the game would reject it (dangling ids, emptied tables).  Always
check a new slice with --verify, which runs the evaluators on both the full
and the sliced state and reports any differences for the focus character.

Usage:
    python scripts/slice_fixture.py <save.txt|save.ck3> -o fixtures/x.txt
    python scripts/slice_fixture.py <save> --char 32778 --family-depth 2 -o out.txt
    python scripts/slice_fixture.py <save> -o out.txt --verify
"""

from __future__ import annotations

import argparse
import gzip
import io
import re
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from parse_gamestate import parse  # noqa: E402
from serialize_gamestate import serialize, compact_whitespace  # noqa: E402


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #

def read_gamestate_text(path: Path) -> str:
    """Return plaintext gamestate from .txt, .txt.gz or a 1.18+ .ck3 save."""
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", errors="ignore").read()
    if path.suffix == ".ck3":
        raw = path.read_bytes()
        off = raw.find(b"PK\x03\x04")
        if off == -1:
            raise ValueError(f"{path}: no embedded ZIP (old or ironman format?)")
        with zipfile.ZipFile(io.BytesIO(raw[off:])) as zf:
            data = zf.read("gamestate")
        return data.decode("utf-8", errors="ignore")
    return path.read_text(encoding="utf-8", errors="ignore")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _as_list(v) -> list:
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def _ints(v) -> list[int]:
    """Flatten a scalar/list/dict-with-'' value into the ints inside it."""
    out: list[int] = []
    if isinstance(v, bool):
        return out
    if isinstance(v, int):
        out.append(v)
    elif isinstance(v, list):
        for x in v:
            out.extend(_ints(x))
    elif isinstance(v, dict):
        for x in v.values():
            out.extend(_ints(x))
    return out


def _filter_list(items, pred):
    """Filter a parsed list while preserving its parser subclass (_RepeatedList)."""
    return type(items)([x for x in items if pred(x)])


# --------------------------------------------------------------------------- #
# Kept-set computation
# --------------------------------------------------------------------------- #

class _Chars:
    """Uniform access to a character record across the three character tables."""

    def __init__(self, raw: dict):
        self.living = raw.get("living", {}) or {}
        self.dead = raw.get("dead_unprunable", {}) or {}
        chars = raw.get("characters", {}) or {}
        self.prunable = chars.get("dead_prunable", {}) or {}

    def get(self, cid: int):
        k = str(cid)
        return self.living.get(k) or self.dead.get(k) or self.prunable.get(k)

    def all_items(self):
        yield from self.living.items()
        yield from self.dead.items()
        yield from self.prunable.items()


def compute_kept(raw: dict, root: int, *, family_depth: int = 2,
                 keep_rulers: bool = True) -> tuple[set[int], dict[str, int]]:
    chars = _Chars(raw)
    kept: set[int] = set()
    why: dict[str, int] = {}

    def add(ids, reason: str):
        n = 0
        for i in ids:
            if isinstance(i, int) and i not in kept and chars.get(i) is not None:
                kept.add(i)
                n += 1
        why[reason] = why.get(reason, 0) + n

    add([root], "focus")

    # ---- rulers --------------------------------------------------------- #
    if keep_rulers:
        titles = (raw.get("landed_titles", {}) or {}).get("landed_titles", {}) or {}
        holders = {t.get("holder") for t in titles.values() if isinstance(t, dict)}
        add([h for h in holders if isinstance(h, int)], "title holders")

    # ---- family closure -------------------------------------------------- #
    parents_of: dict[int, list[int]] = {}
    for cid_s, rec in chars.all_items():
        fd = rec.get("family_data")
        if isinstance(fd, dict):
            for kid in _ints(fd.get("child")):
                parents_of.setdefault(kid, []).append(int(cid_s))

    def relatives(cid: int) -> set[int]:
        rec = chars.get(cid) or {}
        fd = rec.get("family_data") or {}
        out: set[int] = set(parents_of.get(cid, []))
        if isinstance(fd, dict):
            for f in ("primary_spouse", "spouse", "former_spouses", "child",
                      "betrothed", "concubine", "concubinist",
                      "former_concubines", "former_concubinists", "real_father"):
                out.update(_ints(fd.get(f)))
        return out

    frontier = {root}
    for _ in range(max(0, family_depth)):
        nxt: set[int] = set()
        for c in frontier:
            nxt |= relatives(c)
        nxt -= kept
        add(nxt, "family")
        frontier = nxt

    # ---- dynasty house (ordinals need the whole house, dead included) ---- #
    root_rec = chars.get(root) or {}
    house = root_rec.get("dynasty_house")
    if house is not None:
        add([int(cid) for cid, rec in chars.all_items()
             if rec.get("dynasty_house") == house], "own dynasty house")

    # ---- liege chain, heirs, succession, pretenders ---------------------- #
    cur = root
    for _ in range(10):
        rec = chars.get(cur) or {}
        liege = (rec.get("court_data") or {}).get("employer") if isinstance(
            rec.get("court_data"), dict) else None
        vc = (raw.get("vassal_contracts", {}) or {}).get("database", {}) or {}
        for c in vc.values():
            if isinstance(c, dict) and c.get("vassal") == cur:
                liege = c.get("liege")
                break
        if not isinstance(liege, int) or liege in kept and cur != root:
            if isinstance(liege, int):
                add([liege], "liege chain")
            break
        add([liege], "liege chain")
        cur = liege

    ld = root_rec.get("landed_data") if isinstance(root_rec.get("landed_data"), dict) else {}
    ad = root_rec.get("alive_data") if isinstance(root_rec.get("alive_data"), dict) else {}
    pd = root_rec.get("playable_data") if isinstance(root_rec.get("playable_data"), dict) else {}
    add(_ints(ld.get("succession")), "succession")
    add(_ints(ad.get("heir")), "heirs")
    add(_ints(ad.get("pretender")), "pretenders")
    add(_ints(pd.get("knights")), "knights")
    add(_ints(pd.get("diarchy_successor")), "diarchy")

    # ---- court: everyone whose employer/host is the focus character ------ #
    add([int(cid) for cid, rec in chars.all_items()
         if isinstance(rec.get("court_data"), dict)
         and rec["court_data"].get("employer") == root], "courtiers")

    # ---- personal-relation partners ------------------------------------- #
    partners = []
    for r in _as_list((raw.get("relations", {}) or {}).get("active_relations")):
        if isinstance(r, dict):
            if r.get("first") == root:
                partners.append(r.get("second"))
            elif r.get("second") == root:
                partners.append(r.get("first"))
    add(partners, "relation partners")

    # ---- opinion counterparties (the "Notable Opinions" section names them) #
    cp = []
    for o in _as_list((raw.get("opinions", {}) or {}).get("active_opinions")):
        if isinstance(o, dict):
            if o.get("owner") == root:
                cp.append(o.get("target"))
            elif o.get("target") == root:
                cp.append(o.get("owner"))
    add(cp, "opinion counterparties")

    # ---- dynasty / faith / culture heads --------------------------------- #
    dyn_root = raw.get("dynasties", {}) or {}
    heads = [h.get("head_of_house") for h in (dyn_root.get("dynasty_house") or {}).values()
             if isinstance(h, dict)]
    add(heads, "house heads")
    heads2 = [d.get("dynasty_head") for d in (dyn_root.get("dynasties") or {}).values()
              if isinstance(d, dict)]
    add(heads2, "dynasty heads")

    return kept, why


# --------------------------------------------------------------------------- #
# Pruning
# --------------------------------------------------------------------------- #

def prune(raw: dict, kept: set[int]) -> dict[str, tuple[int, int]]:
    """Filter *raw* in place.  Returns {table: (before, after)} for reporting."""
    stats: dict[str, tuple[int, int]] = {}
    ks = {str(i) for i in kept}

    def keyed(container: dict, name: str, label: str):
        before = len(container)
        for k in [k for k in container if str(k) not in ks]:
            del container[k]
        stats[label] = (before, len(container))

    keyed(raw.get("living", {}), "living", "living")
    keyed(raw.get("dead_unprunable", {}), "dead_unprunable", "dead_unprunable")
    chars = raw.get("characters")
    if isinstance(chars, dict) and isinstance(chars.get("dead_prunable"), dict):
        keyed(chars["dead_prunable"], "dead_prunable", "characters.dead_prunable")
    if isinstance(raw.get("character_lookup"), dict):
        keyed(raw["character_lookup"], "character_lookup", "character_lookup")

    # Two-ended tables
    op = raw.get("opinions")
    if isinstance(op, dict) and isinstance(op.get("active_opinions"), list):
        b = len(op["active_opinions"])
        op["active_opinions"] = _filter_list(
            op["active_opinions"],
            lambda o: isinstance(o, dict) and o.get("owner") in kept and o.get("target") in kept)
        stats["opinions"] = (b, len(op["active_opinions"]))
    rel = raw.get("relations")
    if isinstance(rel, dict) and isinstance(rel.get("active_relations"), list):
        b = len(rel["active_relations"])
        rel["active_relations"] = _filter_list(
            rel["active_relations"],
            lambda r: isinstance(r, dict) and r.get("first") in kept and r.get("second") in kept)
        stats["relations"] = (b, len(rel["active_relations"]))

    # Memories: keep those referenced by a kept character
    cmm = raw.get("character_memory_manager")
    if isinstance(cmm, dict) and isinstance(cmm.get("database"), dict):
        wanted: set[str] = set()
        for rec in raw.get("living", {}).values():
            ad = rec.get("alive_data")
            if isinstance(ad, dict):
                wanted.update(str(m) for m in _ints(ad.get("memories")))
        keyed_db = cmm["database"]
        b = len(keyed_db)
        for k in [k for k in keyed_db if str(k) not in wanted]:
            del keyed_db[k]
        stats["character_memory_manager"] = (b, len(keyed_db))

    # Tables no evaluator reads
    if isinstance(raw.get("triggered_event"), list):
        stats["triggered_event"] = (len(raw["triggered_event"]), 0)
        raw["triggered_event"] = type(raw["triggered_event"])()
    ai = raw.get("ai")
    if isinstance(ai, dict):
        for k, v in list(ai.items()):
            if isinstance(v, dict):
                stats[f"ai.{k}"] = (len(v), 0)
                ai[k] = {}
    coa = raw.get("coat_of_arms")
    if isinstance(coa, dict):
        for k in ("coat_of_arms_manager_name_map", "coat_of_arms_manager_database"):
            if isinstance(coa.get(k), dict):
                stats[f"coat_of_arms.{k}"] = (len(coa[k]), 0)
                coa[k] = {}
    hr = raw.get("house_relations")
    if isinstance(hr, dict) and isinstance(hr.get("database"), dict):
        stats["house_relations"] = (len(hr["database"]), 0)
        hr["database"] = {}
    return stats


# --------------------------------------------------------------------------- #
# Verification: evaluators on full vs. slice
# --------------------------------------------------------------------------- #

def _report_texts(raw: dict, char_id: int) -> dict[str, str]:
    from ck3.gamestate import GameState
    from ck3.evaluators.pending import PendingEvaluator
    from ck3.evaluators.military import MilitaryEvaluator
    from ck3.evaluators.culture import CultureEvaluator
    from ck3.evaluators.relationships import RelationshipsEvaluator
    from ck3.evaluators.terrain import TerrainEvaluator
    from ck3.evaluators.market import MarketEvaluator
    from ck3.evaluators.character import character_profile

    gs = GameState(raw)
    gs.build_indices()
    jobs = {
        "pending": lambda: PendingEvaluator(gs, char_id).report().summary(),
        "military": lambda: MilitaryEvaluator(gs, char_id).report().summary(),
        "culture": lambda: CultureEvaluator(gs, char_id).report().summary(),
        "relationships": lambda: RelationshipsEvaluator(gs, char_id).report().summary(),
        "terrain": lambda: TerrainEvaluator(gs, char_id).report().summary(),
        "market": lambda: MarketEvaluator(gs, char_id).report().summary(),
        "character": lambda: character_profile(gs, char_id).summary(),
    }
    out: dict[str, str] = {}
    for name, fn in jobs.items():
        try:
            out[name] = fn()
        except Exception as exc:  # report, don't hide
            out[name] = f"<<{type(exc).__name__}: {exc}>>"
    return out


_ORDINAL = re.compile(r" [IVXL]{1,6}(?=[ ,])")


def _mask(text: str) -> str:
    """Drop name ordinals and column padding before comparing reports.

    name_ordinal() counts every member of a dynasty house, including dead
    ancestors and living kin the slice discards, so ordinals of *other*
    rulers legitimately differ.  Everything else must match exactly.
    """
    return re.sub(r"[ 	]+", " ", _ORDINAL.sub("", text))


def verify(full_raw_text: str, sliced_raw: dict, char_id: int) -> bool:
    import difflib
    print("Verifying: evaluators on full vs slice ...", file=sys.stderr)
    full = parse(full_raw_text)
    a = _report_texts(full, char_id)
    del full
    b = _report_texts(sliced_raw, char_id)
    ok = True
    for name in a:
        if a[name] == b[name]:
            print(f"  [same]  {name}")
            continue
        ma, mb = _mask(a[name]), _mask(b[name])
        if ma == mb:
            print(f"  [same*] {name}  (differs only in name ordinals / padding)")
            continue
        ok = False
        diff = list(difflib.unified_diff(ma.splitlines(), mb.splitlines(),
                                         "full", "slice", lineterm="", n=0))
        print(f"  [DIFF]  {name}: {len(diff)} diff lines")
        for line in diff[:25]:
            print("      " + line)
    return ok


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("save", type=Path, help=".txt / .txt.gz gamestate or 1.18+ .ck3 save")
    ap.add_argument("-o", "--out", type=Path, required=True,
                    help="output path (.txt, or .txt.gz to compress)")
    ap.add_argument("--char", type=int, help="focus character id (default: played character)")
    ap.add_argument("--family-depth", type=int, default=2,
                    help="generations of kin to keep around the focus (default 2)")
    ap.add_argument("--no-rulers", action="store_true",
                    help="do not keep every title holder (much smaller, loses world context)")
    ap.add_argument("--verify", action="store_true",
                    help="re-parse the full save and diff evaluator output against the slice")
    args = ap.parse_args()

    t0 = time.time()
    print(f"Reading {args.save.name} ...", file=sys.stderr)
    text = read_gamestate_text(args.save)
    raw = parse(text)
    print(f"  parsed in {time.time() - t0:.0f}s", file=sys.stderr)

    root = args.char
    if root is None:
        pc = raw.get("played_character", {})
        pc = pc[0] if isinstance(pc, list) else pc
        root = pc.get("character")
    if root is None or str(root) not in raw.get("living", {}):
        print(f"Focus character {root} not found among living characters.", file=sys.stderr)
        return 2

    kept, why = compute_kept(raw, root, family_depth=args.family_depth,
                             keep_rulers=not args.no_rulers)
    print(f"Keeping {len(kept):,} characters:", file=sys.stderr)
    for reason, n in why.items():
        print(f"    +{n:<6,} {reason}", file=sys.stderr)

    stats = prune(raw, kept)
    for label, (b, a) in stats.items():
        print(f"  {label:<38} {b:>9,} -> {a:>9,}", file=sys.stderr)

    print("Serializing ...", file=sys.stderr)
    out_text = compact_whitespace(serialize(raw))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.out.suffix == ".gz":
        with gzip.open(args.out, "wt", encoding="utf-8") as f:
            f.write(out_text)
    else:
        args.out.write_text(out_text, encoding="utf-8")
    print(f"Wrote {args.out}  ({args.out.stat().st_size / 1e6:.1f} MB; "
          f"source text {len(text) / 1e6:.0f} MB)", file=sys.stderr)

    # Round-trip sanity: what we wrote must re-parse to what we pruned.
    from serialize_gamestate import _compare_dicts
    again = parse(out_text)
    diffs = [d for d in _compare_dicts(raw, again, "<root>", max_diffs=200)
             if "{} vs []" not in d and "_QuotedStr" not in d
             and "_RepeatedList → list" not in d]   # benign re-parse artefacts
    print("Round-trip: " + ("clean" if not diffs else f"{len(diffs)}+ differences"),
          file=sys.stderr)
    for d in diffs[:10]:
        print("   ", d, file=sys.stderr)

    if args.verify:
        ok = verify(text, again, root)
        return 0 if ok and not diffs else 1
    return 0 if not diffs else 1


if __name__ == "__main__":
    sys.exit(main())
