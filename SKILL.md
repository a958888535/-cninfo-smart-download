---
name: cninfo-smart-download
description: Use this skill when the task is to batch search, filter, version-resolve, and download reports from cninfo (巨潮资讯), especially when the user wants the latest filing, the corrected or revised filing, or an auditable manifest that explains why a document was kept or skipped.
---

# CNINFO Smart Download

## Overview

This skill turns Codex or OpenClaw into a focused CNINFO report operator. It splits the job into two layers:

- Agent layer:
  translate the user's request into targets, report families, date ranges, and version rules.
- Script layer:
  query CNINFO, group similar filings, prefer revised versions when appropriate, download files, and write manifests.

Prefer the bundled Node script for real work in this workspace because Node is available here. Keep the Python helpers as optional alternatives for environments that already have Python 3 installed.

## When To Use It

Use this skill when the request involves any of these patterns:

- batch download CNINFO reports by issuer, stock code, or keyword
- only keep the latest or corrected version of a report
- separate full reports from summaries, English versions, or notices
- create a manifest for later review before downloading
- run an OpenClaw-style multi-role workflow for disclosure collection

## Team Workflow

When the user explicitly asks for a team or delegated work, use this four-role chain:

1. `intake-planner`
   Convert the user request into explicit targets, report families, dates, and version policy.
2. `screening-analyst`
   Decide query terms, include rules, exclude rules, and how to treat revised or corrected titles.
3. `fetch-operator`
   Run the deterministic script and persist raw manifests, selected manifests, and downloads.
4. `audit-reviewer`
   Check ambiguous groups, confirm replacements, and summarize what still needs human review.

If the user does not explicitly ask for team mode, keep the same role boundaries mentally and execute them in one agent.

## Quick Start

Main runtime in this workspace:

```powershell
node scripts/cninfo_tool.mjs sync `
  --market szse `
  --target "宁德时代" `
  --report-type annual-report `
  --date-from "2024-01-01" `
  --date-to "2026-03-25" `
  --download-policy latest-only `
  --revision-policy prefer-revised `
  --output-dir ".\\downloads\\ningde" `
  --workspace ".\\downloads\\ningde-run"
```

Python alternative if Python 3 is already present:

```powershell
py -3 scripts/cninfo_smart_download.py `
  --query "宁德时代" `
  --report-keyword "年度报告" `
  --date-range "2024-01-01~2026-03-25" `
  --prefer corrected-first `
  --output-dir ".\\downloads\\ningde"
```

## Main Files

- `scripts/cninfo_tool.mjs`
  Node.js pipeline for target resolution, query, selection, download, and manifest writing.
- `scripts/cninfo_smart_download.py`
  Python helper flow for environments that already have Python 3.
- `scripts/cninfo_query.py`
  Query-only helper when you want a dry-run manifest first.
- `references/selection-rules.md`
  Detailed rules for latest vs revised vs summary selection.
- `references/team-playbook.md`
  Role boundaries and handoff guidance for OpenClaw or Codex team mode.
- `agents/team-config.yaml`
  Lightweight team metadata for orchestrated use.

## Operating Rules

1. Turn vague time phrases into exact dates before running.
2. Default to `latest-only` plus `prefer-revised` unless the user explicitly wants every match.
3. Default to excluding summaries, English versions, and cancellation notices unless the user asks for them.
4. For large scopes, create and inspect a manifest before bulk download.
5. If version relationships are ambiguous, keep both top candidates and report the ambiguity instead of silently dropping one.

## Output Expectations

Each serious run should leave behind:

- a target-resolution file
- a raw manifest
- a selected manifest
- a decision log
- a summary
- downloaded files when download mode is enabled

## CNINFO Details This Skill Relies On

This skill is built around observable CNINFO behavior verified on March 25, 2026:

- search page logic uses `/new/hisAnnouncement/query`
- announcement records include fields such as `announcementId`, `adjunctUrl`, `orgId`, `secCode`, and `announcementTitle`
- downloadable files are served from `https://static.cninfo.com.cn/<adjunctUrl>`
- stock metadata is published as JSON such as `/new/data/szse_stock.json`

If CNINFO changes these interfaces later, update the script rather than rewriting the workflow.
