# cninfo-smart-download

`cninfo-smart-download` is an open-source Codex/OpenClaw skill for batch downloading reports from CNINFO (巨潮资讯), with deterministic filtering for latest, revised, corrected, and ESG-style disclosures.

It is built for agent workflows where:

- an agent decides what should be downloaded
- a script performs the actual query, grouping, version selection, download, and manifest writing

## Highlights

- resolves stock targets such as `000333` or `美的集团`
- queries CNINFO announcement records through the current site flow
- groups filings by report family and report period
- prefers full reports over summaries
- prefers revised or corrected versions when appropriate
- downloads selected files and writes auditable manifests
- supports both Codex/OpenClaw skill usage and direct CLI usage

## What Gets Written

Each serious run can produce:

- `targets.json`
- `raw-manifest.json`
- `selected-manifest.json`
- `decision-log.jsonl`
- `summary.json`
- downloaded files

This makes it easier to review why a file was selected, skipped, or kept for manual inspection.

## Included Runtimes

- `scripts/cninfo_tool.mjs`
  Main Node.js runtime. Recommended for Codex and OpenClaw environments.
- `scripts/cninfo_smart_download.py`
  Python helper workflow for environments that already have Python 3.
- `scripts/cninfo_query.py`
  Query-only helper for dry-run review.

## Quick Start

Annual report example:

```powershell
node scripts/cninfo_tool.mjs sync `
  --market szse `
  --target 000333 `
  --report-type annual-report `
  --date-from 2024-01-01 `
  --date-to 2025-12-31 `
  --download-policy latest-only `
  --revision-policy prefer-revised `
  --output-dir .\downloads\midea `
  --workspace .\run\midea
```

ESG example:

```powershell
node scripts/cninfo_tool.mjs sync `
  --market szse `
  --target 000333 `
  --report-type all `
  --keyword ESG报告 `
  --date-from 2024-01-01 `
  --date-to 2025-12-31 `
  --download-policy all-matches `
  --revision-policy keep-both-when-uncertain `
  --output-dir .\downloads\midea-esg `
  --workspace .\run\midea-esg
```

## Use As A Skill

This repository is also a skill package.

- `SKILL.md`
  Main skill instructions for Codex/OpenClaw.
- `agents/openai.yaml`
  Skill UI metadata.
- `agents/team-config.yaml`
  Suggested role handoff chain for multi-agent execution.
- `references/`
  Selection and workflow references.
- `scripts/`
  Deterministic query and download scripts.

To use it in Codex, copy the repository folder into your local skills directory and invoke it as `$cninfo-smart-download`.

## Selection Behavior

The current selection logic is designed to be practical and auditable:

- prefer full reports over summaries
- prefer revised or corrected versions over originals when the title strongly indicates replacement
- keep both candidates when the relationship is unclear and the policy asks for conservative handling

Detailed rules live in `references/selection-rules.md`.

## Live Test Coverage

The project has been live-tested against current CNINFO behavior with examples such as:

- Ping An Bank annual reports
- Midea Group 2024 and 2023 annual reports
- Midea Group ESG reports

These tests verified:

- CNINFO search flow
- static PDF download URLs
- manifest generation
- end-to-end download behavior

## Repository Layout

- `SKILL.md`
- `README.md`
- `LICENSE`
- `package.json`
- `agents/`
- `references/`
- `scripts/`

## Notes And Limitations

- This project relies on observable CNINFO site behavior and currently uses:
  - `https://www.cninfo.com.cn/new/hisAnnouncement/query`
  - `https://static.cninfo.com.cn/<adjunctUrl>`
- CNINFO may change its site behavior over time. If that happens, update the scripts rather than the overall workflow.
- Some disclosure families such as ESG, responsibility reports, committee rules, and multilingual variants can still benefit from more specialized filters depending on your use case.
- Use this project responsibly and make sure your usage complies with CNINFO terms and applicable rules.

## License

MIT
