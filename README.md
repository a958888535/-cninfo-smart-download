# cninfo-smart-download

`cninfo-smart-download` is an open-source Codex/OpenClaw skill for batch downloading reports from CNINFO (巨潮资讯), with deterministic filtering for latest, revised, corrected, and ESG-style disclosures.

It is designed for agent workflows where:

- an agent decides what should be downloaded
- a script does the actual query, grouping, selection, download, and manifest writing

## What It Does

- resolves stock targets such as `000333` or `美的集团`
- queries CNINFO announcement records
- groups similar filings by report family and period
- prefers full reports over summaries
- prefers revised or corrected reports when appropriate
- downloads selected files
- writes `targets.json`, `raw-manifest.json`, `selected-manifest.json`, `decision-log.jsonl`, and `summary.json`

## Included Runtimes

- `scripts/cninfo_tool.mjs`
  Main Node.js runtime. Recommended for Codex and OpenClaw environments.
- `scripts/cninfo_smart_download.py`
  Python helper workflow for environments that already have Python 3.
- `scripts/cninfo_query.py`
  Query-only helper for dry-run review.

## Quick Start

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

Example ESG run:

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

## Repository Layout

- `SKILL.md`
  Skill instructions for Codex/OpenClaw.
- `agents/openai.yaml`
  Skill UI metadata.
- `agents/team-config.yaml`
  Suggested role handoff chain for team execution.
- `references/`
  Selection and workflow references.
- `scripts/`
  Deterministic download/query scripts.

## Notes

- This project relies on observable CNINFO site behavior and currently uses:
  - `https://www.cninfo.com.cn/new/hisAnnouncement/query`
  - `https://static.cninfo.com.cn/<adjunctUrl>`
- CNINFO may change its site behavior over time. If that happens, update the scripts rather than the overall workflow.
- Use this project responsibly and make sure your usage complies with CNINFO terms and applicable rules.

## License

MIT

