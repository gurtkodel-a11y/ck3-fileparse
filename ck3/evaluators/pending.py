"""
ck3.evaluators.pending
~~~~~~~~~~~~~~~~~~~~~~
Surfaces UI pop-ups and invitations that are pending the player's response:

  1. player_event        — the scripted event window currently on screen
  2. pending_character_interactions.player  — interaction sent to the player
     (council invite, marriage proposal, alliance offer, etc.)
  3. important_action_manager entries of type action_invited_to_activity
     — activity invitation (coronation, feast, hunt, …)

Only items where a response is actually outstanding are surfaced.  Standing
sidebar alerts ("you can create a title", "assign a guardian") are intentionally
omitted — they are not time-sensitive pending decisions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from ck3.gamestate import GameState
from ck3.names import char_label, decode_name


# ── Humanising dictionaries ───────────────────────────────────────────────── #

_EVENT_PREFIX_LABELS: dict[str, str] = {
    "bookmark":        "Game Introduction",
    "health":          "Health Event",
    "marriage_effect": "Marriage Event",
    "faith_conversion":"Faith Conversion Event",
    "diarchy":         "Diarchy Event",
    "war_event":       "War Event",
    "ep1":             "Royal Court Event",
    "ep2":             "Tours & Tournaments Event",
    "ep3":             "Wards & Wardens Event",
    "ep4":             "Coronation Event",
    "ce1":             "All Under Heaven Event",
    "fp1":             "Northern Lords Event",
    "VIET":            "VIET Event",
}

_INTERACTION_LABELS: dict[str, str] = {
    "invite_to_council_position_interaction": "Council Position Invitation",
    "arrange_marriage_interaction":           "Marriage Proposal",
    "negotiate_alliance_interaction":         "Alliance Offer",
    "exact_tribute_interaction":              "Tribute Demand",
    "send_gift_interaction":                  "Gift Received",
    "demand_conversion_interaction":          "Conversion Demand",
    "imprison_interaction":                   "Imprisonment Demand",
    "release_prisoner_interaction":           "Prisoner Release Request",
    "declare_war_interaction":                "War Declaration",
    "offer_vassalization_interaction":        "Vassalization Offer",
    "demand_religious_conversion_interaction":"Religious Conversion Demand",
    "revoke_title_interaction":               "Title Revocation Notice",
    "grant_title_interaction":                "Title Grant Offer",
    "invite_to_activity_interaction":         "Activity Invitation",
}

_COUNCIL_TASK_LABELS: dict[str, str] = {
    "task_collect_taxes":      "Collect Taxes",
    "task_educate_successor":  "Educate Successor",
    "task_train_commanders":   "Train Commanders",
    "task_prevent_famine":     "Prevent Famine",
    "task_divert_attentions":  "Divert Attentions",
    "task_fabricate_claims":   "Fabricate Claims",
    "task_study_technology":   "Study Technology",
    "task_promote_culture":    "Promote Culture",
    "task_assist_plots":       "Assist Plots",
    "task_befriend_rulers":    "Befriend Rulers",
    "task_spy_on_character":   "Spy on Character",
    "task_build_spy_network":  "Build Spy Network",
    "task_find_secrets":       "Find Secrets",
    "task_convert_county":     "Convert County",
    "task_recruit_courtiers":  "Recruit Courtiers",
    "court_chaplain_task_proselytize_county": "Proselytize County",
    "court_chaplain_task_theology_scholarship": "Theology Scholarship",
}

_ACTIVITY_LABELS: dict[str, str] = {
    "activity_coronation": "Coronation Ceremony",
    "activity_hunt":       "Grand Hunt",
    "activity_feast":      "Feast",
    "activity_pilgrimage": "Pilgrimage",
    "activity_generic":    "Court Event",
    "activity_travel":     "Royal Progress",
}


# ── Data classes ─────────────────────────────────────────────────────────── #

@dataclass
class PendingItem:
    kind: str             # "event" | "interaction" | "activity_invite"
    header: str           # One-line title shown in bold
    lines: list[str] = field(default_factory=list)   # Detail lines
    deadline: Optional[str] = None


@dataclass
class PendingReport:
    items: list[PendingItem] = field(default_factory=list)

    def summary(self) -> str:
        if not self.items:
            return ""
        parts = ["PENDING PLAYER ATTENTION\n"]
        for i, item in enumerate(self.items, 1):
            parts.append(f"  {i}. {item.header}")
            if item.deadline:
                parts.append(f"     Deadline: {item.deadline}")
            for line in item.lines:
                parts.append(f"     {line}")
        return "\n".join(parts)


# ── Helpers ───────────────────────────────────────────────────────────────── #

def _char_name(gs: GameState, char_id: int | None) -> str:
    if char_id is None:
        return "unknown"
    char = gs.character(char_id)
    if not char:
        return f"char {char_id}"
    return char_label(char, gs, char_id, include_title=False)


def _humanise_event_key(key: str) -> str:
    prefix = key.split(".")[0] if "." in key else key
    return _EVENT_PREFIX_LABELS.get(prefix, f"{prefix.replace('_', ' ').title()} Event")


def _humanise_interaction(key: str) -> str:
    return _INTERACTION_LABELS.get(key, key.replace("_interaction", "").replace("_", " ").title())


def _humanise_activity(type_key: str) -> str:
    return _ACTIVITY_LABELS.get(type_key, type_key.replace("activity_", "").replace("_", " ").title())


def _date_cmp(a: str, b: str) -> int:
    """Return negative if a < b, 0 if equal, positive if a > b."""
    def parts(d: str):
        return tuple(int(x) for x in d.split("."))
    pa, pb = parts(a), parts(b)
    return (pa > pb) - (pa < pb)


# ── Evaluator ─────────────────────────────────────────────────────────────── #

class PendingEvaluator:
    def __init__(self, gs: GameState, char_id: int):
        self.gs = gs
        self.char_id = char_id

    def report(self) -> PendingReport:
        items: list[PendingItem] = []
        self._check_player_event(items)
        self._check_player_interaction(items)
        self._check_activity_invites(items)
        return PendingReport(items=items)

    # ── Source 1: active scripted event pop-up ──────────────────────────── #

    def _check_player_event(self, items: list[PendingItem]) -> None:
        pe = self.gs.raw.get("player_event")
        if not pe or not isinstance(pe, dict):
            return
        if pe.get("character") != self.char_id:
            return

        event_key = pe.get("event", "")
        label = _humanise_event_key(event_key)
        header = f"Active Event: {label}  ({event_key})"

        lines: list[str] = []
        scope = pe.get("scope", {})
        targets = scope.get("event_targets", {}) if isinstance(scope, dict) else {}
        if isinstance(targets, dict):
            named = []
            for tname, ref in targets.items():
                if isinstance(ref, dict) and ref.get("type") == "char":
                    cid = ref.get("identity")
                    if cid:
                        named.append(f"{tname} → {_char_name(self.gs, cid)}")
            if named:
                lines.append("Named characters: " + ",  ".join(named))

        items.append(PendingItem(kind="event", header=header, lines=lines))

    # ── Source 2: interaction directed at the player ─────────────────────── #

    def _check_player_interaction(self, items: list[PendingItem]) -> None:
        pci = self.gs.raw.get("pending_character_interactions", {})
        if not isinstance(pci, dict):
            return
        player_block = pci.get("player", {})
        if not isinstance(player_block, dict):
            return
        if player_block.get("owner") != self.char_id:
            return

        rejected = player_block.get("rejected", {})
        if not isinstance(rejected, dict):
            return

        end_date = rejected.get("end_date", "")
        # Only surface if the deadline hasn't passed yet
        if end_date and end_date != "1.1.1" and _date_cmp(end_date, self.gs.date) <= 0:
            return

        data = rejected.get("data", {})
        if not isinstance(data, dict):
            return

        interaction_key = data.get("character_interaction", "")
        if not interaction_key:
            return

        actor_id = data.get("actor")
        label = _humanise_interaction(interaction_key)
        actor_name = _char_name(self.gs, actor_id)
        header = f"{label}  from {actor_name}"

        lines: list[str] = []

        # Council-specific detail
        if "council" in interaction_key:
            invite_data = data.get("invite_to_council_interaction", {})
            if isinstance(invite_data, dict):
                task_id = invite_data.get("active_council_task")
                if task_id is not None:
                    task = (self.gs.council_tasks.get(task_id)
                            or self.gs.council_tasks.get(str(task_id)))
                    if isinstance(task, dict):
                        task_type = task.get("type", "")
                        task_label = _COUNCIL_TASK_LABELS.get(task_type, task_type.replace("_", " ").title())
                        current_holder_id = task.get("owner")
                        holder_name = _char_name(self.gs, current_holder_id) if current_holder_id else "vacant"
                        lines.append(f"Role: {task_label}  (currently held by {holder_name})")

        # Marriage-specific detail
        if "marriage" in interaction_key:
            s_actor = data.get("secondary_actor")
            s_recip = data.get("secondary_recipient")
            if s_actor and s_recip:
                lines.append(
                    f"Proposed match: {_char_name(self.gs, s_actor)}"
                    f" ↔ {_char_name(self.gs, s_recip)}"
                )

        deadline_str = end_date if end_date and end_date != "1.1.1" else None
        items.append(PendingItem(kind="interaction", header=header,
                                 lines=lines, deadline=deadline_str))

    # ── Source 3: activity invitation (important_action_manager) ─────────── #

    def _check_activity_invites(self, items: list[PendingItem]) -> None:
        iam = self.gs.raw.get("important_action_manager", {})
        if not isinstance(iam, dict):
            return
        active = iam.get("active", {})
        if not isinstance(active, dict):
            return

        for entry in active.values():
            if not isinstance(entry, dict):
                continue
            if entry.get("important_action_type") != "action_invited_to_activity":
                continue
            if entry.get("character") != self.char_id:
                continue

            scope = entry.get("scope", {})
            activity_ref = (scope.get("event_targets", {}).get("activity", {})
                            if isinstance(scope, dict) else {})
            activity_id = activity_ref.get("identity") if isinstance(activity_ref, dict) else None
            if activity_id is None:
                continue

            activity = (self.gs.activities.get(activity_id)
                        or self.gs.activities.get(str(activity_id)))
            if not isinstance(activity, dict):
                items.append(PendingItem(
                    kind="activity_invite",
                    header="Activity Invitation  (details unavailable)",
                ))
                continue

            act_type = activity.get("type", "")
            act_label = _humanise_activity(act_type)
            host_id = activity.get("host")
            host_name = _char_name(self.gs, host_id)
            start_date = activity.get("active_start_date", "")

            header = f"Activity Invitation: {act_label}  hosted by {host_name}"
            lines: list[str] = []
            if start_date:
                lines.append(f"Starts: {start_date}")

            opts = activity.get("options", {})
            if isinstance(opts, dict) and opts:
                opt_parts = [v.replace("_", " ").title() for v in opts.values() if isinstance(v, str)]
                if opt_parts:
                    lines.append("Options: " + ",  ".join(opt_parts))

            attending = activity.get("attending", [])
            if isinstance(attending, list):
                lines.append(f"Confirmed guests so far: {len(attending)}")

            items.append(PendingItem(kind="activity_invite", header=header, lines=lines))
