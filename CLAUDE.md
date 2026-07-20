# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working
with code in this repository.

## Project Overview

TallyBib runs systematic-review **screening + data extraction**: PRISMA
2020 title/abstract and full-text screening, then a data-extraction table
filled cell by cell with a verbatim source location per value. It is a
fork of the "Extractor side" of [GraphBib](https://github.com/Bousficam/GraphBib)
(the wiki/knowledge-graph agent), split out so the two can be worked on,
run, and shared independently. GraphBib remains the sibling repo for the
Obsidian-style wiki - TallyBib is standalone and does not require it.

Each review is a self-contained project under `project-review/<vault>/<name>/`.
`<vault>` groups projects by research domain (set via `$PROJECT_VAULT` or
the first path segment, e.g. `BCINET/mibci`) and is independent of any
GraphBib wiki vault - there is no cross-repo coupling, just a naming
convention you can reuse if the same domain has both a wiki and a review.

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

`project-review/` is gitignored in full (per-user analytical
artifacts, not versioned tooling) - see "Adapting / versioning" and
"Zero data in the repo" below.

## Multiple projects

You can run any number of reviews side by side - they share no state
and don't interact:

```
project-review/
├── BCINET/
│   ├── mibci/                  # project 1
│   ├── tms-dose-response/      # project 2
│   └── dti-biomarkers/         # project 3
└── cardiology/
    └── risk-factors/           # project in a different vault
```

**Vault resolution priority** (used by `/extractor-init`,
`/extractor-table`, and the `/extractor-screen-*` commands when the
vault isn't given explicitly):

1. The argument contains a `/` -> everything before the first `/` is
   the vault (e.g. `BCINET/mibci`).
2. `$PROJECT_VAULT` env var is set -> use it.
3. A single vault already exists under `project-review/` -> use it
   automatically.
4. Multiple vaults exist -> refuse, ask the user to disambiguate.
5. Legacy flat layout (`project-review/<name>/` projects with no
   vault level) -> refuse, ask the user to pick a vault or stay flat.

**Session-start prompt.** When `project-review/` holds >=2 vaults (or
a mix of vault-grouped and legacy flat projects) and `$PROJECT_VAULT`
is unset, the `SessionStart` hook
(`.claude/hooks/session_start_project.py`) lists them and tells
Claude to ask the user which vault to use before running any
extractor command, then persist the choice for the session by
merging `{"env": {"PROJECT_VAULT": "<choice>"}}` into
`.claude/settings.local.json` (preserve the existing `permissions`
block). This avoids re-asking on every command and is inherited by
sub-agents. Stays silent when there's only one vault (or one legacy
project) - nothing to disambiguate.

Naming a project vault after a GraphBib `$WIKI_VAULT` (same string)
is a convention you can use for consistency across the two repos, but
it's never enforced - `$PROJECT_VAULT` and `$WIKI_VAULT` are
independent env vars in independent repos.

## Zero data in the repo

`.gitignore` blanket-excludes `project-review/*` - raw PDFs, CSV
exports, screening decisions, and extraction outputs never enter git
history, regardless of vault/project nesting depth (a gitignored
directory is never descended into, so nested files are excluded too).
The only thing versioned under `.claude/`, `docs/`, `tools/`,
`pdf2md/` is the tooling itself. See `.gitignore` for the full list
(also covers `tools/.cache/`, `pdf2md/Split/*`, and standard
Python/OS cruft).

## House style

**No em dash or en dash.** Never emit the em dash (U+2014) or the en
dash (U+2013) in any output - reports, commit messages, docstrings,
extraction cells. Use a spaced hyphen ` - ` in place of an em dash, and
a plain hyphen `-` in place of an en dash (so ranges stay tight, e.g.
`10-20`), or restructure the sentence. Carried over as a personal
convention from GraphBib; there is no dedicated lint tool on this side,
so apply it by hand.

## Environment Setup

No dedicated conda env ships with this repo. Reuse whichever Python
environment already has the core deps (`PyYAML`, `requests`, `tqdm`) -
e.g. GraphBib's `llm-wiki-agent` env has everything needed for the
conversion pipeline (`marker-pdf`, `pymupdf4llm`) if you're on the same
machine. Otherwise:

```bash
pip install -r requirements.txt      # core only
pip install -e ".[llm]"              # + litellm / openpyxl for --llm extraction
pip install -e ".[conversion]"       # + marker-pdf / pymupdf4llm / markitdown for PDF -> MD
pip install -e ".[all]"              # everything
```

## Sub-agents

Three specialists in `.claude/agents/`. Delegate via `Agent` with
`subagent_type=<name>` when the task fits.

- `screener-tiab` - judge ONE article at title/abstract vs PRISMA
  criteria (haiku, never reads PDFs).
- `screener-fulltext` - judge ONE article at full text vs PRISMA
  criteria (sonnet, returns verbatim excerpt + source location for
  every exclusion).
- `extractor` - fill ONE cell of a SR data-extraction table.

Parent stays orchestrator; sub-agents do the focused work.

## Key Commands

Six slash commands drive the workflow, in `.claude/commands/`:

**Phase 1 - PRISMA screening (optional):**
1. `/extractor-screen-init <name>` - interactive build of PICO +
   inclusion/exclusion criteria -> `screening/criteria.md`.
2. `/extractor-screen-tiab <name>` - pass 1, title/abstract screening.
3. `/extractor-screen-fulltext <name>` - pass 2, full-text screening.

**Phase 2 - data extraction:**
4. `/extractor-init <name>` - interactive project bootstrap (contexte,
   template, instructions).
5. `/extractor-table project-review/<vault>/<name>/` - runs extraction.

**Validation (run before screening starts):**
6. `/extractor-screen-validate-criteria` - audit `criteria.md` for
   defects (vague terms, missing tags, placeholders) before screening.

Full workflow detail: `docs/workflows/screening.md` (PRISMA passes) and
`docs/workflows/data-extraction.md` (extraction table).

## Architecture

**Three layers per extracted cell**, in order: frontmatter (deterministic
YAML field mapping) -> body regex (heuristic clinical-field patterns) ->
LLM (`extractor` sub-agent) with type/closure validation against the
column's TYPE/SCALE spec. Cached in `tools/.cache/extract_llm.json` keyed
by (slug, column, instruction-hash), so re-runs on unchanged instructions
are free.

**Template format (2-row)**: row 1 = column headers, row 2 = per-column
instructions, polymorphic (`a | b | c` categorical strict, `0=low, 1=high`
ordinal coded, `(years)` float with unit, a full sentence = natural-
language rule, empty = agent asks during Phase 1 debrief).

**Detailed output cell format**: `<value> | <source location>` (e.g.
`12.4 +/- 3.1 years | Table 1 row "Age"`) - always traceable back to the
page. **Coded output**: same cells with the source suffix stripped,
canonicalized for direct R/Python/Excel use.

**Tools** (`tools/`):
- `screen_prisma.py`, `screen_dedupe.py`, `screen_fetch_metadata.py`,
  `screen_overlap.py`, `criteria_audit.py` - PRISMA screening mechanics.
- `extract_data.py`, `tabular.py` - data-extraction table engine.
- `_lib.py`, `crossref.py`, `fetch_oa.py` - shared helpers (frontmatter
  parsing, Crossref/OpenAlex/Unpaywall lookups, OA PDF fetch). Forked
  from GraphBib's copies - diverge freely, no link back is maintained.

**Conversion pipeline** (`pdf2md/`) - same PDF/EPUB -> Markdown pipeline
as GraphBib (Marker -> Mistral OCR fallback -> pymupdf4llm fallback ->
frontmatter enrichment). See `docs/workflows/conversion.md`. Forked, not
linked - GraphBib keeps its own copy.

## Adapting / versioning

Only the tooling (`.claude/`, `docs/`, `tools/`, `pdf2md/`) is meant to
be versioned/shared. `project-review/` holds per-study data (raw PDFs,
screening decisions, extraction outputs) - keep that in your own
storage (ownCloud, Downloads) rather than committing it, same convention
as GraphBib.
