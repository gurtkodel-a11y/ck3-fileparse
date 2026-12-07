# Developer diaries — how to use this folder

**Read the digests, not the PDFs.**

| File | Use |
|---|---|
| `silk_and_silver_digest.md` | Steward-oriented summary: trade, economy rework, merchants, usury |
| `by_god_alone_digest.md` | Councilor-oriented summary: rites, tenets, spiritual fulfillment, church situation, puppets |
| `silk_and_silver/*.txt`, `by_god_alone/*.txt` | Full text extracted from the PDFs (`pdftotext`, headers/footers stripped). Grep these for detail |
| `fullpdf_*/` | Original PDFs — only open for screenshots/tables the text lacks |

## Extraction gaps (be honest about what has *not* been read)
- **Image-only PDFs (no text layer):** `202_republics_vision` (S&S #4), `203_adventurer_changes`,
  and `200_puppets_and_theocratic_play` (BGA #3). #200 pages 1–5 were read visually; pages 6–10
  (Playing as the Pope / other clergy) were not. #202/#203 not read at all.
- **`212_trade_in_practice` (S&S #8) begins mid-article** ("…from every route trading there"): the first
  part, including steps 1–3 of the monthly trade loop and the central pool formula, is missing from the PDF.
- Screenshots (UI mock-ups, tooltip numbers) are not in the text extracts.
- `207_performance` (BGA #6) was not summarised — technical, not relevant to advisors.
- `211_guelphs_and_ghibellines`, `208_merchants_republics_and_the_silk_road` and
  `210_truly_everything_else` were only partly digested (trade-league cohesion, usury/Silk Road,
  rite/tenet modding notes respectively).
- Diaries are **pre-release design statements**; several say numbers are non-final. Where the diary and our
  1.21 save/game data disagree, the save/game data wins (see `[check]` tags in the digests).

## Re-export tip
Printing the forum thread to PDF from "Reader view" (or saving the page as HTML / selecting "Save as PDF" with
text kept) preserves the text layer; "print to image" style PDFs do not.
