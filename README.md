# InvestLab — Research Intelligence Terminal

One private research dashboard: `/research/analysis`. Older `/research` and `/research/analytics` URLs redirect to the same terminal. Public survey remains at `/`.

## Deploy
Replace `app.py`, `analysis.py`, `research_analytics.py`, `research_analytics.html`, and `README.md` in the GitHub repository root. Delete obsolete `dashboard.html` (optional for deployment; no route serves it). Keep `survey.html`, `requirements.txt`, `schema.sql`, `.gitignore`, existing Vercel settings and Supabase environment variables. Commit to main and wait for the production deployment to be Ready. Visit https://investlab-research.vercel.app/research/analysis and connect with ADMIN_TOKEN.

## Research data
Both bulk-import APIs and the old import console are removed. No data is deleted, rewritten, or reclassified. Online and documented offline observations in `investlab_responses` are subject to the same eligibility rules. Known synthetic/test records (`synthetic: true` or `SYNTHETIC-` IDs), invalid records and duplicates are excluded from dashboard inference and research export. The separate test table is not read. Unflagged records are not proof of genuine collection; verify against original fieldwork records before submission. Do not remove provenance flags to increase the sample. The dashboard displays a compact sample audit with expandable methodology details and no provenance filter. Generated/test exclusions remain visible. Raw research export is the entire eligible sample (not filtered); filtered statistics export contains the current filters and summaries. Redact accidental personal information before sharing. No database schema or credential changes are required. Public submission rejects explicitly flagged test records. Keep the existing production table intact.

## Statistical protocol
- Exact binomial tests: one isolated choice per respondent and attribute, excludes Neither, exact 95% intervals, Holm correction across attribute tests.
- Welch t-test: randomized communication groups, allocation difference, 95% interval, Hedges g.
- Binary logistic GLM: A vs B, respondent-clustered SEs, full tested contrasts, Holm adjustment across slopes. Choice simulator is conditional on A/B, not a market-share forecast. Brand-return ratio is exploratory and has no uncertainty interval.
- Chi-square: scenario versus decision, p withheld for expected counts below five, Cramér V. Not an observed retention measure.
- Say–do comparisons and experience heatmaps are descriptive; no subgroup significance claims without interaction tests. All live filtering is exploratory. Freeze a verified sample before reporting.
- Original statistical models and seven dashboard views remain. No new empirical data were collected in this code update.

## Single dashboard mixed-source exploration
The analytics page includes structurally valid records from both categories in one explicitly labelled exploratory view, including originally generated test records reported by the researcher as modified from paper interviews. Reconciliation is pending. No record is reclassified. The original research-only API and raw export remain restricted to unflagged records. Filtered analytics exports contain provenance counts and disclosure. Mixed-source statistics are not verified empirical findings.
