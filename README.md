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

### Choosing your columns

Step 1 doesn't hand you a fixed schema to accept or reject - the agent
**co-designs the column list with you**, one question at a time:

- Take the built-in 27-column SR set as-is (a starting point tuned for
  clinical rehab RCTs - identifiers, design, population, intervention,
  outcomes, safety, quality, plus a free-form notes column).
- Walk through it category by category and keep only what's relevant
  (`[Y/n]` per category).
- Start blank and add columns one at a time, or paste your own list.

Whichever route you pick, the agent then asks you the extraction
instruction for each column individually and confirms its
interpretation before moving on - so the template always ends up
matched to your review, not the default set.

**Already have your own template?** Skip the co-design entirely -
point `/extractor-table` straight at your `.xlsx`/`.csv` (with or
without instructions already filled in). It reads every column,
infers what it can (type, whether a categorical is strict or open,
the allowed values), and shows you the result split into what it's
confident about vs. what needs your input, one targeted question per
ambiguous column - before extracting a single cell.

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
