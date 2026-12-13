# By God Alone — digest for the religion tooling

Sources: dev diaries #1, #2, #4, #5 in `dev_diaries/fullpdf_by_god_alone/` (text extracted with
`pdftotext -layout`; diaries #3 "Puppets and Theocratic Play" is image-only and unread; #6+ not yet digested),
plus the installed game files (`Steam/.../Crusader Kings III/game/common/...`, 1.21.1.1).

**Ownership caveat.** The player does not own By God Alone.  The install still ships its files (`pam_*`:
`common/situation/situations/pam_christian_situation.txt` defines `the_christian_church`,
`religion/tenet_types/00_pam_tenets.txt`, `common/puppets/`), but no save carries its *state*: no Christian Church
situation, no divergence values, no ecclesiastical-government rulers, no puppets.  `ck3/evaluators/religion.py`
reads those if they ever appear and says "not present" otherwise.  Everything below marked **[diary]** is
design intent from the diaries and unverified against a save.

## Verified in saves / install (1.21.1.1, free patch)
- Character -> `rite` -> `rites.database[rite].faith`.  Counties carry a `rite` (`county_manager.counties[key].rite`).
- Rite tenet status: `data.tenets:[{tenet, status: core|permitted|known|prohibited}]`; absent = rite unaware.
- Personal: `playable_data.tenets` (adopted), `known_tenets`, `known_doctrines`, `current_spiritual_fulfillment`
  (only written once non-zero; present in Murchad 1066.12.17 = -20, absent in Vratislav 1070.7.2).
- Spiritual fulfillment levels (`common/spiritual_fulfillment/`): negative threshold active when value <= it,
  positive when >= it, 0 neutral.  Christian: Doomed -95, Forsaken -65, Troubled -30, Penitent 0, Absolved 30,
  Settled 65, In Grace 95.  Everyone else: Adrift -65, Searching -30, Observant 0, Devout 30, At Peace 65.
- Clerical regions: `clerical_region_manager.database[n] = {counties:[title ids], title}`; the title is a
  `title_type_ecclesiastical` (`d_et_*`, e.g. `d_et_mainz`) with `holder`, `treasury`, `succession_result_type: appointment`.
  Bohemia sits under Mainz (16 counties) and Magdeburg (4).
- Court Chaplain = `council_task_manager.active[id]` with `type: task_religious_relations`,
  `court_owner` = the ruler, `owner` = the councillor.
- `religion.religions[n]` carries `theocracy_government_type: ecclesiastical_government` and
  `theocracy_lease_contract_type: ecclesiastical_lease`; `theocracy_lease_manager` is empty in 1.21 saves.
- Tenet definitions (`tenet_types/*.txt`) include `personal_tenet_modifier`, `personal_tenet_parameters`, and a
  `traits { virtues / sins }` block that drives the fulfillment weighting (virtue-matching tenets count double).
  Not yet surfaced in reports — natural next step.

## Design intent [diary]
- **Tenets (#1):** each has a faith-wide effect and a personal effect.  Status Core / Permitted / Prohibited / Known.
  Adopting a Permitted/Core tenet is safe; one Known only to you risks anathema; Prohibited must be hidden
  (discovery = blackmail hook).  Dropping a Permitted tenet is free; dropping Core/Prohibited costs stress.
  Open practice spreads to family and court.  New *Study Faith* scheme replaces the old conversion path.
- **Spiritual fulfillment vs piety (#1):** fulfillment is internal (how you stand with God); piety is external
  (how the faith regards you).  Moves via personal tenets, pilgrimages/confessions, and event choices.
- **Rites & ecclesiastical power (#2):** Archdioceses/Patriarchates overlay the secular map; the holder runs bishops,
  spreads his rite through the region (counties follow rites), funds Grand Cathedrals (~30 years via Great Projects),
  and draws on an ecclesiastical treasury fed by tithes through the Ecclesiastical Lease.  Any clergy (or a ruler's
  puppet) can found a rite; Divergence from the faith's main rite >= 50 = potentially heretical (Pope may declare
  heresy by Bull; head may submit or become a heretical faith), > 100 = immediate heresy.  Islam is reorganised into
  rites (Hanafi, Maliki, Shafi'i, Hanbali, Ismaili, Imami, Zayidi, Ibadi…).
- **Christian Church situation (#4):** seven Chapters — Fragile Unity (Instability, 867 start), Saeculum Obscurum
  (Crisis), Conversion Phase (Zeal), Reform Phase (Instability), Investiture Controversy (Crisis), Crusade Phase (Zeal),
  Concord (Stability).  A chapter takes over at 1,000 catalyst points; "Guide the Christian Church" gives +75.
  Participant groups split on clerical/secular, Main Power vs secondary, ecumenical vs heretic.  Papal Bulls: Call a
  Crusade (needs >= 60 fervor, High Church Authority), Declare a Heresy, Permit a Tenet, Forbid a Tenet.
- **Investiture Controversy (#5):** "Conditional" clerical appointment doctrine at start lets secular rulers appoint
  chaplains/archbishops directly (with opinion penalties and catalysts).  A 30-year countdown ends in an Investiture
  Council voting Spiritual Revocable vs Temporal Revocable; clergy default to Spiritual; puppets and the Investiture
  Conflict CB sway votes.

## Open questions
- Whether `current_spiritual_fulfillment` decays/moves by month, and how "Study Faith" shows up in `schemes`.
- Exact Divergence weights per status (diary says per-status weights exist; not in the files we have read).
- Diary #3 (puppets / playable theocracy) and the later holy-site / Ecumenical Council diaries.
