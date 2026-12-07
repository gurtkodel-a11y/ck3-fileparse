"""
ck3.advisors.councilor
~~~~~~~~~~~~~~~~~~~~~~
Councilor (Chaplain) advisor — religious relations and faith affairs.

Draws on:
  - CultureReport   (faith profiles, fervor, holy wars, nearby faiths)
"""

from __future__ import annotations
from dataclasses import dataclass, field

from ck3.advisors.base import BaseAdvisor, Priority
from ck3.culture_data import RELIGION_FAMILY_LABELS


# --------------------------------------------------------------------------- #
# Output dataclass
# --------------------------------------------------------------------------- #

@dataclass
class CouncilorBrief:
    """Structured output from the Councilor advisor."""
    char_name: str
    game_date: str

    # Own faith
    own_faith: str
    own_religion: str
    own_family: str
    fervor: float
    religious_head_name: str | None
    own_titles_held: int

    # Nearby faith landscape
    same_faith_zone01: list[dict]    # faiths sharing your faith, zone 0-1
    same_religion_zone01: list[dict] # same religion, different faith
    hostile_zone01: list[dict]       # pagan/enemy faiths nearby
    holy_wars: list[dict]

    # Analysis
    observations: list[str]
    priorities: list[Priority]

    # 1.21 By God Alone: ruler's own configuration (None on older saves)
    personal_faith: object = None      # FaithReport
    rite_notes: list[str] = field(default_factory=list)

    def summary(self) -> str:
        fam_label = RELIGION_FAMILY_LABELS.get(self.own_family, self.own_family)
        lines = [
            f"Councilor's Brief — {self.char_name}  [{self.game_date}]",
            "=" * 70,
            f"\n--- Your Faith ---",
            f"  Faith:    {self.own_faith}  (fervor {self.fervor:.1f})",
            f"  Religion: {self.own_religion}  ({fam_label})",
            f"  Titles held by your faith: {self.own_titles_held}",
        ]
        if self.religious_head_name:
            lines.append(f"  Religious head: {self.religious_head_name}")

        pf = self.personal_faith
        if pf is not None and getattr(pf, "has_rites", False):
            lines.append("\n--- Your Rite & Beliefs ---")
            lines.append("  " + pf.summary().split("\n", 2)[2].replace("\n", "\n  "))
        for n in self.rite_notes:
            lines.append(f"  {n}")

        # ── Same religion, nearby ────────────────────────────────────────── #
        if self.same_religion_zone01:
            lines.append(f"\n--- Neighbouring Faiths (Same Religion) ---")
            for f in self.same_religion_zone01:
                zone_str = "local " if f["zone"] == 0 else "nearby"
                lines.append(
                    f"  {f['tag']:<28}  fervor {f['fervor']:>5.1f}  "
                    f"titles {f['titles']:>5}  {zone_str}"
                )

        # ── Nearby hostile/pagan faiths ──────────────────────────────────── #
        if self.hostile_zone01:
            lines.append(f"\n--- Nearby Hostile / Pagan Faiths ---")
            for f in self.hostile_zone01:
                zone_str = "local " if f["zone"] == 0 else "nearby"
                lines.append(
                    f"  {f['tag']:<28}  fervor {f['fervor']:>5.1f}  "
                    f"titles {f['titles']:>5}  {zone_str}  [{f['family']}]"
                )

        # ── Holy wars ────────────────────────────────────────────────────── #
        if self.holy_wars:
            lines.append(f"\n--- Holy Wars ({len(self.holy_wars)}) ---")
            for w in self.holy_wars:
                you = "  *** YOU ARE INVOLVED ***" if w["involves_player"] else ""
                lines.append(
                    f"  {w['cb']}  {w['attacker_faith']} → {w['defender_faith']}{you}"
                )
        else:
            lines.append("\n  No active holy wars.")

        # ── Observations & priorities ─────────────────────────────────────── #
        if self.observations:
            lines.append("\n--- Assessment ---")
            for obs in self.observations:
                lines.append(f"  {obs}")

        lines.append("\n--- Priorities ---")
        lines.append(self._fmt_priorities(self.priorities))

        return "\n".join(lines)

    @staticmethod
    def _fmt_priorities(priorities):
        from ck3.advisors.base import BaseAdvisor
        return BaseAdvisor._fmt_priorities(priorities)


# --------------------------------------------------------------------------- #
# Advisor
# --------------------------------------------------------------------------- #

_LOW_FERVOR  = 50.0
_HIGH_FERVOR = 90.0
_PAGAN_FAMILIES = {"rf_pagan"}


class CouncilorAdvisor(BaseAdvisor):
    role = "Councilor"

    def advise(self) -> CouncilorBrief:
        cul = self.council.culture_report

        own_faith_profile = next(
            (f for f in cul.faiths if f.relation_to_player == "same_faith"), None
        )
        own_titles = own_faith_profile.titles_held if own_faith_profile else 0
        head_name = own_faith_profile.religious_head_name if own_faith_profile else None

        # ── Nearby faith breakdown ─────────────────────────────────────────── #
        same_religion = [
            {"tag": f.tag, "fervor": f.fervor, "titles": f.titles_held,
             "zone": f.zone, "family": f.religion_family}
            for f in cul.faiths
            if f.relation_to_player == "same_religion" and f.zone <= 1
        ]

        hostile = [
            {"tag": f.tag, "fervor": f.fervor, "titles": f.titles_held,
             "zone": f.zone, "family": f.religion_family}
            for f in cul.faiths
            if f.relation_to_player == "other" and f.zone <= 1 and f.titles_held >= 5
        ]
        hostile.sort(key=lambda f: -f["titles"])

        holy_wars = [
            {
                "cb": w.cb_type,
                "attacker_faith": w.attacker_faith,
                "defender_faith": w.defender_faith,
                "involves_player": w.involves_player,
            }
            for w in cul.holy_wars
        ]

        # ── Observations ─────────────────────────────────────────────────── #
        observations = []

        if cul.own_faith_fervor < _LOW_FERVOR:
            observations.append(
                f"Faith fervor is low ({cul.own_faith_fervor:.1f}). "
                "Heresy risk rises as fervor falls; consider supporting the church."
            )
        elif cul.own_faith_fervor >= _HIGH_FERVOR:
            observations.append(
                f"Faith fervor is high ({cul.own_faith_fervor:.1f}) — "
                "crusade calls and missionary pressure will be strong."
            )

        local_pagans = [f for f in hostile if "pagan" in f["family"] and f["zone"] == 0]
        if local_pagans:
            names = ", ".join(f["tag"] for f in local_pagans[:3])
            total_pagan_titles = sum(f["titles"] for f in local_pagans)
            observations.append(
                f"Pagan faiths are present within your local zone: {names} "
                f"({total_pagan_titles} titles). Crusade or conversion pressure may apply."
            )

        nearby_pagans = [f for f in hostile if "pagan" in f["family"] and f["zone"] == 1]
        if nearby_pagans:
            total = sum(f["titles"] for f in nearby_pagans)
            observations.append(
                f"{len(nearby_pagans)} pagan faith(s) in the nearby zone "
                f"({total} titles total) — monitor for missionary opportunities."
            )

        if holy_wars:
            player_wars = [w for w in holy_wars if w["involves_player"]]
            if player_wars:
                observations.append("You are a participant in an active holy war.")
            else:
                observations.append(
                    f"{len(holy_wars)} holy war(s) in progress nearby — "
                    "the religious landscape is in flux."
                )

        # Faiths with the no_head doctrine (e.g. Ásatrú) deliberately have no
        # religious head, so its absence isn't a problem to flag.
        no_head_by_design = bool(
            own_faith_profile and "doctrine_no_head" in own_faith_profile.doctrines
        )
        # 1.21: authority is per rite.  A faith may have no head of faith yet
        # the ruler's rite has a head of rite — do not call that "no head".
        pf = self._personal_faith()
        rite_head = bool(pf and pf.has_rites and pf.head_of_rite_id is not None)
        if rite_head and not head_name:
            head_name = f"{pf.head_of_rite_name} (head of rite {pf.rite_name})"
        rite_notes: list[str] = []
        if pf is not None and pf.has_rites:
            self._rite_observations(pf, observations, rite_notes, priorities_hint := [])
        if not head_name and not no_head_by_design:
            observations.append(
                "Your faith has no recognised religious head. "
                "This reduces doctrinal authority and piety generation."
            )

        # ── Priorities ────────────────────────────────────────────────────── #
        priorities: list[Priority] = list(priorities_hint) if pf is not None and pf.has_rites else []

        if cul.own_faith_fervor < _LOW_FERVOR:
            priorities.append(Priority(
                "Shore up faith fervor — support the church; founding a holy order needs a "
                "theocrat or a clerical puppet (e.g. your Court Chaplain) since 1.21.",
                "high",
            ))

        if local_pagans:
            priorities.append(Priority(
                f"Convert or subjugate local pagan territories.",
                "medium",
                "Local pagans reduce religious cohesion and are valid crusade/holy-war targets.",
            ))

        if not head_name and not no_head_by_design and cul.own_religion_tag not in ("", "0"):
            priorities.append(Priority(
                "Seek recognition of a religious head for your faith.",
                "low",
                "A head provides piety bonuses and doctrinal legitimacy.",
            ))

        return CouncilorBrief(
            char_name=cul.char_name,
            game_date=cul.game_date,
            own_faith=cul.own_faith_tag,
            own_religion=cul.own_religion_tag,
            own_family=cul.own_religion_family,
            fervor=cul.own_faith_fervor,
            religious_head_name=head_name,
            own_titles_held=own_titles,
            same_faith_zone01=[],   # same faith is just the player's own; shown in header
            same_religion_zone01=same_religion,
            hostile_zone01=hostile,
            holy_wars=holy_wars,
            observations=observations,
            priorities=priorities,
            personal_faith=pf,
            rite_notes=rite_notes,
        )

    # ── 1.21 rites / personal tenets ──────────────────────────────────────── #

    def _personal_faith(self):
        try:
            return self.council.faith_report
        except Exception:
            return None

    def _rite_observations(self, pf, observations, notes, priorities) -> None:
        """Facts and documented rules only; no invented thresholds."""
        if pf.spiritual_fulfillment is not None and pf.sf_tier:
            observations.append(
                f"Spiritual fulfillment {pf.spiritual_fulfillment:+d}: {pf.sf_tier} — {pf.sf_effect}. "
                "(Tier thresholds from the dev diary; not yet verified against game files.)")
        elif pf.spiritual_fulfillment is not None:
            observations.append(
                f"Spiritual fulfillment {pf.spiritual_fulfillment:+d} (no tier table for this religion).")

        if not pf.personal_tenets and pf.known_tenets:
            observations.append("You have not adopted any personal tenets although you know "
                                f"{len(pf.known_tenets)}; adopting Core/Permitted ones is safe.")
        risky = [t for t in pf.unchosen_known if t.status not in ("core", "permitted")]
        if risky:
            notes.append("Tenets you know that are not Core/Permitted in your rite (adopting risks "
                         "anathema or needs secrecy): " + ", ".join(f"{t.label} [{t.status}]" for t in risky))
        off = [t for t in pf.personal_tenets
               if any(e.key == t for e in pf.rite_tenets) is False and pf.rite_tenets]
        if off:
            observations.append("Personal tenet(s) outside your rite's tenet list: "
                                + ", ".join(t.replace("tenet_", "").replace("_", " ").title() for t in off))

        if not pf.is_main_rite:
            notes.append(f"You follow {pf.rite_name}, not the faith's main rite — its tenets differ "
                         "from the faith's common base.")
        if pf.head_of_rite_id is None:
            notes.append("Your rite has no head of rite.")
        c = pf.chaplain
        if c.char_id is None:
            priorities.append(Priority(
                "No Court Chaplain on your council.", "low",
                "Non-theocrats need a clerical puppet (usually the Court Chaplain) to found rites, "
                "found monastic orders or build cathedrals."))
        else:
            how = []
            if c.hook_held_by_player:
                how.append(f"you hold a {c.hook_type or 'hook'}")
            how.extend(c.relation_hints)
            notes.append(f"Court Chaplain {c.name}: "
                         + ("compliance ingredients visible — " + ", ".join(how) if how else
                            "no hook/family/friend link visible (compliance needs a hook, high devotion, "
                            "friendship, fear or family)") + ".")
        if pf.holy_orders:
            notes.append(f"{len(pf.holy_orders)} holy order(s) belong to your rite.")
