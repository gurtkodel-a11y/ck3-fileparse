# CK3 1.21 ("Florin") — structural changes for the parser/evaluators

Working reference for investigating the DLC/patch-driven changes in how saves
are laid out.  Written 2026-12-06 from a 1.19.0.6 save (playtest5) vs a 1.21.1.1
multiplayer save (Sigurdr, 884.11.13).  **Not exhaustive** — it is a map of
where to dig, with the evidence behind each claim.

Confidence tags used below:
- **[save]** seen directly in the 1.21.1.1 save (structure and/or sample values)
- **[game]** read from Paradox's game files / `.info` docs (1.21.1.1 install)
- **[guess]** inference or hypothesis — verify before relying on it

Related memory-level summary: parser fixes already landed in commit `66de45c`
(rites→faith, `max_power`, district buildings, prosperity).  Those are only the
*first, minimal* fixes — see "What the code still gets wrong" at the bottom.

---

## 0. Files that go with this document

```
scripts/save_structure_diff.py          re-runnable shape-diff tool (see its docstring)
mechanics/ck3_1_21_reference/
  save_structure/
    diff_1.19.0.6_to_1.21.1.1.md        grouped new/removed/changed save paths
    paths_1.21.1.1.txt                  every shape path in the 1.21 save (grep me)
  save_samples/
    samples_trade_districts_religion.json   real records: markets, routes, rites, faiths, merchants...
    samples_enumerations.json               censuses: route modes, tasks, goods, top-level keys...
    murchad_1066_trade_records.json         untrimmed Munster market (Sep vs Dec), routes incl. a commission,
                                            client merchant + company title + tributary contract, council tasks
    murchad_1066_12_17_market_fixture.json.gz   pruned save (922 markets, 829 routes) that MarketEvaluator runs on
                                            with no save: scripts/extract_market_fixture.py (build / load_fixture);
                                            test: python -m unittest tests.test_market_fixture
  buildings/ districts/ trade/ religion/    Paradox's own *.info docs + a few small data files
  misc/game_file_inventory_1.21.1.1.txt     file names of the new game-data folders
```

**Caveats on the structure diff** (read before trusting it):
- It compares *different game dates and different worlds* (1070 Bohemia vs 884
  Scandinavia), so some "new/removed" paths are just content that happened to
  appear (event keys, dated `history`/`changes` entries, per-year keys).
- Collections are sampled (first 150 entries), so optional fields can look
  new/removed by chance.  Anything important should be confirmed by reading a
  specific record.
- Dated keys (e.g. `faiths…changes.883.1.14`) are noise; ignore them.

## 1. The repo's `game/` data is stale (important)

The repo's `game/common/` predates 1.21 structurally, not just in content.
Comparing with the install (`C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings III\game`,
version 1.21.1.1 per `launcher/launcher-settings.json`):

**Folders in the install but absent from the repo** (15, ~1.8 MB total):
`districts`, `trade`, `trade_tasks`, `trade_goods_graphics`, `spiritual_fulfillment`,
`holy_orders`, `roads`, `puppets`, `law_groups`, `title_types`,
`confederation_aspirations`, `holding_sprawl_patterns`, `holding_sprawl_graphics`,
`menu_scenes`, `morpheme_strip_rules`.

**Reorganised folders** (same topic, different layout):
- `buildings/` — repo: 22 flat files (`00_castle_buildings.txt`, `00_standard_economy_buildings.txt`…).
  Install: 87 files in sub-folders `holding_buildings/`, `holding_district_buildings/`,
  `regular_district_buildings/` (19 files), `resource_district_buildings/` (~37 files, one per
  trade good), `entrepot_district_buildings/`, `trade_post_buildings/`, `great_district_buildings/`,
  `special_buildings/`, plus `regular_primary_buildings.txt`, `pam_buildings.txt`.
- `religion/` — repo: `doctrines, fervor_modifiers, holy_sites, religions, religion_families`.
  Install: `doctrine_category_types, doctrine_group_types, doctrine_types, faith_types,
  holy_site_types, religion_family_types, religion_types, rite_icons, rite_names, rite_types,
  tenet_types`.

**Consequences for existing loaders:** `ck3/province_data.py::_BUILDING_FILE_CAT` keys on the
*old filenames*, so district/resource buildings are uncategorised (a prefix heuristic,
`terrain._district_building_category`, papers over this).  Anything reading
`game/common/religion/…` would also be looking at the old layout.
**Decision pending (user):** refresh `game/` wholesale vs. add only the new folders.  A wholesale
refresh will break loaders keyed on old filenames (buildings first) and needs loader updates.

## 2. Buildings, districts, holdings

**Game concept [game]:** a *holding* now contains *districts*; districts contain *buildings*.
`district_type` has a `type` ∈ `regular/special/duchy_capital/holding/great_district/trade_post/entrepot`,
a `primary_building`, a list of `buildings` (first levels buildable inside), and
`can_be_replaced`.  Resource districts exist per trade good (grain, silk, salt…).
Docs: `ck3_1_21_reference/districts/_districts.info`, `buildings/_buildings.info`.

**Save layout [save]:**
```
provinces[<map_province_id>].holding = {
    type: tribal_holding | castle_holding | …
    districts: [id, id]            # regular district slots; 4294967295 = empty slot sentinel
    regular_district_slot_limit: 2
    holding_district: <id>         # the holding's own district
    resource_district: <id>        # the trade-good district (e.g. grain_district)
    entrepot_district: <id>, entrepot_district_type: entrepot_location_district
    special_district / special_district_type   # (when present)
    holding_construction: { building, district_index, building_index, start_time, days,
                            cost:{gold,prestige}, character, owning_title }   # build in progress
    levy, garrison, income, barter_goods }
districts.database[id]  = { type: "grain_district", buildings:[bid, bid], owner: <char/title id> }
buildings.database[id]  = { type: "grain_resource_building_1",
                            fulfilled_trade_good_needs:[{fulfilled_trade_good_needs: unmet_building_need|completely_met_building_need,
                                                         trade_good_fullfilment_instances:int}…],
                            building_constructor, disabled }
```
Note the typo `fullfilment` is the real key.  The 1.21 holding record has no `buildings` list any more
(checked on province 63), which is why the old slot-based reader saw empty holdings.

**Scale [save]:** 18,559 districts (226 distinct district types; most common `villages_district`,
`castle/city/temple_holding_district`, `religious_community_district`, `tribal_holding_district`),
34,199 buildings (756 distinct types).
**Levels [save]:** building type names end in a level: census of trailing level — L1 30,419; L2 3,608;
L3 127; L4 19 (`market_fairs_1/2`, `grain_resource_building_1..4`).  The two naming families seen:
`*_01/_02` (`castle_01`, `pb_*_01`) and `*_1/_2/...` — **[guess]** `pb_*` = "primary building" of a district.
**Buildings have *needs*** — each building lists trade-good needs and whether they're met
(this is the bridge to the trade system, §3).
**Tribal example [save]:** Sjælland (province 63) had 1 holding district (`tribal_holding_district`),
a `grain_district`, and an `entrepot_location_district`; Fyn also had a
`tribal_economy_prestige_district`.

**Open questions:**
- Per-building effect values / costs now live in the new building files (`buildings/**`), not parsed anywhere.
- How `regular_district_slot_limit` is raised; what `domain_limit_grace_period` (new holding key) does.
- Whether level-N buildings replace or stack with level N-1 (save shows only the current type).

## 3. Trade, merchants (Silk and Silver, per the user)

The user attributes this overhaul to the Silk and Silver DLC (trade goods as a major tracked system, routes,
merchants, playable merchants).  The save does contain all of that; I have **not** verified which DLC owns
which structure (the save lists both Silk and Silver and Roads to Power among its DLCs).  **[save]** unless tagged.

**Markets** — `trade_markets.database[id]` (922 in the save; roughly one per duchy):
`{ location, duchy, titles:[…], trade_routes:[ids], good_balances:{<good_index>:{need, import_only_need,
production, surplus, import, export, distribution_import, exploitative_exports, total_production,
entrepot_production}}, category_balances_by_key:{trade_category_X:{same fields}}, imported_category_sources,
modifiers, toll_level, next_toll_change_date, last_toll_change_enactor, toll_exceptions }`.
- 14 categories seen in markets: alcohol, base_metals, beasts_of_burden, carpentry_supplies, cereals,
  clothes, comforts, fabrics, incense, jewelry_materials, luxury_consumption, luxury_items, meat,
  precious_metals.
- **`good_balances` is keyed by a numeric index (0–43), not a name.  [save+game]** The index is the 0-based
  position of the good in the install's `common/trade/trade_good_types/basic_trade_goods.txt` (44 goods).
  Confirmed on Murchad 1066.9.25, Munster market (id 23): index 11 export 38.5 = a route's cattle buy;
  index 40 import 25 = a route's salt sell.
- **[guess, from the same market's arithmetic]** `total_production` = output; `production`/`surplus` = what is
  left after local use (before exports); `need` = demand local output didn't cover (met by `import`).
- `location` is a barony *title* id (Munster: b_waterford).  `titles` are the member barony title ids.
- Commissioning (`character_interactions/11_gdp_merchant_interactions.txt`): costs prestige, lasts 10 years,
  client merchants only, and only goods with an unfulfilled need in the chosen market.
- Commission route in the save (Murchad 1066.12.17, route 818): `mode: commission`, `owner` = merchant,
  `commissioner`, `commission_expiration`, no `gold` key.
- **Reach [inference]:** shortest path over `common/roads/road_types` (cost = provinces - 1) from the market:
  every good the player was offered had a spare surplus within 13; every one not offered, 17 or more.
  `NTrade.BASE_MAX_TRADE_ROUTE_LENGTH = 10` before bonuses.  The real test is engine code
  (`can_create_commission_trade_route`).
- `company_size_small` displays as "Aspiring Business" (medium "Trade Establishment", large "Prominent Company").
- Toll levels defined in `trade/_toll_levels.info`.

**Routes** — `trade_routes.database[id]` (890): `{ owner, mode, created, path:[province ids], roads:[road ids],
trade_markets:[…], trade_goods:[…], focus_type, primary_good, gold, idle_months, transactions:[{trade_market,
trade_good, type:buy|sell, amount, price_per_unit}], demand:[…], modifier, commissioner, commission_expiration,
trader:{character, task, aptitude:[{level}…], trade_route}}`.
- Modes: `distribution` 171, `profit` 578, `commission` 136.
- Trader tasks: `oversee_caravans` 420, `negotiate_deals` 77, `manage_competition` 73 (matches
  `trade/00_trade_tasks.txt`, where aptitude is computed from skills — e.g. negotiate_deals = diplomacy+learning).
- `focus_type` = the good a profit route targets (salt, incense, textiles, furs…).
- 43 distinct goods appear: alum, amber, beer, books_paper, cattle, ceramics, cheese, copper, cotton, dyes, fish, flax,
  fruit, furs, gems, glass, gold, grain, hemp, honey, horses, incense, iron, ivory, jade, jewelry, leather, meat,
  medicaments, millet, oil, rice, salt, silk, silver, spices, stone, sugar, tea, textiles, wine, wood, wool.

**Monopolies** — `trade_monopolies.database[id]` (36): `{owning_character, owning_title, trade_market,
trade_good_category, name}` (e.g. "Bendahara Luxury Items Monopoly").
**Roads** — top-level `roads.database[id]` (4,201): `{type:"aachen_to_cologne_road", tier, trade_routes:[…],
upgrade_start_date, decay_start_date}`.  Game data: `common/roads/`.

**Merchants as rulers [save]:**
- Government `merchant_government` (487 rulers in the save); vassal contract group `tributary_merchant` (485).
- Their "realm" is a **Company** title: `title_type_merchant_family` (1,777 titles; key
  `c_merchant_<name>`, display name like "Jaradaid Company", `date=9999.1.1`).  These are what the
  old reports mislabelled as "Lord of C Merchant 762".
- Laws seen: `company_size_medium`, `company_purpose_family`, `merchant_succession_law`, `male_preference_law`.
- Ruler fields: `landed_data.trade_routes:[ids]`, `trade_competitiveness`, `barter_goods`, `diplo_centers`,
  `liege_tax`, `gold_expenses`, `monthly_treasury*`; `alive_data.treasury*`.
- Tributary contract shape: `{vassal, liege, date:"1.1.1", levels:{0:1,"":[4]}, contract_group:"tributary_merchant"}`.
- Merchant levy is trivial (strength 1–2) — they matter for gold/trade, not war.
- `task_contracts.database[id]` (type e.g. `promote_goods`, `employer`, `owner`, `tier`, `status`): the
  contract/commission layer.  Not explored.
- Also nearby new systems: `mercenary_company_manager` (companies = `title_type_mercenary_company`, 559 titles,
  `mercenary_government` 546 rulers), `title_type_noble_family` (1,396), `title_type_landless_adventurer` (129).

**Open questions:** how a *player* merchant's income/route profit is computed from `transactions`/`gold`;
how `good_balances` indexes resolve; how a county's `potential trade goods` map to districts
(`trade/county_potential_trade_goods`); what `modifiers`/`toll_exceptions` hold.

## 4. Religion: faith vs rite, tenets (By God Alone)

**Core change [save]:** a character no longer has `faith`; it has **`rite`**.
```
character.rite -> rites.database[rite].faith -> faiths.database[faith]      (faith.religion -> religion.religions[n])
county_manager.counties[c].rite        # counties carry a rite too (culture + rite)
```
(`living[].faith`, `secret_faith` are gone in the diff; **[guess]** a `secret_rite` equivalent may exist — not checked.)

**Faith record** `faiths.database[id]` [save]: `faith_type, religion, main_rite, organization, holy_sites,
eminent_holy_sites, tag, name, adjective, adherent(_plural), color, icon, fervor, religious_head,
tenets:[{tenet, status:core}], tenet:[…] (core keys again), doctrine:[…], changes (dated)`.
**Rite record** `rites.database[id]` (152 rites vs 104 faiths): `{rite_type, faith, founder, head_of_rite,
origin_rite, convert, enabled, override_name, source, variables, data:{tag,name,…,fervor,religious_head,
tenets:[{tenet, status: core|known|permitted}], tenet:[…], doctrine:[…]}}`.
- A rite's `tenets` carry richer status than the faith's: Norse faith 41 lists 1 core tenet
  (`tenet_warmonger`), while its main rite 100 lists `bhakti, warmonger, gruesome_festivals` as **core**
  and `legalism, religious_legal_pronouncements` as **known**.  **[guess]** *rite tenets are what the player
  effectively experiences; faith tenets are the common base* — the game file confirms "if this is a faith's
  scripted main Rite, [its tenets] are the faith's effective core tenets" (`religion/_rite_types.info`).
- `head_of_rite` is per rite (for Norse rite 100 it was the culture-head-like id 16916 in 867, then Bagsecg
  17482 by 884).  `faith.religious_head` is the old "head of faith" (often `4294967295` = none).
- Game data: `religion/rite_types/*.txt` define rites (`faith`, `cultures`, `tenets`, `doctrines`,
  `tenet_selection_pair {requires_dlc_flag = by_god_alone, tenet, fallback_tenet}`); `rite_names`, `faith_types`.

**Personal tenets [save + game]:** `living[].playable_data` now has
`tenets:[…]` (the ruler's **chosen personal tenets**, e.g. `tenet_warmonger, tenet_legalism`),
`known_tenets:[…]` (pool they can pick from), `known_doctrines:[…]`, `current_spiritual_fulfillment:int`.
Game data: tenets define `can_pick_as_personal_tenet`, `personal_tenet_modifier`, `personal_tenet_parameters`
(`religion/_tenet_types.info`).  `tenet_types/00_pam_tenets.txt` holds the new By-God-Alone tenets (25).

**Spiritual fulfillment [game+save]:** per-religion-group level tables (`spiritual_fulfillment/`, e.g.
`christian_fulfillment` with `level{threshold, modifier, flags}`); the ruler's current value is
`playable_data.current_spiritual_fulfillment`.  Mechanically unexplored.

**Other religion-adjacent structures [save]:** `holy_orders.holy_orders[id] = {rite, title, titles, founder,
worldliness, holy_order_type, tenet}` (holy orders belong to a *rite*, and have a tenet);
`organization_manager.database[id] = {faith, coat_of_arms_id}`; `clerical_region_manager`; `faiths.saints`;
`religion.religions[n].theocracy_government_type`, `theocracy_lease_contract_type`.

## 5. Other structural changes noticed (lower priority)

- **County prosperity** replaces development: `county_manager.counties[c] = {prosperity, prosperity_progress,
  opinion_of_liege, popular_opinion_level, county_control, county_control_level, culture, rite, timed_modifier}`.
- **Domiciles** (`domiciles.database`): ecclesiastical/other domiciles with building lists and slots.
- **Great projects**, **confederation_manager** (house blocs — "Yamato Bloc"), **situation_manager** and
  **struggle_manager**, **legends**, **accolades**, `landed_titles.important_locations`.
- Character `alive_data`: `treasury`, `monthly_treasury*`, `stress`, `lifestyle_xp`, `inventory.equipped.regalia`,
  `involved_activity_data`; `landed_data`: `strength_for_liege`, `vassal_power_value`, `legend_seeds`,
  `known_schemes`, `decision_cooldowns`.
- `landed_data.power` is *current* strength; use `max_power` (handled).
- Vassal contract groups now seen: `tributary_merchant, celestial_vassal, clan_vassal, feudal_vassal,
  republic_vassal, tributary_nomadic, tribal_vassal, tributary_subjugated, japan_administrative_vassal,
  mandala_vassal, theocracy_vassal, nomad_vassal, admin_vassal, meritocratic_vassal, tributary_settled,
  tributary_mandala(_tribal), wanua_vassal`.  (CLAUDE.md already flags `_contract_label()` as a closed set.)
- Governments seen: republic, feudal, tribal, mercenary, merchant, celestial, clan, nomad, herder, meritocratic,
  japan_administrative, ecclesiastical, wanua, landless_adventurer, mandala, administrative, monastic_holy_order,
  theocracy, holy_order.
- 33 `casus_belli_types` *files* in the install vs 27 in the repo (file counts, not CB counts); `law_groups`, `puppets`, `confederation_aspirations`
  are new game-data folders (unexplored).

## 6. What the code still gets wrong / not yet done

1. `ck3/evaluators/terrain.py` — buildings are read via a heuristic category map; no building levels, costs,
   district *types* surfaced, no construction-in-progress (`holding_construction`) shown.
2. Culture/faith display: faith names still show raw tags; **rite is not surfaced at all** (only its faith);
   personal tenets (`playable_data.tenets`) unread; `tenet` vs rite-tenet status ignored.
3. `evaluators/market.py` reads markets and routes; monopolies, road tiers, toll exceptions, client-contract
   terms, charters and company expertise are still unread.  The relationships
   report still labels company vassals by raw key ("C Merchant 762") — use `title_name_data.name`.
4. `maa_data`, `trait_data`, `culture_data`, `province_data` load repo `game/` files — all stale vs 1.21.
5. Prosperity values are shown in a column labelled "Dev"; prosperity's scale/meaning is unconfirmed.

## 7. Suggested investigation order (for a remote session)

1. Decide the `game/` refresh question (§1).  Until then, work from `ck3_1_21_reference/`.
2. Resolve the `good_balances` index → good mapping (§3) using `paths_1.21.1.1.txt` + `basic_trade_goods.txt`.
3. Add rite + personal-tenet reporting to the culture/character evaluators (§4).
4. Prototype an `economy`/`trade` evaluator for one market (needs a save — ask the user).
5. Reconcile with the Developer Diaries the user is collecting (below).

## 8. Developer Diary notes (user to add)

Digested 2026-12-07 from the 19 dev-diary PDFs the user added:

- `mechanics/dev_diaries/silk_and_silver_digest.md` — trade, tolls, monopolies, distribution routes, roads,
  prosperity/settlement size/control baselines, 11 tax categories, districts, merchants, usury.
- `mechanics/dev_diaries/by_god_alone_digest.md` — rites/tenets/divergence, spiritual fulfillment tiers,
  clerical regions, puppets, Christian Church Situation chapters, holy orders, saints, cardinals.
- `mechanics/changelogs/1.21_changelog_digest.md` — shipped 1.21 / Silk & Silver changelog (final behaviour; **§A corrects
  the diaries**: control/opinion are level scales, 10 tax types, Company Direction, etc.).
- `mechanics/dev_diaries/README.md` — extraction gaps (three PDFs are image-only; #8 starts mid-article).

Open save-vs-diary questions raised by the digests are tagged `[check]` there (e.g. `company_purpose_family`
not in the diary's purpose list; category key names differ from diary names; per-category income fields).
