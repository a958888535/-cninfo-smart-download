# Team Playbook

Use this playbook when the request is broad, multi-company, or has unclear wording.

## Team Topology

1. Intake Planner
   Convert the request into explicit operational constraints.

2. Screening Analyst
   Turn the operational constraints into:
   - query list
   - report keywords
   - exclude keywords
   - corrected-vs-latest preference

3. Fetch Operator
   Execute the deterministic script and save the manifest.

4. Audit Reviewer
   Review grouped selections, retries, and download failures.

## Intake Checklist

- Which issuers: names, stock codes, industries, or "all companies in a theme"?
- Which report family: annual, interim, quarterly, ESG, bond, prospectus, ad hoc?
- Which time window: convert "latest", "this year", "recent years" into absolute dates.
- Which version rule:
  - `corrected-first`: if a later corrected/revised version exists, pick it.
  - `latest-only`: pick the most recent matching title, regardless of why it is newer.
  - `all-matches`: keep all candidates for manual review.
- Which exclusions: `摘要`, `英文版`, `取消`, attachments, presentations?

## Screening Strategy

- Prefer company code plus report keyword when codes are known.
- Prefer company name plus report keyword when only names are known.
- For theme-based collection, start with report keywords and a narrow date window, then review a dry-run manifest before downloading.
- If the request mixes multiple report families, keep them as separate keyword sets and merge the final result later.

## Execution Strategy

- Use `cninfo_query.py` first when:
  - the population is large
  - the selection rule is disputed
  - you expect title ambiguity
- Use `cninfo_smart_download.py` directly when:
  - the scope is already tight
  - the version policy is clear
  - the user wants immediate files

## Audit Rules

- Inspect the manifest groups rather than trusting raw title sorting.
- Flag groups where multiple documents share the same normalized title and publication day.
- Report skipped downloads and HTTP failures.
- If a corrected version exists but the title marker is weak, explain the inference.
