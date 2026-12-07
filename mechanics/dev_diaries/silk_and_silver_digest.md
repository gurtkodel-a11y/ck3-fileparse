# Silk & Silver — dev diary digest (for Steward work)

> **SUPERSEDED IN PLACES — read `mechanics/changelogs/1.21_changelog_digest.md` §A first.** The shipped 1.21 changelog
> corrects several numbers below: control is levels −10…+10 and popular opinion −4…+4 (not 0–100 / −100…+100);
> there are 10 tax types (Hinterland, not generic/woodland); merchants use **Company Direction** (Ennobled…Rapacious),
> not House Unity; purposes are Trader/Artisan/Creditor/Caravaneer (no Reputable/War Profiteer); a merchant holds only
> one commission route; road tier/decay timings differ.

Condensed from the 10 diaries in `fullpdf_silk_and_silver/` (full text extracts in `silk_and_silver/*.txt`).
Diary numbers: #1 Design Vision (Apr 16 2026), #2 Trade Vision (May 12), #3 Merchants Vision (May 26),
#4 Republics Vision (**image-only PDF, not extracted**), #5 Iteration (Sep 1), #6 Merchants/Republics/Silk Road
(Sep 15), #7 Guelphs & Ghibellines (Oct 20), #8 Trade in Practice, #9 Art/Music/Modding, plus "Dev Diary 203
Adventurer Changes" (**image-only, not extracted**).

**Reliability tags:** `[diary]` = designers' statement, possibly changed by release (early diaries repeatedly say
"numbers non-final"); `[save]`/`[game]` = confirmed in `mechanics/ck3_1_21_changes.md`; `[check]` = diary and
our save/game data should be compared before we rely on it.  Later diaries (#5, #8, #9) supersede earlier ones.

---

## 1. Trade system (the core new layer)

**Markets.** One per de jure duchy (~900+), located in the duchy capital barony (`market_capital` in data).
They track monthly Production vs Needs per good/category.  Holding the market's capital lets you grant
Monopolies and set Tolls.  [diary #2, #9] — matches save `trade_markets` (922) [save].

**Goods & categories.** ~50 goods (we see 43 in a save), ~20 categories.  Buildings ask for a *category*
(e.g. "cereals" accepts grain/millet/rice).  Production and prices are plain modifiers
(`<good>_production_add/_mult/_flat`, `<good>_buy/sell_price_add/_mult`, same per category).  [diary #9]
- **Basic goods** (distribution routes can carry): Cereals (grain, rice, millet), Meat (cured meat, fish),
  Beasts of Burden (horses, cattle), Basic Metals (iron, copper), Precious Metals (gold, silver),
  Carpentries (wood, hemp), Stone.
- **Non-basic:** Comforts (cheese, fruit, oil, honey, tea), Salt, Clothes (textiles, furs, leather),
  Fabrics (wool, cotton, flax), Dyes, Alum, Luxury Items (ceramics, glass, jewelry, lacquerware, silk),
  Precious Stones (gems, amber, ivory, jade), Medicaments, Incense, Luxury Consumables (sugar, spices),
  Books/Paper, Alcohol (wine, beer).  [diary #5]
- `[check]` Save category keys differ from diary names: `base_metals`≈Basic Metals, `carpentry_supplies`≈Carpentries,
  `jewelry_materials`≈Precious Stones, `luxury_consumption`≈Luxury Consumables (inferred from names only).
  Our save sample showed 14 of ~20 categories — likely just the ones active in those markets.
- Goods have a `base_price` and an optional map `origin` used to stop entrepôt circle-trading (goods flow
  "away from origin"). [diary #5, #9]

**Needs (how buildings consume goods).** A building *need* names a good/category + amount and grants its modifiers
only while met.  Needs can be conditional on faith: `not_rite_parameter = alcohol_forbidden` means faiths that
forbid alcohol simply have no alcohol need.  A Jain holding needs Comforts instead of Meat for food.
**→ Religion changes the Steward's picture** (cross-advisor link). [diary #9, #1-economy]
Needs are served in "Market Priority" order: ordinary needs, then category needs, then entrepôts last.
Two clocks: up to a month between a route selling a good and the destination building receiving it. [diary #8]

**Routes.** Three kinds; a government gets only one of Profit/Distribution: [diary #8]
| Kind | Who | Rules |
|---|---|---|
| Profit | Merchants, Republics (Patricians via trade posts) | Must stop in a home market; limited by Max Routes, markets per route, Range (route length along roads), Capacity, Competitiveness; earns gold; pays tolls |
| Distribution | Feudal/Clan/Tribal/Administrative **dukes and up**: 1 duke, 2 king, 3 emperor, 4 hegemon (+mods) | Exactly 2 markets, both owned by you or a vassal; carries *all* basic goods both can supply; no capacity/length limit; no tolls; **served before any profit route**, higher tier first; earns nothing |
| Commission | A landed Patron hires a Merchant client | Pick market + good; merchant contracted 10 years; AI duke 50% yearly check → hegemon 80%, −10 per active commission |

- Route has a **Primary Good** (earns Trade Expertise in that category; names the route); order of stops is automatic.
- Route Length is measured along **roads**; roads give +5% (tier 1) to +25% (tier 5) max route length.
- Profit routes get **suspended** (claim nothing) if they lose a home-market stop or exceed length; moving the
  company **destroys all routes**; on succession the primary heir inherits routes up to their limit.
- `[save]` route `mode` ∈ {distribution, profit, commission} ✓ matches diary; trader `task` ∈
  {oversee_caravans, negotiate_deals, manage_competition} ✓.

**Competitiveness.** Share of a market's pool ∝ Competitiveness, but a route that wants less than its share
frees the remainder for others (shares are dynamic, not fixed %).  Character-level base (laws, domicile, domain size,
skills) + situational (trade posts and market modifiers only count in that market; route/trader task modifiers). [diary #8]
Trader tasks: Manage Competition → competitiveness; Negotiate Deals → acumen gain; Oversee Caravans → capacity. [diary #3]

**Monopolies.** Granted by the market owner (capital holder): one *Need Category* or *Complete*; *Normal* (locks out
others, no price change) or *Exploitative* (can take from total production, shrinking local supply).  Never expire;
inherited; survive market ownership change; end by Rescind (can't be refused, costs prestige), Trade League collapse,
or war (Trade League at 70 cohesion: "Enforce a Monopoly" CB).  Never lock out Distribution Routes.  AI very reluctant
to grant, especially Complete/Exploitative. [diary #2, #8] — save `trade_monopolies` (36) [save].

**Tolls.** Six levels: None 0%, Minimal 1, Low 2, Medium 3 (default), High 4, Very High 5.  Charged only on *sales on
profit routes*, as % of gross.  Market owner, their direct vassals and merchant clients are exempt.  **Income counts as
commerce tax** (so commerce-tax multipliers boost it; liege can tax it).  36-month change cooldown belongs to the
*person* who changed it (resets on inheritance/conquest).  Merchants can ask for a 10-year Toll Exception.  AI reviews
every 5 years (greedy/indebted/warlike → up; generous → down). [diary #8] — save has `toll_level`, `next_toll_change_date`,
`last_toll_change_enactor`, `toll_exceptions` [save].

**Roads.** 4,119 road segments (2,060 land / 2,059 sea), tiers 0–5; any route using a road counts (volume irrelevant);
upgrade when enough routes, else on a timer of 5/10/20/30/40 months; **no routes → lose a tier every 24 months**.
A province takes only its best road's modifiers (e.g. tier 3: +0.3 monthly commerce tax, −6 travel danger, +10 province
size baseline, +15% route length/travel speed). [diary #8, #9] — save `roads.database` (4,201) [save].

**Entrepôts & trade posts.** Entrepôts (Cairo, Baghdad, Constantinople, Venice…) resell goods imported from "upstream";
fill needs last.  Trade posts are Republic-only districts in others' county capitals. [diary #5, #2]

**Game start.** ~430 historical Merchant Companies per bookmark; world pre-seeded with AI routes; if you pick a seeded
character their routes are wiped. [diary #8]

---

## 2. Economy rework (applies to **every** landed ruler — this is the Steward's bread and butter)

**Development is split** into *Prosperity* (wealth; multiplies tax; attracts traders) and *Settlement Size* (1–10
population scale per **holding**, not county). [diary #1] `[save]` county `prosperity`/`prosperity_progress` ✓.
- Settlement size **gates district slots**: 2 regular slots at size 1 → 6 at size 9.  Big holdings have many needs and
  penalties to control/popular opinion; small ones export.  Big cities depend on small ones for food. [diary #9-econ]
- **Food need** scales with size; unmet food lowers size baseline and popular opinion. [diary #8]

**Control** now trends toward a **baseline** (no longer maxes at 100): <50 → penalties (mostly economic), >50 → benefits
(mostly military).  Baseline comes from stationed troops (incl. MaA), fortifications/walls district, eras, capital bonus.
Temporary boosts decay back to baseline. [diary #1, #8]  *(Directly explains the Berlin "7% control" worry class of
problems: it is now a baseline problem, not just a number.)*
**Popular opinion**: −100..+100 with local baseline (buildings); positive gives economic benefits and feeds control,
negative cuts taxes/levies and can cause uprisings. [diary #1, #8]

**Taxes split into 11 categories:** generic, agricultural, mining, religious, urban, artisan, maritime, tribal, civic,
woodland, commerce (each: province `monthly_<cat>_tax`, holding `<cat>_tax_mult`, character `monthly_<cat>_income`).
No more global tax multiplier. [diary #9] `[check]` where/if the save stores per-category income.
- Religious tax: holy sites/religious buildings (niche for feudal, big for Mandala).
- Commerce tax: market buildings + roads + **tolls**.

**Districts & buildings.** Holdings = districts; districts contain buildings (all old regular buildings removed;
special buildings kept).  Slot types: regular, holding (1), resource (1, every county capital), duchy_capital,
special, great, trade_post, entrepôt. [diary #1, #8, #9] — save `districts.database`, `buildings.database` [save].
- **Resource district** (one per county capital): produces one main trade good; owner gets taxes either way.  County has
  3–5 *potential* goods; you can switch (loses the district's buildings).  Mining district yields all minable goods.
  Sub-buildings: refine the good, use a second good to boost output, or consume the good for extra tax.
- **Rural** districts: raise agri/mining/hinterland tax, *lower* settlement-size baseline.
  **Urban**: Housing (raises size → more slots), Guild (turns raw goods into refined → artisan tax; needs inputs),
  Market (only source of commerce tax; raises merchants' *sell* prices; applies to your tolls), Walls (control baseline,
  fort level), Entertainment (popular opinion; needs comforts/spices → urban tax), Military/Siege-works (MaA benefits).
- Duchy-capital district examples: Bailiwick (agri tax/production), Assay (civic tax, mining, control).
- Building *levels* now unlock from different innovations; districts have levels (building `district_level_requirement`).
- 300+ new buildings.  Lifestyle perks and traditions reworked (e.g. Seafarers now tied to port district;
  Breadbasket perk for feeding bigger cities). [diary #5, #9-econ]

**Goal stated by designers:** slow economic snowballing; players and AI economies closer; reward stationing MaA and
building castles. [diary #1, #9-econ]

---

## 3. Merchants (landless government) & Patron relationship — for vassal/court context

- Government `merchant_government`; realm = **Company** title; Domicile ("Company Palace") integrated into a city; all
  routes start at the palace; palace size caps Max Routes. [diary #3]
- **Patron** = holder of the county containing the palace; merchant is a tributary **Beneficiary** and is expected to
  supply the patron's holding needs.  Gold→Prestige via patron interactions; **Merchant Charter** (one active per
  patron; use it *for* the patron — invest in buildings/prosperity — or *against* — big prestige, risk of
  imprisonment).  [diary #3] → *Landed ruler's lever:* merchants are the realistic way to get needs filled.
- **Company Size** tiers (Aspiring Business → … → Trade Empire), gated by **Acumen** (profit-driven, monthly),
  bought with Prestige; boosts Competitiveness, unlocks charters from higher-tier characters.
  `[save]` laws `company_size_medium` seen ✓.
- **Company Purposes:** Reputable (default), Artisan, Creditor, War Profiteer, Caravaneer.
  `[check]` our save shows `company_purpose_family` — not in the diary's list (diary is May; may have been renamed).
- **House Unity** for merchants: high = prestige, low = competitiveness (levels Concerted/Cooperative/…/Fractious/Divided).
- **Trade Expertise** is stored on the *title* (survives succession); per-category levels give price bonuses and domicile
  prestige at milestones. [diary #2, #9]
- Competition: House Relations with merchants selling the same goods decay; Sabotage/Challenge Competitor
  opportunities; Steal Market Insights scheme. [diary #6]
- **Usury is now a doctrine** (Forbidden / Permitted with outsiders / Honest business).  Any merchant can lend gold at
  Open Interest (+25%), Disguised (+15%) or no interest; lender gets a Strong Hook while debt lasts; debtors whose faith
  condemns usury can void an openly-written bond.  **→ Councilor ↔ Steward cross-link; also hook inventory for Spymaster.** [diary #6]
- **Silk Road Situation** gives merchants in the region route length/capacity/expertise-decay bonuses by phase;
  available to all Silk & Silver owners (Dynastic Cycle part needs All Under Heaven). [diary #6]

## 4. Republics / Trade Leagues (lower priority for this player)
Assembly voting on laws; doges/podestas/patricians; Trade posts; **Trade Leagues** (title-based confederations) with
5 cohesion bands (Casual Barter 0–20, Shared Markets 20–45, Joint Ventures 45–70, Commercial Consortium 70–95,
Mercantile Union 95–100), Trade War/Enforce Monopoly CBs. Guelphs & Ghibellines is an Italian situation.
Republic details were in the image-only Diary #4 — **not read**.

---

## 5. What this means for the Steward brief (candidate content)

Facts we can already read from the save [save]; judgement thresholds still `[check]`:
1. **Market posture for each holding/duchy in the player's realm:** need vs production per category, surplus/deficit, toll level,
   monopolies present, routes touching it.
2. **Distribution-route use:** is the ruler a duke+ owning two market capitals? How many allowed vs built (1/2/3/4 by tier)?
3. **Merchant vassals/clients:** who (company titles with real names), size, purpose, routes into the player's markets,
   commissions active/expiring.
4. **Per-building needs met/unmet** (`fulfilled_trade_good_needs`), including faith-conditional needs.
5. **Control & popular opinion vs baseline;** settlement size, free district slots, food shortfall.
6. **Tax mix by category** (needs verification of save fields).
7. **Roads:** tiers along the realm's trade corridors; decaying roads (no routes).
8. Replace the "building categories absent" heuristic with district/building-level reasoning.
