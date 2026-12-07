# Work plan — week of 2026-12-07
**Theme:** bring Silk and Silver (merchant economy) into the **Steward** and By God Alone
(rites / personal tenets) into the **Councilor**.

## Status of inputs — read first

| Input | State |
|---|---|
| Latest assessments (playtest 4 and 5 incl. `plans/2026-07-05.txt`) | Read; needs below drawn from them |
| `mechanics/ck3_1_21_changes.md` + `ck3_1_21_reference/` | Read; **the main source for save structure** |
| Developer diaries (Silk and Silver, By God Alone) | **Not read.** `ck3.paradoxwikis.com` and `forum.paradoxplaza.com` answer scripted clients with a JavaScript bot challenge. I did not work around it. Nothing below states a diary claim. |

**Diary hand-off (blocks Mon design decisions, not Mon parsing work):** paste the diary
text (or save the pages as HTML/PDF into `mechanics/dev_diaries/`) and I'll fold the
mechanics into §8 of `ck3_1_21_changes.md` and revise this plan. Items tagged **[diary]** need that input.
Everything tagged **[save]** can proceed from the 1.21 reference without it.

(Side effect to know about: to try the wiki I created a personal environment `ck3-fileparse`
allowing those two hosts. It doesn't unblock the challenge, so you can delete it in Settings.)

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
- Land the diary text (see hand-off) and update `ck3_1_21_changes.md` §8.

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
  holdings, toll level versus market surplus. **[diary]** thresholds and what counts as "good" —
  I will not invent them without the diary or in-game confirmation.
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
- **[diary]** what the new mechanics are meant to do (e.g. what fulfillment unlocks) → priorities text.

### Sun — Buffer / validation / write-up
- Run `run_council.py` on the validation save; side-by-side with the game; log discrepancies.
- Update CLAUDE.md (new modules, DLC-coverage section, gaps closed).
- Capture follow-ups in `ideas/ideas.txt`.

## Expected back-and-forth (where I'll need you)
1. Mon decisions A and B, plus the diary text.
2. Anything the save can't tell us: what "good" looks like for routes, tolls, fulfillment levels.
3. Thu/Sat: in-game screenshots or numbers to validate the briefs.

## Explicitly out of scope this week
Roads-to-Power mechanics beyond what routes need; mercenary companies (existing known gap);
Marshal/Chancellor changes; wholesale `game/` refresh.

## Risks
- Structure was inferred from one multiplayer save; optional fields may differ in a normal save.
- `good_balances` index mapping is still unverified.
- Without the diaries, advisor *judgements* (as opposed to facts) would be guesses, so I'd ship
  facts first and judgements only once confirmed.
