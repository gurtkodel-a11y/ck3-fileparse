#!/usr/bin/env python3
"""
run_market.py — Trade market report on the most recent save.

    python run_market.py                      # markets in your realm
    python run_market.py --market flanders    # any market, by name
    python run_market.py --char 12345
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding="utf-8")

from parse_gamestate import parse
from ck3.gamestate import GameState
from ck3.evaluators.market import MarketEvaluator
from run_latest import SAVES_DIR, _extract_gamestate


def _load(path: Path | None) -> tuple[Path, str]:
    """The given save, or the most recent one that is not in binary format."""
    if path:
        return path, _extract_gamestate(path)
    for save in sorted(SAVES_DIR.glob("*.ck3"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            return save, _extract_gamestate(save)
        except SystemExit:
            continue
    sys.exit(f"No readable .ck3 save found in {SAVES_DIR}")


def main():
    ap = argparse.ArgumentParser(description="Trade market report.")
    ap.add_argument("--char", type=int, help="Override the played character ID")
    ap.add_argument("--market", nargs="+", help="Show these markets instead (name search)")
    ap.add_argument("--save", type=Path, help="A specific .ck3 file (default: most recent)")
    args = ap.parse_args()

    save, text = _load(args.save)
    print(f"Save:       {save.name}", file=sys.stderr)

    gs = GameState(parse(text))
    evaluator = MarketEvaluator(gs, args.char or gs.played_character_id)

    if not args.market:
        print(evaluator.report().summary())
        return
    for query in args.market:
        hits = evaluator.find(query)
        if not hits:
            print(f"No market matching '{query}'.")
        for market_id in hits:
            print(evaluator.market(market_id).summary())


if __name__ == "__main__":
    main()
