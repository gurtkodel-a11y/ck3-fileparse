# Work plan — week of 2026-12-07
**Theme:** bring Silk and Silver (merchant economy) into the **Steward** and By God Alone
(rites / personal tenets) into the **Councilor**.

## Status of inputs — read first

| Input | State |
|---|---|
| Latest assessments (playtest 4 and 5 incl. `plans/2026-07-05.txt`) | Read; needs below drawn from them |
| `mechanics/ck3_1_21_changes.md` + `ck3_1_21_reference/` | Read; **the main source for save structure** |
| 1.21 changelog (RTF → `mechanics/changelogs/1.21_changelog.txt`) | **Read and digested** (`1.21_changelog_digest.md`). It is the *shipped* behaviour and corrects the diaries (§A there). Covers Silk & Silver + free update; not the original By God Alone release notes |
| Developer diaries (Silk and Silver, By God Alone) | **Read and digested** (2026-12-07, after you added the PDFs): `mechanics/dev_diaries/silk_and_silver_digest.md`, `by_god_alone_digest.md`, `README.md`. Gaps: 3 PDFs are image-only (S&S #4 Republics, #203 Adventurers, BGA #3 Puppets pp. 6-10) and S&S #8 begins mid-article. |

Where diary and changelog disagree, **changelog wins** (control/opinion levels, 10 tax types, Company Direction, one commission route per merchant).
Items tagged **[diary]** are now backed by the digests; items tagged **[check]** mean the diary and our
1.21 save/game data disagree or the save field is unconfirmed, so verify before writing judgement logic.

(Side effect: to try the wiki I created a personal environment `ck3-fileparse` allowing two hosts; it didn't get
past their bot challenge, so you can delete it in Settings.)

## What the diaries add (design inputs, details in the digests)

**Steward — the economy rework hits every landed ruler, not just merchants:**
- Development became **prosperity** (wealth) + **settlement size** (1-10, gates district slots); control (levels −10…+10) and popular
  opinion (−4…+4) now trend to **baselines** (stationed troops/fortifications raise control baseline). This is the likely
  mechanism behind recurring "Berlin 7% control" style problems, so the Steward should report current-vs-baseline.
- **10 tax types** (changelog; diary said 11) replace the single tax; **tolls are commerce tax** (market owner = holder of the duchy-capital market).
- **Distribution routes** (duke+: 1/2/3/4 by tier; two markets you or a vassal own; carry basic goods; served before
  merchants) are the landed ruler's own trade tool; merchants fill the rest. Commission routes hire merchants for 10 years.
- Building **needs** can be faith-conditional (alcohol forbidden, Jain food needs) -> a Steward x Councilor cross-link.
- Monopolies, toll cooldown (36 months, per person), roads decaying after 24 months idle, merchant patron/charter system.

**Councilor — rites, personal tenets, and a global church state machine:**
- Characters/counties follow **rites**; tenet statuses Core/Permitted/Known/Prohibited; **divergence** (>=50 heretical
  territory, >100 instant heresy); head of rite vs head of faith (none under Chalcedonianism).
- **Spiritual fulfillment** (-100..100) has 7 Christian tiers (-95/-65/-30/0/+30/+65/+95) with concrete unlocks.
- **Puppets**: Court Chaplain compliant via hook / devotion / friendship / fear / family; non-theocrats need a clerical
  puppet to found rites, found monastic orders, build cathedrals.
- **Christian Church Situation** (7 chapters, participant groups, Great Schism track; 1066/1178 starts are post-schism).
- Existing playtest advice to re-check: "found a holy order" (now needs a theocrat or puppet), "no religious head" (head
  of rite), conversion (now Study Faith).

## What the assessments say the advisors need

**Steward (from playtest 5, 1088 plan, and playtest 4):**
- Berlin control stuck at 7% for 3+ check-ins; domain at its limit (6 holdings). The brief flags low
  control but cannot say *why* or whether trade/merchant income offsets it.
- Military and urban building categories absent in both playtests; the advisor can only say
  "category missing". No gold-income view exists at all ("Economy evaluator" is still the top
  evaluator gap in CLAUDE.md).
- Playtest 4 (Japan) is a densely populated multi-region save where merchant/company rulers are everywhere.

**Councilor (from playtest 5):**
- Faith strategy has been the main lever: Pomerelia holy war (fervor 91.2%), holy order founded,
  Pope relationship reset, Záštita's clerical vows. The brief reports fervor and nearby faiths but
  nothing about *how the ruler's own beliefs are configured*.
- Playtest 4's faith (pundarika) has no religious head; the brief only flags the absence.

## Known code gaps these features hit (from `ck3_1_21_changes.md` §6)
1. Rite never surfaced; faith tags shown raw; personal tenets (`playable_data.tenets`) unread.
2. Nothing reads trade (markets, routes, monopolies, roads) or merchant/company titles; relationships
   still labels companies like "C Merchant 762".
3. `game/` data is stale vs 1.21 (needs the refresh decision, §1 of that doc).
4. Prosperity shown in a column labelled "Dev".

## Day-by-day

### Mon — Decide the foundations (needs you, ~30 min)
- **Decision A:** refresh `game/` wholesale vs add only the new folders (`trade`, `trade_tasks`,
  `districts`, `spiritual_fulfillment`, religion `rite_types`/`tenet_types`). Recommendation: add the new
  folders only; defer the wholesale refresh because it breaks loaders keyed on old filenames.
- **Decision B:** which save do we validate against? Need a 1.21 save with (i) a player on the council
  era you care about and (ii) a merchant-heavy region. The 1.21 sample is a multiplayer Scandinavia
  save (884); playtest saves are 1.19. Ideal: a fresh playtest 4 or 5 save on 1.21.
- ~~Land the diary text~~ done 2026-12-07 (digests + §8 pointer). **Decision C (new):** which remaining
  `[check]` items you can settle in-game: changelog digest §E (good/bad control levels to quote, road decay timing,
  whether `company_purpose_family` is "Trader", tax-type fields). Company purposes/House-Unity question is
  already settled by the changelog.

### Tue — Steward groundwork: trade data layer **[save]**
- New `ck3/trade_data.py` (static: trade goods, categories, trader tasks, toll levels) — mirrors
  `maa_data.py` pattern.
- Resolve the open `good_balances` numeric-index → good mapping (verify: category total == sum of its goods).
- GameState indices: `markets`, `trade_routes`, `monopolies`, `roads`; per-ruler `trade_routes`;
  `title_by_key` for company titles (`title_type_merchant_family`).
- Fix company labelling in `relationships.py` via `title_name_data.name` (CLAUDE.md remaining gap).
- Test: unit tests against the sample JSON in `save_samples/`.

### Wed — Steward groundwork: economy evaluator (v1)
- New `ck3/evaluators/economy.py`: for the ruler — owned/commissioned routes (mode, primary good, gold,
  idle months), markets in the domain (need/surplus/toll), monopolies, merchant vassals
  (`tributary_merchant` contracts, company size/purpose), income/expense fields
  (`monthly_treasury*`, `liege_tax`, `gold_expenses`).
- Surface raw facts only (level 1). Flag unknown goods/modes rather than dropping them.
- Hook `economy_report` into `Council` (lazy, like the other reports).

### Thu — Steward advisor integration **[save]**, refine with **[diary]**
- `StewardBrief` gains: trade/market posture, idle routes, unmet building needs
  (`fulfilled_trade_good_needs`), monopoly holdings, merchant-vassal summary.
- Replace the thin "building gaps" logic with district/building-level reasoning where data exists
  (district types, `holding_construction` in progress, levels).
- Observations/priorities for: idle routes, low-aptitude traders vs task, unmet needs in the best
  holdings, toll level versus market surplus.  **[diary]** now supplies the rules to encode:
  - landed-ruler framing ("trade happens to you"): distribution-route eligibility/allowance by title tier
    (duke 1 / king 2 / emperor 3 / hegemon 4), commission routes, merchants as the way to get needs filled;
  - toll rules (6 levels, 36-month personal cooldown, exemptions; income is commerce tax);
  - control/popular-opinion **level and baseline** reporting (save already has `county_control_level`, `popular_opinion_level`), settlement size vs free district slots,
  food need; prosperity labelled as prosperity (fixes the "Dev" column);
  - tax mix across the 10 tax types (skill→tax mapping is in the changelog) **[check: save fields]**;
  - faith-conditional needs (alcohol, food) as a cross-advisor note.
  Numeric "good/bad" thresholds are still confirmed in-game with you, not invented.
- Validation: you compare the brief to the in-game Trade/Economy screens.

### Fri — Councilor groundwork: rites and personal tenets **[save]**
- Surface the **rite** for the ruler and key characters (`character.rite → rites.database → faith`),
  rite-level tenet status (core/known/permitted) next to faith tenets, `head_of_rite`.
- `tenet_types` / `rite_types` loaders (`ck3/religion_data.py`) for labels and the By-God-Alone
  tenets (`00_pam_tenets.txt`, 25).
- Read `playable_data.tenets`, `known_tenets`, `known_doctrines`, `current_spiritual_fulfillment`;
  add to `character_profile()` (fields + summary).
- Culture evaluator: stop showing raw faith tags; use faith/rite names.

### Sat — Councilor advisor integration
- `CouncilorBrief` gains: ruler's chosen vs available personal tenets, spiritual fulfillment level
  (via `spiritual_fulfillment/` tables), rite vs faith divergence among nearby rulers, holy orders
  (now keyed by rite; include founder/worldliness/tenet).
- Revisit the "no religious head" observation — heads exist per rite now, so check `head_of_rite`
  before flagging (playtest 4's pundarika case is the regression test).
- **[diary]** now supplies the content to encode (digest §6):
  - SF tier label + what the tier unlocks (Doomed ≤-95 … In Grace ≥+95) **[check thresholds vs
    `spiritual_fulfillment/` game data]**; personal tenets vs the ruler's traits (virtue/sin alignment);
  - Court Chaplain as puppet candidate: compliance conditions (hook / devotion / friend / fear / family);
  - rite divergence bands (≥50 heretical territory, >100 instant heresy);
  - Christian Church Situation: current chapter, main power, participant group, "what this phase means for you"
    (needs `situation_manager` reader); remember 1066/1178 starts are post-Schism;
  - corrected playtest advice: holy-order founding needs a theocrat or clerical puppet; conversion goes through
    Study Faith; usury doctrine ↔ merchant debts (also a Spymaster hook-inventory item).

### Sun — Buffer / validation / write-up
- Run `run_council.py` on the validation save; side-by-side with the game; log discrepancies.
- Update CLAUDE.md (new modules, DLC-coverage section, gaps closed).
- Capture follow-ups in `ideas/ideas.txt`.

## Expected back-and-forth (where I'll need you)
1. Mon decisions A, B and C (diary text is already in).
2. Anything the save can't tell us: what "good" looks like for routes, tolls, fulfillment levels.
3. Thu/Sat: in-game screenshots or numbers to validate the briefs.

## Explicitly out of scope this week
Roads-to-Power mechanics beyond what routes need; mercenary companies (existing known gap);
Marshal/Chancellor changes; wholesale `game/` refresh.

## Risks
- Structure was inferred from one multiplayer save; optional fields may differ in a normal save.
- `good_balances` index mapping is still unverified.
- Diaries are pre-release design statements and some numbers were explicitly non-final; where they
  conflict with the save/game files, the files win. Facts ship first, judgement thresholds only once confirmed.
- Diary coverage gaps: Republics (S&S #4), Adventurers, Puppets pp. 6-10, and the opening of "Trade in
  Practice" (monthly loop steps 1-3) are unread; the trade-balance formula is therefore unconfirmed.

---
## Progress log — 2026-12-07 (autonomous session, user away)
Decisions taken by me (reversible): **A** = additive only — loaders read `mechanics/ck3_1_21_reference/` as
fallback, `game/` untouched. **B** = no 1.21 save of the playtest characters is in the repo, so everything
was built and tested on synthetic fixtures shaped like the reference samples; **real validation is still owed**.
Done (all committed, `python3 -m pytest tests -q` green):
- Tue: `ck3/trade_data.py`, GameState trade tables/indices, company-title labels (`org_title_label`).
- Wed: `ck3/evaluators/economy.py`, `Council.economy_report`, `run_report.py --modules economy`.
- Thu: Steward brief "Trade & Economy" section; Prosperity labelling; negative-control / idle-route / unmet-need flags
  (only documented rules used; no invented "good/bad" thresholds).
- Fri/Sat: `ck3/religion_data.py`, `ck3/evaluators/faith.py`, `Council.faith_report`, Councilor "Your Rite & Beliefs";
  head-of-rite now prevents the false "no religious head" flag; holy-order advice corrected; real faith names in culture/military reports.
Not done: character_profile rite/tenet fields; `situation_manager` (Christian Church Situation) reader; tax-type fields;
good-index verification (needs a real market's `category_balances_by_key`); roads; Decision C in-game checks.
Next step for you: run `python run_latest.py --modules economy faith` on a 1.21 save and compare to the game.
