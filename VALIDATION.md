# Validation List

Running list of things that need confirming against the live game. Claude adds
items as it ships changes; the owner validates in batches and Claude checks
items off with the save and date.

- **BLOCKING** = further work depends on the answer; Claude will raise these
  to the owner directly.
- Otherwise, items wait for the next validation run.

Format: `- [ ] (area) what to check — how to check it — save/date added`

## Open

### Blocking
- [ ] (access) **BLOCKING for the rest of Phase 1:** the cloud session has no
  save files (gitignored, local to your Mac). To model Royal Court artifacts,
  Northern Lords raids, Coronations and the Japan fields I need real data:
  please upload one extracted Japan save (or tell me another way to get it
  here). Until then I can only do game-file-driven work. — 2026-11-27

### Non-blocking
- [ ] (relationships) Seven more bond types now appear in Personal Relations
  (blood_brother, disciple, fellow_disciple, elder, favorite_child, wet_nurse,
  nursed_child) — previously dropped silently. Check a character who has one
  (e.g. a ward's wet nurse, a favourite child) shows it correctly and not as
  noise — any save, 2026-11-27
- [ ] (relationships) I classified `court_physician` and `antiquarian` as
  "background" (not shown). Confirm that's right, or tell me they matter —
  2026-11-27
- [ ] (Japan / vassals) Vassal groups now print as "Ritsuryō (administrative)
  vassals" / "Sōryō (feudal) vassals" (previously a generic title-cased key).
  Check the wording is what you'd call them, and that every vassal group in the
  Relationships report matches the in-game vassal screen — playtest4, 2026-11-27
- [ ] (coverage) Run `run_report.py` on the Japan save and read the final
  "Data coverage notes" block: anything listed there is real data the toolkit
  doesn't model yet. Paste it to me — playtest4, 2026-11-27
- [ ] (Japan / titles) Noble-family and clan-headship titles show real names
  (e.g. "the Kiyohara Family") — compare title names in the character's title
  list to in-game — playtest4, carried over from CLAUDE.md
- [ ] (Japan / government) Ritsuryō/Sōryō government labels match in-game
  — compare to the government screen — playtest4, carried over
- [ ] (military) Mercenary capacity is included in "Total max / Combat power"
  but not labelled — confirm a currently hired company is the explanation when
  numbers exceed levy + MaA — playtest5

## Checked off
_(none yet)_
