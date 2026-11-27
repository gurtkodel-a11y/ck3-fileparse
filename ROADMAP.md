# CK3 Fileparse — Roadmap

Long-term plan. Companion files: `VALIDATION.md` (running list of things to
confirm in-game), `ideas/ideas.txt` (unprioritised idea cupboard),
`CLAUDE.md` (architecture and per-module status).

## Intent

A toolkit that reads CK3 saves accurately enough that an LLM assistant can sit
beside the player during play: parsing the data, answering questions, and
eventually narrating the game from a first-person perspective.

- **Audience:** the owner only, for now. Multiplayer is run by the owner as DM,
  using the same single-user workflow. Packaging for others is a later question.
- **LLM integration:** Claude (MCP server and/or skill over this toolkit).
- **Accuracy is the foundation.** The in-game comparison is the only real test
  suite, so unknown or unparsed data must be visible, never silently dropped.
- **Feedback loop:** playtests drive priorities. Gaps found while playing
  outrank gaps found by inspection.

## Working agreement

- Claude ships small changes and logs anything needing an in-game check in
  `VALIDATION.md`. It does not ask permission up front.
- Claude raises to the owner only validation items that block further work
  (marked **BLOCKING**). The owner validates in batches, in dedicated sessions.
- Items are checked off (with save + date) as validation runs happen.

## Phase 1 — Make "accurate" systematic  *(current)*

Focus save: **playtest 4 (Japan)**, since it exercises most DLCs at once.
More DLCs are coming from the owner, so a new playtest is expected soon;
the DLC work should generalize rather than hardcode Japan.

1. **Surface unknowns.** Evaluators report unrecognized keys, relation types,
   government types, title-transfer types and similar, instead of dropping or
   generically labelling them. Goal: DLC drift announces itself.
2. **DLC risk areas** (see CLAUDE.md "DLC Coverage"), Japan-save first:
   - All Under Heaven: government types in `_contract_label()`, title-transfer
     types in `history.py`.
   - Royal Court: artifacts, inspirations, feasts in `gamestate.py`; artifact
     skill bonuses in `character.py`.
   - Northern Lords: raid army fields in `military.py`.
   - Coronations: regalia, uncrowned state, legitimacy.
   - Wards and Wardens: unknown ward relation subtypes.
3. **Known gaps:** mercenary contracts (military), opinion scores, remaining
   key-only title labels in `relationships.py` and the Chancellor advisor.
4. **Fact checks.** Confirmed in-game facts per save are recorded in
   `VALIDATION.md` and, where practical, turned into automated assertions so
   fixed bugs stay fixed.

**Done when:** a report on the Japan save contains no unexplained "unknown"
buckets, and every DLC area above is either modelled or explicitly listed as
out of scope.

## Phase 2 — Missing evaluators

- Economy: income, buildings, development return.
- Opinions and faction risk (quantitative, from `raw["opinions"]`).
- Realm tree with sub-vassals and indirect levy.
- Tools from the idea cupboard that keep recurring: guardian finder, betrothal
  status, character lookup by name, succession law, war-retargeting flag,
  knight-who-is-also-vassal flag.

## Phase 3 — Queryable facade (the path to Claude)

- A single stable API over the evaluators, with typed, documented functions an
  LLM can call (e.g. profile a character, locate a character, list vassals
  by opinion).
- Every answer carries **provenance** (save field and date) and **confidence**
  (modelled / inferred / unknown), so Claude can say what it doesn't know.
- Expose via an MCP server so Claude can call it during play, loading the
  latest save on demand.

## Phase 4 — First-person and narrative

- Extend `character_narrative` up the planned rungs: Family, Court, Holdings,
  Domain, Local, Continental, Global.
- A "what does this character know" filter: first-person views limited to what
  the character plausibly has information about.

## Phase 5 — Conversational advisor

- Claude, with the facade as tools and `assessments/` (assessments + plans) as
  memory of the player's goals, helps during live play: answering questions,
  flagging risks after each save, proposing plans.
- Multiplayer: the owner (as DM) runs the same workflow per player character.

## Later / unscheduled

- Packaging for other players (setup, save discovery, docs).
- Terrain and sea-lane weights in `geography.py`.
- Culture hybridisation, hostile faith relations.
- Memory-decay follow-up in `character_narrative` (see ideas.txt).
