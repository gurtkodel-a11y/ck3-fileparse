# By God Alone — dev diary digest (for Councilor work)

> **Note:** the 1.21 changelog (`mechanics/changelogs/1.21_changelog_digest.md` §C) adds shipped details: a new
> *Precepts* doctrine category (dietary, alcohol, **usury**), tenet trade effects, rite-drift rebalancing, and
> "prohibited tenets lose popularity".  It does **not** contain the original By God Alone release notes, so SF tier
> thresholds and chapter effects below remain diary-sourced (`[check]`).

Condensed from the 9 diaries in `fullpdf_by_god_alone/` (full text extracts in `by_god_alone/*.txt`).
Diary numbers: #0 "Salve in Domino" overview (Mar 31 2026), #1 Tenets & Spiritual Fulfillment (Apr 27),
#2 Ecclesiastical Power & Rites (May 5), #3 Puppets & Theocratic Play (May 19; **image-only PDF — pages 1–5 read
visually, 6–10 not**), #4 Christian Church Situation (Jun 23), #5 Investiture Controversy (Aug 20), #6 Performance
(not summarised; technical), #7 (Almost) Everything Else (Sep 21), #8 Art/Music/Modding/Achievements (Sep 29).

**Tags:** `[diary]` designers' statement (may differ at release); `[save]`/`[game]` confirmed in
`mechanics/ck3_1_21_changes.md`; `[check]` compare diary and our data before relying on it.

---

## 1. The core idea: faith is practised, not possessed
Right to rule flows from God; Christianity-first expansion ("emphasis on Catholicism"), but Rites, tenets, spiritual
fulfillment and holy-site changes apply to **all** faiths. [diary #0]

### Four-level religion structure: Religious Family → Religion → Faith → **Rite**
- Characters and **counties follow a Rite** (not just a faith); rites belong to a faith.  Counties convert faster
  between rites of the same faith; metropolitans convert their region's counties. [diary #2]
  `[save]` `character.rite`, `county.rite`, `rites.database[*].faith` ✓.
- Rite effective tenets = the faith's effective core tenets when it is the main rite. `[game]`
- Islam is reorganised into rites (Sunni/Shia schools etc.); Chinese religions can be rites under a parent. [diary #2, #8]

### Tenets
- Every tenet has a **faith/rite-wide effect** and a **personal effect** (only for characters who adopt it).  ~26 new
  Christian tenets (Peace of God, Apostolic Succession, Transubstantiation, Hesychasm, Scholasticism, Simony,
  Mortification of the Flesh, Dulia, Anachoresis, Philanthropia, Ora et Labora…); old tenets get personal effects too. [diary #1]
  `[game]` `00_pam_tenets.txt` = 25 new tenets ✓.
- **Status** per rite: **Core / Permitted / Known / Prohibited** (+ Unknown = faith hasn't heard of it).
  Characters also have a "known" pool.  Tenets become Known through characters (clergy preaching, Ecumenical Councils,
  Study Faith, travel/foreign guests).  Promotion to Permitted/Prohibited/Core is by Ecumenical Council or Head of Faith
  (Catholic: Papal Bull). [diary #1, #2]  `[save]` rite `tenets[{tenet,status: core|known|permitted}]` ✓ (no "prohibited"
  seen in our sample — `[check]`).
- **Personal tenets:** adopting a Permitted/Core tenet is safe; adopting one *Known to you but not your faith* risks
  anathema; adopting a **Prohibited** one must be secret — discoverers get a Hook.  Dropping a Permitted tenet for
  another has a cost; dropping Core/Prohibited costs Stress.  Convictions leak to family/court who may adopt them;
  AI more likely to found rites around tenets they hold.  Number of personal tenet slots is limited
  (dynasty perk "A Faithful Flock" adds one). [diary #1, #7]  `[save]` `playable_data.tenets / known_tenets /
  known_doctrines` ✓.

### Spiritual Fulfillment (SF): −100 … +100, internal to the character
Tracks how closely life matches the faith's ideals (distinct from **Piety**, which is outward respect).  Moves via
(1) personal tenet choices (aligned with the character's virtue/sin traits — virtue-matching tenets weigh ×2),
(2) religious acts (pilgrimage, confession), (3) event choices. [diary #1]  `[save]` `playable_data.current_spiritual_fulfillment` ✓.

**Christian tiers (thresholds from the diary):**
| SF | Tier | Notable effects |
|---|---|---|
| ≤ −95 | Doomed | much higher stress gain; murder schemes cost no stress; hostile schemes vs clergy free; may fabricate hooks on own Court Chaplain |
| −65 | Forsaken | free rein vs clergy, smaller stress multiplier |
| −30 | Troubled | only Chaplain-hook permission |
| 0 | Penitent | neutral |
| +30 | Absolved | hostile schemes vs clergy cost extra SF; Befriend your Chaplain |
| +65 | Settled | better stress drain; Befriend Head of Rite; Act of Devotion decision |
| +95 | In Grace | best stress reduction; Mentor in Spiritual Fulfillment decision |
Non-Christian faiths: simpler **3-tier** fallback that only swings stress. `[check]` exact thresholds against
`game/common/spiritual_fulfillment/` before shipping labels.
Related: **Study Faith** scheme replaces the old conversion path (learn tenets/doctrines, or convert with a penalty
smoothed by theological overlap); **Last Rites** decision (heir gets modifiers based on institution supported;
event reflects SF). [diary #1]

---

## 2. Church structure, rites and divergence [diary #0, #2]
- **Ecclesiastical (clerical region) titles**: Archdioceses (West) / Patriarchates (East), following Roman provincial
  borders, shaped differently per bookmark (867/1066/1178); the Head of Faith can create/merge them.  Holder
  (archbishop/patriarch) oversees bishops, takes a share of bishopric taxes, runs church Great Projects, enforces teaching.
  `[save]` `clerical_region_manager` ✓.
- **Clerical Appointment score** picks the next archbishop from local clergy; Head of Faith can override (parachute a Cardinal).
- **Grand Cathedrals** = Great Projects (~30 years), built anywhere but mostly at archdiocese seats; funded by the
  archbishop plus contributions from lieges/vassals/allies; becomes a clerical **Domicile**; raises the archbishop's weight.
  Holy Sites are now **dynamic** (Head of Faith blesses a Great Building containing a relic).
- **Ecclesiastical government & Treasury:** tithes flow bishops → archbishops → Pope; Treasury is separate from gold and
  spendable only on church business (title creation, holding construction, mercenaries, Holy Order endowments,
  Councils, cathedrals).  **Ecclesiastical Lease** = temple-holding contract.  Secular ruler decision **Levy the Tithes**
  extracts a one-shot tribute from clerical vassals (large Piety cost; expect papal reaction).  Theocrats can be Court
  Chaplains (two income streams). `[save]` `religion.theocracy_lease_contract_type`, ecclesiastical government ✓.
- **Founding a Rite** (clergy only: Patriarch/Archbishop/Head of a Holy Order, or via a Puppet): pick tenets to elevate/demote and
  doctrines to swap; each change costs Piety scaled by parent Fervor; UI predicts **Divergence**.
  **Divergence ≥ 50 → potentially heretical** (Papal Bull can name it Heresy; head may submit or become its own faith);
  **> 100 immediately** heretical faith.  Powerful rites can turn **Schismatic** (crisis → possible schism). Creating a new
  faith now flows through rites; the old "stockpile Piety, design faith" route is gone.
  `[save]` `faiths.database[*].changes`, rite `origin_rite`, `convert`, `enabled` ✓.
- **Rite scripted history:** rites can be activated on a date; script can move rites between faiths. [diary #8]
- 867 start: most Christians are one faith, **Chalcedonian Christianity**, split into rites (Roman/Carolingian, Insular,
  Mozarabic, Greek, Slavic [Cyril & Methodius story], Georgian…); Head of Faith absent until the **Great Schism**.
  **1066 and 1178 starts: Schism already happened** (Catholic vs Orthodox treat each other as *Astray*, not Hostile). [diary #0, #7]

## 3. Puppets (secular ruler's route into church matters) [diary #3, #0]
A **Puppet** is a real NPC who acts per your orders; costs/consequences fall on *them*.  Your **Court Chaplain** is the
persistent candidate; **Compliant** requires a condition: Hook, very high Devotion level, friend/lover, fear, or family.
Via a compliant chaplain: found a Rite (if Rite Head), plan/build Grand Cathedral with Church Treasury, Mass-convert
neighbouring pagans, excommunicate in same archdiocese, request new clerical region, elevate to See, make Head of Faith where none
exists.  Second puppet type: the **Pope**.  Cardinalate route: make a kinsman Court Chaplain → *Request Cardinalate for
Court Chaplain* → he becomes your clerical puppet. [diary #3, #7]
`[check]` — Diary #3 pages 6–10 (Playing as Pope/other clergy) not read.

## 4. Christian Church Situation (global state machine) [diary #4, #5, #7]
Seven **Chapters**, each of a type; progress by **Catalysts** (1,000 pts to take over; "Guide the Christian Church"
decision = +75 toward a chosen chapter, 10-year cooldown):
| Chapter | Type | Highlights |
|---|---|---|
| Fragile Unity | Instability | 867 opener; easy rite swaying; Levy the Tithes decision |
| Saeculum Obscurum | Crisis | cheaper councils/indulgences; secular rulers can appoint own chaplains; clergy may marry; Great Schism concludes here |
| Conversion Phase | Zeal | main-power faith converts counties +50%, others −25%; bulls half price; Mass Rite Conversion project |
| Reform Phase | Instability | cheaper excommunications; legatine missions; monastic patron investment |
| Investiture Controversy | Crisis | 30-year countdown to Investiture Council (Spiritual vs Temporal Revocable appointment); "Investiture Conflict" CB; secular rulers lose county control |
| Crusade Phase | Zeal | GHW cooldowns cleared; cheaper holy orders/MaA/religious wars; Pope may proclaim Kingdom of Heaven |
| Concord | Stability | faster cathedrals; mend Great Schism; heretics may seek communion |
Participant groups: Clerical vs Secular × Main Power vs Secondary × Ecumenical vs Heretic (6 groups); **Main Power** = the
Christian faith with most counties, recomputed dynamically.  Great Schism is a separate track while Chalcedonian.
**Bulls** (Catholic head only): Call a Crusade (≥60 fervor, spiritual head, no GHW in progress), Declare a Heresy,
Permit a Tenet (fervor loss), Forbid a Tenet (fervor gain).  `[save]` `situation_manager` ✓ (not yet read by us).
**Conditional clerical appointment** doctrine (default at start): both secular and clerical sides may appoint freely;
replacing a chaplain lowers his opinion and pushes the situation toward Investiture/Saeculum; replacing an archbishop
applies "Meddling in Clerical Appointments" and a decade of clergy-wide opinion penalty.

## 5. Orders, saints, cardinals, antipopes [diary #0, #7]
- **Holy Orders split:** *Military* (lease castles/cities; hireable vs Hostile/Evil faiths) vs *Monastic* (lease temples;
  champion one core tenet; give patrons Piety + SF; no levies).  Every order has its own **Rite**; both can expand.
  `[save]` `holy_orders[*].rite/tenet/holy_order_type/worldliness` ✓.  *Found Monastic Order* needs a theocracy **or a clerical puppet**.
  Interactions: Bestow a Monastery, Donate, Ask to Take Monastic Vows (Devoted trait), Patronize Monastic Movement.
- **Saints:** canonization decision (2 steps; needs Dulia Permitted/Core for Christians; ancestor with a virtue and no sin
  trait); cost scales with dynasty saints; Head of Faith may refuse; tomb → travel POI; *Extract a Relic* (≤4 per saint).
  Non-Christian equivalents (Wali, Divus, Siddha, Kami…).
- **College of Cardinals** (≤70, alert <15): papabile archetypes Pious / Populist / Powerful; secular lever = puppet
  cardinal + Increase Papabile Score / Influence Vote; new Pope's rite can become the mainline and change a core tenet.
- **Antipopes**, Great Schism Cause/Prevent decisions (not available at 1066/1178 — schism already occurred), Servants of God
  dynasty legacy track (extra tenet slot, cheaper church holdings, cardinal odds…).

---

## 6. What this means for the Councilor brief (candidate content)
Facts we can read [save]; thresholds/labels `[check]`:
1. **Ruler's rite and faith** (not just faith), rite-level tenet statuses, head of rite, **divergence** from mainline if computable.
2. **Personal faith:** chosen vs known vs available tenets, slot count, SF value + tier label, any tenet conflicting with traits.
3. **Court Chaplain as puppet candidate:** who, compliance condition (hook/devotion/friend/family), clerical region membership.
4. **Clerical landscape in the realm:** archdiocese(s) overlapping the realm, archbishop identity/loyalty, cathedral projects.
5. **Christian Church Situation:** current chapter, main power, schism state, player's participant group → "what this
   phase means for you" (cheaper X, risk Y).
6. **Holy orders / monastic patronage;** saints in family; relics; cardinal kin.
7. **Cross-advisor:** usury doctrine → merchant debts; alcohol/other rite parameters → building needs (Steward).
8. Fix existing assumptions: "no religious head" must consider **head of rite** and the no-head-until-schism rule;
   "found a holy order" advice must note the puppet requirement for non-theocrats.
