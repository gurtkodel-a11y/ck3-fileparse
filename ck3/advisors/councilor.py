"""
ck3.advisors.councilor
~~~~~~~~~~~~~~~~~~~~~~
Councilor (Chaplain) advisor — religious relations and faith affairs.

Draws on:
  - CultureReport   (faith profiles, fervor, holy wars, nearby faiths)
  - ReligionReport  (rite, personal tenets, realm rites, clerical regions,
                     chaplain, holy sites — the 1.21 / By God Alone model)

Interpretive rules come from the By God Alone dev diaries
(mechanics/dev_diaries/fullpdf_by_god_alone/); each observation that rests on a
diary claim rather than a save field says so, since the expansion's numbers may
still change before release.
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

    # Rite-era detail (None on pre-1.21 saves)
    religion: object | None = None

    # Analysis
    observations: list[str] = field(default_factory=list)
    priorities: list[Priority] = field(default_factory=list)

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

        # ── Rite-era detail ──────────────────────────────────────────────── #
        rel = self.religion
        if rel is not None and rel.format_ok:
            lines.append("\n" + "=" * 70)
            lines.append(rel.summary().split("\n", 2)[2].lstrip("\n"))
            lines.append("=" * 70)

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
        gs = self.council.gs
        # Display names (1.21 saves carry them on the faith record; raw tags otherwise)
        faith_names = {f.get("tag"): f.get("name") for f in gs.faiths.values()
                 if isinstance(f, dict) and f.get("tag") and f.get("name")}
        disp = lambda tag: faith_names.get(tag, tag)

        own_faith_profile = next(
            (f for f in cul.faiths if f.relation_to_player == "same_faith"), None
        )
        own_titles = own_faith_profile.titles_held if own_faith_profile else 0
        head_name = own_faith_profile.religious_head_name if own_faith_profile else None

        # ── Nearby faith breakdown ─────────────────────────────────────────── #
        same_religion = [
            {"tag": disp(f.tag), "fervor": f.fervor, "titles": f.titles_held,
             "zone": f.zone, "family": f.religion_family}
            for f in cul.faiths
            if f.relation_to_player == "same_religion" and f.zone <= 1
        ]

        hostile = [
            {"tag": disp(f.tag), "fervor": f.fervor, "titles": f.titles_held,
             "zone": f.zone, "family": f.religion_family}
            for f in cul.faiths
            if f.relation_to_player == "other" and f.zone <= 1 and f.titles_held >= 5
        ]
        hostile.sort(key=lambda f: -f["titles"])

        holy_wars = [
            {
                "cb": w.cb_type,
                "attacker_faith": disp(w.attacker_faith),
                "defender_faith": disp(w.defender_faith),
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
        if not head_name and not no_head_by_design:
            observations.append(
                "Your faith has no recognised religious head. "
                "This reduces doctrinal authority and piety generation."
            )

        # ── Rite-era observations (religion report) ──────────────────────── #
        rel = self.council.religion_report
        priorities: list[Priority] = []
        if rel.format_ok:
            self._rite_observations(rel, observations, priorities)

        # ── Priorities ────────────────────────────────────────────────────── #

        if cul.own_faith_fervor < _LOW_FERVOR:
            priorities.append(Priority(
                "Shore up faith fervor — found a holy order or support the church.",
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
            own_faith=disp(cul.own_faith_tag),
            own_religion=(rel.religion_name if rel.format_ok else cul.own_religion_tag),
            own_family=cul.own_religion_family,
            fervor=cul.own_faith_fervor,
            religious_head_name=head_name,
            own_titles_held=own_titles,
            same_faith_zone01=[],   # same faith is just the player's own; shown in header
            same_religion_zone01=same_religion,
            hostile_zone01=hostile,
            holy_wars=holy_wars,
            religion=rel,
            observations=observations,
            priorities=priorities,
        )

    # ------------------------------------------------------------------ #
    # Rite-era interpretation
    # ------------------------------------------------------------------ #

    @staticmethod
    def _rite_observations(rel, obs: list[str], pri: list[Priority]) -> None:
        # Spiritual fulfillment (only if the save records it)
        if rel.fulfillment is not None:
            obs.append(
                f"Spiritual fulfillment is {rel.fulfillment:+.0f} ({rel.fulfillment_tier}): "
                f"{rel.fulfillment_effect}. [levels from the game's spiritual_fulfillment files]"
            )

        # Personal tenets and their standing in the rite
        hidden = [t for t in rel.personal_tenets if t.risk == "hidden"]
        anathema = [t for t in rel.personal_tenets if t.risk == "anathema_risk"]
        unruled = [t for t in rel.personal_tenets if t.risk == "unruled"]
        if not rel.personal_tenets:
            obs.append("You have adopted no personal tenets; every tenet slot is unused conviction.")
        if hidden:
            names = ", ".join(t.label for t in hidden)
            obs.append(f"You practise a PROHIBITED tenet ({names}). Anyone who catches you "
                       "gains a blackmail hook. [dev diary #1]")
            pri.append(Priority(f"Drop or conceal prohibited tenet(s): {names}.", "high",
                                "Prohibited tenets must be practised in secret; discovery yields a hook."))
        if anathema:
            names = ", ".join(t.label for t in anathema)
            obs.append(f"{names} is unknown to your rite; the Church could declare it anathema "
                       "if it learns of it. [dev diary #1]")
            pri.append(Priority(f"Watch the standing of {names} in your rite.", "medium"))
        if unruled:
            obs.append("Known-but-unruled tenets you practise (" +
                       ", ".join(t.label for t in unruled) +
                       ") could be promoted or forbidden by a Papal Bull or council at any time.")
        if rel.known_tenets_outside_rite:
            obs.append(f"You know {len(rel.known_tenets_outside_rite)} tenet(s) your own rite does not "
                       "(" + ", ".join(k.removeprefix('tenet_').replace('_', ' ')
                                         for k in rel.known_tenets_outside_rite[:5]) +
                       "): raw material for founding or steering a rite.")

        # Realm composition
        total = rel.realm_county_total
        if total:
            off = len(rel.offside_counties)
            alt = len(rel.other_rite_counties)
            if off:
                pct = 100 * off // total
                obs.append(f"{off} of {total} realm counties ({pct}%) follow a different faith "
                           f"({', '.join(sorted({c.faith for c in rel.offside_counties}))}).")
                if pct >= 25:
                    pri.append(Priority("Address the large other-faith population.", "medium",
                                        "Conversion pressure, a mission, or a holy war are the levers."))
            if alt:
                obs.append(f"{alt} realm counties keep another rite of your own faith "
                           "(counties follow rites, so a regional archbishop will tend to pull them to his).")

        # Clerical regions
        for g in rel.regions:
            if g.relation == "vacant":
                obs.append(f"The See of {g.name} ({g.realm_counties} of your counties) is vacant; "
                           "the next holder is chosen from local clergy — a chance to influence it.")
            elif g.relation == "other":
                tone = ""
                if g.holder_rite and g.holder_rite != rel.rite_name:
                    tone = f", and he follows the {g.holder_rite}, not your {rel.rite_name}"
                obs.append(f"{g.realm_counties} of your counties sit under {g.holder_name}, "
                           f"Archbishop of {g.name}, a foreign cleric{tone}. "
                           "Metropolitans spread their rite across their region regardless of realm borders.")
            elif g.relation == "your_vassal":
                obs.append(f"You are liege of the Archbishop of {g.name} ({g.holder_name}) — "
                           "you hold the lever over the rite taught in those counties.")

        # Divergent rites in own faith
        for r in rel.rites:
            if r.is_main or r.diff_count < 10 or (r.counties + r.rulers) == 0:
                continue
            obs.append(f"The {r.name} differs from the main rite on {r.diff_count} tenets/doctrines "
                       f"({r.counties} counties, {r.rulers} rulers) — a possible heresy-bull target if it "
                       "keeps drifting (the Pope can condemn a sufficiently divergent rite). [proxy: the game's Divergence score is not stored]")
        if not rel.rite_is_main and rel.head_of_faith_name:
            obs.append(f"Your rite is a divergent one; you stand under {rel.head_of_faith_name} as "
                       f"head of faith but {rel.head_of_rite_name or 'no one'} heads your rite.")

        # Holy sites
        lost = [s for s in rel.holy_sites if s.held_by_own_faith is False]
        if lost:
            obs.append("Holy sites of your faith held by other faiths: " +
                       ", ".join(f"{s.place} ({s.holder_name or 'unheld'})" for s in lost) +
                       " — standing grounds for a great holy war.")

        # Chaplain
        if rel.chaplain is None:
            obs.append("No Court Chaplain is seated.")
            pri.append(Priority("Appoint a Court Chaplain.", "medium"))
        elif rel.chaplain.get("learning") is not None and rel.chaplain["learning"] < 10:
            obs.append(f"Your Court Chaplain {rel.chaplain['name']} has modest learning "
                       f"({rel.chaplain['learning']}); religious-relations tasks scale with it.")

        if rel.christian_church:
            obs.append(f"The Christian Church situation is in the {rel.christian_church.get('phase') or 'current'} "
                       "chapter; chapter effects apply to all Christian rulers. [dev diary #4]")
