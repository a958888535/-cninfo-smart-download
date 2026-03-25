# Selection Rules

This file defines the deterministic rules used to decide what "latest" and "corrected" mean for CNINFO report downloads.

## Integration Notes

- The bundled scripts use the CNINFO site query flow exposed through `https://www.cninfo.com.cn/new/hisAnnouncement/query`.
- Download URLs are constructed from each result's `adjunctUrl`, usually under `https://static.cninfo.com.cn/`.
- Treat those endpoint details as operational assumptions inferred from site behavior, not as a stable public API contract.

## Default Exclusions

Exclude these title markers unless the user explicitly wants them:

- `摘要`
- `英文版`
- `取消`

Optional exclusions depending on the task:

- `提示性公告`
- `说明会`
- `投资者关系活动记录表`

## Correction Markers

These markers increase the revision score:

- strong:
  - `修正版`
  - `更正版`
  - `更新后`
  - `更正后`
  - `修订后`
- medium:
  - `修订`
  - `更正`
  - `补充`
  - `补充更正`

## Title Normalization

To compare documents that belong to the same logical report:

1. Remove whitespace and punctuation variants.
2. Remove bracketed revision markers such as `（修订版）`, `（更正版）`, `（更新后）`.
3. Keep the report family marker such as `年度报告`, `半年度报告`, `第一季度报告`, `ESG报告`.
4. Keep the issuer identity if present.

This produces a base title used for grouping.

## Selection Policy

### `corrected-first`

Use when the user wants the latest valid version of each report.

Sort each group by:

1. correction score
2. publication timestamp
3. announcement id

Take the top item.

### `latest-only`

Use when the user only cares about the newest publication that matches the title filter.

Sort each group by:

1. publication timestamp
2. correction score
3. announcement id

Take the top item.

### `all-matches`

Use when the user wants the full candidate set for legal review, model training, or manual reconciliation.

## When To Escalate

Do not silently auto-select when:

- the same normalized title appears with multiple files on the same day
- the result set mixes summary and full report titles in a way the user did not specify
- the later document title does not clearly say revised/corrected, but seems to replace an earlier one

In those cases, save the manifest and explain the ambiguity.
