"""
ck3.trade_data
~~~~~~~~~~~~~~
Static trade definitions (CK3 1.21+, Silk and Silver), loaded lazily from
game/common/trade/ and game/common/roads/road_types/.
"""

from __future__ import annotations

import heapq
import re
from functools import lru_cache
from pathlib import Path

from parse_gamestate import parse

_COMMON = Path(__file__).resolve().parent.parent / "game" / "common"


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
    return tuple(k for k, _ in _parse_dir(_COMMON / "trade" / "trade_good_types"))


@lru_cache(maxsize=None)
def categories() -> dict[str, tuple[str, ...]]:
    """category key → member good keys."""
    out = {}
    for key, block in _parse_dir(_COMMON / "trade" / "trade_good_categories"):
        members = block.get("trade_goods", [])
        out[key] = tuple(members if isinstance(members, list) else [members])
    return out


@lru_cache(maxsize=None)
def toll_rates() -> dict[str, float]:
    """toll level key → share of the sale price paid to the market owner."""
    return {
        key: float(block.get("market_owner_toll_rate", 0))
        for key, block in _parse_dir(_COMMON / "trade" / "trade_market_toll_levels")
    }


@lru_cache(maxsize=None)
def _road_graph() -> dict[int, list[tuple[int, int]]]:
    graph: dict[int, list[tuple[int, int]]] = {}
    for _, block in _parse_dir(_COMMON / "roads" / "road_types"):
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


def good_label(key: str) -> str:
    return key.removeprefix("trade_good_").replace("_", " ").title()


def category_label(key: str) -> str:
    return key.removeprefix("trade_category_").replace("_", " ").title()


def toll_label(key: str) -> str:
    return key.removeprefix("toll_level_").removesuffix("_tolls").replace("_", " ").title()
