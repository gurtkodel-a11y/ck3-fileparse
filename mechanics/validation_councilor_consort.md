# Validation guide — Religion (Councilor) and Consort reports

Written so a fresh thread can pick this up cold.  Both reports were drafted against saves only; **nothing
below has been checked against the game yet.**  Goal: compare each report line with what CK3 shows, and record
every mismatch (template at the bottom).

Code: `ck3/evaluators/religion.py`, `ck3/advisors/councilor.py`, `ck3/evaluators/consort.py`,
`ck3/advisors/consort.py`.  Background: `mechanics/by_god_alone.md` (diary digest; the player does **not** own
By God Alone, so its state is absent from saves).

## How to run

```powershell
$env:PYTHONIOENCODING='utf-8'
python hold_council.py "<path>.ck3" --out assessments/validation_run     # one parse; religion, consort, all briefs
python run_latest.py --modules religion consort                           # newest save, evaluator reports only
python run_latest.py --modules religion consort --char 44372              # another character's view
```
`run_council.py` / `run_report.py` take an **extracted .txt/.gz**, not a .ck3.  Use a 1.21 save (has a `rites`
block); older saves only exercise the fallback ("predates the rite system").

## Reference outputs (what the code printed — compare to the game)

**Vratislav 1070.7.2** (`King_Vratislav_of_Bohemia_1070_07_02.ck3`, char 40263, Catholic / Roman Rite)

| Check in game | Report says |
|---|---|
| Character > Faith window: rite, faith, head | Roman Rite, Catholicism, head of faith Anselmo (also head of rite) |
| Tenets of Roman Rite | Core: Armed Pilgrimages, Communal Identity, Communion. Permitted: Vows of Poverty, Adaptive, Asceticism. Prohibited: Gnosticism, Pentarchy, Natural Primitivism, Polyamory |
| Your personal tenets | Communal Identity only (core, safe) |
| Piety | 331 spendable / 1181 lifetime |
| Spiritual fulfillment | **Not recorded** (field absent in this save) — game should show 0/neutral |
| Rites of Catholicism, counties | Roman 611, Mozarabism 37, Ambrosian 15, Insularism 13 (Faith window > rites) |
| Realm counties | 20 total: 16 Roman Rite, 4 Slovianska Pravda (Dresden, Meissen, Vogtland, Wolkenstein) |
| Archbishops over your realm | Mainz: Siegfried (16 of your counties, 77 total, Roman Rite); Magdeburg: Werner (4 of 15) |
| Court Chaplain | Jan (also a clerical vassal, Opava) |
| Holy sites of Catholicism | Jerusalem (held by Abu Mansur al-Nizar, other faith), Rome, Santiago, Cologne, Canterbury |
| Consort | Świętosława Piast, 22, on **Manage Domain**; effective skills dip 7 mar 4 stew 6 int 7 lea 0 |
| Her opinion of you | +25 (grateful +10, guardian of relative +15) — temporary modifiers only |
| Her claims | 10 (Lesser Poland pressed, Greater Poland, Poznań, Czarnków, Kalisz…) |
| Children with her | Boleslav 7M, Bořivoj 6M, Vladislav 5M, ranked #5/#6/#7 in line; first heir is Konrád (not your child) |
| House head | Bolesław III Piast, King of Poland |

**Murchad 1066.12.17** (`Petty_King_Murchad_of_Munster_1066_12_17.ck3`, Insularism): spiritual fulfillment −20
should read **Penitent** (negative thresholds are "at or below": −30 Troubled, 0 neutral); consort Rangearde
Trencavel on default Assist Ruler with stewardship 12 (report suggests Manage Domain); she is Roman Rite vs his
Insularism ("different rite").

## Checklist — Religion / Councilor

1. **Realm makeup.**  Does the in-game county count by faith/rite match?  The realm is found by walking
   `de_facto_liege` down from your titles — confirm it includes vassal-held counties and excludes none.
2. **Clerical regions.**  Open the Faith/Church view: does each listed archbishop really hold that See, and do
   the "your counties" counts match the region map?  Also check counties the report says are in **no** region
   (Murchad's Munster printed "None of your counties lie inside a recorded clerical region").
3. **Tenet status** per rite (core/permitted/known/prohibited) against the rite's tenet panel.  "Known" means the
   rite knows it but has not ruled; absent from the list means unknown to the rite.
4. **Personal tenet risk labels** (safe / unruled / hidden / anathema_risk) are from the diary, not the game.
   Adopt a Permitted, a Known and a Prohibited tenet in a test game and see what the game actually warns.
5. **Fulfillment level names** (Doomed … In Grace; non-Christian Adrift … At Peace) vs the in-game bar.
6. **Rite "differences"** are a proxy for Divergence (not stored).  Compare the ordering with the game's
   divergence display if visible (BGA needed — likely unavailable).  Do not treat the "heresy-bull target" line
   as real until checked.
7. **Holy-site holders**: holder is the county holder of the site's barony — confirm for Jerusalem/Rome.
8. **Chaplain learning** value (effective skill, excludes perks/artifacts) vs the character sheet.

## Checklist — Consort

1. **Council seat**: task shown vs the council window.  Confirm the six spouse tasks and their skills
   (Court Politics=diplomacy, Chivalry=martial, Manage Domain=stewardship, Court Intrigue=intrigue,
   Patronage=learning, Assist Ruler=small bonus to all).
2. **Effective skills** exclude perks and artifacts — expect small gaps vs the sheet.
3. **Opinions** are temporary modifiers only; the in-game opinion also has base terms (traits, faith, culture).
   Expect the report to differ from the tooltip total; verify the *listed* modifiers appear in the tooltip.
4. **Pregnancy** is read from the `pregnant` trait — check with a known pregnant consort.
5. **Claims**: list and "pressed" flag vs the consort's claims.  The brief says claims may pass to children and do
   not give *you* a claim — unverified CK3 behaviour, please confirm or remove.
6. **House head / in-law ties** and "ruling house" (head holds any title).
7. **Succession order** matches the in-game succession view (note: report labels each as your child or not).
8. **Secrets** involving the consort come from the save and may be unknown to you in play — decide whether that
   belongs in a player-facing report.
9. **Names**: Polish ogonek names decode wrongly ("S_wiE_tosL_awa" → "Šwiétosława", should be Świętosława).
   `ck3/names.py` maps `E_`→é only.  Collect more examples before changing.
10. Concubines, multiple spouses, a female ruler, and a ruler with no spouse are untested against real data.

## Known gaps / not built

- By God Alone state (Christian Church situation, divergence, puppets, ecumenical councils, ecclesiastical
  rulers' treasuries beyond region treasury) — fields read if present, never seen.
- Tenet virtue/sin alignment with the ruler's traits (data is in `tenet_types/*.txt`, not surfaced).
- Study Faith schemes, holy-order hiring terms, Grand Cathedral projects, county rite-conversion progress.
- Consort: no matchmaking link, no guardian/ward detail, no education of children, no marriage date or
  marriage-alliance link (alliance bonds live in the Relationships report).
- Diary #3 (puppets) is image-only and unread; diaries #6+ not provided.

## Mismatch log template

```
Report/section:      (e.g. Religion > Ecclesiastical Regions)
Save + character:
Report says:
Game shows:
Suspected cause:     (renamed field? DLC? heuristic? name decoding?)
```
