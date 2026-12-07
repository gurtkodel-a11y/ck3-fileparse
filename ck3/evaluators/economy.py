"""
ck3.evaluators.economy
~~~~~~~~~~~~~~~~~~~~~~
Level-1 economy facts for CK3 1.21+ (Silk and Silver): the ruler's finances,
trade routes, markets in their realm, monopolies, merchant vassals, county
control/prosperity levels, and unmet building trade-good needs.

Facts only — judgement lives in ``ck3.advisors.steward``.  Anything the
parser does not recognise (a route mode, a missing field) is surfaced as-is
or flagged in ``notes`` rather than dropped.

Pre-1.21 saves have none of this data; the report then has ``has_trade_data
= False`` and the summary says so.

Field provenance (see mechanics/ck3_1_21_changes.md §3 for sample records):
  routes     trade_routes.database  (owner / commissioner / trader)
  markets    trade_markets.database (duchy, toll_level, good_balances)
  monopolies trade_monopolies.database
  finances   alive_data.gold, landed_data.{balance, liege_tax, gold_expenses,
             trade_competitiveness}; other ``*treasury*`` / ``income`` fields
             are surfaced raw in ``raw_finance`` because their semantics are
             not confirmed.
  counties   county_manager.counties[key] (prosperity, county_control_level,
             popular_opinion_level)

Usage:
    from ck3.evaluators.economy import EconomyEvaluator
    print(EconomyEvaluator(gs, char_id).report().summary())
"""

from __future__ import annotations
from dataclasses import dataclass, field

from ck3.gamestate import GameState
from ck3.names import decode_name, char_label
from ck3 import trade_data as td
from ck3.province_data import load_barony_provinces, load_county_capitals
from ck3.evaluators.base import _ensure_list, title_place, org_title_label

_NO_ID = 4294967295          # CK3's "none" sentinel in id fields
KNOWN_ROUTE_MODES = frozenset({"distribution", "profit", "commission"})


# --------------------------------------------------------------------------- #
# Dataclasses
# --------------------------------------------------------------------------- #

@dataclass
class RouteInfo:
    route_id: str
    mode: str
    role: str                    # "owner" | "commissioner"
    primary_good: str            # label, "" if none
    focus_type: str
    gold: float
    idle_months: int
    n_markets: int
    n_goods: int
    trader_id: int | None = None
    trader_name: str = ""
    trader_task: str = ""
    trader_aptitude: str = ""    # estimated level (lower bound), "" if unknown
    commissioner_id: int | None = None
    commission_expiration: str = ""
    known_mode: bool = True


@dataclass
class MarketInfo:
    market_id: str
    duchy_key: str
    duchy_name: str
    owner_id: int | None
    owner_name: str
    toll_level: str
    next_toll_change: str
    n_routes: int
    in_player_realm: bool
    top_surplus: list[tuple[str, float]] = field(default_factory=list)   # (good label, surplus)
    top_shortfall: list[tuple[str, float]] = field(default_factory=list)  # (good label, need - production)


@dataclass
class MonopolyInfo:
    monopoly_id: str
    name: str
    category: str
    market_id: str
    owner_id: int | None
    owner_name: str


@dataclass
class MerchantVassal:
    char_id: int
    name: str
    company: str
    size_law: str
    purpose_law: str
    n_routes: int
    trade_competitiveness: float


@dataclass
class CountyEconomy:
    county_key: str
    name: str
    prosperity: int
    prosperity_progress: float
    control: float
    control_level: int | None
    popular_opinion_level: int | None
    opinion_of_liege: float | None
    timed_modifier: str


@dataclass
class NeedsSummary:
    """Building trade-good needs across the ruler's own holdings."""
    holdings_scanned: int = 0
    buildings_scanned: int = 0
    needs_total: int = 0
    needs_unmet: int = 0
    needs_met: int = 0
    needs_other: dict[str, int] = field(default_factory=dict)   # unrecognised statuses
    constructions: list[str] = field(default_factory=list)      # "<barony>: <building> (N days)"


@dataclass
class EconomyReport:
    char_id: int
    char_name: str
    game_date: str
    has_trade_data: bool
    government: str
    gold: float
    balance: float | None            # landed_data.balance (per-month net, unconfirmed)
    liege_tax: float | None
    gold_expenses: float | None
    trade_competitiveness: float | None
    raw_finance: dict[str, object]   # unconfirmed income/treasury fields, shown as found
    routes: list[RouteInfo]
    markets: list[MarketInfo]        # markets in the ruler's own duchies / realm
    monopolies: list[MonopolyInfo]
    merchant_vassals: list[MerchantVassal]
    counties: list[CountyEconomy]
    needs: NeedsSummary
    notes: list[str] = field(default_factory=list)

    # -- convenience --------------------------------------------------------- #

    def idle_routes(self, min_months: int = 1) -> list[RouteInfo]:
        return [r for r in self.routes if r.idle_months >= min_months and r.mode != "commission"]

    def routes_by_mode(self) -> dict[str, list[RouteInfo]]:
        out: dict[str, list[RouteInfo]] = {}
        for r in self.routes:
            out.setdefault(r.mode, []).append(r)
        return out

    def summary(self) -> str:
        L = [f"Economy — {self.char_name}  [{self.game_date}]", "=" * 70]
        L.append("\n--- Finances ---")
        L.append(f"  Gold on hand:   {self.gold:,.1f}")
        for label, v in (("Balance", self.balance), ("Liege tax", self.liege_tax),
                         ("Expenses", self.gold_expenses),
                         ("Trade competitiveness", self.trade_competitiveness)):
            if v is not None:
                L.append(f"  {label + ':':<22}{v:,.2f}")
        for k, v in sorted(self.raw_finance.items()):
            L.append(f"  [raw] {k} = {v}")

        if not self.has_trade_data:
            L.append("\n(No 1.21 trade data in this save — routes/markets unavailable.)")
        else:
            L.append(f"\n--- Trade Routes ({len(self.routes)}) ---")
            if not self.routes:
                L.append("  none owned or commissioned")
            for mode, rs in sorted(self.routes_by_mode().items()):
                tag = "" if mode in KNOWN_ROUTE_MODES else "  (UNRECOGNISED MODE)"
                L.append(f"  {mode.title()} ({len(rs)}){tag}")
                for r in sorted(rs, key=lambda x: -x.gold):
                    who = f" via {r.trader_name} [{r.trader_task} {r.trader_aptitude}]" if r.trader_name else ""
                    good = f" focus {r.primary_good}" if r.primary_good else ""
                    idle = f"  IDLE {r.idle_months}mo" if r.idle_months else ""
                    exp = f" until {r.commission_expiration}" if r.commission_expiration else ""
                    L.append(f"    #{r.route_id} {r.role}: {r.n_markets} markets, {r.n_goods} goods,"
                             f" gold {r.gold:,.1f}{good}{idle}{who}{exp}")

            L.append(f"\n--- Markets in realm ({len(self.markets)}) ---")
            for m in sorted(self.markets, key=lambda x: x.duchy_name)[:25]:
                own = "yours" if m.owner_id == self.char_id else f"owner {m.owner_name or '?'}"
                sur = ", ".join(f"{g} {v:.0f}" for g, v in m.top_surplus) or "—"
                sho = ", ".join(f"{g} {v:.0f}" for g, v in m.top_shortfall) or "—"
                L.append(f"  {m.duchy_name:<22} {own:<22} toll {m.toll_level:<14} routes {m.n_routes}")
                L.append(f"      surplus: {sur}   shortfall: {sho}")

            L.append(f"\n--- Monopolies ({len(self.monopolies)}) ---")
            for mo in self.monopolies:
                L.append(f"  {mo.name or mo.category} — {td.category_label(mo.category)} (market {mo.market_id}, {mo.owner_name})")
            if not self.monopolies:
                L.append("  none held")

            L.append(f"\n--- Merchant vassals ({len(self.merchant_vassals)}) ---")
            for mv in self.merchant_vassals:
                L.append(f"  {mv.name} — {mv.company}  [{mv.size_law}, {mv.purpose_law}]  "
                         f"routes {mv.n_routes}, competitiveness {mv.trade_competitiveness:g}")

        L.append(f"\n--- Counties in domain ({len(self.counties)}) ---")
        L.append(f"  {'County':<24} {'Prosp':>5} {'Control':>9} {'Pop.op':>6}")
        for c in sorted(self.counties, key=lambda x: (x.control_level if x.control_level is not None else 99)):
            lvl = f"L{c.control_level:+d}" if c.control_level is not None else "—"
            po = f"{c.popular_opinion_level:+d}" if c.popular_opinion_level is not None else "—"
            L.append(f"  {c.name:<24} {c.prosperity:>5} {c.control:>5.0f} {lvl:>3} {po:>6}")

        n = self.needs
        L.append("\n--- Building needs (own holdings) ---")
        L.append(f"  {n.holdings_scanned} holdings, {n.buildings_scanned} buildings: "
                 f"{n.needs_unmet} unmet / {n.needs_met} met of {n.needs_total} need slots")
        for k, v in sorted(n.needs_other.items()):
            L.append(f"  [unrecognised need status] {k}: {v}")
        for c in n.constructions:
            L.append(f"  building: {c}")
        for note in self.notes:
            L.append(f"\nNote: {note}")
        return "\n".join(L)


# --------------------------------------------------------------------------- #
# Evaluator
# --------------------------------------------------------------------------- #

class EconomyEvaluator:
    def __init__(self, gs: GameState, char_id: int):
        self.gs = gs
        self.char_id = char_id
        gs.build_indices()

    # ------------------------------------------------------------------ #

    def report(self) -> EconomyReport:
        gs, cid = self.gs, self.char_id
        char = gs.character(cid) or {}
        ad = char.get("alive_data", {}) if isinstance(char.get("alive_data"), dict) else {}
        ld = char.get("landed_data", {}) if isinstance(char.get("landed_data"), dict) else {}
        notes: list[str] = []

        raw_gold = ad.get("gold", {})
        gold = float(raw_gold.get("value", 0) or 0) if isinstance(raw_gold, dict) else float(raw_gold or 0)

        def _f(d, k):
            v = d.get(k)
            return float(v) if isinstance(v, (int, float)) else None

        raw_finance: dict[str, object] = {}
        for src in (ad, ld):
            for k, v in src.items():
                if ("treasury" in k or k == "income") and k not in raw_finance:
                    raw_finance[k] = v if not isinstance(v, (dict, list)) else _short(v)

        has_trade = bool(gs.trade_routes or gs.trade_markets)
        report = EconomyReport(
            char_id=cid,
            char_name=char_label(char, gs, cid) if char else str(cid),
            game_date=gs.date,
            has_trade_data=has_trade,
            government=str(ld.get("government", "")),
            gold=gold,
            balance=_f(ld, "balance"),
            liege_tax=_f(ld, "liege_tax"),
            gold_expenses=_f(ld, "gold_expenses"),
            trade_competitiveness=_f(ld, "trade_competitiveness"),
            raw_finance=raw_finance,
            routes=self._routes(),
            markets=self._markets(),
            monopolies=self._monopolies(),
            merchant_vassals=self._merchant_vassals(),
            counties=self._counties(),
            needs=self._needs(ld),
            notes=notes,
        )
        unknown = {r.mode for r in report.routes if not r.known_mode}
        if unknown:
            notes.append(f"Unrecognised route modes surfaced as-is: {sorted(unknown)}")
        return report

    # ------------------------------------------------------------------ #

    def _name(self, char_id) -> str:
        if char_id in (None, _NO_ID):
            return ""
        c = self.gs.character(char_id)
        return char_label(c, self.gs, int(char_id), include_title=False) if c else str(char_id)

    def _skills(self, char_id) -> dict[str, int]:
        try:
            from ck3.evaluators.character import character_profile
            return dict(character_profile(self.gs, int(char_id)).effective_skills)
        except Exception:
            return {}

    def _routes(self) -> list[RouteInfo]:
        gs, cid = self.gs, self.char_id
        seen: set[str] = set()
        out: list[RouteInfo] = []
        pairs = [("owner", p) for p in gs.route_items_owned_by(cid)]
        pairs += [("commissioner", p) for p in gs.commissioned_routes(cid)]
        for role, (rid, r) in pairs:
            if rid in seen:
                continue
            seen.add(rid)
            mode = str(r.get("mode", "unknown"))
            trader = r.get("trader") if isinstance(r.get("trader"), dict) else {}
            t_id = trader.get("character")
            task = str(trader.get("task", ""))
            apt = ""
            if t_id not in (None, _NO_ID) and task:
                est = td.trader_aptitude(task, self._skills(t_id))
                apt = est[1] if est else ""
            primary = r.get("primary_good")
            comm = r.get("commissioner")
            out.append(RouteInfo(
                route_id=str(rid), mode=mode, role=role,
                primary_good=td.good_label(primary) if primary and primary != "none" else "",
                focus_type=str(r.get("focus_type", "")) if r.get("focus_type") != "none" else "",
                gold=float(r.get("gold", 0) or 0),
                idle_months=int(r.get("idle_months", 0) or 0),
                n_markets=len(_ensure_list(r.get("trade_markets"))),
                n_goods=len(_ensure_list(r.get("trade_goods"))),
                trader_id=int(t_id) if t_id not in (None, _NO_ID) else None,
                trader_name=self._name(t_id), trader_task=task, trader_aptitude=apt,
                commissioner_id=int(comm) if comm not in (None, _NO_ID) else None,
                commission_expiration=str(r.get("commission_expiration", "") or ""),
                known_mode=mode in KNOWN_ROUTE_MODES,
            ))
        return out

    def _realm_duchy_ids(self) -> set[int]:
        """Title ids of duchies the ruler holds, plus those held by their direct vassals."""
        gs = self.gs
        holders = {self.char_id}
        for c in gs.contracts_for_liege(self.char_id):
            v = c.get("vassal")
            if v is not None:
                holders.add(int(v))
        ids: set[int] = set()
        for h in holders:
            for tid in gs._titles_by_holder.get(h, []):
                t = gs.titles.get(tid)
                if isinstance(t, dict) and str(t.get("key", "")).startswith("d_"):
                    ids.add(int(tid))
        return ids

    def _markets(self) -> list[MarketInfo]:
        gs = self.gs
        duchy_ids = self._realm_duchy_ids()
        out: list[MarketInfo] = []
        for did in sorted(duchy_ids):
            for mid, m in gs.markets_in_duchy(did):
                duchy = gs.title(did) or {}
                key = str(duchy.get("key", ""))
                holder = duchy.get("holder")
                bal = m.get("good_balances", {}) if isinstance(m.get("good_balances"), dict) else {}
                surplus, short = [], []
                for idx, b in bal.items():
                    if not isinstance(b, dict):
                        continue
                    label = td.good_label(td.good_key_for_index(idx))
                    s = float(b.get("surplus", 0) or 0)
                    gap = float(b.get("need", 0) or 0) - float(b.get("production", 0) or 0) - float(b.get("import", 0) or 0)
                    if s > 0:
                        surplus.append((label, s))
                    if gap > 0:
                        short.append((label, gap))
                surplus.sort(key=lambda x: -x[1])
                short.sort(key=lambda x: -x[1])
                out.append(MarketInfo(
                    market_id=str(mid), duchy_key=key,
                    duchy_name=org_title_label(duchy) or title_place(key, duchy),
                    owner_id=int(holder) if holder is not None else None,
                    owner_name=self._name(holder),
                    toll_level=td.toll_label(m.get("toll_level")),
                    next_toll_change=str(m.get("next_toll_change_date", "") or ""),
                    n_routes=len(_ensure_list(m.get("trade_routes"))),
                    in_player_realm=True,
                    top_surplus=surplus[:3], top_shortfall=short[:3],
                ))
        return out

    def _monopolies(self) -> list[MonopolyInfo]:
        gs = self.gs
        out = []
        holders = {self.char_id} | {int(c["vassal"]) for c in gs.contracts_for_liege(self.char_id)
                                    if c.get("vassal") is not None}
        for h in holders:
            for mid, mo in gs.monopolies_owned_by(h):
                out.append(MonopolyInfo(
                    monopoly_id=str(mid), name=decode_name(str(mo.get("name", ""))),
                    category=str(mo.get("trade_good_category", "")),
                    market_id=str(mo.get("trade_market", "")),
                    owner_id=h, owner_name=self._name(h)))
        return out

    def _merchant_vassals(self) -> list[MerchantVassal]:
        gs = self.gs
        out = []
        for c in gs.contracts_for_liege(self.char_id):
            if c.get("contract_group") != "tributary_merchant":
                continue
            v = c.get("vassal")
            vc = gs.character(v) if v is not None else None
            if not vc:
                continue
            vld = vc.get("landed_data", {}) if isinstance(vc.get("landed_data"), dict) else {}
            laws = [str(x) for x in _ensure_list(vld.get("laws"))]
            size = next((l for l in laws if l.startswith("company_size_")), "")
            purpose = next((l for l in laws if l.startswith("company_purpose_")), "")
            company = ""
            for t in gs.titles_held_by(int(v)):
                company = org_title_label(t)
                if company:
                    break
            tc = vld.get("trade_competitiveness")
            out.append(MerchantVassal(
                char_id=int(v), name=self._name(v), company=company or "(unnamed company)",
                size_law=size.replace("company_size_", "") or "?",
                purpose_law=purpose.replace("company_purpose_", "") or "?",
                n_routes=len(_ensure_list(vld.get("trade_routes"))),
                trade_competitiveness=float(tc) if isinstance(tc, (int, float)) else 0.0))
        return out

    def _domain_titles(self, ld: dict) -> list[dict]:
        out = []
        for tid in _ensure_list(ld.get("domain")):
            t = self.gs.title(tid)
            if isinstance(t, dict):
                out.append(t)
        return out

    def _counties(self) -> list[CountyEconomy]:
        gs = self.gs
        char = gs.character(self.char_id) or {}
        ld = char.get("landed_data", {}) if isinstance(char.get("landed_data"), dict) else {}
        cm = gs.raw.get("county_manager", {}).get("counties", {})
        keys: list[str] = []
        for t in gs.titles_held_by(self.char_id):
            k = str(t.get("key", ""))
            if k.startswith("c_"):
                keys.append(k)
        # baronies in the domain also live in a county — include that county once
        for t in self._domain_titles(ld):
            k = str(t.get("key", ""))
            if k.startswith("b_"):
                ck = _county_of_barony(gs, t)
                if ck and ck not in keys:
                    keys.append(ck)
        out = []
        for ck in keys:
            c = cm.get(ck)
            if not isinstance(c, dict):
                continue
            rec = gs.title_by_key(ck)
            tm = c.get("timed_modifier")
            tm_s = ", ".join(str(m.get("modifier", "")) for m in _ensure_list(tm) if isinstance(m, dict))
            ol = c.get("opinion_of_liege")
            out.append(CountyEconomy(
                county_key=ck, name=org_title_label(rec) or title_place(ck, rec),
                prosperity=int(c.get("prosperity", c.get("development", 0)) or 0),
                prosperity_progress=float(c.get("prosperity_progress", c.get("development_progress", 0)) or 0),
                control=float(c.get("county_control", 0) or 0),
                control_level=int(c["county_control_level"]) if "county_control_level" in c else None,
                popular_opinion_level=int(c["popular_opinion_level"]) if "popular_opinion_level" in c else None,
                opinion_of_liege=float(ol) if isinstance(ol, (int, float)) else None,
                timed_modifier=tm_s))
        return out

    def _needs(self, ld: dict) -> NeedsSummary:
        gs = self.gs
        ns = NeedsSummary()
        if not gs.buildings_db:
            return ns
        barony_map = load_barony_provinces()
        cap_map = load_county_capitals()
        for t in self._domain_titles(ld):
            key = str(t.get("key", ""))
            bkey = cap_map.get(key, key) if key.startswith("c_") else key
            pid = barony_map.get(bkey)
            prov = gs.provinces.get(str(pid)) if pid is not None else None
            holding = prov.get("holding") if isinstance(prov, dict) else None
            if not isinstance(holding, dict):
                continue
            ns.holdings_scanned += 1
            dids = [d for d in _ensure_list(holding.get("districts")) if d != _NO_ID]
            for fld in ("holding_district", "resource_district", "entrepot_district", "special_district"):
                d = holding.get(fld)
                if d not in (None, _NO_ID):
                    dids.append(d)
            for did in dids:
                dist = gs.districts.get(str(did))
                if not isinstance(dist, dict):
                    continue
                for bid in _ensure_list(dist.get("buildings")):
                    if bid == _NO_ID:
                        continue
                    b = gs.buildings_db.get(str(bid))
                    if not isinstance(b, dict):
                        continue
                    ns.buildings_scanned += 1
                    for need in _ensure_list(b.get("fulfilled_trade_good_needs")):
                        if not isinstance(need, dict):
                            continue
                        st = str(need.get("fulfilled_trade_good_needs", ""))
                        ns.needs_total += 1
                        if st == "unmet_building_need":
                            ns.needs_unmet += 1
                        elif st == "completely_met_building_need":
                            ns.needs_met += 1
                        else:
                            ns.needs_other[st] = ns.needs_other.get(st, 0) + 1
            hc = holding.get("holding_construction")
            if isinstance(hc, dict) and hc.get("building"):
                name = title_place(bkey, t)
                ns.constructions.append(
                    f"{name}: {hc.get('building')} ({float(hc.get('days', 0) or 0):.0f} days)")
        return ns


def _county_of_barony(gs: GameState, barony: dict) -> str:
    """Resolve a barony title record to its county key via de_jure_liege."""
    lid = barony.get("de_jure_liege")
    t = gs.title(lid) if lid is not None else None
    return str(t.get("key", "")) if isinstance(t, dict) else ""


def _short(v, n: int = 80) -> str:
    s = str(v)
    return s if len(s) <= n else s[: n - 1] + "…"
