"""
ck3.evaluators.consort
~~~~~~~~~~~~~~~~~~~~~~
Consort / household evaluator.  Level 1: facts about the ruler's spouse(s),
concubines and children as *political and personal assets* — the consort
council seat, kin ties, claims, faith/culture fit, opinions, hooks, secrets,
heirs.

Save facts this relies on (verified on a 1.21.1.1 save, 1070.7.2):
  * ``family_data``: ``primary_spouse``, ``spouse`` (int or list; includes
    dead/former ids that no longer resolve), ``former_spouses``, ``concubine``,
    ``child``.
  * The consort's council seat is a council task whose ``court_owner`` is the
    ruler and whose type is one of the six ``councillor_spouse`` tasks
    (common/council_tasks/00_spouse_tasks.txt): Assist Ruler (default, small
    bonus in every skill), Court Politics (diplomacy), Chivalry (martial),
    Manage Domain (stewardship), Court Intrigue (intrigue), Patronage (learning).
    NB only the default carries "spouse" in its key.
  * Pregnancy is the ``pregnant`` trait (there is no pregnancy record).
  * ``opinions.active_opinions[{owner,target,temporary_opinion}]`` holds only
    *temporary* modifiers; base opinion (traits, faith, culture) is not stored.
  * ``relations.active_relations[{first,second,active_hook_0/1}]`` holds hooks.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict

from ck3.gamestate import GameState
from ck3.names import decode_name, char_label
from ck3.evaluators.base import _ensure_list
from ck3.evaluators.character import character_profile

# task type -> (label, skill key in effective_skills or None)
SPOUSE_TASKS: dict[str, tuple[str, str | None]] = {
    "task_spouse_default": ("Assist Ruler", None),
    "task_court_politics": ("Court Politics", "dip"),
    "task_chivalry":       ("Chivalry", "mar"),
    "task_manage_domain":  ("Manage Domain", "stew"),
    "task_court_intrigue": ("Court Intrigue", "int"),
    "task_patronage":      ("Patronage", "lea"),
}
_SKILL_NAMES = {"dip": "diplomacy", "mar": "martial", "stew": "stewardship",
                "int": "intrigue", "lea": "learning", "prow": "prowess"}

# Suggest a different council task only when the better skill beats the
# current one by at least this much (heuristic, not a game rule).
TASK_SWITCH_MARGIN = 3
# A dedicated task is worth recommending over the default when the skill is at
# least this high (heuristic).
DEDICATED_TASK_FLOOR = 8


@dataclass
class ChildRow:
    char_id: int
    name: str
    age: int
    gender: str
    succession_rank: int | None      # 1 = first in line
    of_this_consort: bool
    imprisoned: bool = False


@dataclass
class ConsortProfile:
    char_id: int
    name: str
    role: str                         # primary_spouse | spouse | concubine
    age: int
    gender: str
    health: float
    health_label: str
    fertility: float
    pregnant: bool
    personality: list[str]
    education: str | None
    skills: dict[str, int]            # effective
    faith: str
    culture: str
    rite: str | None
    same_rite: bool | None            # None when rites are not recorded (pre-1.21 saves)
    same_faith: bool
    same_culture: bool
    house: str
    house_head: str | None            # char_label of the dynasty head
    house_head_is_ruler: bool         # head holds a title
    location: str
    imprisoned: bool
    seat_task: str | None             # task type, e.g. task_manage_domain
    seat_label: str | None
    seat_skill: str | None            # skill key the task uses
    seat_skill_value: int | None
    best_task: str | None             # best dedicated task by effective skill
    best_task_label: str | None
    best_task_value: int | None
    opinion_of_ruler: int | None      # sum of temporary modifiers
    opinion_of_ruler_mods: list[str]
    opinion_by_ruler: int | None
    hooks: list[str]
    bonds: list[str]                  # lover / rival / friend etc.
    claims: list[str]
    secrets: list[str]
    children: list[ChildRow]


@dataclass
class ConsortReport:
    char_id: int
    char_name: str
    game_date: str
    ruler_gender: str
    members: list[ConsortProfile]
    children: list[ChildRow]          # every living child of the ruler
    succession: list[str]             # first few in line, labelled
    former_spouses: int               # ids listed as former spouses (alive or dead)
    betrothed: list[str]
    seat_holder_id: int | None

    def to_dict(self) -> dict:
        return asdict(self)

    def summary(self) -> str:
        L = [f"Consort Report — {self.char_name} (id {self.char_id})  [{self.game_date}]",
             "=" * 70]
        if not self.members:
            L.append("\n  No spouse or concubine.")
        for m in self.members:
            role = {"primary_spouse": "Spouse", "spouse": "Spouse (secondary)",
                    "concubine": "Concubine"}[m.role]
            seat = " [council seat]" if m.char_id == self.seat_holder_id else ""
            L.append(f"\n--- {role}: {m.name}{seat} ---")
            flags = []
            if m.pregnant:
                flags.append("PREGNANT")
            if m.imprisoned:
                flags.append("IMPRISONED")
            L.append(f"  Age {m.age} {m.gender}  health {m.health:.1f} ({m.health_label})  "
                     f"fertility {m.fertility:.2f}" + (f"  [{', '.join(flags)}]" if flags else ""))
            L.append(f"  Faith {m.faith}" + (f" / {m.rite}" if m.rite else "") +
                     f"  Culture {m.culture}  — "
                     + ("same faith" if m.same_faith else "DIFFERENT FAITH") + ", "
                     + ({True: "same rite, ", False: "different rite, ", None: ""}[m.same_rite])
                     + ("same culture" if m.same_culture else "different culture"))
            L.append("  Skills (effective): " + "  ".join(f"{k} {v}" for k, v in m.skills.items()))
            if m.personality:
                L.append("  Personality: " + ", ".join(m.personality) +
                         (f"  | education: {m.education}" if m.education else ""))
            L.append(f"  House: {m.house}" + (f"  (head: {m.house_head})" if m.house_head else ""))
            L.append(f"  Location: {m.location}")
            if m.seat_label:
                use = f" — uses {_SKILL_NAMES[m.seat_skill]} {m.seat_skill_value}" if m.seat_skill else ""
                L.append(f"  Council task: {m.seat_label}{use}")
                if m.best_task_label and m.best_task != m.seat_task:
                    L.append(f"    best-fit task by skill: {m.best_task_label} ({m.best_task_value})")
            if m.opinion_of_ruler is not None:
                mods = f"  ({'; '.join(m.opinion_of_ruler_mods)})" if m.opinion_of_ruler_mods else ""
                L.append(f"  Opinion of you (temporary modifiers only): {m.opinion_of_ruler:+d}{mods}")
            if m.opinion_by_ruler is not None:
                L.append(f"  Your opinion of them (temporary modifiers only): {m.opinion_by_ruler:+d}")
            for h in m.hooks:
                L.append(f"  Hook: {h}")
            for b in m.bonds:
                L.append(f"  Bond: {b}")
            if m.claims:
                L.append(f"  Holds {len(m.claims)} claim(s): " + "; ".join(m.claims[:5]) +
                         ("; …" if len(m.claims) > 5 else ""))
            if m.secrets:
                L.append("  Secrets in save involving them (save-level truth; may be hidden in-game): "
                         + ", ".join(m.secrets))
            if m.children:
                L.append(f"  Children with you ({len(m.children)}): " + ", ".join(
                    f"{c.name} ({c.age}{c.gender[0].upper()}"
                    + (f", #{c.succession_rank} in line" if c.succession_rank else "") + ")"
                    for c in m.children))

        others = [c for c in self.children if not any(c.char_id == x.char_id for m in self.members for x in m.children)]
        if others:
            L.append("\n--- Other children (by other/former partners) ---")
            for c in others:
                L.append(f"  {c.name} ({c.age}{c.gender[0].upper()})"
                         + (f"  #{c.succession_rank} in line" if c.succession_rank else ""))
        if self.succession:
            L.append("\n--- Succession (first in line) ---")
            for i, s in enumerate(self.succession, 1):
                L.append(f"  {i}. {s}")
        if self.betrothed:
            L.append("\n--- Betrothals ---")
            L.extend(f"  {b}" for b in self.betrothed)
        if self.former_spouses:
            L.append(f"\n  Former spouses on record: {self.former_spouses}")
        return "\n".join(L)


# --------------------------------------------------------------------------- #

class ConsortEvaluator:
    def __init__(self, gs: GameState, char_id: int):
        self.gs = gs
        self.char_id = char_id
        gs.build_indices()
        self._secrets = (gs.raw.get("secrets") or {}).get("secrets") or {}

    # -- helpers ---------------------------------------------------------- #
    def _name(self, cid) -> str:
        c = self.gs.character(cid)
        return decode_name(c.get("first_name", str(cid))) if c else str(cid)

    def _label(self, cid, titles=True) -> str:
        c = self.gs.character(cid)
        return char_label(c, self.gs, cid, include_title=titles) if c else str(cid)

    def _age(self, cid) -> int:
        try:
            return character_profile(self.gs, int(cid)).age
        except Exception:
            return 0

    def _rite_name(self, char) -> str | None:
        if not char or char.get("rite") is None:
            return None
        r = self.gs.rites.get(str(char["rite"])) or {}
        return (r.get("data") or {}).get("name") or r.get("rite_type")

    def _opinion(self, owner: int, target: int) -> tuple[int | None, list[str]]:
        total, found, names = 0, False, []
        for o in self.gs.opinions_list():
            if isinstance(o, dict) and o.get("owner") == owner and o.get("target") == target:
                for m in _ensure_list(o.get("temporary_opinion", [])):
                    if isinstance(m, dict):
                        v = m.get("modify", m.get("value", 0)) or 0
                        total += int(v)
                        found = True
                        names.append(f"{str(m.get('modifier', '?')).removesuffix('_opinion').replace('_', ' ')} {int(v):+d}")
        return (total if found else None), names

    def _hooks(self, a: int, b: int) -> list[str]:
        out = []
        for r in _ensure_list(self.gs.raw.get("relations", {}).get("active_relations", [])):
            if not isinstance(r, dict):
                continue
            pair = (r.get("first"), r.get("second"))
            if set(pair) != {a, b}:
                continue
            for i, holder in ((0, pair[0]), (1, pair[1])):
                h = r.get(f"active_hook_{i}")
                if isinstance(h, dict):
                    who = "You hold" if holder == self.char_id else f"{self._name(holder)} holds"
                    out.append(f"{who} a {str(h.get('type', '?')).replace('_', ' ')}"
                               + (f" (expires {h['expiration_date']})" if h.get("expiration_date") else ""))
        return out

    def _secrets_for(self, cid: int) -> list[str]:
        out = []
        for s in self._secrets.values():
            if isinstance(s, dict) and (s.get("owner") == cid or cid in _ensure_list(s.get("participants", []))):
                out.append(str(s.get("type", "?")).removeprefix("secret_").replace("_", " "))
        return out

    def _seat(self) -> dict[int, str]:
        """consort char id -> task type, for tasks on this ruler's council."""
        out = {}
        for t in self.gs.council_tasks.values():
            if (isinstance(t, dict) and t.get("court_owner") == self.char_id
                    and t.get("type") in SPOUSE_TASKS and isinstance(t.get("owner"), int)):
                out[int(t["owner"])] = t["type"]
        return out

    # -- main ------------------------------------------------------------- #
    def report(self) -> ConsortReport:
        gs = self.gs
        ruler = gs.character(self.char_id)
        if ruler is None:
            raise ValueError(f"Character {self.char_id} not found")
        fd = ruler.get("family_data") or {}
        ld = ruler.get("landed_data") or {}
        rprof = character_profile(gs, self.char_id)
        r_rite = ruler.get("rite")
        r_faith = gs.char_faith_id(ruler)

        succession = [int(x) for x in _ensure_list(ld.get("succession", [])) if isinstance(x, int)]
        rank = {cid: i + 1 for i, cid in enumerate(succession)}

        def rows(ids):
            out = []
            for cid in ids:
                c = gs.character(cid)
                if not c:
                    continue
                p = character_profile(gs, cid)
                out.append(ChildRow(cid, self._name(cid), p.age, p.gender, rank.get(cid), False, p.is_imprisoned))
            return out

        spouse_ids = [i for i in _ensure_list(fd.get("spouse", [])) if isinstance(i, int) and gs.character(i)]
        primary = fd.get("primary_spouse")
        spouse_ids.sort(key=lambda i: i != primary)
        concubine_ids = [i for i in _ensure_list(fd.get("concubine", [])) if isinstance(i, int) and gs.character(i)]
        seat = self._seat()

        all_children = rows([c for c in _ensure_list(fd.get("child", [])) if isinstance(c, int)])
        members = []
        for cid, role in ([(i, "primary_spouse" if i == primary else "spouse") for i in spouse_ids]
                          + [(i, "concubine") for i in concubine_ids]):
            members.append(self._member(cid, role, ruler, rprof, r_rite, r_faith, seat, rank, all_children))

        betrothed = [self._label(i, titles=False) for i in _ensure_list(fd.get("betrothed", []))
                     if isinstance(i, int) and gs.character(i)]
        succ_labels = []
        for cid in succession[:5]:
            c = gs.character(cid)
            if c:
                rel = "your child" if cid in [x.char_id for x in all_children] else "other relation"
                succ_labels.append(f"{self._label(cid, titles=False)} ({rel})")
        return ConsortReport(
            char_id=self.char_id, char_name=rprof.name, game_date=gs.date, ruler_gender=rprof.gender,
            members=members, children=all_children, succession=succ_labels,
            former_spouses=len(_ensure_list(fd.get("former_spouses", []))),
            betrothed=betrothed, seat_holder_id=next(iter(seat), None))

    def _member(self, cid, role, ruler, rprof, r_rite, r_faith, seat, rank, all_children) -> ConsortProfile:
        gs = self.gs
        c = gs.character(cid)
        p = character_profile(gs, cid)
        sk = p.effective_skills
        task = seat.get(cid)
        label, skill_key = SPOUSE_TASKS.get(task, (None, None)) if task else (None, None)
        # best dedicated task by effective skill
        best_key = max((k for _, k in SPOUSE_TASKS.values() if k), key=lambda k: sk.get(k, 0))
        best_task = next(t for t, (_, k) in SPOUSE_TASKS.items() if k == best_key)
        head_title = ""
        head_is_ruler = False
        head = None
        if p.dynasty_head_id:
            hc = gs.character(p.dynasty_head_id)
            if hc:
                head = self._label(p.dynasty_head_id)
                head_is_ruler = bool(gs.titles_held_by(p.dynasty_head_id))
        o_in, o_mods = self._opinion(cid, self.char_id)
        o_out, _ = self._opinion(self.char_id, cid)
        bonds = [f"{r.relation_type} — {r.other_name}" for r in p.personal_relations]
        claims = []
        for cl in gs.claims_held_by(cid):
            t = cl.get("title") or {}
            from ck3.evaluators.base import title_place
            lbl = title_place(cl.get("title_key", ""), t)
            holder = t.get("holder")
            claims.append(f"{lbl}" + (" (yours)" if holder == self.char_id else "")
                          + (" [pressed]" if cl.get("pressed") else ""))
        my_children_ids = {x for x in _ensure_list((c.get("family_data") or {}).get("child", [])) if isinstance(x, int)}
        kids = [ChildRow(k.char_id, k.name, k.age, k.gender, k.succession_rank, True, k.imprisoned)
                for k in all_children if k.char_id in my_children_ids]
        return ConsortProfile(
            char_id=cid, name=self._label(cid, titles=False), role=role, age=p.age, gender=p.gender,
            health=p.health, health_label=p.health_label, fertility=p.fertility,
            pregnant="pregnant" in set(gs.trait_names(_ensure_list(c.get("traits", [])))),
            personality=p.personality_traits, education=p.education_trait, skills=sk,
            faith=p.faith, culture=p.culture, rite=self._rite_name(c),
            same_rite=(c.get("rite") == r_rite) if (c.get("rite") is not None and r_rite is not None) else None,
            # compare resolved faith names: unlanded characters in older saves carry no
            # faith field and character_profile falls back to their house head
            same_faith=p.faith == rprof.faith,
            same_culture=p.culture == rprof.culture,
            house=str(self._house_name(c)), house_head=head, house_head_is_ruler=head_is_ruler,
            location=p.location_name or "?", imprisoned=p.is_imprisoned,
            seat_task=task, seat_label=label, seat_skill=skill_key,
            seat_skill_value=sk.get(skill_key) if skill_key else None,
            best_task=best_task, best_task_label=SPOUSE_TASKS[best_task][0], best_task_value=sk.get(best_key),
            opinion_of_ruler=o_in, opinion_of_ruler_mods=o_mods, opinion_by_ruler=o_out,
            hooks=self._hooks(cid, self.char_id), bonds=bonds, claims=claims,
            secrets=self._secrets_for(cid), children=kids)

    def _house_name(self, c) -> str:
        from ck3.names import house_prefix_name
        h = self.gs.dynasty_house(c.get("dynasty_house")) if c.get("dynasty_house") is not None else None
        if not h:
            return "(lowborn)"
        try:
            prefix, name = house_prefix_name(h)
            return f"{prefix} {name}".strip()
        except Exception:
            return str(h.get("key", "?"))
