"""
ck3.evaluators.market
~~~~~~~~~~~~~~~~~~~~~
Trade markets (CK3 1.21+, Silk and Silver).

MarketEvaluator.report()          — markets touching a ruler's realm, their
                                    commissions and client merchants
MarketEvaluator.market(market_id) — full profile of ANY market, home or foreign
MarketEvaluator.find(query)       — market ids matching a name

Save-field readings, validated against Murchad of Munster, 1066:
  good_balances index → trade_data.goods() position
  total_production = output; surplus = left after local use, before exports
  (the game's own "Surplus" column is AFTER exports, i.e. surplus - export)
  need = demand still open after the first local output went to building
         needs; `production` = output left over to meet it; shortage =
         need - production - import (validated vs game, Vratislav 1070.7.2:
         honey 15-1.75 = 13.25, horses 15-2.5 = 12.5, furs 165-1.25-62.2 =
         101.5, Moravia textiles 63-2 = 61).  Category shortages are separate
         and additional (comforts 55 - 15 - 1 = 39).
  route gold = sum of amount * price_per_unit over its transactions (sells
         positive, buys negative), per month; matches the game's per-market,
         per-good breakdown exactly.

  toll income (estimate) = toll rate x value of goods merchants BUY at the
         market (all routes).  One data point: Vratislav 1070.7.2, Bohemian
         Market, 3% x 6.77 = 0.20; the game's ledger shows +0.2.  Selling-side
         and all-trade variants give 0.77 / 0.97, which do not fit.

Not confirmed:
  - The market owner is taken to be the holder of the market's barony.  In the
    validated case that character also held the county.
  - Source distances are our own shortest road path.  The game's test for what
    a merchant can supply is engine code; in the one case checked, goods within
    13 steps were offered and goods 17+ were not.

Older saves have no trade data; the report is then empty.
"""

from __future__ import annotations
from dataclasses import dataclass, field

from ck3 import trade_data as td
from ck3.gamestate import GameState
from ck3.names import decode_name, char_label
from ck3.province_data import load_barony_provinces

_NO_CHAR = 4294967295
_MIN_AMOUNT = 0.5          # ignore smaller surpluses / shortages
_MAX_SOURCE_DISTANCE = 25  # road steps; farther supply is not practical
_RULER_TIERS = ("c_", "d_", "k_", "e_")
_NO_DATE = "1.1.1"


def modifier_label(key: str) -> str:
    """'gdp_epidemic_2_trade_modifier' -> 'Epidemic 2 (trade)'."""
    k = key
    for pre in ("gdp_market_", "gdp_", "trade_good_"):
        if k.startswith(pre):
            k = k[len(pre):]
            break
    suffix = ""
    for tail, text in (("_capacity_modifier", " (capacity)"), ("_trade_modifier", " (trade)"),
                       ("_modifier", "")):
        if k.endswith(tail):
            k, suffix = k[: -len(tail)], text
            break
    return k.replace("_", " ").capitalize() + suffix


def _date_key(d: str):
    try:
        return tuple(int(x) for x in d.split("."))
    except ValueError:
        return (0, 0, 0)


# --------------------------------------------------------------------------- #
# Output dataclasses
# --------------------------------------------------------------------------- #

@dataclass
class GoodBalance:
    good: str              # trade_good_* key
    produced: float        # total local output
    surplus: float         # left after local use (before exports)
    exported: float
    need: float            # total demand
    imported: float
    local: float = 0.0           # output left over toward the open need
    distribution: float = 0.0    # part of `imported` carried by distribution routes

    @property
    def spare(self) -> float:
        """The game's "Surplus": left after exports."""
        return max(0.0, self.surplus - self.exported)

    @property
    def shortage(self) -> float:
        return max(0.0, self.need - self.local - self.imported)


@dataclass
class CategoryNeed:
    category: str          # trade_category_* key
    need: float
    local: float
    imported: float

    @property
    def shortage(self) -> float:
        return max(0.0, self.need - self.local - self.imported)


@dataclass
class Transaction:
    kind: str              # "buy" | "sell"
    market_id: int
    market_name: str
    good: str
    amount: float
    price: float

    @property
    def gold(self) -> float:
        """Monthly gold this trade moves for the route: sells +, buys -."""
        value = self.amount * self.price
        return value if self.kind == "sell" else -value


@dataclass
class RouteInfo:
    route_id: str
    owner_id: int
    owner_label: str       # company name + owner
    mode: str              # profit | commission | distribution
    goods: list[str]
    stops: list[str]       # market names
    stop_ids: list[int]
    transactions: list[Transaction]
    profit: float | None
    commissioner_id: int | None
    expires: str
    ruler_owned: bool = False

    def describe(self, market_id: int | None = None) -> list[str]:
        kind = "ruler's " + self.mode if self.ruler_owned else self.mode
        head = (f"{self.owner_label} — {kind} route, "
                f"{', '.join(td.good_label(g) for g in self.goods)}")
        if self.expires:
            head += f" (until {self.expires})"
        lines = [head, f"  stops: {', '.join(self.stops)}"]
        for t in self.transactions:
            lines.append(
                f"  {t.kind:<4} {t.amount:>7.1f} {td.good_label(t.good):<12} in {t.market_name}"
                f"  ({t.gold:+.2f} gold)"
            )
        if not self.transactions:
            lines.append("  no trades recorded last month")
        if self.profit is not None:
            lines.append(f"  route gold: {self.profit:+.2f} per month")
        return lines


@dataclass
class Condition:
    """A timed modifier on a market (or on one merchant's dealings there)."""
    label: str
    stacks: int
    until: str                     # latest expiry among the stacks
    who: str = ""                  # merchant name, for per-merchant modifiers


@dataclass
class Source:
    """Nearest market with spare supply of a good this market lacks."""
    good: str
    distance: int
    market_name: str
    spare: float


@dataclass
class MarketProfile:
    market_id: int
    name: str
    barony_name: str
    owner_id: int | None
    owner_name: str
    owner_relation: str            # "you" | "in your realm" | "foreign"
    county_holder_name: str        # set only when it differs from the owner
    toll_level: str
    toll_rate: float
    baronies_held: int
    baronies_in_realm: int
    is_home: bool
    goods: list[GoodBalance]
    categories: list[CategoryNeed]
    routes: list[RouteInfo]
    sources: list[Source]
    conditions: list[Condition] = field(default_factory=list)
    toll_lock_until: str = ""      # tolls cannot be changed before this date
    toll_lock_by: str = ""
    toll_exceptions: list[str] = field(default_factory=list)
    toll_base: float = 0.0         # monthly value of goods merchants buy here

    @property
    def toll_estimate(self) -> float:
        return self.toll_base * self.toll_rate

    def shortages(self) -> list[tuple[str, float]]:
        """(label, amount) for every unfilled good or category need."""
        out = [(td.good_label(g.good), g.shortage) for g in self.goods
               if g.shortage >= _MIN_AMOUNT]
        out += [(f"{td.category_label(c.category)} (any)", c.shortage)
                for c in self.categories if c.shortage >= _MIN_AMOUNT]
        return sorted(out, key=lambda x: -x[1])

    def summary(self) -> str:
        home = "  [home market]" if self.is_home else ""
        lines = [
            f"\n--- {self.name}{home} ---",
            f"  Location:  {self.barony_name}",
            f"  Owner:     {self.owner_name} ({self.owner_relation})",
        ]
        if self.county_holder_name:
            lines.append(f"  County held by: {self.county_holder_name}")
        lines.append(f"  Tolls:     {td.toll_label(self.toll_level)} ({self.toll_rate:.0%})")
        lines.append(
            f"  Realm share: {self.baronies_in_realm} of {self.baronies_held} held baronies"
        )
        if self.toll_base:
            lines.append(
                f"  Est. toll take: {self.toll_estimate:+.2f} gold/month for the owner "
                f"(estimate: {self.toll_rate:.0%} of {self.toll_base:.2f} bought here)")
        if self.toll_lock_until:
            by = f" (last set by {self.toll_lock_by})" if self.toll_lock_by else ""
            lines.append(f"  Toll change locked until {self.toll_lock_until}{by}")
        for e in self.toll_exceptions:
            lines.append(f"  Toll exception: {e}")
        if self.conditions:
            lines.append("  Conditions:")
            for c in self.conditions:
                who = f" [{c.who}]" if c.who else ""
                n = f" x{c.stacks}" if c.stacks > 1 else ""
                until = "" if c.until.startswith("9999") else f" until {c.until}"
                lines.append(f"    {c.label}{n}{who}{until}")

        made = sorted((g for g in self.goods if g.produced >= _MIN_AMOUNT),
                      key=lambda g: -g.produced)
        lines.append(f"\n  {'Produced':<14}{'Made':>8}{'Exported':>10}{'Surplus':>9}")
        for g in made:
            lines.append(f"  {td.good_label(g.good):<14}{g.produced:>8.1f}"
                         f"{g.exported:>10.1f}{g.spare:>9.1f}")

        imported = [g for g in self.goods if g.imported >= _MIN_AMOUNT]
        if imported:
            lines.append("\n  Imports: " + ", ".join(
                f"{td.good_label(g.good)} {g.imported:.1f} of {g.need:.1f}"
                + (f" ({g.distribution:.1f} by distribution)" if g.distribution >= _MIN_AMOUNT else "")
                for g in imported))
        short = self.shortages()
        lines.append("  Shortages: " + (", ".join(f"{n} {a:.1f}" for n, a in short) or "none"))

        if self.sources:
            lines.append(f"\n  Nearest spare supply for shortages (road steps, approximate, within {_MAX_SOURCE_DISTANCE}):")
            for s in self.sources:
                lines.append(f"    {td.good_label(s.good):<12}{s.distance:>4}  "
                             f"{s.market_name} — {s.spare:.1f} spare")

        lines.append(f"\n  Routes stopping here ({len(self.routes)}):")
        for r in self.routes:
            lines.extend("    " + line for line in r.describe())
        return "\n".join(lines)


@dataclass
class MarketReport:
    char_name: str
    game_date: str
    markets: list[MarketProfile] = field(default_factory=list)
    commissions: list[RouteInfo] = field(default_factory=list)
    clients: list[tuple[int, str]] = field(default_factory=list)   # (char_id, label)
    client_routes: list[RouteInfo] = field(default_factory=list)   # non-commission

    def summary(self) -> str:
        lines = [f"Market Report — {self.char_name}  [{self.game_date}]", "=" * 70]
        if not self.markets:
            lines.append("  No trade market data for this realm.")
            return "\n".join(lines)

        lines.append(f"\n--- Your Commissions ({len(self.commissions)}) ---")
        for r in self.commissions:
            lines.extend("  " + line for line in r.describe())

        lines.append(f"\n--- Client Merchants ({len(self.clients)}) ---")
        for _, label in self.clients:
            lines.append(f"  {label}")
        for r in self.client_routes:
            lines.extend("    " + line for line in r.describe())

        for m in self.markets:
            lines.append(m.summary())
        return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Evaluator
# --------------------------------------------------------------------------- #

class MarketEvaluator:
    def __init__(self, gs: GameState, char_id: int):
        self.gs = gs
        self.char_id = char_id
        gs.build_indices()
        self._markets = {
            int(k): v for k, v in gs.trade_markets.items() if isinstance(v, dict)
        }
        self._routes = {
            k: v for k, v in gs.trade_routes.items() if isinstance(v, dict)
        }
        self._barony_provinces = load_barony_provinces() if self._markets else {}

    # ── names and relations ──────────────────────────────────────────────── #

    def _title(self, title_id) -> dict:
        t = self.gs.title(title_id) if title_id is not None else None
        return t if isinstance(t, dict) else {}

    def _title_name(self, title: dict) -> str:
        name = (title.get("title_name_data") or {}).get("name")
        return name or str(title.get("key", "?"))

    def _char_name(self, char_id) -> str:
        char = self.gs.character(char_id) if char_id is not None else None
        if not isinstance(char, dict):
            return "nobody"
        return decode_name(char.get("first_name", "?"))

    def _base_market_name(self, market_id: int) -> str:
        duchy = self._title((self._markets.get(market_id) or {}).get("duchy"))
        data = duchy.get("title_name_data") or {}
        adjective = data.get("adj") or self._title_name(duchy)
        return f"{adjective} Market"

    def market_name(self, market_id: int) -> str:
        """Adjective + Market; the duchy is added when two markets share it
        (Moravia and Moray are both "Moravian")."""
        if not hasattr(self, "_dup_names"):
            counts: dict[str, int] = {}
            for mid in self._markets:
                n = self._base_market_name(mid)
                counts[n] = counts.get(n, 0) + 1
            self._dup_names = {n for n, c in counts.items() if c > 1}
        name = self._base_market_name(market_id)
        if name in self._dup_names:
            duchy = self._title((self._markets.get(market_id) or {}).get("duchy"))
            name += f" ({self._title_name(duchy)})"
        return name

    def _is_ruler(self, char_id) -> bool:
        """Holds a county-or-higher title (not just a merchant family)."""
        char = self.gs.character(char_id) or {}
        domain = (char.get("landed_data") or {}).get("domain", [])
        for tid in domain if isinstance(domain, list) else [domain]:
            title = self._title(tid)
            if (title.get("type") != "title_type_merchant_family"
                    and str(title.get("key", "")).startswith(_RULER_TIERS)):
                return True
        return False

    def _merchant_label(self, char_id) -> str:
        char = self.gs.character(char_id) or {}
        if self._is_ruler(char_id):
            return char_label(char, self.gs, char_id)
        domain = (char.get("landed_data") or {}).get("domain", [])
        for tid in domain if isinstance(domain, list) else [domain]:
            title = self._title(tid)
            if title.get("type") == "title_type_merchant_family":
                return f"{self._title_name(title)} ({self._char_name(char_id)})"
        return self._char_name(char_id)

    def _in_realm(self, title: dict) -> bool:
        """True if the player holds this title or any de facto liege of it."""
        seen = set()
        while title:
            if title.get("holder") == self.char_id:
                return True
            liege = title.get("de_facto_liege")
            if liege is None or liege in seen:
                return False
            seen.add(liege)
            title = self._title(liege)
        return False

    def _province(self, market_id: int) -> int | None:
        barony = self._title(self._markets[market_id].get("location"))
        return self._barony_provinces.get(barony.get("key"))

    # ── pieces ───────────────────────────────────────────────────────────── #

    def _good_balances(self, market_id: int) -> list[GoodBalance]:
        keys = td.goods()
        out = []
        for index, b in (self._markets[market_id].get("good_balances") or {}).items():
            i = int(index)
            if i >= len(keys) or not isinstance(b, dict):
                continue
            out.append(GoodBalance(
                good=keys[i],
                produced=float(b.get("total_production", 0)),
                surplus=float(b.get("surplus", 0)),
                exported=float(b.get("export", 0)),
                need=float(b.get("need", 0)),
                imported=float(b.get("import", 0)),
                local=float(b.get("production", 0)) if b.get("need", 0) else 0.0,
                distribution=float(b.get("distribution_import", 0)),
            ))
        return out

    def _category_needs(self, market_id: int) -> list[CategoryNeed]:
        raw = self._markets[market_id].get("category_balances_by_key") or {}
        return [
            CategoryNeed(key, float(b.get("need", 0)), float(b.get("production", 0)),
                         float(b.get("import", 0)))
            for key, b in raw.items() if isinstance(b, dict)
        ]

    def _route(self, route_id: str) -> RouteInfo:
        r = self._routes[route_id]
        stop_ids = [m for m in r.get("trade_markets", []) if m in self._markets]
        transactions = [
            Transaction(t.get("type", "?"), t.get("trade_market"),
                        self.market_name(t.get("trade_market")),
                        t.get("trade_good", "?"), float(t.get("amount", 0)),
                        float(t.get("price_per_unit", 0)))
            for t in r.get("transactions", []) if isinstance(t, dict)
        ]
        owner = r.get("owner")
        goods = list(r.get("trade_goods", []))
        if r.get("mode") == "distribution":
            # a distribution route lists everything it *may* carry; show what moved
            moved = {t.good for t in transactions}
            goods = [g for g in goods if g in moved]
        return RouteInfo(
            route_id=route_id,
            owner_id=owner,
            owner_label=self._merchant_label(owner),
            mode=r.get("mode", "?"),
            goods=goods,
            stops=[self.market_name(m) for m in stop_ids],
            stop_ids=stop_ids,
            transactions=transactions,
            profit=r.get("gold"),
            commissioner_id=r.get("commissioner"),
            expires=r.get("commission_expiration", ""),
            ruler_owned=self._is_ruler(owner),
        )

    def _sources(self, market_id: int, balances: list[GoodBalance],
                 needs: list[CategoryNeed]) -> list[Source]:
        wanted = {g.good for g in balances if g.shortage >= _MIN_AMOUNT}
        for c in needs:
            if c.shortage >= _MIN_AMOUNT:
                wanted.update(td.categories().get(c.category, ()))
        origin = self._province(market_id)
        if not wanted or origin is None:
            return []
        distances = td.road_distances(origin)

        best: dict[str, Source] = {}
        for other in self._markets:
            if other == market_id:
                continue
            distance = distances.get(self._province(other))
            if distance is None or distance > _MAX_SOURCE_DISTANCE:
                continue
            for g in self._good_balances(other):
                if g.good not in wanted or g.spare < _MIN_AMOUNT:
                    continue
                current = best.get(g.good)
                if current is None or (distance, -g.spare) < (current.distance, -current.spare):
                    best[g.good] = Source(g.good, distance, self.market_name(other), g.spare)
        return sorted(best.values(), key=lambda s: (s.distance, s.good))

    # ── public ───────────────────────────────────────────────────────────── #

    def find(self, query: str) -> list[int]:
        """Market ids whose name, duchy key or barony name contains *query*."""
        q = query.lower()
        hits = []
        for mid, m in self._markets.items():
            duchy = self._title(m.get("duchy"))
            barony = self._title(m.get("location"))
            text = " ".join([
                self.market_name(mid), str(duchy.get("key", "")),
                self._title_name(duchy), self._title_name(barony),
            ]).lower()
            if q in text:
                hits.append(mid)
        return hits

    def _toll_base(self, market_id: int) -> float:
        """Monthly value of goods merchants buy at this market, over all routes."""
        total = 0.0
        for r in self._routes.values():
            if market_id not in r.get("trade_markets", []):
                continue
            for t in r.get("transactions", []):
                if isinstance(t, dict) and t.get("trade_market") == market_id \
                        and t.get("type") == "buy":
                    total += float(t.get("amount", 0)) * float(t.get("price_per_unit", 0))
        return total

    def _conditions(self, m: dict) -> list[Condition]:
        grouped: dict[str, list[str]] = {}
        raw = m.get("modifier") or []
        for x in raw if isinstance(raw, list) else [raw]:
            if isinstance(x, dict) and x.get("modifier"):
                grouped.setdefault(x["modifier"], []).append(str(x.get("expiration_date", "")))
        out = [Condition(modifier_label(k), len(v), max(v, key=_date_key))
               for k, v in grouped.items()]
        for cid, entry in (m.get("modifiers") or {}).items():
            mod = entry.get("modifier") if isinstance(entry, dict) else None
            for x in mod if isinstance(mod, list) else [mod]:
                if isinstance(x, dict) and x.get("modifier"):
                    out.append(Condition(modifier_label(x["modifier"]), 1,
                                         str(x.get("expiration_date", "")),
                                         self._char_name(int(cid))))
        return sorted(out, key=lambda c: (c.who != "", c.label))

    def market(self, market_id: int) -> MarketProfile:
        """Full profile of one market, whether or not it is in the realm."""
        m = self._markets[market_id]
        barony = self._title(m.get("location"))
        county = self._title(barony.get("de_jure_liege"))
        owner = barony.get("holder")
        county_holder = county.get("holder")
        if owner == self.char_id:
            relation = "you"
        else:
            relation = "in your realm" if self._in_realm(barony) else "foreign"

        held = [t for t in (self._title(x) for x in m.get("titles", []))
                if t.get("holder") not in (None, _NO_CHAR)]
        capital = ((self.gs.character(self.char_id) or {})
                   .get("landed_data", {}).get("realm_capital"))
        balances = self._good_balances(market_id)
        needs = self._category_needs(market_id)
        toll = m.get("toll_level", "toll_level_no_tolls")

        return MarketProfile(
            market_id=market_id,
            name=self.market_name(market_id),
            barony_name=self._title_name(barony),
            owner_id=owner,
            owner_name=self._char_name(owner),
            owner_relation=relation,
            county_holder_name=(self._char_name(county_holder)
                                if county_holder not in (None, owner) else ""),
            toll_level=toll,
            toll_rate=td.toll_rates().get(toll, 0.0),
            baronies_held=len(held),
            baronies_in_realm=sum(1 for t in held if self._in_realm(t)),
            is_home=capital in m.get("titles", []),
            goods=balances,
            categories=needs,
            routes=[self._route(rid) for rid, r in self._routes.items()
                    if market_id in r.get("trade_markets", [])],
            sources=self._sources(market_id, balances, needs),
            conditions=self._conditions(m),
            toll_lock_until=(m.get("next_toll_change_date")
                             if m.get("next_toll_change_date") not in (None, _NO_DATE) else ""),
            toll_lock_by=(self._char_name(m["last_toll_change_enactor"])
                          if m.get("last_toll_change_enactor") is not None else ""),
            toll_exceptions=[
                f"{self._char_name(e.get('character'))}: "
                f"{td.toll_label(e.get('toll_level', ''))} until {e.get('end_date', '?')}"
                for e in (m.get("toll_exceptions") or []) if isinstance(e, dict)],
            toll_base=self._toll_base(market_id),
        )

    def report(self) -> MarketReport:
        realm_ids = [
            mid for mid, m in self._markets.items()
            if any(self._in_realm(self._title(t)) for t in m.get("titles", []))
        ]
        markets = sorted((self.market(mid) for mid in realm_ids),
                         key=lambda p: (not p.is_home, -p.baronies_in_realm, p.name))

        clients = []
        for contract in self.gs.contracts_for_liege(self.char_id):
            if contract.get("contract_group") == "tributary_merchant":
                cid = contract.get("vassal")
                clients.append((cid, self._merchant_label(cid)))
        client_ids = {cid for cid, _ in clients}

        commissions = [self._route(rid) for rid, r in self._routes.items()
                       if r.get("commissioner") == self.char_id]
        client_routes = [self._route(rid) for rid, r in self._routes.items()
                         if r.get("owner") in client_ids
                         and r.get("commissioner") != self.char_id]

        return MarketReport(
            char_name=self._char_name(self.char_id),
            game_date=self.gs.date,
            markets=markets,
            commissions=commissions,
            clients=clients,
            client_routes=client_routes,
        )
