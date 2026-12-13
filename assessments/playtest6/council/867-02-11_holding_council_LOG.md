# Holding Council — process log
Session: first run of the "holding council" procedure. Save: `Jarl_Sigurdr_of_Sjalland_867_02_11.ck3` (867.2.11, CK3 1.21.1.1, single-player; `currently_played_characters = [19160]`).
Purpose of this log: review how the briefs were produced, so the procedure can become a skill and the repeated steps a dedicated tool.

## Status after the follow-up session
- **Tool gap A — done.** `hold_council.py` (+ `ck3/savefile.py`, `ck3/council_dossier.py`): finds the newest readable save, parses once (~25 s), writes `*_DOSSIER.md`, `*_REPORTS.md` (5 evaluators + 5 advisor briefs), `*_RUNLOG.md`, optional `--json`. A full session now costs one parse instead of seven.
- **Gap B — mostly done** (in the dossier): council roster with better-alternative comparison and vassal flag, finances + runway + the game's own pending prompts, laws/government/limits/succession order/claims, concubines, household bonds (deduped), spouse's parents, intrigue sweep **with a positive control** (it reports how many schemes/secrets it actually saw). Still open: faith tenets (parse gap), House/dynasty depth, mercenaries/artifacts.
- **Name fix — done.** `T_` = Þ at word start, ð elsewhere; `D_` = ð. Verified on all 86 affected names in this save; guarded so all-caps keys like `EAST_FRANCIA` are unchanged. `tests/test_names.py`.
- **Newly noticed:** the dossier's pending-prompt list includes `action_powerful_vassal_not_on_council` (a strong vassal the game thinks should have a seat), `action_in_debt`, `action_can_create_title`, `action_can_offer_hostage`, `action_station_men_at_arms`. These are the game's own nudges and worth reading with the brief.
- **Not yet done (C list):** relationship-report title labels ("Raniriki"), own-children house-head hooks, Marshal/Chancellor threat ranking by reachability, empty Councilor brief, profile "(you)" mislabel. "Domain 7/4" in the raw data: I don't know what the game counts toward `domain_limit`, so the dossier prints it as unverified.

## Steps actually taken in the first (manual) session
1. **Locate save.** `Get-ChildItem` on `%USERPROFILE%\Documents\Paradox Interactive\Crusader Kings III\save games`, sorted by mtime. Newest = the Sigurdr save (3:02 PM); `autosave_exit.ck3` is newer-than-most but is the 17 MB older Bohemia run. *Matching by title name ("Jarl_Sigurdr…") was done by eye.*
2. **Read `run_latest.py`/`run_council.py`** to learn how to drive them. `run_latest.py` would have picked this save automatically, but `run_council.py` only takes an extracted `.txt`, and there is no `--latest` option.
3. **Extract gamestate** with an inline `python -c` (SAV0 header → find `PK\x03\x04` → unzip `gamestate`) into the scratchpad: 137.6 MB plaintext. Header magic `SAV0`, not ironman.
4. **`run_report.py <txt>`** (all 5 modules) → 35 s parse+eval, 33 KB output.
5. **`run_council.py <txt>`** (all 5 advisors) → 8 KB output. These briefs were thin (see "Tool gaps").
6. **Wrote `profiles.py`** (ad-hoc) calling `character_profile()` for: the ruler, spouse, chaplain, 3 children, court members, and the rival Élla. Run took ~30 s because it re-parses the save.
7. **Raw-field probes** (`probe*.py`, 4 rounds, each re-parsing the save ≈ 30 s) to answer questions the evaluators don't:
   - who actually sits on the council → `council_task_manager.active` filtered by `court_owner == 19160` (found that **four of five seats are held by vassal counts**, not courtiers; the existing reports only show Bléja and Dan as "Council").
   - gold / income / expenses / laws / government / succession list / domain & vassal limits → `character.alive_data` and `character.landed_data`.
   - claims → `gs.claims_held_by()`.
   - concubine → `family_data.concubine` (the Relationships report doesn't print concubines).
   - pending "take loan" prompt → `important_action_manager`.
8. **Profiled the four vassal councillors + Björn of Uppland** (3rd re-parse).
9. **Checked schemes and secrets** touching the court. First attempt used the wrong key (`schemes.database` instead of `schemes.active`) and silently reported "0"; second attempt crashed on a list-valued `target`; third attempt worked → no schemes or secrets involve the court. *(Lesson: absence results from ad-hoc probes need a positive control.)*
10. **Wrote briefs** (`867-02-11_holding_council_BRIEFS.md`) in each advisor's voice. Facts from the tools; judgments/suggestions mine, labelled as such. No plans written (per standing preference that you set goals).

Total: ~10 tool-heavy steps, 7 full parses of a 137 MB file (~35 s each). Most wall time was re-parsing.

## Tool gaps found (candidates for a dedicated tool / fixes)
**A. A single `hold_council.py` entry point** that: finds latest save → extracts → parses once → builds *all* of below → writes one JSON/markdown "council dossier". Would have replaced steps 2–9 and avoided 6 redundant parses.

**B. Missing data in existing reports**
- *Council roster.* Nowhere do reports say who holds Chancellor/Steward/Marshal/Spymaster/Chaplain. The Relationships "Court → Council" lists only Bléja and Dan. Need `council_roster(gs, char_id)` showing seat, holder, holder's relevant skill, whether the holder is a vassal, and the best alternative courtier by skill.
- *Finances.* Gold (−11.1), monthly income (+0.96), expenses, pending loan prompt: not in any report. Only Terrain/Market touch money.
- *Laws/government/succession.* `tribal_government`, `tribal_authority_0`, partition succession, male preference, domain limit 4 / vassal limit 20, the full succession order: none surfaced. Succession order matters (after Sigurdr's children the save lists **Björn of Uppland** next).
- *Concubines* not printed anywhere (Thuríðr id 48374).
- *Claims held* by the ruler (4 claims on Uppland-area titles + Närke) not surfaced in any report, although `gs.claims_held_by()` exists.
- *Faith tenets* print as "none" — almost certainly a parse gap (Norse pagan has tenets); doctrines print but truncated ("…").
- *Dynasty/House* detail minimal (prestige only; no renown/legacies/House members list).
- *Schemes & secrets* touching the court: not checked by Spymaster.
- *Mercenaries, artifacts, inspirations, wards-and-wardens relation subtypes* — still the known DLC gaps from CLAUDE.md; not blocking here.

**C. Quality problems in current output**
- **Name decoding:** `þ`/`ð` are mis-decoded: "SigfriT" (Sigfríðr), "T orfinnr" (Þorfinnr), "T ora", "T uriD r", "FróT i", "RógnfríD r". Rule: `T `/`T` = þ, `D`/`D ` = ð in the save's encoding. High priority for a name-heavy reading experience.
- **Title labels:** Relationships report calls Áke's county "Raniriki" and the merchant lords "Lord of C Merchant 692"; Terrain/Military call them "Álfheimar" and "Lord of Roskilde Company". The key-guessing path in `relationships.py` (noted in CLAUDE.md) still bites.
- **Hooks:** Spymaster lists "house_head_hook on Alof / Tóra" — those are your own children; leverage is meaningless there. Should be filtered (own household).
- **Marshal threat ranking** is by raw power among "local+nearby" rulers, so the top threats are the Duke of the Hebrides and the Duke of York, which are sea-distant. The practically relevant neighbours (Bagsecg of Jylland, Björn of Uppland, Haraldr in Norway) are buried. Needs a land/sea-adjacency or "who has a claim / is reachable in a season" filter.
- **Chancellor "alliance targets"** likewise ranks by power only.
- **Councilor brief** is nearly empty; no faith-specific content (tenets, holy sites, fervor trends, who in realm is non-pagan: Bléja is Christian).
- **Character profile "Dynasty head: id X (you)"** for unlanded courtiers is mislabelled: it means "they head their own one-person house", and "(you)" is the profile subject, not the player.
- Windows console: needed `PYTHONIOENCODING=utf-8`; PowerShell `2>&1` on native commands produces spurious NativeCommandError noise (cosmetic).

## Suggested skill outline ("holding council")
1. Locate newest parseable save; confirm the played character and date with you.
2. Single-parse dossier (tool A).
3. Positive-control any "none found" result before reporting absence.
4. One brief per seat holder, plus the consort (family/culture/dynasty). Each brief: *what the tools show* (facts, source), *advisor's reading* (judgment, labelled), *open questions for the player*. No unilateral plans.
5. Save briefs + this kind of log under `assessments/playtestN/council/<date>_*`.
6. Close by listing tool gaps hit.

## Open items for you
- Should this be playtest6? I filed it under `assessments/playtest6/council/` on that assumption; `/initialize_playtest` has **not** been run.
- Confirm Haraldr is AI-controlled in this save (the file says single player; I have no sign of the second player).
