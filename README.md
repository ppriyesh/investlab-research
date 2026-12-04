# InvestLab 2.0
Public survey `/`; private researcher console `/research`. No real fund data: all profiles and returns are synthetic experimental stimuli. Actual responses must come from real consenting adults.

## Local test
Python 3.12 recommended. `python -m venv .venv`, activate it, then `pip install -r requirements.txt`.
macOS/Linux: `INVESTLAB_LOCAL=1 ADMIN_TOKEN=local-test uvicorn app:app --port 8000`
Windows PowerShell: `$env:INVESTLAB_LOCAL='1'; $env:ADMIN_TOKEN='local-test'; uvicorn app:app --port 8000`
Open http://localhost:8000 and http://localhost:8000/research; enter local-test in researcher console. Local submissions stay in local.sqlite. Never upload pilot/test records to the production database.

## Deploy
1. Create Supabase project, enable Data API, run schema.sql in SQL Editor. Copy project URL and server-only secret key (legacy service_role also supported). Never publish key.
2. Create a private GitHub repository with these project files at root. Do not commit data or secrets.
3. Import repository in Vercel; select FastAPI framework preset. Add SUPABASE_URL, SUPABASE_SECRET_KEY, ADMIN_TOKEN (long random password) to production environment variables. Do not set INVESTLAB_LOCAL on Vercel. Deploy.
4. Visit deployed domain and /research. Test on separate pilot database first; verify saving, authentication and exports. Use fresh production DB and freeze protocol before recruiting. Rotate token if exposed. Restrict console access to research team. Public submit is not bot-proof; add rate limiting/CAPTCHA before broad public distribution; respondent ID deduplicates retries, not repeat people.
5. Dashboard polls every 30 seconds while open. Raw export contains complete submitted records. Store offline encrypted backups; restrict access; redact free text before sharing. Add project contact and retention period to consent notice before recruitment; confirm institution requirements.

## Analysis
Download responses.json from dashboard; run `python analysis.py responses.json` in project folder. Produces participants.csv, choices.csv, results.json. Exact binomial tests compare each isolated attribute preference against 50% among A/B choices; report Neither separately. Welch t-test compares mean allocation to newer AMC in randomized groups. Binary logistic regression uses A-minus-B attribute differences and respondent-clustered standard errors; not a model of opt-outs. Regression unit: ln(AUM), AMC age per 10 years, rating per star, returns/fee/risk per percentage point, familiar and adaptive binary. Chi-square stress test only reported if expected counts >=5. No multiplicity adjustment yet; pre-specify transparency as primary, treat remaining tests exploratory or use Holm correction at final analysis. No true historical market data included. Qualitative prompts: code manually by theme, preserve disconfirming cases and double-code subset. Do not repeatedly test for significance to decide stopping; set sample goal before recruitment. Randomized message comparison measures bundled description, not pure transparency, and stress tasks bundle performance and style. Volatility is illustrative not estimated from synthetic charts. No causal claims about real-world flows.
