#!/usr/bin/env python3
"""
save_structure_diff.py — Compare the *shape* of two CK3 saves (keys and value
types, not values) to find new/removed/changed fields between game versions.

Why: DLC/patch changes (e.g. 1.21: rites, districts, trade, prosperity) silently
break evaluators that read renamed or moved fields.  This tool makes the
differences visible instead of discovered by accident.

Usage:
    python scripts/save_structure_diff.py OLD_SAVE NEW_SAVE [-o OUT_DIR]
        [--depth 5] [--sample 200]
    python scripts/save_structure_diff.py NEW_SAVE --dump-paths PREFIX [--depth 6]

OLD_SAVE / NEW_SAVE may be a .ck3 file (SAV0 header + zip, or plain zip) or an
already-extracted gamestate .txt.  Ironman/binary saves are rejected.

Outputs (in OUT_DIR, default ./structure_diff_out):
    diff.md            grouped new / removed / type-changed paths
    paths_old.txt      every shape path seen in OLD_SAVE (sorted)
    paths_new.txt      every shape path seen in NEW_SAVE (sorted)

Shape-path notation:
    a.b.c:int            scalar leaf with type(s)
    a.items[].x:str      key 'x' inside entries of an id-keyed collection 'items'
    a.list[]:int         list element type
Id-keyed collections (databases whose keys are numeric ids) are collapsed to
``[]`` so thousands of entries cost one set of paths; at most --sample entries
are sampled per collection.
"""
from __future__ import annotations

import argparse
import io
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from parse_gamestate import parse  # noqa: E402

_BINARY_MAGIC = (b"SAV0", b"U1\x01", b"U1\x00")


def load_gamestate_text(path: Path) -> str:
    if path.suffix.lower() == ".txt":
        return path.read_text(encoding="utf-8", errors="ignore")
    data = path.read_bytes()
    off = data.find(b"PK\x03\x04")
    if off == -1:
        sys.exit(f"{path.name}: no zip payload found (binary/ironman save?)")
    with zipfile.ZipFile(io.BytesIO(data[off:])) as zf:
        raw = zf.read("gamestate")
    if raw[:4] in _BINARY_MAGIC or raw[:2] in (b"U1",):
        sys.exit(f"{path.name}: binary gamestate (ironman) — needs ck3-melt")
    return raw.decode("utf-8", errors="ignore")


def _tname(v) -> str:
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    return type(v).__name__


def _is_id_collection(d: dict) -> bool:
    """True for database-like dicts: numeric ids, title keys (c_foo), or any
    large dict whose values are mostly dicts (e.g. counties keyed by name)."""
    if len(d) < 3:
        return False
    keys = list(d.keys())[:50]
    num = sum(1 for k in keys if str(k).lstrip("-").isdigit())
    if num / len(keys) >= 0.8:
        return True
    titleish = sum(1 for k in keys if len(str(k)) > 2 and str(k)[1] == "_" and str(k)[0] in "ekdcb")
    if titleish / len(keys) >= 0.8:
        return True
    if len(d) >= 40:
        vals = list(d.values())[:50]
        if sum(1 for v in vals if isinstance(v, dict)) / len(vals) >= 0.8:
            return True
    return False


def collect(obj, prefix: str, depth: int, sample: int, out: dict[str, set]) -> None:
    """Add shape paths for obj into out (path -> set of type names)."""
    if depth < 0:
        return
    if isinstance(obj, dict):
        if _is_id_collection(obj):
            p = prefix + "[]"
            out.setdefault(p, set()).add("collection")
            for v in list(obj.values())[:sample]:
                collect(v, p, depth - 1, sample, out)
        else:
            for k, v in obj.items():
                p = f"{prefix}.{k}" if prefix else str(k)
                if isinstance(v, (dict, list)):
                    out.setdefault(p, set()).add(_tname(v))
                    collect(v, p, depth - 1, sample, out)
                else:
                    out.setdefault(p, set()).add(_tname(v))
    elif isinstance(obj, list):
        p = prefix + "[]"
        out.setdefault(p, set()).add("list")
        for v in obj[:sample]:
            if isinstance(v, (dict, list)):
                collect(v, p, depth - 1, sample, out)
            else:
                out.setdefault(p, set()).add(_tname(v))


def shape_of(path: Path, depth: int, sample: int) -> dict[str, set]:
    print(f"parsing {path.name} ...", file=sys.stderr)
    raw = parse(load_gamestate_text(path))
    out: dict[str, set] = {}
    collect(raw, "", depth, sample, out)
    return out


def fmt(path: str, types: set) -> str:
    return f"{path}:{'|'.join(sorted(types))}"


def write_diff(old: dict, new: dict, out_dir: Path, old_name: str, new_name: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "paths_old.txt").write_text(
        "\n".join(fmt(p, t) for p, t in sorted(old.items())), encoding="utf-8")
    (out_dir / "paths_new.txt").write_text(
        "\n".join(fmt(p, t) for p, t in sorted(new.items())), encoding="utf-8")

    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = sorted(p for p in set(old) & set(new)
                     if old[p] != new[p] and old[p] - {"collection", "list"} != new[p] - {"collection", "list"})

    def top(p: str) -> str:
        return p.split(".", 1)[0].split("[]", 1)[0]

    lines = [f"# Save structure diff\n", f"- old: `{old_name}`", f"- new: `{new_name}`",
             f"- paths: old {len(old)}, new {len(new)}; +{len(added)} / -{len(removed)} / ~{len(changed)}\n"]
    for title, items in (("New in NEW", added), ("Missing from NEW (removed/moved)", removed)):
        lines.append(f"## {title}\n")
        groups = defaultdict(list)
        for p in items:
            groups[top(p)].append(p)
        for g, ps in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            lines.append(f"### {g}  ({len(ps)})")
            for p in ps[:60]:
                src = new if title.startswith("New") else old
                lines.append(f"- `{fmt(p, src[p])}`")
            if len(ps) > 60:
                lines.append(f"- … {len(ps) - 60} more (see paths_*.txt)")
            lines.append("")
    lines.append("## Type changes\n")
    for p in changed[:200]:
        lines.append(f"- `{p}`: {'|'.join(sorted(old[p]))} -> {'|'.join(sorted(new[p]))}")
    (out_dir / "diff.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out_dir/'diff.md'}  (+{len(added)} / -{len(removed)} / ~{len(changed)})", file=sys.stderr)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("saves", nargs="+", type=Path, help="OLD NEW  (or just NEW with --dump-paths)")
    ap.add_argument("-o", "--out", type=Path, default=Path("structure_diff_out"))
    ap.add_argument("--depth", type=int, default=5)
    ap.add_argument("--sample", type=int, default=200)
    ap.add_argument("--dump-paths", metavar="PREFIX",
                    help="print shape paths under PREFIX for the (last) save and exit")
    a = ap.parse_args()

    if a.dump_paths is not None:
        s = shape_of(a.saves[-1], a.depth, a.sample)
        for p, t in sorted(s.items()):
            if p.startswith(a.dump_paths):
                print(fmt(p, t))
        return
    if len(a.saves) != 2:
        ap.error("need OLD and NEW saves")
    old = shape_of(a.saves[0], a.depth, a.sample)
    new = shape_of(a.saves[1], a.depth, a.sample)
    write_diff(old, new, a.out, a.saves[0].name, a.saves[1].name)


if __name__ == "__main__":
    main()
