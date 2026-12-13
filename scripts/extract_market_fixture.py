#!/usr/bin/env python3
"""
extract_market_fixture.py — shrink a 1.21 save to what MarketEvaluator needs.

Saves are gitignored (huge); this keeps a few hundred KB that lets the market
evaluator run, and be tested, without the save.

    # build (needs the save)
    python scripts/extract_market_fixture.py build SAVE.ck3 OUT.json.gz

    # use (no save needed)
    from scripts.extract_market_fixture import load_fixture
    gs = load_fixture("mechanics/ck3_1_21_reference/save_samples/<name>.json.gz")
    MarketEvaluator(gs, gs.played_character_id).report()

Kept: every trade market (compact balances), every route touching a market the
player's realm is in or that a route owner of the player's realm uses, the titles
and characters those reference, the player and their client merchants.
Dropped: everything else.  Only fields the evaluator reads are copied.
"""

from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_TITLE_FIELDS = ("key", "type", "holder", "de_facto_liege", "de_jure_liege",
                 "title_name_data", "trade_market", "capital")
_BALANCE_FIELDS = ("need", "import", "export", "surplus", "production",
                   "total_production")
_ROUTE_DROP = ("path", "roads", "variables", "demand")


def build(save_path: Path, out_path: Path) -> None:
    from parse_gamestate import parse
    from run_latest import _extract_gamestate

    raw = parse(_extract_gamestate(save_path))
    played = raw["played_character"]
    played = (played[0] if isinstance(played, list) else played)["character"]

    titles = raw["landed_titles"]["landed_titles"]
    living = raw["living"]
    markets = {k: v for k, v in raw["trade_markets"]["database"].items()
               if isinstance(v, dict)}

    need_titles: set[str] = set()
    need_chars: set[str] = {str(played)}

    def keep_title(tid) -> None:
        """Keep a title and its de facto liege chain (realm membership test)."""
        while tid is not None and str(tid) not in need_titles and str(tid) in titles:
            need_titles.add(str(tid))
            tid = titles[str(tid)].get("de_facto_liege")

    out_markets = {}
    for mid, m in markets.items():
        balances = {}
        for index, b in (m.get("good_balances") or {}).items():
            slim = {f: b[f] for f in _BALANCE_FIELDS if b.get(f)}
            if slim:
                balances[index] = slim
        categories = {
            key: {f: b[f] for f in ("need", "production", "import") if b.get(f)}
            for key, b in (m.get("category_balances_by_key") or {}).items()
        }
        out_markets[mid] = {
            "location": m.get("location"), "duchy": m.get("duchy"),
            "titles": m.get("titles", []), "toll_level": m.get("toll_level"),
            "good_balances": balances, "category_balances_by_key": categories,
        }
        keep_title(m.get("duchy"))
        keep_title(m.get("location"))
        loc = titles.get(str(m.get("location")), {})
        keep_title(loc.get("de_jure_liege"))
        for t in m.get("titles", []):
            keep_title(t)

    # Realm membership + merchant clients of the player.
    player = living[str(played)]
    cap = player.get("landed_data", {}).get("realm_capital")
    keep_title(cap)
    contracts = raw["vassal_contracts"]["database"]
    out_contracts = {
        k: v for k, v in contracts.items()
        if isinstance(v, dict) and v.get("liege") == played
        and v.get("contract_group") == "tributary_merchant"
    }
    clients = {str(v["vassal"]) for v in out_contracts.values()}
    need_chars |= clients

    # Routes: all of them (the evaluator filters by market), minus bulky fields.
    out_routes = {}
    for rid, r in raw["trade_routes"]["database"].items():
        if not isinstance(r, dict):
            continue
        out_routes[rid] = {k: v for k, v in r.items() if k not in _ROUTE_DROP}
        need_chars.add(str(r.get("owner")))

    # Holders of kept titles; company titles of route owners.
    for tid in list(need_titles):
        holder = titles[tid].get("holder")
        if holder is not None:
            need_chars.add(str(holder))
    for cid in list(need_chars):
        domain = living.get(cid, {}).get("landed_data", {}).get("domain", [])
        for t in domain if isinstance(domain, list) else [domain]:
            if titles.get(str(t), {}).get("type") == "title_type_merchant_family":
                need_titles.add(str(t))

    out_chars = {}
    for cid in need_chars:
        c = living.get(cid)
        if not isinstance(c, dict):
            continue
        ld = c.get("landed_data", {})
        out_chars[cid] = {
            "first_name": c.get("first_name"),
            "landed_data": {k: ld[k] for k in ("domain", "realm_capital") if k in ld},
        }

    fixture = {
        "date": raw["date"],
        "played_character": {"character": played},
        "landed_titles": {"landed_titles": {
            t: {f: titles[t][f] for f in _TITLE_FIELDS if f in titles[t]}
            for t in need_titles
        }},
        "living": out_chars,
        "vassal_contracts": {"database": out_contracts},
        "trade_markets": {"database": out_markets},
        "trade_routes": {"database": out_routes},
    }
    with gzip.open(out_path, "wt", encoding="utf-8") as f:
        json.dump(fixture, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{out_path}: {out_path.stat().st_size / 1024:.0f} KB — "
          f"{len(out_markets)} markets, {len(out_routes)} routes, "
          f"{len(need_titles)} titles, {len(out_chars)} characters")


def load_fixture(path):
    """GameState built from a fixture file (no save needed)."""
    from ck3.gamestate import GameState
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return GameState(json.load(f))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "build":
        build(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        sys.exit(__doc__)
