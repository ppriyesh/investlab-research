# InvestLab Research Intelligence — additive upgrade

Keep the existing survey, console and import feature. This adds /research/analytics and /api/analytics/v3, using the existing database and researcher authorization. No database writes or schema changes. No credentials included.

## Install
1. Download/extract the ZIP. Copy research_analytics.py and research_analytics.html into the same GitHub folder as app.py. Keep the current requirements.txt (FastAPI, numpy, pandas, scipy, statsmodels already used by InvestLab).
2. At the very end of app.py (after app, db and auth are defined), append:

```python
from research_analytics import install
install(app, db, auth)
```

This assumes your current helpers have the original signatures db('GET') -> list of raw response dictionaries, and auth(request) -> raises HTTPException for invalid bearer token. If your helpers differ, adapt those two arguments. If synthetic records live in a separate table and your current db supports demo=True, instead use `install(app, lambda method: db(method) + db(method, demo=True), auth)`; use only if the two tables are distinct. Do not duplicate records.
3. Commit the two new files and updated app.py to GitHub. Vercel redeploys automatically. Open https://investlab-research.vercel.app/research/analytics and enter ADMIN_TOKEN. Choose Synthetic test records to inspect the generated demonstration. The default selection is non-synthetic, which still needs verification of technical/pilot records.
4. Verify counts against original console. Check all tabs, filters, exports and incorrect-password behavior. Never share the administrator token. Preserve data labels in screenshots and exports.

## Statistical protocol
- Exact binomial tests: isolated attribute contrasts; one decision per participant per attribute, excludes opt-outs; exact 95% intervals, Holm correction across eight tests.
- Welch two-sample t-test: allocation in randomized communication groups; mean difference, 95% CI, Hedges g. Treat as primary if prespecified before real collection.
- Binary logistic GLM: A vs B; differences in attributes; respondent-clustered SEs. Full-level contrasts match original survey: brand 0→1, ln AUM ratio 18000/650, AMC age 3→15 years (scaled per decade), rating 3→5, return 12→16%, fee 1.10→0.65%, style traditional→adaptive, risk 20→12%. Display odds ratio intervals, Holm across eight slopes. Minimum display floor 30 clusters, 100 binary decisions; check sample adequacy and convergence. Other survey versions or changed attribute ranges require updating contrasts. Brand-return coefficient ratio exploratory, no uncertainty interval.
- Chi-square: two stress groups versus decisions; p suppressed if expected cell <5; Cramér V. Not an observed retention test.
- Say–do: within-person isolated choice among those naming / not naming each priority; descriptive, not a difference between incompatible rates. Experience heatmap descriptive. No claims of subgroup significance without interaction models.
- Synthetic tests and non-synthetic records are never pooled. Source labels rely on synthetic=true or SYNTHETIC- respondent ID; verify all records have correct provenance. Unflagged does not establish genuine participation. Structural checks do not detect bots. Text excerpts require manual redaction and theme coding. Repeated filtering and live testing are exploratory. Use a frozen, verified sample for final inference.

## Testing and limitations
Python syntax and JS syntax checked. Statistical smoke test with 100 generated fixture records (not saved to database), source isolation, subgroup filters and JSON serialization passed. No access to deployed app or current source files; integration assumptions based on original app schema and pasted dashboard. No end-to-end browser/cloud test. Full refresh recalculates from raw data every 30 seconds while connected; may require caching for larger studies. Existing original console/import unchanged. Exports contain analysis summaries, not underlying raw records; use original raw export for provenance audit.
