"""
ck3.advisors.consort
~~~~~~~~~~~~~~~~~~~~
Consort advisor — the household as a political and personal asset: the spouse's
council seat, kin ties, faith fit, claims, heirs.

Draws on:
  - ConsortReport    (spouses, concubines, children, succession)
  - ReligionReport   (only to say whether a faith/rite mismatch is the ruler's
                      concern; see the Councilor for what to do about it)

Heuristics here (task-switch margin, dedicated-task floor) are judgement calls,
not game rules; the thresholds live in ck3/evaluators/consort.py.
"""

from __future__ import annotations
from dataclasses import dataclass, field

from ck3.advisors.base import BaseAdvisor, Priority
from ck3.evaluators.consort import (
    SPOUSE_TASKS, TASK_SWITCH_MARGIN, DEDICATED_TASK_FLOOR, _SKILL_NAMES,
)


@dataclass
class ConsortBrief:
    char_name: str
    game_date: str
    report: object
    observations: list[str] = field(default_factory=list)
    priorities: list[Priority] = field(default_factory=list)

    def summary(self) -> str:
        lines = [f"Consort's Brief — {self.char_name}  [{self.game_date}]", "=" * 70]
        body = self.report.summary().split("\n", 2)[2].lstrip("\n")
        lines.append(body)
        if self.observations:
            lines.append("\n--- Assessment ---")
            lines.extend(f"  {o}" for o in self.observations)
        lines.append("\n--- Priorities ---")
        lines.append(BaseAdvisor._fmt_priorities(self.priorities))
        return "\n".join(lines)


class ConsortAdvisor(BaseAdvisor):
    role = "Consort"

    def advise(self) -> ConsortBrief:
        rep = self.council.consort_report
        obs: list[str] = []
        pri: list[Priority] = []

        if not rep.members:
            obs.append("You have no spouse or concubine.")
            if not rep.children:
                pri.append(Priority("Arrange a marriage.", "high",
                                    "No household and no children: nothing stands behind your succession. "
                                    "run_matchmaker.py screens candidates."))
            else:
                pri.append(Priority("Consider remarriage.", "low"))
            if rep.betrothed:
                obs.append("Betrothed: " + ", ".join(rep.betrothed) + ".")
            return ConsortBrief(rep.char_name, rep.game_date, rep, obs, pri)

        seated = [m for m in rep.members if m.char_id == rep.seat_holder_id]
        if not seated:
            m = max(rep.members, key=lambda m: max(m.skills.values()) if m.skills else 0)
            obs.append(f"No member of your household holds the consort council seat; "
                       f"{m.name} would fill it.")
            pri.append(Priority(f"Seat {m.name} on the council.", "low"))

        for m in rep.members:
            n = m.name
            # council task fit
            if m.char_id == rep.seat_holder_id and m.seat_task:
                if m.seat_skill is None:
                    if (m.best_task_value or 0) >= DEDICATED_TASK_FLOOR:
                        obs.append(f"{n} is on the default Assist Ruler task, but their "
                                   f"{_SKILL_NAMES[SPOUSE_TASKS[m.best_task][1]]} is {m.best_task_value}; "
                                   f"{m.best_task_label} would use it.")
                        pri.append(Priority(f"Switch {n} to {m.best_task_label}.", "low"))
                elif (m.best_task_value or 0) - (m.seat_skill_value or 0) >= TASK_SWITCH_MARGIN:
                    obs.append(f"{n}'s task ({m.seat_label}, {_SKILL_NAMES[m.seat_skill]} "
                               f"{m.seat_skill_value}) is a weak fit; {m.best_task_label} "
                               f"({m.best_task_value}) would be stronger.")
                    pri.append(Priority(f"Reassign {n} to {m.best_task_label}.", "medium"))
                else:
                    obs.append(f"{n}'s council task ({m.seat_label}) is a reasonable fit "
                               f"(skill {m.seat_skill_value or 'n/a'}; best alternative "
                               f"{m.best_task_label} {m.best_task_value}).")
            if m.pregnant:
                obs.append(f"{n} is pregnant.")
            if m.imprisoned:
                obs.append(f"{n} is imprisoned.")
            if not m.same_faith:
                obs.append(f"{n} follows {m.faith}, not your faith — expect opinion friction and "
                           "conversion questions (see the Councilor).")
            elif m.same_rite is False:
                obs.append(f"{n} follows the {m.rite}, a different rite of your faith.")
            if m.health < 3.0 or m.age >= 55:
                obs.append(f"{n} is in fragile circumstances (age {m.age}, health {m.health:.1f}, "
                           f"{m.health_label}).")
            if m.opinion_of_ruler is not None and m.opinion_of_ruler < 0:
                obs.append(f"{n}'s temporary opinion of you is negative ({m.opinion_of_ruler:+d}).")
            if m.house_head_is_ruler and m.house_head:
                obs.append(f"{n}'s house ({m.house}) is headed by {m.house_head} — "
                           "in-law ties to a ruling house.")
            pressed = [c for c in m.claims if "[pressed]" in c]
            if m.claims:
                obs.append(f"{n} holds {len(m.claims)} claim(s)"
                           + (f", {len(pressed)} pressed" if pressed else "")
                           + " (claims can pass to children; "
                             "they do not by themselves give *you* a claim).")
            if m.secrets:
                obs.append(f"The save records secret(s) involving {n}: {', '.join(m.secrets)}. "
                           "(Save-level truth — may not be known to you in play.)")
            for b in m.bonds:
                if any(k in b for k in ("lover", "rival", "nemesis")):
                    obs.append(f"{n} bond: {b}.")
            if m.hooks:
                obs.append(f"Hooks involving {n}: " + "; ".join(m.hooks) + ".")

        # Heirs
        kids = rep.children
        sons = [c for c in kids if c.gender == "male"]
        if not kids:
            obs.append("You have no living children.")
            pri.append(Priority("Secure an heir.", "high"))
        elif not sons:
            obs.append(f"{len(kids)} living child(ren) but no sons; check succession law.")
        if rep.succession and rep.succession[0].endswith("(other relation)") and kids:
            obs.append(f"Your first heir is not your child ({rep.succession[0].split(' (')[0]}); "
                       f"your eldest in line is #{min((c.succession_rank or 99) for c in kids)}.")
        return ConsortBrief(rep.char_name, rep.game_date, rep, obs, pri)
