"""
ck3.evaluators.religion
~~~~~~~~~~~~~~~~~~~~~~~
Religion evaluator for the 1.21+ (rite-based) save format and the
"By God Alone" expansion model.  Level 1: facts only; interpretation is the
Councilor advisor's job.

Mental model (from the By God Alone dev diaries, mechanics/dev_diaries/):

  * A character follows a **rite**, which belongs to a **faith**.  Counties
    follow rites too, not just faiths.
  * Every tenet has a *status within a rite*: core / permitted / known /
    prohibited (absent = the rite is unaware the tenet exists).
  * Rulers may adopt **personal tenets**; whether that is safe depends on the
    tenet's status in their rite (prohibited => must be hidden, blackmail risk).
  * **Spiritual Fulfillment** (-100..+100) tracks how well the life lived
    matches the rite; Christians get seven named tiers.
  * **Ecclesiastical titles** (archdioceses / patriarchates) overlay the
    secular map; their holders run the clergy and push their rite onto the
    region's counties.
  * **Divergence** measures how far a rite has drifted from its faith's main
    rite; >=50 is "potentially heretical", >=100 is immediate heresy.

What a save actually contains (verified on a 1.21.1.1 save, 1070.7.2):
rites, rite tenet statuses, personal tenets / known tenets / known doctrines,
county rites, clerical regions + holders + treasuries, holy sites, holy orders.
NOT present in that save, and therefore reported as "not recorded" rather than
guessed: spiritual fulfillment, divergence scores, the Christian Church
situation, puppets, Ecumenical Councils.  The evaluator reads those fields if a
later build writes them (``playable_data.current_spiritual_fulfillment``,
a ``situation_manager`` entry whose type contains ``christian_church``).

Divergence itself is a game-internal weighted score we cannot reproduce, so
``RiteProfile.tenet_diffs`` / ``doctrine_diffs`` expose the raw differences
from the faith's main rite instead — a *proxy*, labelled as such.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field, asdict

from ck3.gamestate import GameState
from ck3.names import decode_name
from ck3.evaluators.base import title_place, _ensure_list

_NO_ONE = 4294967295          # Paradox "none" sentinel for ids

# Spiritual-fulfillment levels, read from the install's
# common/spiritual_fulfillment/00_spiritual_fulfillment_types.txt (1.21.1.1):
# a NEGATIVE threshold is active when fulfillment is <= it, a POSITIVE one when
# >= it, and 0 is the neutral fallback.  Level names come from the English
# localization (christian_fulfillment_level_N / default_fulfillment_level_N).
# (threshold, name, effect summary)
_SF_CHRISTIAN = [
    (-95, "Doomed",   "stress gain +50%, piety gain -10%; murder and hostile schemes against clergy cost no stress; "
                      "may fabricate hooks on your Chaplain and Head of Rite; flagellant/humbling options"),
    (-65, "Forsaken", "stress gain +25%, piety gain -5%; hostile schemes against clergy free of fulfillment/stress loss; "
                      "may fabricate a hook on your Chaplain"),
    (-30, "Troubled", "stress gain +10%; flagellant decision; conversion harder"),
    (0,   "Penitent", "neutral: nothing unlocked, nothing penalised"),
    (30,  "Absolved", "stress loss +10%; Befriend your Chaplain; cheaper pilgrimage"),
    (65,  "Settled",  "stress loss +25%; Befriend your Head of Rite; Act of Devotion decision; easier conversion"),
    (95,  "In Grace", "stress loss +50%, hostile-scheme defence +20; Befriend the Head of Faith; "
                      "Mentor in Spiritual Fulfillment decision; suicide blocked"),
]
_SF_DEFAULT = [
    (-65, "Adrift",    "stress gain +25%, same-faith opinion -10; cheaper to leave the faith; harder conversion"),
    (-30, "Searching", "stress gain +10%, same-faith opinion -5"),
    (0,   "Observant", "neutral"),
    (30,  "Devout",    "stress loss +10%, same-faith opinion +5; cheaper pilgrimage"),
    (65,  "At Peace",  "stress loss +25%, same-faith opinion +10; easier conversion"),
]


def spiritual_fulfillment_tier(value: float, christian: bool = True) -> tuple[str, str]:
    """(level name, effect summary) for a fulfillment value, per the game's own rule."""
    levels = _SF_CHRISTIAN if christian else _SF_DEFAULT
    neutral = next(l for l in levels if l[0] == 0)
    best = None
    for thr, name, eff in levels:
        if thr < 0 and value <= thr:
            if best is None or thr < best[0]:      # deepest negative level reached
                best = (thr, name, eff)
        elif thr > 0 and value >= thr:
            if best is None or thr > best[0] or best[0] < 0:
                best = (thr, name, eff)
    best = best or neutral
    return best[1], best[2]


_SMALL = {"of", "and", "the", "to", "in"}


def tenet_label(key: str) -> str:
    words = key.removeprefix("tenet_").split("_")
    return " ".join(w if (w in _SMALL and i) else w.capitalize() for i, w in enumerate(words))


def doctrine_label(key: str) -> str:
    return key.removeprefix("doctrine_").replace("_", " ").title()


# --------------------------------------------------------------------------- #
# Dataclasses
# --------------------------------------------------------------------------- #

@dataclass
class PersonalTenet:
    key: str
    label: str
    rite_status: str            # core | permitted | known | prohibited | unknown_to_rite
    risk: str                   # "safe" | "unruled" | "hidden" | "anathema_risk"


@dataclass
class RiteProfile:
    rite_id: str
    name: str
    faith_id: str
    is_main: bool
    head_id: int | None
    head_name: str | None
    founder_name: str | None
    source: str                 # "historical" | founded in play
    counties: int               # counties currently following this rite
    rulers: int                 # title-holding rulers following it
    fervor: float
    # tenet -> (status in main rite, status in this rite); only where they differ
    tenet_diffs: list[tuple[str, str, str]] = field(default_factory=list)
    doctrine_diffs: list[tuple[str, str]] = field(default_factory=list)  # (+/-, doctrine)

    @property
    def diff_count(self) -> int:
        return len(self.tenet_diffs) + len(self.doctrine_diffs)


@dataclass
class RegionProfile:
    key: str
    name: str
    holder_id: int | None
    holder_name: str | None
    holder_rite: str | None
    holder_faith: str | None
    relation: str               # "you" | "your_vassal" | "your_liege" | "other" | "vacant"
    treasury: float | None
    region_counties: int
    realm_counties: int         # of YOUR realm's counties, how many sit in this region
    realm_counties_other_rite: int


@dataclass
class CountyRiteRow:
    county: str
    rite: str
    faith: str
    same_faith: bool


@dataclass
class HolySiteRow:
    site_type: str
    place: str
    holder_name: str | None
    held_by_own_faith: bool | None


@dataclass
class ReligionReport:
    char_id: int
    char_name: str
    game_date: str
    format_ok: bool             # False on pre-1.21 saves (no rites layer)

    # Personal faith
    faith_name: str
    religion_name: str
    is_christian: bool
    rite_name: str
    rite_is_main: bool
    head_of_faith_name: str | None
    head_of_rite_name: str | None
    head_of_rite_id: int | None
    rite_tenets: dict[str, list[str]]          # status -> tenet keys (this rite)
    personal_tenets: list[PersonalTenet]
    known_tenets_outside_rite: list[str]       # you know them; your rite does not
    known_doctrine_count: int
    piety: float
    piety_accumulated: float
    fulfillment: float | None                  # None = not in save
    fulfillment_tier: str | None
    fulfillment_effect: str | None

    # Rites of own faith
    rites: list[RiteProfile]

    # Realm composition
    realm_county_total: int
    realm_by_rite: dict[str, int]
    realm_by_faith: dict[str, int]
    offside_counties: list[CountyRiteRow]      # different faith from yours
    other_rite_counties: list[CountyRiteRow]   # same faith, different rite

    # Church structure
    regions: list[RegionProfile]
    chaplain: dict | None
    clergy_vassals: list[dict]
    holy_sites: list[HolySiteRow]
    holy_orders: list[dict]

    # Expansion-era state (absent in pre-By-God-Alone saves)
    situations: list[str]
    christian_church: dict | None

    def to_dict(self) -> dict:
        return asdict(self)

    # ------------------------------------------------------------------ #
    def summary(self) -> str:
        L = [f"Religion Report — {self.char_name} (id {self.char_id})  [{self.game_date}]",
             "=" * 70]
        if not self.format_ok:
            L.append("  This save predates the rite system (no rites.database); "
                     "see the Culture report's faith section instead.")
            return "\n".join(L)

        L.append("\n--- Personal Faith ---")
        L.append(f"  Faith: {self.faith_name}  ({self.religion_name})")
        L.append(f"  Rite:  {self.rite_name}" + ("  (the faith's main rite)" if self.rite_is_main else "  (a divergent rite)"))
        if self.head_of_faith_name:
            L.append(f"  Head of faith: {self.head_of_faith_name}")
        if self.head_of_rite_name:
            L.append(f"  Head of rite:  {self.head_of_rite_name}")
        L.append(f"  Piety: {self.piety:.0f} spendable / {self.piety_accumulated:.0f} lifetime")
        if self.fulfillment is not None:
            L.append(f"  Spiritual fulfillment: {self.fulfillment:+.0f}  — {self.fulfillment_tier}"
                     f"  ({self.fulfillment_effect})")
        else:
            L.append("  Spiritual fulfillment: not recorded in this save")

        L.append("\n--- Tenets of Your Rite ---")
        for status in ("core", "permitted", "known", "prohibited"):
            keys = self.rite_tenets.get(status, [])
            if keys:
                L.append(f"  {status.title():<10} " + ", ".join(tenet_label(k) for k in keys))

        L.append("\n--- Your Personal Tenets ---")
        if self.personal_tenets:
            for t in self.personal_tenets:
                L.append(f"  {t.label:<26} {t.rite_status.replace('_', ' '):<16} [{t.risk}]")
        else:
            L.append("  None adopted.")
        if self.known_tenets_outside_rite:
            L.append("  Known to you but not to your rite: "
                     + ", ".join(tenet_label(k) for k in self.known_tenets_outside_rite))
        L.append(f"  Doctrines you know of: {self.known_doctrine_count}")

        if self.rites:
            L.append(f"\n--- Rites of {self.faith_name} ---")
            L.append("  (differences vs the main rite are a PROXY — the game's Divergence score "
                     "is not stored in the save)")
            for r in self.rites:
                tag = "main" if r.is_main else f"{r.diff_count} differences"
                head = f"  head: {r.head_name}" if r.head_name else ""
                L.append(f"  {r.name:<24} counties {r.counties:>4}  rulers {r.rulers:>4}  [{tag}]{head}")
                if not r.is_main and r.counties + r.rulers > 0:
                    for t, a, b in r.tenet_diffs[:6]:
                        L.append(f"      tenet {tenet_label(t)}: {a} -> {b}")
                    for sign, d in r.doctrine_diffs[:4]:
                        L.append(f"      doctrine {sign}{doctrine_label(d)}")

        L.append(f"\n--- Your Realm's Religious Makeup ({self.realm_county_total} counties) ---")
        for name, n in sorted(self.realm_by_rite.items(), key=lambda kv: -kv[1]):
            L.append(f"  {name:<30} {n:>4}")
        if self.offside_counties:
            L.append(f"  Counties of another faith ({len(self.offside_counties)}):")
            for c in self.offside_counties[:12]:
                L.append(f"    {c.county:<24} {c.rite}  [{c.faith}]")
            if len(self.offside_counties) > 12:
                L.append(f"    … and {len(self.offside_counties) - 12} more")
        if self.other_rite_counties:
            L.append(f"  Counties of another rite, same faith ({len(self.other_rite_counties)}):")
            for c in self.other_rite_counties[:12]:
                L.append(f"    {c.county:<24} {c.rite}")

        L.append("\n--- Ecclesiastical Regions Touching Your Realm ---")
        if self.regions:
            for g in self.regions:
                who = g.holder_name or "VACANT"
                rel = {"you": "you", "your_vassal": "your vassal", "your_liege": "your liege",
                       "other": "foreign", "vacant": "vacant"}.get(g.relation, g.relation)
                tre = f"  treasury {g.treasury:.0f}" if g.treasury is not None else ""
                rite = f", {g.holder_rite}" if g.holder_rite else ""
                L.append(f"  {g.name:<22} {who} ({rel}{rite}){tre}  "
                         f"— {g.realm_counties} of your counties, {g.region_counties} total")
        else:
            L.append("  None of your counties lie inside a recorded clerical region.")

        L.append("\n--- Clergy in Your Service ---")
        if self.chaplain:
            c = self.chaplain
            L.append(f"  Court Chaplain: {c['name']}  (learning {c.get('learning', '?')}, {c.get('rite', '?')})")
        else:
            L.append("  No Court Chaplain seated.")
        for v in self.clergy_vassals:
            L.append(f"  Clerical vassal: {v['name']} — {v['title']}  ({v['rite']})")

        if self.holy_orders:
            L.append("\n--- Holy Orders ---")
            for h in self.holy_orders:
                L.append(f"  {h['label']}  — {h['note']}")

        if self.holy_sites:
            L.append(f"\n--- Holy Sites of {self.faith_name} ---")
            for s in self.holy_sites:
                mine = {True: "yours/co-faith", False: "OTHER FAITH", None: "?"}[s.held_by_own_faith]
                L.append(f"  {s.site_type.replace('_', ' ').title():<22} {s.place:<20} "
                         f"{s.holder_name or 'unheld':<18} [{mine}]")

        L.append("\n--- Expansion-era State ---")
        if self.christian_church:
            cc = self.christian_church
            L.append(f"  Christian Church situation: chapter {cc.get('phase', '?')}")
        elif self.is_christian:
            L.append("  Christian Church situation: not present in this save "
                     "(pre-By-God-Alone build).")
        if self.situations:
            L.append("  Active situations: " + ", ".join(self.situations))
        return "\n".join(L)


# --------------------------------------------------------------------------- #
# Evaluator
# --------------------------------------------------------------------------- #

class ReligionEvaluator:
    def __init__(self, gs: GameState, char_id: int):
        self.gs = gs
        self.char_id = char_id
        gs.build_indices()

    # -- small lookups --------------------------------------------------- #

    def _name(self, cid) -> str | None:
        if cid is None or int(cid) == _NO_ONE:
            return None
        c = self.gs.character(cid)
        return decode_name(c.get("first_name", str(cid))) if c else str(cid)

    def _rite(self, rid) -> dict:
        return self.gs.rites.get(str(rid)) or {}

    def _rite_name(self, rid) -> str:
        r = self._rite(rid)
        return (r.get("data") or {}).get("name") or r.get("rite_type", str(rid))

    def _faith_name(self, fid) -> str:
        f = self.gs.faith(fid) or {}
        return f.get("name") or f.get("tag") or str(fid)

    def _char_rite_id(self, char: dict | None):
        return None if not char or char.get("rite") is None else char["rite"]

    @staticmethod
    def _status_map(rite: dict) -> dict[str, str]:
        out = {}
        for t in _ensure_list((rite.get("data") or {}).get("tenets", [])):
            if isinstance(t, dict) and t.get("tenet"):
                out[t["tenet"]] = t.get("status", "known")
        return out

    # -- main ------------------------------------------------------------ #

    def report(self) -> ReligionReport:
        gs = self.gs
        char = gs.character(self.char_id)
        if char is None:
            raise ValueError(f"Character {self.char_id} not found")
        name = decode_name(char.get("first_name", str(self.char_id)))

        if not gs.rites:
            return self._legacy_stub(name)

        rid = self._char_rite_id(char)
        rite = self._rite(rid)
        fid = str(rite.get("faith", gs.char_faith_id(char)))
        faith = gs.faith(fid) or {}
        religion = gs.religion(faith.get("religion", "")) or {}
        is_christian = "christian" in str(religion.get("tag", "")) or \
                       "special_doctrine_is_christian_faith" in _ensure_list(faith.get("doctrine", []))

        status = self._status_map(rite)
        rite_tenets: dict[str, list[str]] = defaultdict(list)
        for k, s in status.items():
            rite_tenets[s].append(k)

        pd = char.get("playable_data") or {}
        personal = self._personal_tenets(_ensure_list(pd.get("tenets", [])), status)
        known = _ensure_list(pd.get("known_tenets", []))
        outside = [k for k in known if k not in status]

        sf = pd.get("current_spiritual_fulfillment")
        sf_tier = sf_eff = None
        if sf is not None:
            sf = float(sf)
            sf_tier, sf_eff = spiritual_fulfillment_tier(sf, christian=is_christian)

        piety = (char.get("alive_data") or {}).get("piety") or {}

        head_title = faith.get("religious_head")
        head_name = None
        if head_title is not None and int(head_title) != _NO_ONE:
            t = gs.title(head_title)
            if t and t.get("holder") is not None:
                head_name = self._name(t["holder"])
        hor = rite.get("head_of_rite")

        # Per-rite follower counts
        county_rites = self._county_rites()
        counties_by_rite = Counter(r for r in county_rites.values() if r is not None)
        rulers_by_rite = self._rulers_by_rite()

        rites = self._faith_rites(fid, counties_by_rite, rulers_by_rite)

        realm = self._realm_counties(county_rites)
        regions = self._regions(realm, county_rites, rid, fid)

        return ReligionReport(
            char_id=self.char_id, char_name=name, game_date=gs.date, format_ok=True,
            faith_name=self._faith_name(fid),
            religion_name=str(religion.get("tag", "")).replace("_religion", "").replace("_", " ").title(),
            is_christian=is_christian,
            rite_name=self._rite_name(rid),
            rite_is_main=str(faith.get("main_rite")) == str(rid),
            head_of_faith_name=head_name,
            head_of_rite_name=self._name(hor), head_of_rite_id=None if hor is None or int(hor) == _NO_ONE else int(hor),
            rite_tenets={k: v for k, v in rite_tenets.items()},
            personal_tenets=personal,
            known_tenets_outside_rite=outside,
            known_doctrine_count=len(_ensure_list(pd.get("known_doctrines", []))),
            piety=float(piety.get("currency", 0) or 0),
            piety_accumulated=float(piety.get("accumulated", 0) or 0),
            fulfillment=sf, fulfillment_tier=sf_tier, fulfillment_effect=sf_eff,
            rites=rites,
            realm_county_total=len(realm),
            realm_by_rite=self._tally(realm, county_rites, by="rite"),
            realm_by_faith=self._tally(realm, county_rites, by="faith"),
            offside_counties=self._rows(realm, county_rites, fid, same_faith=False),
            other_rite_counties=self._rows(realm, county_rites, fid, same_faith=True, rid=rid),
            regions=regions,
            chaplain=self._chaplain(),
            clergy_vassals=self._clergy_vassals(),
            holy_sites=self._holy_sites(fid),
            holy_orders=self._holy_orders(fid, rid),
            situations=self._situations(),
            christian_church=self._christian_church(),
        )

    # -- pieces ---------------------------------------------------------- #

    def _legacy_stub(self, name: str) -> ReligionReport:
        return ReligionReport(
            char_id=self.char_id, char_name=name, game_date=self.gs.date, format_ok=False,
            faith_name="", religion_name="", is_christian=False, rite_name="", rite_is_main=False,
            head_of_faith_name=None, head_of_rite_name=None, head_of_rite_id=None,
            rite_tenets={}, personal_tenets=[], known_tenets_outside_rite=[], known_doctrine_count=0,
            piety=0.0, piety_accumulated=0.0, fulfillment=None, fulfillment_tier=None,
            fulfillment_effect=None, rites=[], realm_county_total=0, realm_by_rite={},
            realm_by_faith={}, offside_counties=[], other_rite_counties=[], regions=[],
            chaplain=None, clergy_vassals=[], holy_sites=[], holy_orders=[], situations=[],
            christian_church=None)

    @staticmethod
    def _personal_tenets(keys: list[str], status: dict[str, str]) -> list[PersonalTenet]:
        out = []
        for k in keys:
            s = status.get(k, "unknown_to_rite")
            risk = {"core": "safe", "permitted": "safe", "known": "unruled",
                    "prohibited": "hidden"}.get(s, "anathema_risk")
            out.append(PersonalTenet(k, tenet_label(k), s, risk))
        return out

    def _county_rites(self) -> dict[str, str | None]:
        cm = (self.gs.raw.get("county_manager") or {}).get("counties") or {}
        return {k: (str(v["rite"]) if isinstance(v, dict) and v.get("rite") is not None else None)
                for k, v in cm.items()}

    def _rulers_by_rite(self) -> Counter:
        gs = self.gs
        seen: set[int] = set()
        c: Counter = Counter()
        for t in gs.titles.values():
            if not isinstance(t, dict) or t.get("holder") is None:
                continue
            h = int(t["holder"])
            if h in seen:
                continue
            seen.add(h)
            ch = gs.character(h)
            if ch and ch.get("rite") is not None:
                c[str(ch["rite"])] += 1
        return c

    def _faith_rites(self, fid: str, counties: Counter, rulers: Counter) -> list[RiteProfile]:
        gs = self.gs
        faith = gs.faith(fid) or {}
        main = self._rite(faith.get("main_rite"))
        main_status = self._status_map(main)
        main_docs = set(_ensure_list((main.get("data") or {}).get("doctrine", [])))
        out = []
        for rid, r in gs.rites.items():
            if not isinstance(r, dict) or str(r.get("faith")) != str(fid):
                continue
            is_main = str(rid) == str(faith.get("main_rite"))
            st = self._status_map(r)
            tdiffs = []
            if not is_main:
                for k in sorted(set(st) | set(main_status)):
                    a, b = main_status.get(k, "unknown"), st.get(k, "unknown")
                    if a != b:
                        tdiffs.append((k, a, b))
            docs = set(_ensure_list((r.get("data") or {}).get("doctrine", [])))
            ddiffs = [] if is_main else (
                [("+", d) for d in sorted(docs - main_docs)] + [("-", d) for d in sorted(main_docs - docs)])
            founder = r.get("founder")
            out.append(RiteProfile(
                rite_id=str(rid), name=self._rite_name(rid), faith_id=str(fid), is_main=is_main,
                head_id=None if r.get("head_of_rite") in (None, _NO_ONE) else int(r["head_of_rite"]),
                head_name=self._name(r.get("head_of_rite")),
                founder_name=self._name(founder) if founder is not None else None,
                source=str(r.get("source", "")),
                counties=counties.get(str(rid), 0), rulers=rulers.get(str(rid), 0),
                fervor=float((r.get("data") or {}).get("fervor", 0) or 0),
                tenet_diffs=tdiffs, doctrine_diffs=ddiffs))
        out.sort(key=lambda p: (not p.is_main, -p.counties))
        return out

    def _realm_counties(self, county_rites: dict) -> list[str]:
        """County title KEYS in the player's de facto realm (BFS down de_facto_liege)."""
        gs = self.gs
        children: dict[str, list[str]] = defaultdict(list)
        for tid, t in gs.titles.items():
            if isinstance(t, dict) and t.get("de_facto_liege") is not None:
                children[str(t["de_facto_liege"])].append(str(tid))
        char = gs.character(self.char_id) or {}
        roots = [str(x) for x in _ensure_list((char.get("landed_data") or {}).get("domain", []))]
        seen, stack, counties = set(), list(roots), []
        while stack:
            tid = stack.pop()
            if tid in seen:
                continue
            seen.add(tid)
            t = gs.title(tid)
            if isinstance(t, dict) and str(t.get("key", "")).startswith("c_"):
                counties.append(t["key"])
            stack.extend(children.get(tid, []))
        return sorted(set(counties))

    def _rite_faith(self, rid) -> str:
        return str(self._rite(rid).get("faith", ""))

    def _tally(self, realm: list[str], county_rites: dict, by: str) -> dict[str, int]:
        c: Counter = Counter()
        for k in realm:
            rid = county_rites.get(k)
            if rid is None:
                continue
            c[self._rite_name(rid) if by == "rite" else self._faith_name(self._rite_faith(rid))] += 1
        return dict(c)

    def _county_label(self, key: str) -> str:
        return title_place(key, self.gs.title_by_key(key))

    def _rows(self, realm, county_rites, fid, same_faith: bool, rid=None) -> list[CountyRiteRow]:
        rows = []
        for k in realm:
            r = county_rites.get(k)
            if r is None:
                continue
            cf = self._rite_faith(r)
            if same_faith:
                if cf != str(fid) or str(r) == str(rid):
                    continue
            elif cf == str(fid):
                continue
            rows.append(CountyRiteRow(self._county_label(k), self._rite_name(r),
                                      self._faith_name(cf), cf == str(fid)))
        return rows

    def _regions(self, realm: list[str], county_rites: dict, my_rid, my_fid) -> list[RegionProfile]:
        gs = self.gs
        db = (gs.raw.get("clerical_region_manager") or {}).get("database") or {}
        realm_ids = {str(t_id) for t_id, t in gs.titles.items()
                     if isinstance(t, dict) and t.get("key") in set(realm)}
        # liege chain of the player, for relation labelling
        liege_chain, cur = set(), self.char_id
        for _ in range(8):
            c = gs.contract_for_vassal(cur)
            if not c:
                break
            cur = int(c["liege"])
            liege_chain.add(cur)
        out = []
        for _, reg in db.items():
            if not isinstance(reg, dict):
                continue
            cids = {str(x) for x in _ensure_list(reg.get("counties", []))}
            mine = cids & realm_ids
            if not mine:
                continue
            t = gs.title(reg.get("title")) or {}
            h = t.get("holder")
            hc = gs.character(h) if h is not None else None
            if h is None:
                rel = "vacant"
            elif int(h) == self.char_id:
                rel = "you"
            elif gs.contract_for_vassal(int(h)) and int(gs.contract_for_vassal(int(h))["liege"]) == self.char_id:
                rel = "your_vassal"
            elif int(h) in liege_chain:
                rel = "your_liege"
            else:
                rel = "other"
            other_rite = 0
            for tid in mine:
                key = (gs.title(tid) or {}).get("key")
                r = county_rites.get(key)
                if r is not None and str(r) != str(my_rid):
                    other_rite += 1
            tre = t.get("treasury")
            out.append(RegionProfile(
                key=t.get("key", ""), name=title_place(t.get("key", ""), t),
                holder_id=None if h is None else int(h), holder_name=self._name(h) if h is not None else None,
                holder_rite=self._rite_name(hc["rite"]) if hc and hc.get("rite") is not None else None,
                holder_faith=self._faith_name(gs.char_faith_id(hc)) if hc else None,
                relation=rel,
                treasury=float(tre["value"]) if isinstance(tre, dict) and "value" in tre else
                         (float(tre) if isinstance(tre, (int, float)) else None),
                region_counties=len(cids), realm_counties=len(mine), realm_counties_other_rite=other_rite))
        out.sort(key=lambda g: -g.realm_counties)
        return out

    def _chaplain(self) -> dict | None:
        gs = self.gs
        for t in gs.council_tasks.values():
            if (isinstance(t, dict) and t.get("court_owner") == self.char_id
                    and t.get("type") == "task_religious_relations"):
                cid = t.get("owner")
                ch = gs.character(cid)
                if not ch:
                    return None
                lea = None
                try:
                    from ck3.evaluators.character import character_profile
                    lea = character_profile(gs, int(cid)).effective_skills.get("lea")
                except Exception:
                    pass
                return {"id": int(cid), "name": self._name(cid), "learning": lea,
                        "rite": self._rite_name(ch["rite"]) if ch.get("rite") is not None else None}
        return None

    def _clergy_vassals(self) -> list[dict]:
        gs = self.gs
        out = []
        for c in gs.contracts_for_liege(self.char_id):
            if "theocracy" not in str(c.get("contract_group", "")):
                continue
            v = int(c["vassal"])
            ch = gs.character(v) or {}
            doms = _ensure_list((ch.get("landed_data") or {}).get("domain", []))
            best = None
            for d in doms:
                t = gs.title(d)
                if t and (best is None or t.get("key", "z")[0] < best.get("key", "z")[0]):
                    best = t
            out.append({"id": v, "name": self._name(v),
                        "title": title_place(best.get("key", ""), best) if best else "?",
                        "rite": self._rite_name(ch["rite"]) if ch.get("rite") is not None else "?"})
        return out

    def _holy_sites(self, fid: str) -> list[HolySiteRow]:
        gs = self.gs
        faith = gs.faith(fid) or {}
        sites = (gs.raw.get("religion") or {}).get("holy_sites") or {}
        out = []
        for sid in _ensure_list(faith.get("holy_sites", [])):
            s = sites.get(str(sid))
            if not isinstance(s, dict):
                continue
            bar = gs.title(s.get("barony")) or {}
            county = gs.title(bar.get("de_facto_liege")) if bar.get("de_facto_liege") is not None else None
            holder = (county or bar).get("holder")
            hc = gs.character(holder) if holder is not None else None
            same = None if hc is None else gs.char_faith_id(hc) == str(fid)
            out.append(HolySiteRow(
                site_type=str(s.get("holy_site_type", "?")),
                place=title_place(bar.get("key", ""), bar) if bar else "?",
                holder_name=self._name(holder) if holder is not None else None,
                held_by_own_faith=same))
        return out

    def _holy_orders(self, fid: str, rid) -> list[dict]:
        gs = self.gs
        ho = (gs.raw.get("holy_orders") or {}).get("holy_orders") or {}
        out = []
        for oid, o in ho.items():
            if not isinstance(o, dict):
                continue
            mine = o.get("hired_by") == self.char_id
            same_faith = self._rite_faith(o.get("rite")) == str(fid)
            if not (mine or same_faith):
                continue
            hired = o.get("hired_by")
            out.append({
                "id": str(oid), "type": o.get("holy_order_type", "?"),
                "label": str(o.get("holy_order_type", "?")).removeprefix("ho_").replace("_", " ").title(),
                "founder": self._name(o.get("founder")),
                "hired_by_you": mine,
                "note": ("HIRED BY YOU" if mine else
                         (f"hired by {self._name(hired)}" if hired is not None else "unhired"))
                        + f"; founder {self._name(o.get('founder')) or '?'}; "
                          f"{len(_ensure_list(o.get('titles', [])))} holdings"})
        out.sort(key=lambda h: not h["hired_by_you"])
        return out

    def _situations(self) -> list[str]:
        db = (self.gs.raw.get("situation_manager") or {}).get("database") or {}
        return sorted({str(s.get("type")) for s in db.values() if isinstance(s, dict) and s.get("type")})

    def _christian_church(self) -> dict | None:
        db = (self.gs.raw.get("situation_manager") or {}).get("database") or {}
        for s in db.values():
            if isinstance(s, dict) and "christian_church" in str(s.get("type", "")):
                hist = _ensure_list(s.get("history", []))
                last = hist[-1] if hist and isinstance(hist[-1], dict) else {}
                phase = (last.get("catalyst") or {}).get("phase") if isinstance(last, dict) else None
                return {"type": s.get("type"), "phase": phase, "raw_keys": sorted(s.keys())}
        return None
