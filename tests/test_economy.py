from ck3.gamestate import GameState
from ck3.evaluators.economy import EconomyEvaluator


def _gs():
    raw = {
        "date": "1066.9.15",
        "living": {
            "1": {"first_name": "Toryo", "birth": "1030.1.1",
                  "alive_data": {"gold": {"value": 120.5}, "monthly_treasury": 3.2},
                  "landed_data": {"government": "feudal_government", "balance": 2.5,
                                  "liege_tax": 0.1, "gold_expenses": 1.0,
                                  "trade_competitiveness": 10, "domain": [20, 21]}},
            "2": {"first_name": "Merch", "birth": "1030.1.1",
                  "landed_data": {"laws": ["company_size_medium", "company_purpose_family"],
                                  "trade_routes": [5, 6], "trade_competitiveness": 12}},
        },
        "landed_titles": {"landed_titles": {
            "10": {"key": "d_mutsu", "holder": 1},
            "20": {"key": "c_a", "holder": 1, "de_jure_liege": 10},
            "21": {"key": "b_zzz_unknown", "holder": 1, "de_jure_liege": 20},
            "30": {"key": "c_merchant_x", "holder": 2, "type": "title_type_merchant_family",
                   "title_name_data": {"name": "Jaradaid Company", "article": "the "}},
        }},
        "vassal_contracts": {"database": {"1": {"vassal": 2, "liege": 1,
                                                "contract_group": "tributary_merchant"}}},
        "trade_routes": {"database": {
            "5": {"owner": 1, "mode": "profit", "primary_good": "trade_good_silk", "gold": 4.2,
                  "idle_months": 3, "trade_markets": [7], "trade_goods": ["a", "b"],
                  "trader": {"character": 2, "task": "oversee_caravans"}},
            "6": {"owner": 2, "mode": "commission", "commissioner": 1,
                  "commission_expiration": "1076.9.15"},
            "7": {"owner": 1, "mode": "weird_new_mode"}}},
        "trade_markets": {"database": {"7": {"duchy": 10, "toll_level": "toll_level_low_tolls",
            "trade_routes": [5], "good_balances": {
                "0": {"need": 10, "production": 4, "import": 1, "surplus": 0},
                "36": {"need": 0, "production": 9, "surplus": 9}}}}},
        "trade_monopolies": {"database": {"9": {"owning_character": 1, "trade_market": 7,
                                                "trade_good_category": "trade_category_luxury_items",
                                                "name": "Mutsu Luxury Items Monopoly"}}},
        "county_manager": {"counties": {"c_a": {"prosperity": 3, "prosperity_progress": 1.5,
                                                "county_control": 33, "county_control_level": -2,
                                                "popular_opinion_level": 1}}},
    }
    return GameState(raw)


def test_economy_report_facts():
    r = EconomyEvaluator(_gs(), 1).report()
    assert r.has_trade_data and r.gold == 120.5 and r.balance == 2.5
    assert r.raw_finance == {"monthly_treasury": 3.2}
    modes = {x.route_id: x for x in r.routes}
    assert set(modes) == {"5", "6", "7"}
    assert modes["5"].trader_task == "oversee_caravans" and modes["5"].primary_good == "Silk"
    assert modes["6"].role == "commissioner" and modes["6"].commission_expiration == "1076.9.15"
    assert not modes["7"].known_mode and any("weird_new_mode" in n for n in r.notes)
    assert [x.route_id for x in r.idle_routes()] == ["5"]
    m = r.markets[0]
    assert m.toll_level == "Low Tolls" and m.top_surplus[0][0] == "Silk"
    assert m.top_shortfall[0][0] == "Grain" and m.top_shortfall[0][1] == 5
    assert r.monopolies[0].name.startswith("Mutsu")
    assert r.merchant_vassals[0].company == "the Jaradaid Company"
    assert r.merchant_vassals[0].size_law == "medium" and r.merchant_vassals[0].n_routes == 2
    assert r.counties[0].control_level == -2 and r.counties[0].prosperity == 3
    s = r.summary()
    assert "UNRECOGNISED MODE" in s and "IDLE 3mo" in s and "[raw] monthly_treasury" in s


def test_pre_121_save_degrades():
    gs = GameState({"date": "1066.1.1", "living": {"1": {"first_name": "X", "birth": "1030.1.1"}}})
    r = EconomyEvaluator(gs, 1).report()
    assert not r.has_trade_data and "No 1.21 trade data" in r.summary()


def test_steward_brief_includes_trade_notes():
    from ck3.advisors import Council
    gs = _gs()
    gs.played_character_id = 1
    brief = Council(gs, 1).steward.advise()
    assert brief.uses_prosperity in (True, False)
    text = brief.summary()
    assert "Trade & Economy" in text
    assert "idle" in text and "Negative control" in text
    assert any("negative control level" in o for o in brief.observations)
