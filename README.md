# TallyBib

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

## Description

**A Claude Code agent for systematic-review data extraction.** Point
it at a set of included articles and a template describing what to
extract, and it fills the table cell by cell - frontmatter, then body
regex, then an LLM sub-agent for anything left - with a verbatim
source location (`Table 1`, `p.4 §"Methods"`, …) on every value, so
any cell can be audited back to the page it came from.

It also includes a **PRISMA 2020 screening** pipeline (title/abstract
then full-text) to go from raw CSV exports to a set of included
articles - **this part is still in development**, expect rough edges.
Extraction is the reliable, primary use case; screening is optional
and can be skipped entirely if you already know which articles to
extract from.

```
project-review/<vault>/<name>/   # one folder per review project
├── contexte.md                  # PICO, objective, question, outcomes
├── screening/                   # PRISMA 2020 - IN DEV, optional
└── extraction/                  # data-extraction table + output - THE core workflow
```

## Quick start

Extraction-first path - skips screening entirely, for when you
already have your set of included articles.

```bash
pip install -r requirements.txt      # core deps
pip install -e ".[llm]"              # + litellm/openpyxl, needed for --llm extraction
```

Every step below has a slash-command form AND a natural-language form
- both trigger the same command, Claude Code matches your sentence to
the right one by its description. Use whichever you prefer; the slash
form is exact, the natural-language form is there so you don't have
to memorize syntax.

1. **Bootstrap a project.**

   ```
   /extractor-init myproject
   ```
   *or, in natural language:* "start a new review project called
   myproject" / "create an extraction project for myproject"

   Interactive wizard: creates `project-review/<vault>/myproject/`, then
   walks you through `contexte.md` (review type, objective, research
   question, primary outcomes), co-designs the extraction template
   (pick from the default 27-column SR set - see below, a category
   subset, or a custom list), and asks you the extraction instruction
   for each column one at a time.

2. **Add your articles.** Either drop already-converted Markdown into
   `project-review/<vault>/myproject/extraction/biblio/markdown/`, or drop
   PDFs into `extraction/biblio/raw/` and convert them:

   ```bash
   python pdf2md/pdf2md_marker.py \
       project-review/<vault>/myproject/extraction/biblio/raw/ \
       project-review/<vault>/myproject/extraction/biblio/markdown/
   ```
   *or, in natural language:* "convert the PDFs in
   extraction/biblio/raw/ to markdown" (same trigger as
   `docs/workflows/conversion.md`, no slash command needed - it's a
   workflow, not a registered command).

   List the article slugs under "Source list" in `contexte.md` (or
   just leave them in the folder - the resolver picks up everything
   there).

3. **Run the extraction.**

   ```
   /extractor-table project-review/<vault>/myproject/
   ```
   *or, in natural language:* "run the extraction for myproject" /
   "fill the data-extraction table for project-review/<vault>/myproject/"

   Re-checks your column instructions for ambiguity (the comprehension
   debrief gate), then fills every cell: frontmatter -> body regex ->
   LLM fallback for whatever's left. Ambiguous cells are tagged
   `TO PRECISE` and grouped for a quick end-of-batch resolution instead
   of interrupting the run.

4. **Get your output.**

   ```
   project-review/<vault>/myproject/extraction/output/
   ├── extraction-detailed.xlsx   # value + verbatim source location, for audit
   └── extraction-coded.xlsx      # canonicalized, source stripped, R/Python-ready
   ```

That's the whole loop. See "How extraction works" below for the
template format and cell-filling rules, and `CLAUDE.md` for the vault
convention when running several review projects at once.

### The default 27-column SR set

When you don't paste a custom column list at Step 1, the template is
seeded from `DEFAULT_SR_COLUMNS` in `tools/extract_data.py` - 27
fields grouped by category:

| Category | Columns |
|---|---|
| Identifiers | `slug`, `first_author`, `year`, `journal`, `doi`, `country` |
| Design | `design`, `n_total`, `n_intervention`, `n_control` |
| Population | `age_mean`, `sex_pct_female`, `population`, `chronicity` |
| Baseline outcome | `baseline_fm` |
| Intervention | `intervention`, `intervention_subfamily`, `n_sessions`, `session_duration_min` |
| Outcomes | `primary_outcome_delta`, `p_value`, `effect_size`, `confidence_interval` |
| Safety | `adverse_events` |
| Quality | `risk_of_bias`, `trial_registration` |
| Free-form | `notes` |

This is a **starting point tuned for clinical rehab RCTs** (the domain
GraphBib/TallyBib were built for - notably `baseline_fm` is the
Fugl-Meyer motor scale), not a universal SR schema. At Step 1 you can
take it whole, pick a category subset interactively, or paste your own
list via `--columns` - most reviews outside that domain will want to
swap `baseline_fm` for their own primary outcome and adjust from there.

## How extraction works

**Template format (2-row Excel/CSV)**:
- Row 1 = column headers (variable names)
- Row 2 = per-column instructions, polymorphic:
  - `a | b | c` -> categorical strict (`| ...` makes it open)
  - `0=low, 1=high` -> ordinal coded (returns the code)
  - `(int)` / `(integer)` -> integer, rounds source decimals
  - `(years)` / `(0-100)` / `(mV)` -> float with unit
  - Sentence (3+ words) -> natural-language extraction rule
  - Empty -> implicit, agent asks during the Phase 1 debrief

**Three layers per cell**, in order: frontmatter (deterministic YAML
field mapping) -> body regex (heuristic clinical-field patterns) -> LLM
via the `extractor` sub-agent, with type/closure validation against
the column's spec. Cached in `tools/.cache/extract_llm.json` keyed by
(slug, column, instruction-hash), so re-runs on unchanged instructions
are free. Cells already filled by the user are never overwritten.

**Detailed output cell format**: `<value> | <source location>` (e.g.
`12.4 +/- 3.1 years | Table 1 row "Age"` or `RCT | Methods §"Study
design"`) - always traceable back to the page.

**Coded output**: same cells with the `| <source>` suffix stripped,
units removed for floats, decimals rounded for ints, categorical
labels canonicalized, strict mismatches blanked, open novel values
kept-but-flagged. Drop straight into R / Python / Excel pivot tables.

**Instruction review pass**: after you author column instructions
(interactively or via a batch run), the agent scans all of them for
10 issue types (empty instruction, no `NR` fallback on a strict
categorical, missing units, inconsistent tokens, …), severity-triages
them, and resolves each one with you before extraction starts - the
main quality gate that prevents downstream extraction failures.

**Backward compatible**: the single-file legacy 4-row template
(INSTRUCTIONS / TYPE / SCALE markers) still works with
`tools/extract_data.py <template>` directly - same flow without a
project folder.

## Screening (in development)

Optional pre-extraction phase - PRISMA 2020, title/abstract then
full-text - to go from raw database exports to a set of included
articles. **Still under active development**: the mechanics work
(dedup, PubMed/OpenAlex/Crossref metadata fetch, PRISMA flowchart,
verbatim-excerpt audit trail on every exclusion) but expect rough
edges and less polish than the extraction workflow.

```
/extractor-screen-init <name>          # build PICO + IN/OUT criteria
/extractor-screen-validate-criteria    # audit criteria.md before running
/extractor-screen-tiab <name>          # pass 1 - title/abstract
/extractor-screen-fulltext <name>      # pass 2 - full text
```

Included articles are auto-copied into `extraction/articles/`, ready
for `/extractor-table`. Full detail in `docs/workflows/screening.md`.

## Multiple projects & further reading

Run several reviews side by side under `project-review/<vault>/<name>/`
- see `CLAUDE.md` for the vault-resolution rules and the session-start
prompt that fires when more than one vault exists. `CLAUDE.md` also
covers the full sub-agent list, architecture, and house style.
