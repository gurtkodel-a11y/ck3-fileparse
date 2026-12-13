"""
ck3.trade_data
~~~~~~~~~~~~~~
Static data loader for the CK3 1.21 (Silk and Silver) trade system:
trade goods, trade-good categories, trader tasks, and toll-level labels.
Mirrors the pattern of ``maa_data.py`` / ``culture_data.py``.

Data sources (first existing wins, per file):
  1. ``game/common/trade/...``  (once the new 1.21 folders are copied in)
  2. ``mechanics/ck3_1_21_reference/trade/``  (the reference snapshot that
     ships in the repo)

Known limits of the reference snapshot:
  * ``00_trade_good_categories.txt`` there holds only 22 of the game's
    categories; saves reference others (``trade_category_alcohol``,
    ``..._cereals``, ``..._luxury_items`` ...).  Unknown categories are
    labelled from their key, never dropped.
  * ``good_balances`` in a market is keyed by a numeric index.  The working
    hypothesis (UNVERIFIED) is that index N is the Nth good *in file order*
    of ``basic_trade_goods.txt``.  Observed ids in the sample (0-43 minus
    2, 21, 35 = rice, jade, lacquerware) are consistent with that: a
    Scandinavian sample would not trade those.  ``verify_good_index_mapping``
    checks it against a real market (category total == sum of its goods).

Usage:
    from ck3.trade_data import good_key_for_index, good_label, trader_aptitude
"""

from __future__ import annotations
import heapq
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from parse_gamestate import parse

_ROOT = Path(__file__).resolve().parent.parent
_SEARCH_DIRS = [
    _ROOT / "game" / "common" / "trade" / "trade_good_types",
    _ROOT / "game" / "common" / "trade" / "trade_good_categories",
    _ROOT / "game" / "common" / "trade_tasks",
    _ROOT / "game" / "common" / "trade",
    _ROOT / "mechanics" / "ck3_1_21_reference" / "trade",
]


def _find(filename: str) -> Path | None:
    for d in _SEARCH_DIRS:
        p = d / filename
        if p.is_file():
            return p
    return None


def _read(filename: str) -> str:
    p = _find(filename)
    if p is None:
        return ""
    return p.read_text(encoding="utf-8-sig", errors="ignore")


def _strip_comments(text: str) -> str:
    return re.sub(r"#[^\n]*", "", text)


def _top_level_blocks(text: str) -> list[tuple[str, str]]:
    """Return [(name, body)] for each top-level ``name = { ... }`` block."""
    text = _strip_comments(text)
    out: list[tuple[str, str]] = []
    i, n = 0, len(text)
    head = re.compile(r"([A-Za-z_][\w.]*)\s*=\s*\{")
    while i < n:
        m = head.search(text, i)
        if not m:
            break
        depth, j = 1, m.end()
        while j < n and depth:
            c = text[j]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            j += 1
        out.append((m.group(1), text[m.end():j - 1]))
        i = j
    return out


# --------------------------------------------------------------------------- #
# Trade goods
# --------------------------------------------------------------------------- #

@dataclass
class TradeGood:
    key: str                      # "trade_good_grain"
    index: int                    # position in file order (market good_balances id, unverified)
    base_price: float = 0.0
    is_basic: bool = False        # distribution routes auto-carry basic goods only
    origin: tuple[int, int] | None = None

    @property
    def label(self) -> str:
        return good_label(self.key)


_goods_cache: list[TradeGood] | None = None


def load_trade_goods() -> list[TradeGood]:
    """All trade goods in file order (index = position)."""
    global _goods_cache
    if _goods_cache is not None:
        return _goods_cache
    goods: list[TradeGood] = []
    for name, body in _top_level_blocks(_read("basic_trade_goods.txt")):
        if not name.startswith("trade_good_"):
            continue
        price = re.search(r"base_price\s*=\s*([\d.]+)", body)
        basic = re.search(r"is_basic\s*=\s*(yes|no)", body)
        origin = re.search(r"origin\s*=\s*\{\s*(-?\d+)\s+(-?\d+)\s*\}", body)
        goods.append(TradeGood(
            key=name,
            index=len(goods),
            base_price=float(price.group(1)) if price else 0.0,
            is_basic=bool(basic and basic.group(1) == "yes"),
            origin=(int(origin.group(1)), int(origin.group(2))) if origin else None,
        ))
    _goods_cache = goods
    return goods


def trade_good(key: str) -> TradeGood | None:
    for g in load_trade_goods():
        if g.key == key or g.key == f"trade_good_{key}":
            return g
    return None


def good_key_for_index(index: int | str) -> str:
    """Map a market ``good_balances`` numeric id to a good key (UNVERIFIED mapping).

    Out-of-range ids return ``"unknown_good_<n>"`` rather than raising, so
    callers can surface the anomaly.
    """
    goods = load_trade_goods()
    try:
        i = int(index)
    except (TypeError, ValueError):
        return f"unknown_good_{index}"
    if 0 <= i < len(goods):
        return goods[i].key
    return f"unknown_good_{i}"


def good_label(key: str) -> str:
    """'trade_good_books_paper' -> 'Books Paper'; accepts bare keys too."""
    if not key:
        return "(none)"
    k = re.sub(r"^trade_good_", "", str(key))
    return k.replace("_", " ").title()


def is_basic_good(key: str) -> bool:
    g = trade_good(key)
    return bool(g and g.is_basic)


# --------------------------------------------------------------------------- #
# Categories
# --------------------------------------------------------------------------- #

_cats_cache: dict[str, list[str]] | None = None


def load_trade_categories() -> dict[str, list[str]]:
    """category key -> [good keys].  Partial in the reference snapshot (see module doc)."""
    global _cats_cache
    if _cats_cache is not None:
        return _cats_cache
    cats: dict[str, list[str]] = {}
    for name, body in _top_level_blocks(_read("00_trade_good_categories.txt")):
        if not name.startswith("trade_category_"):
            continue
        inner = re.search(r"trade_goods\s*=\s*\{([^}]*)\}", body)
        cats[name] = re.findall(r"trade_good_\w+", inner.group(1)) if inner else []
    _cats_cache = cats
    return cats


def category_label(key: str) -> str:
    if not key:
        return "(none)"
    return re.sub(r"^trade_category_", "", str(key)).replace("_", " ").title()


# --------------------------------------------------------------------------- #
# Trader tasks
# --------------------------------------------------------------------------- #

APTITUDE_LEVELS = ("terrible", "poor", "average", "good", "excellent")

# Skill names as they appear in aptitude formulas -> short skill keys used by
# CharacterProfile.effective_skills (dip mar stew int lea prow).
_SKILL_SHORT = {
    "diplomacy": "dip", "martial": "mar", "stewardship": "stew",
    "intrigue": "int", "learning": "lea", "prowess": "prow",
}


@dataclass
class TraderTask:
    key: str
    default: bool = False
    skills: list[str] = field(default_factory=list)     # skills summed ...
    divisor: float = 1.0                                # ... then divided by this
    breakpoints: tuple[int, ...] = (5, 8, 13, 21)
    scaling: dict[str, dict[str, float]] = field(default_factory=dict)  # level -> {modifier: value}

    @property
    def label(self) -> str:
        return self.key.replace("_", " ").title()

    @property
    def effect(self) -> str:
        """The route modifier this task scales (e.g. 'trade_capacity_mult')."""
        for mods in self.scaling.values():
            for k in mods:
                return k
        return ""


_tasks_cache: dict[str, TraderTask] | None = None


def load_trader_tasks() -> dict[str, TraderTask]:
    global _tasks_cache
    if _tasks_cache is not None:
        return _tasks_cache
    tasks: dict[str, TraderTask] = {}
    for name, body in _top_level_blocks(_read("00_trade_tasks.txt")):
        apt = re.search(r"aptitude\s*=\s*\{([^}]*)\}", body)
        skills: list[str] = []
        divisor = 1.0
        if apt:
            for line in apt.group(1).splitlines():
                m = re.match(r"\s*(?:value|add)\s*=\s*(\w+)", line)
                if m and m.group(1) in _SKILL_SHORT:
                    skills.append(m.group(1))
                d = re.match(r"\s*divide\s*=\s*([\d.]+)", line)
                if d:
                    divisor = float(d.group(1))
        bp = re.search(r"aptitude_level_breakpoints\s*=\s*\{([^}]*)\}", body)
        breakpoints = tuple(int(x) for x in bp.group(1).split()) if bp else (5, 8, 13, 21)
        scaling: dict[str, dict[str, float]] = {}
        sm = re.search(r"scaling_modifiers\s*=\s*\{(.*)\}", body, re.S)
        if sm:
            for lvl, inner in re.findall(r"(\w+)\s*=\s*\{([^}]*)\}", sm.group(1)):
                scaling[lvl] = {k: float(v) for k, v in
                                re.findall(r"(\w+)\s*=\s*(-?[\d.]+)", inner)}
        tasks[name] = TraderTask(
            key=name,
            default=bool(re.search(r"default\s*=\s*yes", body)),
            skills=skills, divisor=divisor, breakpoints=breakpoints, scaling=scaling,
        )
    _tasks_cache = tasks
    return tasks


def trader_aptitude(task_key: str, effective_skills: dict[str, int]) -> tuple[float, str] | None:
    """Estimate (aptitude value, level name) for a trader on a task.

    ``effective_skills`` uses short keys (dip/mar/stew/int/lea/prow).
    Excludes the ``gdp_merchant_legacy_3_trader_aptitude_bonus_value`` term
    (a legacy perk we cannot read), so the result is a lower bound.
    Returns None for an unknown task.
    """
    task = load_trader_tasks().get(task_key)
    if task is None:
        return None
    total = sum(effective_skills.get(_SKILL_SHORT[s], 0) for s in task.skills)
    value = total / task.divisor if task.divisor else total
    level = sum(1 for b in task.breakpoints if value >= b)
    return value, APTITUDE_LEVELS[min(level, len(APTITUDE_LEVELS) - 1)]


# --------------------------------------------------------------------------- #
# Tolls
# --------------------------------------------------------------------------- #

def toll_label(key: str | None) -> str:
    """'toll_level_low_tolls' -> 'Low Tolls'.  Level definitions are not in the
    reference snapshot (only the .info doc), so labels come from the key."""
    if not key:
        return "(none)"
    return re.sub(r"^toll_level_", "", str(key)).replace("_", " ").title()


# --------------------------------------------------------------------------- #
# Verification helper
# --------------------------------------------------------------------------- #

def verify_good_index_mapping(market: dict, category_key: str) -> dict:
    """Check the index->good hypothesis against one real market record.

    Sums ``production`` over the goods the loaded category lists and compares
    with ``category_balances_by_key[category_key].production``.  Returns
    {'category', 'expected', 'summed', 'ok', 'missing'}.  Needs a real save
    (the repo samples are truncated), so this is for ad-hoc validation.
    """
    cat = load_trade_categories().get(category_key, [])
    balances = market.get("good_balances", {}) or {}
    summed = 0.0
    for idx, bal in balances.items():
        if good_key_for_index(idx) in cat and isinstance(bal, dict):
            summed += float(bal.get("production", 0) or 0)
    cb = (market.get("category_balances_by_key", {}) or {}).get(category_key, {})
    expected = float(cb.get("production", 0) or 0) if isinstance(cb, dict) else 0.0
    return {
        "category": category_key, "expected": expected, "summed": round(summed, 4),
        "ok": abs(expected - summed) < 1e-3, "missing": not cat,
    }


# --------------------------------------------------------------------------- #
# Market-evaluator layer (from trade-market-report): definition-order goods,
# categories, toll rates, road graph.  Game-validated against Murchad/Vratislav.
# --------------------------------------------------------------------------- #

_GAME_COMMON = _ROOT / "game" / "common"


def _parse_dir(folder: Path) -> list[tuple[str, dict]]:
    """Top-level (key, block) pairs from every .txt in *folder*, in file order."""
    out: list[tuple[str, dict]] = []
    for path in sorted(folder.glob("*.txt")):
        text = re.sub(r"#.*", "", path.read_text(encoding="utf-8-sig"))
        out.extend((k, v) for k, v in parse(text).items() if isinstance(v, dict))
    return out


@lru_cache(maxsize=None)
def goods() -> tuple[str, ...]:
    """
    Trade good keys in definition order.  A save's `good_balances` is keyed by
    the 0-based position in this list.
    """
    return tuple(k for k, _ in _parse_dir(_GAME_COMMON / "trade" / "trade_good_types"))


@lru_cache(maxsize=None)
def categories() -> dict[str, tuple[str, ...]]:
    """category key → member good keys."""
    out = {}
    for key, block in _parse_dir(_GAME_COMMON / "trade" / "trade_good_categories"):
        members = block.get("trade_goods", [])
        out[key] = tuple(members if isinstance(members, list) else [members])
    return out


@lru_cache(maxsize=None)
def toll_rates() -> dict[str, float]:
    """toll level key → share of the sale price paid to the market owner."""
    return {
        key: float(block.get("market_owner_toll_rate", 0))
        for key, block in _parse_dir(_GAME_COMMON / "trade" / "trade_market_toll_levels")
    }


@lru_cache(maxsize=None)
def _road_graph() -> dict[int, list[tuple[int, int]]]:
    graph: dict[int, list[tuple[int, int]]] = {}
    for _, block in _parse_dir(_GAME_COMMON / "roads" / "road_types"):
        provinces = block.get("provinces")
        if not isinstance(provinces, list) or len(provinces) < 2:
            continue
        a, b, cost = provinces[0], provinces[-1], len(provinces) - 1
        graph.setdefault(a, []).append((b, cost))
        graph.setdefault(b, []).append((a, cost))
    return graph


@lru_cache(maxsize=None)
def road_distances(origin: int) -> dict[int, int]:
    """
    Shortest road distance (province steps) from map province *origin* to every
    province that is an end point of some road.  Approximates the game's route
    length; ignores bonuses and any engine-side restrictions.
    """
    graph = _road_graph()
    dist = {origin: 0}
    queue = [(0, origin)]
    while queue:
        d, node = heapq.heappop(queue)
        if d > dist[node]:
            continue
        for neighbour, cost in graph.get(node, []):
            if d + cost < dist.get(neighbour, float("inf")):
                dist[neighbour] = d + cost
                heapq.heappush(queue, (d + cost, neighbour))
    return dist


def toll_name(key: str) -> str:
    """Short toll label used by the market evaluator: 'toll_level_medium_tolls' -> 'Medium'.
    (toll_label() above keeps the 'Low Tolls' form the economy evaluator uses.)"""
    return key.removeprefix("toll_level_").removesuffix("_tolls").replace("_", " ").title()
