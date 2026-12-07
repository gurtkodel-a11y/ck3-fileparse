"""
ck3.evaluators.faith
~~~~~~~~~~~~~~~~~~~~
Level-1 facts about a ruler's *own* religious configuration under By God
Alone (1.21): rite vs faith, rite-level tenet statuses, personal tenets,
spiritual fulfilment, head of rite, holy orders of the rite, and the Court
Chaplain (the candidate "puppet").

Pre-1.21 saves have a ``faith`` on the character and no rites; the report
then carries the faith only (``has_rites`` False).

Not computable from the save (stated, not guessed):
  * rite divergence (no stored number; needs the mainline comparison)
  * Court Chaplain compliance (hook / devotion / friendship / fear / family
    is evaluated by the game); we list the *ingredients* we can see.
"""

from __future__ import annotations
from dataclasses import dataclass, field

from ck3.gamestate import GameState
from ck3.names import decode_name, char_label
from ck3.religion_data import sf_tier, tenet_label, SF_MIN, SF_MAX
from ck3.evaluators.base import _ensure_list

_NO_ID = 4294967295


@dataclass
class TenetEntry:
    key: str
    label: str
    status: str            # core | permitted | known | prohibited | ...
    chosen: bool = False   # also one of the ruler's personal tenets


@dataclass
class HolyOrderInfo:
    order_id: str
    order_type: str
    tenet: str
    worldliness: float | None
    founder_name: str


@dataclass
class ChaplainInfo:
    char_id: int | None
    name: str = ""
    hook_held_by_player: bool = False
    hook_type: str = ""
    relation_hints: list[str] = field(default_factory=list)  # e.g. "child", "friend"
    clergy_note: str = ""


@dataclass
class FaithReport:
    char_id: int
    char_name: str
    game_date: str
    has_rites: bool
    faith_id: str
    faith_name: str
    religion_name: str
    religion_family: str
    fervor: float
    rite_id: str
    rite_name: str
    rite_type: str
    is_main_rite: bool
    head_of_rite_id: int | None
    head_of_rite_name: str
    faith_head_id: int | None
    rite_tenets: list[TenetEntry]
    faith_core_tenets: list[str]
    personal_tenets: list[str]
    known_tenets: list[str]
    unchosen_known: list[TenetEntry]        # known to the ruler, not adopted, with rite status
    spiritual_fulfillment: int | None
    sf_tier: str
    sf_effect: str
    holy_orders: list[HolyOrderInfo]
    chaplain: ChaplainInfo
    notes: list[str] = field(default_factory=list)

    def summary(self) -> str:
        L = [f"Personal Faith — {self.char_name}  [{self.game_date}]", "=" * 70]
        L.append(f"  Faith: {self.faith_name}  ({self.religion_name}, fervor {self.fervor:.1f})")
        if self.has_rites:
            main = "main rite" if self.is_main_rite else "a non-main rite"
            L.append(f"  Rite:  {self.rite_name}  ({main})")
            head = self.head_of_rite_name or ("none" if self.head_of_rite_id is None else f"id {self.head_of_rite_id}")
            L.append(f"  Head of rite: {head}"
                     + (f"   Head of faith: id {self.faith_head_id}" if self.faith_head_id else "   Head of faith: none"))
            by = {}
            for t in self.rite_tenets:
                by.setdefault(t.status, []).append(t)
            for st in ("core", "permitted", "known", "prohibited"):
                if st in by:
                    L.append(f"  Rite tenets — {st}: " + ", ".join(
                        t.label + ("*" if t.chosen else "") for t in by[st]))
            for st, ts in by.items():
                if st not in ("core", "permitted", "known", "prohibited"):
                    L.append(f"  Rite tenets — {st}: " + ", ".join(t.label for t in ts))
            L.append("    (* = also a personal tenet of yours)")
        L.append(f"\n  Personal tenets: " + (", ".join(tenet_label(t) for t in self.personal_tenets) or "none"))
        if self.unchosen_known:
            L.append("  Known but not adopted: " + ", ".join(
                f"{t.label} [{t.status}]" for t in self.unchosen_known))
        if self.spiritual_fulfillment is not None:
            tier = f" — {self.sf_tier}: {self.sf_effect}" if self.sf_tier else " (tier labels only known for Christian faiths)"
            L.append(f"  Spiritual fulfillment: {self.spiritual_fulfillment:+d} ({SF_MIN}..{SF_MAX}){tier}")
        if self.holy_orders:
            L.append(f"\n  Holy orders of this rite ({len(self.holy_orders)}):")
            for h in self.holy_orders:
                w = f", worldliness {h.worldliness:.0f}" if h.worldliness is not None else ""
                L.append(f"    {h.order_type or 'order'} #{h.order_id}: tenet {tenet_label(h.tenet) if h.tenet else '—'}{w}")
        c = self.chaplain
        if c.char_id is not None:
            L.append(f"\n  Court Chaplain: {c.name}"
                     + (f"  [hook: {c.hook_type}]" if c.hook_held_by_player else "")
                     + (f"  [{', '.join(c.relation_hints)}]" if c.relation_hints else "")
                     + (f"  {c.clergy_note}" if c.clergy_note else ""))
        else:
            L.append("\n  Court Chaplain: none on your council")
        for n in self.notes:
            L.append(f"  Note: {n}")
        return "\n".join(L)


class FaithEvaluator:
    def __init__(self, gs: GameState, char_id: int, relationships_report=None):
        self.gs = gs
        self.char_id = char_id
        self._rel = relationships_report   # optional: reuse Council's cached report

    def report(self) -> FaithReport:
        gs, cid = self.gs, self.char_id
        char = gs.character(cid) or {}
        pd = char.get("playable_data", {}) if isinstance(char.get("playable_data"), dict) else {}
        notes: list[str] = []

        faith_id = gs.char_faith_id(char)
        faith = gs.faith(faith_id) or {} if faith_id else {}
        rite_id = str(char.get("rite", "")) if char.get("rite") is not None else ""
        rite = gs.rites.get(rite_id) if rite_id else None
        has_rites = isinstance(rite, dict)
        rdata = rite.get("data", {}) if has_rites and isinstance(rite.get("data"), dict) else {}

        rel = gs.religion(faith.get("religion")) if faith.get("religion") is not None else None
        religion_name = _nm(rel) if rel else ""
        religion_family = str((rel or {}).get("family", "") or (rel or {}).get("religion_family", ""))
        # Christian detection fallback: use the religion's name/tag when no family field is stored
        if not religion_family and "christ" in (religion_name + str((rel or {}).get("tag", ""))).lower():
            religion_family = "rf_christian"

        personal = [str(t) for t in _ensure_list(pd.get("tenets"))]
        known = [str(t) for t in _ensure_list(pd.get("known_tenets"))]

        rite_tenets: list[TenetEntry] = []
        for e in _ensure_list(rdata.get("tenets")):
            if isinstance(e, dict) and e.get("tenet"):
                k = str(e["tenet"])
                rite_tenets.append(TenetEntry(k, tenet_label(k), str(e.get("status", "?")), k in personal))
        status_of = {t.key: t.status for t in rite_tenets}
        unchosen = [TenetEntry(k, tenet_label(k), status_of.get(k, "not in your rite"))
                    for k in known if k not in personal]

        faith_core = []
        for e in _ensure_list(faith.get("tenets")):
            if isinstance(e, dict) and e.get("status") == "core" and e.get("tenet"):
                faith_core.append(str(e["tenet"]))

        sf = pd.get("current_spiritual_fulfillment")
        sf_val = int(sf) if isinstance(sf, (int, float)) else None
        tier = sf_tier(sf_val, religion_family) if sf_val is not None else None

        head_id = rite.get("head_of_rite") if has_rites else None
        head_id = None if head_id in (None, _NO_ID) else int(head_id)
        fh = faith.get("religious_head")
        faith_head = None if fh in (None, _NO_ID) else int(fh)
        if not has_rites and faith_id:
            notes.append("Pre-1.21 save: no rites; faith-level data only.")
        notes.append("Rite divergence is not stored in the save and is not computed here.")

        return FaithReport(
            char_id=cid, char_name=char_label(char, gs, cid) if char else str(cid),
            game_date=gs.date, has_rites=has_rites,
            faith_id=str(faith_id or ""), faith_name=_nm(faith) or str(faith.get("tag", "")),
            religion_name=religion_name, religion_family=religion_family,
            fervor=float(faith.get("fervor", 0) or 0),
            rite_id=rite_id, rite_name=_nm(rdata) or str(rite.get("rite_type", "")) if has_rites else "",
            rite_type=str(rite.get("rite_type", "")) if has_rites else "",
            is_main_rite=has_rites and str(faith.get("main_rite")) == rite_id,
            head_of_rite_id=head_id, head_of_rite_name=self._name(head_id),
            faith_head_id=faith_head,
            rite_tenets=rite_tenets, faith_core_tenets=faith_core,
            personal_tenets=personal, known_tenets=known, unchosen_known=unchosen,
            spiritual_fulfillment=sf_val, sf_tier=tier[0] if tier else "",
            sf_effect=tier[1] if tier else "",
            holy_orders=self._holy_orders(rite_id) if has_rites else [],
            chaplain=self._chaplain(char),
            notes=notes)

    def _name(self, cid) -> str:
        if cid is None:
            return ""
        c = self.gs.character(cid)
        return char_label(c, self.gs, int(cid), include_title=False) if c else str(cid)

    def _holy_orders(self, rite_id: str) -> list[HolyOrderInfo]:
        ho = self.gs.raw.get("holy_orders", {})
        ho = ho.get("holy_orders", {}) if isinstance(ho, dict) else {}
        out = []
        for oid, o in (ho.items() if isinstance(ho, dict) else []):
            if isinstance(o, dict) and str(o.get("rite")) == rite_id:
                w = o.get("worldliness")
                f = o.get("founder")
                out.append(HolyOrderInfo(
                    str(oid), str(o.get("holy_order_type", "")), str(o.get("tenet", "") or ""),
                    float(w) if isinstance(w, (int, float)) else None,
                    self._name(None if f in (None, _NO_ID) else f)))
        return out

    def _chaplain(self, char: dict) -> ChaplainInfo:
        gs = self.gs
        ld = char.get("landed_data", {}) if isinstance(char.get("landed_data"), dict) else {}
        for mid in _ensure_list(ld.get("council")):
            task = gs.council_task_for_char(mid)
            ttype = str(task.get("type", "")) if isinstance(task, dict) else ""
            if "chaplain" not in ttype and "court_chaplain" not in ttype:
                continue
            info = ChaplainInfo(char_id=int(mid), name=self._name(mid))
            if self._rel is not None:
                for h in self._rel.hooks_held:
                    if h.other_id == int(mid):
                        info.hook_held_by_player, info.hook_type = True, h.hook_type
                for fm in self._rel.family:
                    if fm.char_id == int(mid):
                        info.relation_hints.append(fm.relation)
                for pr in self._rel.personal_relations:
                    if pr.other_id == int(mid):
                        info.relation_hints.append(pr.relation_type)
            mc = gs.character(mid) or {}
            mld = mc.get("landed_data")
            if isinstance(mld, dict) and any(k in str(mld.get("government", ""))
                                             for k in ("ecclesiastical", "theocracy", "monastic")):
                info.clergy_note = "(clerical ruler)"
            return info
        return ChaplainInfo(char_id=None)


def _nm(rec) -> str:
    if not isinstance(rec, dict):
        return ""
    n = rec.get("name")
    return decode_name(n) if isinstance(n, str) and n else ""
