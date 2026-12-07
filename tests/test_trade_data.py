"""Tests for ck3.trade_data, GameState trade indices, and company-title labels.
Run:  python3 -m pytest tests -q
Fixtures are synthetic mini-saves shaped like the 1.21 samples in
mechanics/ck3_1_21_reference/save_samples/."""
import json
from pathlib import Path

from ck3 import trade_data as td
from ck3.gamestate import GameState
from ck3.evaluators.base import org_title_label, title_full_label

SAMPLES = Path(__file__).resolve().parent.parent / "mechanics/ck3_1_21_reference/save_samples"


def test_goods_loaded_in_file_order():
    goods = td.load_trade_goods()
    assert len(goods) == 44
    assert goods[0].key == "trade_good_grain" and goods[0].is_basic
    assert td.good_key_for_index("43") == "trade_good_books_paper"
    assert td.good_key_for_index(99) == "unknown_good_99"
    assert td.good_label("trade_good_books_paper") == "Books Paper"


def test_observed_market_ids_consistent_with_hypothesis():
    # ids absent from the Scandinavian sample are rice/jade/lacquerware
    enums = json.load(open(SAMPLES / "samples_enumerations.json"))
    seen = set(enums["market_good_balance_ids"])
    missing = {td.good_key_for_index(i) for i in range(44) if i not in seen}
    assert missing == {"trade_good_rice", "trade_good_jade", "trade_good_lacquerware"}
    # Route transactions (all 890 routes) mention rice and jade, which the
    # 150-market sample lacks -- sampling, not contradiction.  Lacquerware is
    # absent from both.  Any *other* transacted good must be in the mapped ids.
    seen_goods = {td.good_key_for_index(i) for i in seen}
    unexplained = set(enums["trade_goods_in_transactions"]) - seen_goods
    assert unexplained == {"trade_good_rice", "trade_good_jade"}


def test_trader_tasks_and_aptitude():
    tasks = td.load_trader_tasks()
    assert set(tasks) == {"manage_competition", "negotiate_deals", "oversee_caravans"}
    assert tasks["negotiate_deals"].default
    assert tasks["oversee_caravans"].effect == "trade_capacity_mult"
    assert td.trader_aptitude("oversee_caravans", {"stew": 4})[1] == "terrible"
    assert td.trader_aptitude("oversee_caravans", {"stew": 13})[1] == "good"
    assert td.trader_aptitude("negotiate_deals", {"dip": 12, "lea": 8}) == (10.0, "average")
    assert td.trader_aptitude("nope", {}) is None


def test_verify_mapping_helper():
    market = {"good_balances": {"0": {"production": 10}, "1": {"production": 5}},
              "category_balances_by_key": {"trade_category_mandala_arms": {"production": 0}}}
    r = td.verify_good_index_mapping(market, "trade_category_cereals")
    assert r["missing"]  # category not in the partial reference file


def _raw():
    return {
        "trade_routes": {"database": {"1": {"owner": 7, "mode": "profit"},
                                      "2": {"owner": 8, "mode": "commission", "commissioner": 7}}},
        "trade_markets": {"database": {"5": {"duchy": 100, "location": 1}}},
        "trade_monopolies": {"database": {"9": {"owning_character": 7}}},
        "landed_titles": {"landed_titles": {
            "11": {"key": "c_merchant_x", "type": "title_type_merchant_family",
                   "title_name_data": {"name": "Jaradaid Company", "article": "the "}},
            "12": {"key": "c_paris", "type": "title_type_default_static"}}},
    }


def test_gamestate_trade_indices():
    gs = GameState(_raw())
    assert [r["mode"] for r in gs.routes_owned_by(7)] == ["profit"]
    assert [rid for rid, _ in gs.commissioned_routes(7)] == ["2"]
    assert gs.markets_in_duchy(100)[0][0] == "5"
    assert gs.monopolies_owned_by(7)[0][0] == "9"
    assert gs.title_by_key("c_merchant_x")["type"] == "title_type_merchant_family"
    assert GameState({}).trade_routes == {}  # old saves


def test_company_title_label():
    gs = GameState(_raw())
    rec = gs.title_by_key("c_merchant_x")
    assert org_title_label(rec) == "the Jaradaid Company"
    assert title_full_label("c_merchant_x", rec) == "the Jaradaid Company"
    assert title_full_label("c_paris", gs.title_by_key("c_paris")) == "Count of Paris"
