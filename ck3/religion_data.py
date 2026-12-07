"""
ck3.religion_data
~~~~~~~~~~~~~~~~~
Static labels/tables for the By God Alone (1.21) religion mechanics.

Spiritual-fulfilment tier thresholds come from the dev diary (#1), NOT from
game files -- the repo does not yet hold ``game/common/spiritual_fulfillment/``.
Treat labels as provisional (``SF_TIERS_SOURCE``); the Christian tier names
are the diary's.  Non-Christian faiths use a simpler 3-tier scheme whose
thresholds are unconfirmed, so for them we report only the number.
"""

from __future__ import annotations
import re

SF_MIN, SF_MAX = -100, 100
SF_TIERS_SOURCE = "dev diary #1 (unverified against game/common/spiritual_fulfillment)"

# (threshold, name, notable effect).  Negative thresholds: SF <= threshold.
# Positive thresholds: SF >= threshold.  0 = neutral fallback.
_CHRISTIAN_NEG = [(-95, "Doomed", "much higher stress gain; hostile schemes vs clergy cost no stress"),
                  (-65, "Forsaken", "free rein vs clergy, smaller stress multiplier"),
                  (-30, "Troubled", "can only hook your Court Chaplain")]
_CHRISTIAN_POS = [(95, "In Grace", "best stress reduction; Mentor in Spiritual Fulfillment decision"),
                  (65, "Settled", "better stress drain; Befriend Head of Rite; Act of Devotion decision"),
                  (30, "Absolved", "hostile schemes vs clergy cost extra SF; Befriend your Chaplain")]
_NEUTRAL = (0, "Penitent", "neutral")


def sf_tier(value: float, religion_family: str = "rf_christian") -> tuple[str, str] | None:
    """(tier name, effect) for a Christian ruler's spiritual fulfilment, else None."""
    if "christian" not in (religion_family or "").lower():
        return None
    for thr, name, eff in _CHRISTIAN_NEG:
        if value <= thr:
            return name, eff
    for thr, name, eff in _CHRISTIAN_POS:
        if value >= thr:
            return name, eff
    return _NEUTRAL[1], _NEUTRAL[2]


def tenet_label(key: str) -> str:
    """'tenet_peace_of_god' -> 'Peace Of God'."""
    return re.sub(r"^tenet_", "", str(key)).replace("_", " ").title()


def doctrine_label(key: str) -> str:
    return re.sub(r"^doctrine_", "", str(key)).replace("_", " ").title()


# Divergence bands (diary #2); the save does not store a divergence number.
DIVERGENCE_HERETICAL = 50
DIVERGENCE_INSTANT_HERESY = 100

# Tenet statuses seen in rite records.  "prohibited"/"unknown" exist in the
# design but were not seen in our sample; they are still handled.
TENET_STATUS_ORDER = ("core", "permitted", "known", "prohibited", "unknown")
