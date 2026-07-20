# TallyBib

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**A coding agent skill for systematic-review screening and data
extraction.** Drop CSV exports from PubMed/Scopus/etc. into a project
folder and TallyBib runs PRISMA 2020 screening (title/abstract, then full
text) and fills a data-extraction table cell by cell, with a verbatim
source location on every value.

This is a fork of the "Extractor side" of
[GraphBib](https://github.com/Bousficam/GraphBib), split into its own
repo so the systematic-review tooling can be run and shared independently
of the wiki/knowledge-graph agent. It shares GraphBib's PDF -> Markdown
conversion pipeline and a few HTTP helpers (Crossref, Unpaywall), forked
rather than linked - the two repos can diverge freely from here.

```
project-review/
└── <vault>/<name>/       # One folder per review project
    ├── contexte.md       # PICO, objective, question, outcomes
    ├── screening/        # PRISMA 2020 - pass 1 (T/A) + pass 2 (full text)
    └── extraction/       # Data-extraction table + output
```

## Systematic review - screening + extraction

Review projects live under `project-review/<vault>/<name>/` -
self-contained per review, organized in two sequential phases. The
`<vault>` groups projects by research domain (set via `$PROJECT_VAULT`
or as the first path segment, e.g. `BCINET/mibci`).

```
project-review/BCINET/mibci/
├── contexte.md          # Shared scope (PICO, objective, question, outcomes)
├── screening/           # PRISMA 2020 - pass 1 (T/A) + pass 2 (full text)
│   ├── criteria.md            # PICO + IN/OUT criteria with mnemonic tags
│   ├── identified/            # User drops CSV exports (pubmed.csv, scopus.csv, …)
│   ├── tiab-decisions.csv     # Per-record decisions from pass 1
│   ├── fulltext-decisions.csv # Per-article decisions from pass 2 (with verbatim excerpts)
│   ├── 1st-pass/{raw,markdown}/   # PDFs auto-fetched + converted for pass 2
│   └── reports/{tiab,fulltext,prisma-flowchart}.md  # Auto-generated
└── extraction/          # Phase 2 - data extraction
    ├── instructions.md  # Per-column extraction spec (agent-authored from Phase 1 debrief)
    ├── template.xlsx    # 2-row template (variable name + instruction)
    ├── articles/        # MDs of included articles
    └── output/
        ├── extraction-detailed.xlsx   # Verbatim + units + source location
        └── extraction-coded.xlsx      # Strict per-instruction (R-ready)
```

**Six slash commands drive the workflow:**

#### Phase 1 - PRISMA screening (optional)

1. **`/extractor-screen-init <name>`** - interactive build of PICO +
   inclusion / exclusion criteria -> `screening/criteria.md`. Each
   criterion gets a mnemonic tag (`wrong-population`, `not-RCT`,
   `non-english`, …) consumed by the screener sub-agents in their
   decision output.

2. **`/extractor-screen-tiab <name>`** - pass 1, title/abstract.
   - Dedupes CSV exports (DOI > PMID > fuzzy title/author/year)
   - Fetches missing abstracts via PubMed -> OpenAlex -> Crossref cascade
   - Delegates one decision per record to the `screener-tiab`
     sub-agent (haiku - title + abstract only, never reads PDFs)
   - **Reads `background/notes.md`** when present (domain primer
     authored by the user - gives every screener decision the same
     context)
   - Defaults to over-inclusion (`uncertain` -> retrieve)
   - **Flags side-useful excludes** (`intro` / `discussion` /
     `method` / `reco` / `general`)
   - Auto-fetches PDFs of included articles via Unpaywall
   - Lists paywalled PDFs in `1st-pass/missing.md` for manual fetch
   - Updates the PRISMA flowchart

3. **`/extractor-screen-fulltext <name>`** - pass 2, full text.
   - Reads each article's MD body via the `screener-fulltext`
     sub-agent (sonnet - Methods + Results mandatory)
   - **Reads `background/notes.md`** when present (same primer as T/A)
   - Every full-text exclusion carries a **verbatim excerpt + source
     location** (audit trail)
   - **Re-evaluates side-use on a more reliable basis** (the body) -
     with optional justifying excerpt + location per side flag
   - Mandatory user audit gate (sample + all `uncertain` + all
     `side_use` flagged rows)
   - Copies included articles into `extraction/articles/`
   - Copies side-flagged excludes into
     `extraction/biblio/side/<category>/<slug>.md` + appends to the
     per-category `index.md`

#### Phase 2 - data extraction

4. **`/extractor-init <name>`** - interactive bootstrap.
   Creates the full project skeleton (both `screening/` and
   `extraction/`), then walks you through:
   - **contexte.md** (5 structured questions: review type, objective,
     research question, primary outcomes, style notes - plus 0-5
     targeted follow-ups; eligibility criteria section for inclusion/
     exclusion rules used to flag wrongly-included articles)
   - **template** (co-design if blank: default 27-col SR set,
     category subset, or paste custom list)
   - **instructions** (per-column dialog: type-hint / categorical-strict /
     categorical-open / coded / NL - with int vs float and strict vs open
     confirmation)
   - **mandatory instruction review pass**: after saisie, scans all
     columns for 10 issue types (empty, no NR fallback, open/closed
     ambiguity, missing units, inconsistent tokens, etc.), severity
     triage, resolves one by one before finalising

5. **`/extractor-table project-review/<vault>/<name>/`** - runs extraction.
   - **Article resolution**: for each article, locates PDF
     (`extraction/biblio/raw/` or, if the project went through screening,
     `screening/1st-pass/raw/`) and MD; copies both (never moves). Fuzzy
     PDF search when the filename doesn't match the slug exactly.
   - **Eligibility check**: compares each article's characteristics
     against the review's eligibility criteria in `screening/criteria.md`
     (or `contexte.md` if no screening was run); flags potential
     mismatches before extraction begins; user decides.
   - Deterministic + LLM extraction; ambiguous cells tagged
     `À PRÉCISER - [verbatim]` without interrupting the batch.
   - **End-of-batch resolution**: ambiguous cells grouped by column;
     agent proposes adapted instruction; user can accept (updates
     `template.xlsx` row 2 + `instructions.md`, re-extracts) or ignore.
   - **Adaptive refinement proposals** (add column / split / refine
     instruction) based on observed patterns, after each batch.
   - **Output format**: both detailed and coded files carry two header
     rows - row 1 = column names, row 2 = instructions.

6. **`/extractor-screen-validate-criteria`** - deterministic audit of
   `screening/criteria.md` before screening starts (vague terms, missing
   tags, placeholders, subjective phrasing).

**Template format (2-row)**:
- Row 1 = column headers (variable names)
- Row 2 = per-column instructions, polymorphic:
  - `a | b | c` -> categorical strict (`| ...` makes it open)
  - `0=low, 1=high` -> ordinal coded (returns the code)
  - `(int)` / `(integer)` -> integer, rounds source decimals
  - `(years)` / `(0-100)` / `(mV)` -> float with unit
  - Sentence (3+ words) -> natural-language extraction rule
  - Empty -> implicit, agent asks during Phase 1 debrief

**Detailed output cell format**: `<value> | <source location>`
(e.g. `12.4 +/- 3.1 years | Table 1 row "Age"` or `RCT | Methods §"Study design"`).
The source location is precise - `Table N` / `Fig N` / `p.N §"heading"` /
`Section §"subsection"` - so you can audit any cell back to the page.

**Coded output**: same cells with the `| <source>` suffix stripped,
units removed for floats, decimals rounded for ints, categorical
labels canonicalized, strict mismatches blanked, open novel values
kept-but-flagged. Drop straight into R / Python / Excel pivot tables.

**Three layers per cell**: frontmatter (deterministic) -> body regex
(heuristic) -> LLM via the `extractor` sub-agent (haiku) with
type/closure validation. Cached in `tools/.cache/extract_llm.json`
keyed by (slug, column, instruction-hash) so re-runs on unchanged
instructions are free.

**Backward compatible**: the single-file legacy 4-row template
(INSTRUCTIONS / TYPE / SCALE markers) still works with
`tools/extract_data.py <template>` directly - same flow without the
project folder.

## Installation

```bash
pip install -r requirements.txt      # core only
pip install -e ".[llm]"              # + litellm / openpyxl for --llm extraction
pip install -e ".[conversion]"       # + marker-pdf / pymupdf4llm / markitdown for PDF -> MD
pip install -e ".[all]"              # everything
```

See `CLAUDE.md` for the full architecture, sub-agent list, and house
style notes.
