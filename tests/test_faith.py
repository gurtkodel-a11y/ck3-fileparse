from ck3.gamestate import GameState
from ck3.evaluators.faith import FaithEvaluator
from ck3.religion_data import sf_tier


def _gs(christian=True):
    raw = {
        "date": "1066.9.15",
        "living": {
            "1": {"first_name": "Toryo", "birth": "1030.1.1", "rite": 100,
                  "playable_data": {"tenets": ["tenet_warmonger", "tenet_legalism"],
                                    "known_tenets": ["tenet_warmonger", "tenet_legalism", "tenet_dulia"],
                                    "current_spiritual_fulfillment": 90},
                  "landed_data": {"council": [2]}},
            "2": {"first_name": "Chap", "birth": "1020.1.1", "rite": 100,
                  "court_data": {"council_task": 5}, "landed_data": {}},
        },
        "council_task_manager": {"active": {"5": {"type": "task_chaplain"}}},
        "rites": {"database": {"100": {"rite_type": "norse_pagan", "faith": 41, "head_of_rite": 2,
            "data": {"name": "Norse Rite", "tenets": [
                {"tenet": "tenet_warmonger", "status": "core"},
                {"tenet": "tenet_legalism", "status": "known"}]}}}},
        "faiths": {"database": {"41": {"religion": 14, "main_rite": 100, "name": "Asatru", "fervor": 67.6,
                                       "religious_head": 4294967295,
                                       "tenets": [{"tenet": "tenet_warmonger", "status": "core"}]}}},
        "religion": {"religions": {"14": {"tag": "christianity_religion" if christian else "norse",
                                          "name": "Christianity" if christian else "Norse"}}},
        "holy_orders": {"holy_orders": {"0": {"rite": 100, "holy_order_type": "ho_x",
                                              "tenet": "tenet_ora_et_labora", "worldliness": 12}}},
    }
    return GameState(raw)


def test_sf_tiers():
    assert sf_tier(-100)[0] == "Doomed" and sf_tier(-30)[0] == "Troubled"
    assert sf_tier(0)[0] == "Penitent" and sf_tier(29)[0] == "Penitent"
    assert sf_tier(30)[0] == "Absolved" and sf_tier(95)[0] == "In Grace"
    assert sf_tier(50, "rf_pagan") is None


def test_faith_report():
    r = FaithEvaluator(_gs(), 1).report()
    assert r.has_rites and r.rite_name == "Norse Rite" and r.is_main_rite
    assert r.head_of_rite_id == 2 and r.faith_head_id is None
    assert [t.key for t in r.rite_tenets if t.chosen] == ["tenet_warmonger", "tenet_legalism"]
    assert [(t.key, t.status) for t in r.unchosen_known] == [("tenet_dulia", "not in your rite")]
    assert r.spiritual_fulfillment == 90 and r.sf_tier == "Settled"
    assert r.holy_orders[0].tenet == "tenet_ora_et_labora"
    assert r.chaplain.char_id == 2 and r.chaplain.name
    s = r.summary()
    assert "Norse Rite" in s and "Head of faith: none" in s


def test_non_christian_has_no_tier():
    r = FaithEvaluator(_gs(christian=False), 1).report()
    assert r.spiritual_fulfillment == 90 and r.sf_tier == ""
    assert "tier labels only known for Christian" in r.summary()


def test_pre_121_degrades():
    gs = GameState({"living": {"1": {"first_name": "X", "birth": "1030.1.1", "faith": 3}},
                    "religion": {"faiths": {"3": {"name": "Catholic", "fervor": 50, "tenets": []}}}})
    r = FaithEvaluator(gs, 1).report()
    assert not r.has_rites and r.faith_name == "Catholic"
    assert any("Pre-1.21" in n for n in r.notes)


def test_councilor_brief_smoke():
    from ck3.advisors import Council
    gs = _gs()
    gs.played_character_id = 1
    brief = Council(gs, 1).councilor.advise()
    text = brief.summary()
    assert "Your Rite & Beliefs" in text and "Norse Rite" in text
    # head of rite exists -> must not claim "no recognised religious head"
    assert not any("no recognised religious head" in o for o in brief.observations)
