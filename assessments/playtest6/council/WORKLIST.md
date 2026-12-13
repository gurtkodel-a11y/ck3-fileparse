# Playtest 6 worklist — Sigurdr, Duke of Sjælland (from the 867-02-11 holding council)

Next session: do **1 (Consort briefing)** first, then **2 (Councilor briefing)**.
Each item says what to find, where the data likely lives, and how the player validates it in game.
Facts vs. interpretation stay separated; no plans are made for the player (they set goals).
Context files (branch `trade-market-report`): `assessments/playtest6/council/867-02-11_holding_council_{DOSSIER,BRIEFS,REPORTS,LOG}.md`.
Decisions so far: `867-02-11_council_DECISIONS.md` (this folder). Idea notes: `ideas/ideas.txt`.

## 1. Consort briefing — Bléja of Northumbria (id 19356) and the household
Surface (validate against the character, family and house screens):
- [ ] Skills/traits, seat fit, faith (Christian) and culture (Anglo-Saxon) vs. the ruler's.
- [ ] Her opinion of Sigurdr (-15 seen) and every modifier behind it; his opinion of her.
      Needs opinion parsing (`raw["opinions"]`, fields `owner`/`target`; not yet parsed).
- [ ] Her kin: Élla (father, Duke of Northumbria, mutual rival AND ally), Ecgwyn (mother),
      Élfgar (brother, Count of Annandale, Élla's heir). Which alliances depend on the marriage.
- [ ] Children: Knud (9, heir, martial focus), Alof (7F, diplomacy focus), Þóra (3F): traits,
      guardians/wards (Wards and Wardens), friendships, education; succession effect of
      male-preference + partition law.
- [ ] Concubine Þuríðr (id 48374): the conflict with Bléja; pregnancy/fertility state; offspring.
- [ ] Betrothal/marriage candidates for Knud and Alof (hook into `run_matchmaker.py`).
- [ ] House af Sigurdr: renown, legacies, members, adult males (few: Sigurdr and Knud),
      who heads whom. (Dynasty depth is thin in current tools.)
- [ ] Culture: traditions, culture head (Björn Munso), what the children inherit.
- [ ] Fix known mislabel: profile "Dynasty head: id X (you)" for unlanded courtiers.
- [ ] Open question for the player: does Bléja stay in the council consort seat?

## 2. Councilor briefing — Dan (id 39769, Court Chaplain) and faith
Surface (validate against the faith window):
- [ ] **Tenets** — print "none" for Norse pagan: almost certainly a parse gap. Find where the
      save stores them; also stop truncating doctrines ("...").
- [ ] Rite vs. faith, spiritual fulfillment + tier, head of rite, holy orders (`faith.py`, 1.21;
      not yet validated against a real 1.21 save of the player).
- [ ] Holy sites: existence, holders, which are near the realm.
- [ ] Fervor (50) and trend if stored; piety banked (759) and what it can buy.
- [ ] Realm religious makeup: non-pagans at court/realm (Bléja is Christian); per-county faith.
- [ ] Neighbouring faiths; "hostile" relation (needs doctrine cross-reference; still uncomputed).
- [ ] Chaplain contribution beyond skill fit (puppet ingredients); faith actions as facts only
      (holy war CBs, conversion, reformation).

## 3. Open questions the player left (answer from the save or in game)
- [ ] **Björn Munso kinship trace**: why he is 4th in the succession line; can the family-member
      alliance prompt reach him? (Walk `family_data` from Sigurdr id 19160; needs the save.)
- [ ] Which powerful vassal triggers `action_powerful_vassal_not_on_council`?
- [ ] Loan terms (size, interest, repayment) — check in game before accepting; not in the save data we read.
- [ ] Which debt-modifier set applies at -11 gold (`debt_level_*` vs `treasury_debt_level_*`)?
- [ ] Which county's control to raise first (Sjælland 30%, Fyn 35%, Lolland-Falster 35%)?
      Does control affect trade-route income? (Unchecked.)

## 4. Standing plans and directions (player decisions, not tool output)
- Defensive vs. Jylland (Bagsecg); economy and control at home; forts later (expensive).
- Loan -> infrastructure + control; commission a salt route (salt 10, source Kołobrzeg, 3 road-steps);
  raiding later to help repayment (yield not modelled yet).
- Alliance with Björn preferred over pressing Uppland claims; NO alliance with Bagsecg.
- Long-term: create the Kingdom of Denmark and vassalize Bagsecg.
- Kjartan stays physician (seneschal maybe later). No active spying for now; watch Élla, Frirek, factions.

## 5. Tool and evaluator work
- [ ] Raiding planner: reachable targets, risk vs. yield, route plotting; model raid_army fields
      (see `ideas/ideas.txt`).
- [ ] Opinion-score parsing (blocks consort and vassal-faction work).
- [ ] From the LOG "C list": relationships title labels ("Raniriki"), own-children house-head hooks
      in the Spymaster output, Marshal/Chancellor threat ranking by reachability (not raw power),
      empty Councilor brief, "Domain 7/4" meaning unverified.
- [ ] Still-open gaps: House/dynasty depth, mercenaries, artifacts, ward relation subtypes.
- [ ] Merge housekeeping: playtest6 council files live on `trade-market-report`; decisions/worklist
      live on `ccr-4692fac4-s0374c`. Combine when convenient.
