"""Tests for game-file-derived vocabularies and the unknowns registry.

These need only the game/ directory, not a save file.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from ck3 import game_data, unknowns
from ck3.evaluators.base import _contract_label


def test_contract_groups_cover_dlc_governments():
    groups = game_data.contract_group_keys()
    for g in ("feudal_vassal", "admin_vassal", "celestial_vassal",
              "japan_administrative_vassal", "japan_feudal_vassal"):
        assert g in groups


def test_every_game_relation_is_classified():
    """A new relation type added by a DLC/patch must be classified deliberately."""
    unclassified = [k for k in game_data.scripted_relation_keys()
                    if game_data.relation_category(k) == "unknown"]
    assert unclassified == []


def test_bonds_and_background_are_disjoint():
    assert not (game_data.BOND_RELATIONS & game_data.BACKGROUND_RELATIONS)


def test_contract_label_known_and_unknown():
    unknowns.reset()
    assert _contract_label("feudal_vassal") == "Feudal vassals"
    assert "Ritsur" in _contract_label("japan_administrative_vassal")
    assert unknowns.is_empty()
    _contract_label("zzz_new_vassal")
    assert unknowns.items() == {"contract_group": {"zzz_new_vassal": 1}}


def test_unknowns_summary_counts_and_examples():
    unknowns.reset()
    unknowns.note("relation_type", "x", "a")
    unknowns.note("relation_type", "x", "b")
    s = unknowns.summary()
    assert "x ×2" in s and "a; b" in s
