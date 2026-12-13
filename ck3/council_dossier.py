"""
ck3.council_dossier
~~~~~~~~~~~~~~~~~~~
"Holding council" data layer: everything an advisor needs about the ruler's
court, gathered from ONE parsed GameState.

The existing evaluators answer "what does the realm look like"; this module
answers the questions they leave open when you sit down with your council:

  * Who actually holds each council seat (often vassals, not courtiers), how
    good are they at it, and who in the court would be better?
  * Money (gold, income, runway, pending loan prompt), laws, government,
    domain/vassal limits, succession order, claims.
  * Household: spouse(s), concubines, children, guardian/ward bonds.
  * An intrigue sweep (schemes + secrets touching the court) that reports
    its own positive control, so "none found" can be trusted.

Judgement is deliberately absent: this layer reports facts; the advisor
(Claude, in conversation) interprets them.

    from ck3.council_dossier import build_dossier
    d = build_dossier(gs, char_id)
    print(d.to_markdown())          # or d.to_dict() for JSON
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict

from ck3.gamestate import GameState, _ensure_list
from ck3.names import decode_name, char_label
from ck3.evaluators.character import character_profile, _council_role_label
from ck3.evaluators.consort import SPOUSE_TASKS

# seat -> (task type, effective-skill key, skill label)
SEATS: list[tuple[str, str, str, str]] = [
    ("Chancellor",     "task_foreign_affairs",     "dip",  "Diplomacy"),
    ("Steward",        "task_collect_taxes",       "stew", "Stewardship"),
    ("Marshal",        "task_organize_levies",     "mar",  "Martial"),
    ("Spymaster",      "task_disrupt_schemes",     "int",  "Intrigue"),
    ("Court Chaplain", "task_religious_relations", "lea",  "Learning"),
]
_SKILL_ORDER = [("dip", "Dip"), ("mar", "Mar"), ("stew", "Stew"),
                ("int", "Int"), ("lea", "Lea"), ("prow", "Prow")]
_TIER = {"e": "Emperor", "k": "King", "d": "Duke", "c": "Count", "b": "Baron"}
ADULT_AGE = 16


# --------------------------------------------------------------------------- #
# Dataclasses
# --------------------------------------------------------------------------- #

@dataclass
class PersonLine:
    char_id: int
    label: str                    # decoded name + house (+ title when relevant)
    age: int
    gender: str
    faith: str
    culture: str
    skills: dict[str, int]        # effective
    traits: list[str]
    note: str = ""


@dataclass
class SeatHolder:
    seat: str
    skill_label: str
    vacant: bool
    holder: PersonLine | None = None
    holder_skill: int | None = None
    is_vassal: bool = False
    holder_titles: str = ""
    last_change: str = ""
    better_alternatives: list[PersonLine] = field(default_factory=list)
    alt_skill_values: list[int] = field(default_factory=list)


@dataclass
class Finances:
    gold: float
    income: float
    expenses: float
    months_to_break_even: float | None
    prestige: float
    piety: float
    pending_prompts: list[str]


@dataclass
class Realm:
    government: str
    laws: list[str]
    domain_used: int
    domain_limit: int | None
    vassals_towards_limit: int | None
    vassal_limit: int | None
    succession_result_type: str
    succession_order: list[PersonLine]
    claims: list[str]
    vassal_groups: dict[str, int]


@dataclass
class Household:
    spouses: list[PersonLine]
    concubines: list[PersonLine]
    children: list[PersonLine]
    heir_id: int | None
    bonds: list[str]                    # guardian/ward/friend/rival between household members & ruler
    consort_parents: list[PersonLine]   # spouse's parents/siblings, when resolvable


@dataclass
class IntrigueSweep:
    court_size: int
    schemes_in_save: int
    schemes_touching_court: list[str]
    secrets_in_save: int
    secrets_touching_court: list[str]
    active_factions_targeting: int
    control_ok: bool                    # positive control: the sweep did find *some* schemes/secrets in the save


@dataclass
class Dossier:
    save_date: str
    char_id: int
    ruler: PersonLine
    finances: Finances
    realm: Realm
    council: list[SeatHolder]
    consort_seat: PersonLine | None
    household: Household
    court_pool: list[PersonLine]
    intrigue: IntrigueSweep

    def to_dict(self) -> dict:
        return asdict(self)

    def to_markdown(self) -> str:
        return _render(self)


# --------------------------------------------------------------------------- #
# Builders
# --------------------------------------------------------------------------- #

class _Ctx:
    def __init__(self, gs: GameState, char_id: int):
        self.gs, self.char_id = gs, char_id
        self._profiles: dict[int, object] = {}

    def profile(self, cid: int):
        if cid not in self._profiles:
            try:
                self._profiles[cid] = character_profile(self.gs, cid)
            except Exception:
                self._profiles[cid] = None
        return self._profiles[cid]

    def person(self, cid: int, *, with_title: bool = False, note: str = "") -> PersonLine | None:
        p = self.profile(cid)
        c = self.gs.character(cid)
        if p is None or c is None:
            return None
        return PersonLine(
            char_id=cid,
            label=char_label(c, self.gs, cid, include_title=with_title),
            age=p.age, gender=p.gender, faith=p.faith, culture=p.culture,
            skills=dict(p.effective_skills),
            traits=list(p.personality_traits) + list(p.lifestyle_traits) + list(p.commander_traits),
            note=note,
        )


def _title_label(gs: GameState, title: dict | None, key: str | None) -> str:
    key = key or (title or {}).get("key", "?")
    name = ((title or {}).get("title_name_data") or {}).get("name")
    name = decode_name(name) if name else key.split("_", 1)[-1].replace("_", " ").title()
    return f"{_TIER.get(key[:1], 'Title')} of {name}" if key[:2] in ("e_", "k_", "d_", "c_", "b_") else name


def _building_court_ids(ctx: _Ctx) -> set[int]:
    """Characters in the ruler's household/court (for the intrigue sweep)."""
    gs, cid = ctx.gs, ctx.char_id
    ids = {cid}
    fd = (gs.character(cid) or {}).get("family_data") or {}
    for k in ("spouse", "primary_spouse", "concubine", "child"):
        for v in _ensure_list(fd.get(k, [])):
            if isinstance(v, int):
                ids.add(v)
    for t in gs.council_tasks.values():
        if isinstance(t, dict) and t.get("court_owner") == cid and isinstance(t.get("owner"), int):
            ids.add(t["owner"])
    from ck3.evaluators.relationships import RelationshipsEvaluator
    for c in RelationshipsEvaluator(gs, cid).report().courtiers:
        ids.add(c.char_id)
    return ids


def build_dossier(gs: GameState, char_id: int, *, relationships_report=None) -> Dossier:
    gs.build_indices()
    ctx = _Ctx(gs, char_id)
    char = gs.character(char_id)
    ad = char.get("alive_data", {}) or {}
    ld = char.get("landed_data", {}) or {}
    fd = char.get("family_data", {}) or {}

    # --- court pool (candidates for seats): adult, living, in the ruler's court
    if relationships_report is None:
        from ck3.evaluators.relationships import RelationshipsEvaluator
        relationships_report = RelationshipsEvaluator(gs, char_id).report()
    pool_ids = [c.char_id for c in relationships_report.courtiers]
    pool: list[PersonLine] = []
    for pid in pool_ids:
        pl = ctx.person(pid)
        if pl and pl.age >= ADULT_AGE:
            pool.append(pl)

    # --- council seats
    tasks = [t for t in gs.council_tasks.values()
             if isinstance(t, dict) and t.get("court_owner") == char_id]
    by_type = {t.get("type"): t for t in tasks}
    council: list[SeatHolder] = []
    for seat, ttype, skey, slabel in SEATS:
        t = by_type.get(ttype)
        owner = t.get("owner") if t else None
        if not isinstance(owner, int):
            council.append(SeatHolder(seat, slabel, vacant=True,
                                      last_change=(t or {}).get("last_councillor_change", "")))
            continue
        holder = ctx.person(owner, with_title=True)
        hs = holder.skills.get(skey, 0) if holder else None
        contract = gs.contract_for_vassal(owner)
        is_vassal = bool(contract and contract.get("liege") == char_id)
        better = sorted((p for p in pool if p.char_id != owner and p.skills.get(skey, 0) > (hs or 0)),
                        key=lambda p: -p.skills.get(skey, 0))[:3]
        council.append(SeatHolder(
            seat, slabel, False, holder, hs, is_vassal,
            last_change=t.get("last_councillor_change", ""),
            better_alternatives=better,
            alt_skill_values=[p.skills.get(skey, 0) for p in better],
        ))

    consort_seat = None
    for t in tasks:
        if str(t.get("type")) in SPOUSE_TASKS and isinstance(t.get("owner"), int):
            consort_seat = ctx.person(t["owner"])

    # --- finances
    gold = float((ad.get("gold") or {}).get("value", 0.0))
    income = float(ad.get("income", 0.0) or 0.0)
    expenses = float(ld.get("gold_expenses", 0.0) or 0.0)
    net = income - expenses
    runway = (-gold / net) if gold < 0 and net > 0 else None
    prompts = []
    iam = (gs.raw.get("important_action_manager") or {}).get("active") or {}
    for v in iam.values():
        if isinstance(v, dict) and v.get("character") == char_id:
            prompts.append(str(v.get("important_action_type")))
    prompts = [f"{k}{' ×' + str(prompts.count(k)) if prompts.count(k) > 1 else ''}" for k in dict.fromkeys(prompts)]
    pres = (ad.get("prestige") or {}).get("currency", 0)
    piet = (ad.get("piety") or {}).get("currency", 0)
    fin = Finances(gold, income, expenses, runway, float(pres), float(piet), prompts)

    # --- realm
    succ = [ctx.person(i) for i in _ensure_list(ld.get("succession", []))[:8] if isinstance(i, int)]
    claims = []
    for cl in gs.claims_held_by(char_id):
        t = cl["title"] or {}
        holder = t.get("holder")
        hl = char_label(gs.character(holder), gs, holder, include_title=False) if isinstance(holder, int) and gs.character(holder) else "unheld"
        claims.append(f"{_title_label(gs, t, cl['title_key'])} (held by {hl})" + (" — pressed" if cl["pressed"] else ""))
    groups: dict[str, int] = {}
    for c in gs.contracts_for_liege(char_id):
        g = str(c.get("contract_group", "?"))
        groups[g] = groups.get(g, 0) + 1
    realm = Realm(
        government=str(ld.get("government", "?")),
        laws=[str(x) for x in _ensure_list(ld.get("laws", []))],
        domain_used=len(_ensure_list(ld.get("domain", []))),
        domain_limit=ld.get("domain_limit"),
        vassals_towards_limit=ld.get("vassals_towards_limit"),
        vassal_limit=ld.get("vassal_limit"),
        succession_result_type=str(ld.get("succession_result_type", "?")),
        succession_order=[s for s in succ if s],
        claims=claims, vassal_groups=groups,
    )

    # --- household
    def many(key):
        return [i for i in _ensure_list(fd.get(key, [])) if isinstance(i, int)]
    spouses = [p for p in (ctx.person(i) for i in many("spouse")) if p]
    concubines = [p for p in (ctx.person(i) for i in many("concubine")) if p]
    children = [p for p in (ctx.person(i) for i in many("child")) if p]
    prof = ctx.profile(char_id)
    household_ids = {char_id} | {p.char_id for p in spouses + concubines + children}
    pair_types: dict[frozenset, set] = {}
    names: dict[int, str] = {char_id: ctx.person(char_id).label.split(",")[0]}
    for p in spouses + children:
        names[p.char_id] = p.label.split(",")[0]
    for cid2 in household_ids:
        pr = ctx.profile(cid2)
        for rel in (pr.personal_relations if pr else []):
            names.setdefault(rel.other_id, rel.other_name)
            if rel.other_id in household_ids or cid2 == char_id:
                pair_types.setdefault(frozenset((cid2, rel.other_id)), set()).add(rel.relation_type)
    bonds = [f"{' ⇄ '.join(sorted(names[i] for i in pair))}: {', '.join(sorted(types))}"
             for pair, types in pair_types.items()]
    consort_parents = []
    if spouses:
        sfd = (gs.character(spouses[0].char_id) or {}).get("family_data") or {}
        for key in ("father", "mother", "real_father"):
            v = sfd.get(key)
            if isinstance(v, int):
                pl = ctx.person(v, with_title=True)
                if pl:
                    pl.note = key
                    consort_parents.append(pl)
        # spouse's father/mother may be recorded only from the parent's side: scan its children lists
        if not consort_parents:
            sid = spouses[0].char_id
            for cid2, c2 in _iter_chars(gs):
                if sid in _ensure_list((c2.get("family_data") or {}).get("child", [])):
                    pl = ctx.person(cid2, with_title=True)
                    if pl:
                        pl.note = "parent"
                        consort_parents.append(pl)
    household = Household(spouses, concubines, children,
                          (ld.get("succession") or [None])[0] if _ensure_list(ld.get("succession")) else None,
                          sorted(bonds), consort_parents)

    # --- intrigue sweep with positive control
    court_ids = _building_court_ids(ctx)
    schemes = (gs.raw.get("schemes") or {}).get("active") or {}
    hit_s = []
    n_schemes = 0
    for k, v in schemes.items():
        if not isinstance(v, dict):
            continue
        n_schemes += 1
        tgt = v.get("target")
        tgt = tgt.get("target") if isinstance(tgt, dict) else tgt
        ids = {v.get("owner")} | set(_ensure_list(tgt))
        if ids & court_ids:
            hit_s.append(f"{v.get('type')} (owner {v.get('owner')}, target {tgt}, progress {v.get('progress')})")
    secrets = (gs.raw.get("secrets") or {}).get("secrets") or {}
    hit_x = []
    n_secrets = 0
    for k, v in secrets.items():
        if not isinstance(v, dict):
            continue
        n_secrets += 1
        ids = set()
        for f in ("owner", "target", "participants"):
            ids |= {i for i in _ensure_list(v.get(f, [])) if isinstance(i, int)}
        if ids & court_ids:
            hit_x.append(f"{v.get('type')} (owner {v.get('owner')})")
    factions = (gs.raw.get("faction_manager") or {}).get("factions") or {}
    n_fac = sum(1 for v in factions.values() if isinstance(v, dict) and v.get("target") == char_id)
    sweep = IntrigueSweep(len(court_ids), n_schemes, hit_s, n_secrets, hit_x, n_fac,
                          control_ok=(n_schemes > 0 and n_secrets > 0))

    return Dossier(
        save_date=str(gs.date), char_id=char_id, ruler=ctx.person(char_id, with_title=True),
        finances=fin, realm=realm, council=council, consort_seat=consort_seat,
        household=household, court_pool=pool, intrigue=sweep,
    )


def _iter_chars(gs: GameState):
    chars = gs.raw.get("living") or {}
    for k, v in chars.items():
        if isinstance(v, dict):
            try:
                yield int(k), v
            except (TypeError, ValueError):
                continue


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #

def _sk(p: PersonLine) -> str:
    return "  ".join(f"{lab} {p.skills.get(k, 0)}" for k, lab in _SKILL_ORDER)


def _person(p: PersonLine) -> str:
    g = "F" if p.gender == "female" else "M"
    tr = ", ".join(p.traits[:4])
    extra = f"  [{p.note}]" if p.note else ""
    return f"{p.label} (id {p.char_id}) — {p.age}{g}, {p.faith}/{p.culture}; {_sk(p)}; {tr}{extra}"


def _render(d: Dossier) -> str:
    o: list[str] = []
    a = o.append
    r = d.ruler
    a(f"# Council dossier — {r.label}  [{d.save_date}]")
    a("")
    a("Facts only (effective skills exclude perks/artifacts). Interpretation is the advisor's job.")
    a("")
    f = d.finances
    a("## Finances")
    a(f"- Gold {f.gold:+.1f}; income {f.income:+.2f}/mo; expenses {f.expenses:.2f}/mo; prestige {f.prestige:.0f}; piety {f.piety:.0f}")
    if f.months_to_break_even is not None:
        a(f"- In debt: ≈{f.months_to_break_even:.0f} months to break even at current net income")
    if f.pending_prompts:
        a(f"- Pending game prompts: {', '.join(f.pending_prompts)}")
    a("")
    re_ = d.realm
    a("## Realm")
    a(f"- Government: {re_.government}; laws: {', '.join(re_.laws) or '—'}")
    vl = f"{re_.vassals_towards_limit}/{re_.vassal_limit}" if re_.vassal_limit is not None else "?"
    a(f"- Domain titles held {re_.domain_used} (raw domain_limit {re_.domain_limit}; what counts toward it is unverified); vassals toward limit {vl}; "
      f"contracts: {', '.join(f'{k} ×{v}' for k, v in re_.vassal_groups.items()) or '—'}")
    a(f"- Succession ({re_.succession_result_type}):")
    for i, s in enumerate(re_.succession_order, 1):
        a(f"  {i}. {s.label} — {s.age}{'F' if s.gender == 'female' else 'M'}")
    a("- Claims held: " + ("; ".join(re_.claims) if re_.claims else "none"))
    a("")
    a("## Council seats")
    for s in d.council:
        if s.vacant:
            a(f"- **{s.seat}**: VACANT" + (f" (last change {s.last_change})" if s.last_change else ""))
            continue
        tag = " [your vassal]" if s.is_vassal else ""
        a(f"- **{s.seat}**: {s.holder.label}{tag} — {s.skill_label} {s.holder_skill}")
        a(f"    {_person(s.holder)}")
        if s.better_alternatives:
            alts = "; ".join(f"{p.label.split(',')[0]} ({v})" for p, v in zip(s.better_alternatives, s.alt_skill_values))
            a(f"    Better {s.skill_label} in your court: {alts}")
        else:
            a(f"    No one in your court has higher {s.skill_label}.")
    if d.consort_seat:
        a(f"- **Consort seat**: {_person(d.consort_seat)}")
    a("")
    h = d.household
    a("## Household")
    for lab, group in (("Spouse", h.spouses), ("Concubine", h.concubines), ("Child", h.children)):
        for p in group:
            heir = " ← heir" if p.char_id == h.heir_id else ""
            a(f"- {lab}: {_person(p)}{heir}")
    if h.consort_parents:
        a("- Spouse's kin: " + "; ".join(f"{p.label} [{p.note}]" for p in h.consort_parents))
    if h.bonds:
        a("- Bonds: " + "; ".join(h.bonds))
    a("")
    a("## Court pool (adults, for seat comparisons)")
    for p in sorted(d.court_pool, key=lambda p: p.label):
        a(f"- {_person(p)}")
    a("")
    i = d.intrigue
    a("## Intrigue sweep")
    a(f"- Checked {i.court_size} court/household characters against {i.schemes_in_save} schemes and {i.secrets_in_save} secrets in the save"
      + ("" if i.control_ok else "  ⚠ CONTROL FAILED: sweep saw no schemes/secrets at all, so 'none' below is NOT reliable"))
    a(f"- Schemes touching your court: {'; '.join(i.schemes_touching_court) or 'none'}")
    a(f"- Secrets touching your court: {'; '.join(i.secrets_touching_court) or 'none'}")
    a(f"- Factions targeting you: {i.active_factions_targeting}")
    return "\n".join(o) + "\n"
