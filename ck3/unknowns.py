"""
ck3.unknowns
~~~~~~~~~~~~
A process-wide registry of things the toolkit met in a save but does not
model: unrecognised relation types, vassal-contract groups, title-transfer
types, and so on.

Why: a missed DLC field should announce itself instead of being silently
dropped or mislabelled.  Evaluators call ``note()`` at the point where they
would otherwise skip or generically label something; ``run_report.py`` (and
anything else) prints ``summary()`` at the end.

Usage::

    from ck3 import unknowns
    unknowns.reset()                       # at the start of a run
    unknowns.note("relation_type", "elder", "char 123 <-> 456")
    print(unknowns.summary())
"""

from __future__ import annotations

from collections import defaultdict

_MAX_EXAMPLES = 3

# category -> key -> [count, [example contexts]]
_seen: dict[str, dict[str, list]] = defaultdict(dict)


def reset() -> None:
    _seen.clear()


def note(category: str, key: str, context: str = "") -> None:
    """Record that *key* (in *category*) was met but is not modelled."""
    entry = _seen[category].setdefault(key, [0, []])
    entry[0] += 1
    if context and len(entry[1]) < _MAX_EXAMPLES and context not in entry[1]:
        entry[1].append(context)


def is_empty() -> bool:
    return not any(_seen.values())


def items() -> dict[str, dict[str, int]]:
    """Machine-readable view: {category: {key: count}}."""
    return {c: {k: v[0] for k, v in d.items()} for c, d in _seen.items() if d}


def summary() -> str:
    if is_empty():
        return "Data coverage: nothing unrecognised."
    lines = [
        "Data coverage notes — met in the save but not modelled "
        "(possible missed DLC/mod data):"
    ]
    for category in sorted(_seen):
        for key, (count, examples) in sorted(_seen[category].items()):
            ex = f"  e.g. {'; '.join(examples)}" if examples else ""
            lines.append(f"  [{category}] {key} ×{count}{ex}")
    return "\n".join(lines)
