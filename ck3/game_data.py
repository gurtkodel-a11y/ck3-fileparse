"""
ck3.game_data
~~~~~~~~~~~~~
Key vocabularies derived from the game's own definition files, so the
toolkit's "known" sets follow the installed game/DLCs instead of hardcoded
lists that go stale.

Public API:
    top_level_keys(rel_dir)        → list[str]  top-level `key = {` names in
                                                every .txt under game/<rel_dir>
    contract_group_keys()          → frozenset  vassal/tributary contract groups
    scripted_relation_keys()       → frozenset  every scripted relation type
    government_keys()              → frozenset  government types
    contract_group_label(key)      → str        display label for a contract group
    relation_category(key)         → "bond" | "background" | "unknown"

Everything is cached; the game directory is read once per process.
"""

from __future__ import annotations

import pathlib
import re
from functools import lru_cache

_GAME_DIR = pathlib.Path(__file__).parent.parent / "game"
_OPEN_RE = re.compile(r"^([A-Za-z0-9_.:]+)\s*=\s*\{")


def _strip_comment(line: str) -> str:
    return line.split("#", 1)[0]


@lru_cache(maxsize=None)
def top_level_keys(rel_dir: str) -> tuple[str, ...]:
    """Names of depth-0 `name = {` blocks across all .txt files in game/<rel_dir>.

    Depth is tracked by brace counting, so nested blocks are not returned.
    Handles a leading BOM and `#` comments.  Returns () if the directory is
    missing (e.g. a checkout without game files).
    """
    root = _GAME_DIR / rel_dir
    if not root.is_dir():
        return ()
    keys: list[str] = []
    for path in sorted(root.glob("*.txt")):
        text = path.read_text(encoding="utf-8-sig", errors="ignore")
        depth = 0
        for raw_line in text.splitlines():
            line = _strip_comment(raw_line).strip()
            if depth == 0:
                m = _OPEN_RE.match(line)
                if m:
                    keys.append(m.group(1))
            depth += line.count("{") - line.count("}")
            if depth < 0:
                depth = 0
    return tuple(keys)


@lru_cache(maxsize=None)
def contract_group_keys() -> frozenset[str]:
    return frozenset(top_level_keys("common/subject_contracts/groups"))


@lru_cache(maxsize=None)
def scripted_relation_keys() -> frozenset[str]:
    return frozenset(top_level_keys("common/scripted_relations"))


@lru_cache(maxsize=None)
def government_keys() -> frozenset[str]:
    return frozenset(top_level_keys("common/governments"))


# --------------------------------------------------------------------------- #
# Contract-group labels
# --------------------------------------------------------------------------- #

_CONTRACT_LABEL_OVERRIDES = {
    "admin_vassal":    "Administrative vassals",
    "celestial_vassal": "Celestial vassals",
    "japan_administrative_vassal": "Ritsuryō (administrative) vassals",
    "japan_feudal_vassal":         "Sōryō (feudal) vassals",
}


def contract_group_label(key: str) -> str:
    """Human label for a vassal_contracts `contract_group` value.

    Known game groups get a derived label (`X_vassal` → "X vassals",
    `tributary_Y` → "Tributaries (Y)").  Keys absent from the game files are
    still labelled readably but are *not* silently accepted — the caller
    should register them via ck3.unknowns (see base._contract_label).
    """
    if key in _CONTRACT_LABEL_OVERRIDES:
        return _CONTRACT_LABEL_OVERRIDES[key]
    if key.endswith("_vassal"):
        return f"{key[:-7].replace('_', ' ').title()} vassals"
    if key.startswith("tributary_"):
        return f"Tributaries ({key[10:].replace('_', ' ')})"
    return key.replace("_", " ").title()


# --------------------------------------------------------------------------- #
# Scripted-relation classification
# --------------------------------------------------------------------------- #

#: Established personal bonds worth surfacing in profiles/reports.
BOND_RELATIONS = frozenset({
    "friend", "best_friend", "rival", "nemesis", "lover", "soulmate",
    "crush", "old_flame", "mentor", "student", "intrigue_mentor",
    "intrigue_student", "guardian", "ward", "soldier_friend",
    "oaf", "bully", "grudge", "victim",
    # Added after auditing game/common/scripted_relations: real, lasting bonds
    # that were previously dropped silently.
    "blood_brother", "disciple", "fellow_disciple", "elder",
    "favorite_child", "wet_nurse", "nursed_child",
})

#: Known relation keys that are deliberately NOT bonds: pending/forming states,
#: bookkeeping flags, and fertility-wedding markers.
BACKGROUND_RELATIONS = frozenset({
    "potential_friend", "potential_rival", "potential_lover", "potential_hook",
    "wedding_very_bad_fertility", "wedding_bad_fertility",
    "wedding_good_fertility", "wedding_very_good_fertility",
    "activity_recurrer", "event_recurrer",
    "court_physician", "antiquarian",
})


def relation_category(key: str) -> str:
    """'bond', 'background', or 'unknown' (not seen in either set)."""
    if key in BOND_RELATIONS:
        return "bond"
    if key in BACKGROUND_RELATIONS:
        return "background"
    return "unknown"
