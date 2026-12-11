# NovaTech revenue cockpit

[![CI](https://github.com/amaral-code/novatech-revenue-cockpit/actions/workflows/ci.yml/badge.svg)](https://github.com/amaral-code/novatech-revenue-cockpit/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/amaral-code/novatech-revenue-cockpit)](https://github.com/amaral-code/novatech-revenue-cockpit/releases)

[Português](README.md)

This is project 29 of the series.

## Explain it in 1 minute

1. **Problem:** leadership asks "how much will we bill, and where is the risk?" The answer is spread across 4 models, each with its own CSV.
2. **Decision:**
   - no training here;
   - each model's version is pinned by file hash, and each panel shows the model's limits;
   - access is decided in the data layer.
3. **Engineering:**
   - SHA-256 contracts;
   - scope tested for 15 reps and 4 regions;
   - bcrypt login with lockout;
   - non-root Docker;
   - validated Terraform;
   - 66 tests.
4. **Proof:**
   - 0 rows from another owner;
   - 7 provoked failures with 0 exceptions;
   - worst p95 of 0.58 s.
5. **What went wrong:**
   - A missing score file once showed "Hot leads: 0".
   - Upgrading the models to v1.1.0 zeroed the first key of the attention ranking.

Revenue cockpit for NovaTech. It brings together, on one screen, the quarterly forecast, the pipeline, hot leads, at-risk customers and cross-sell, all from the pinned releases of 4 portfolio models. Each person sees only their own data: leadership sees the whole company, a manager sees their region, and a rep sees their book. The protocol was committed before the code, and 7 failures were provoked and measured.

## Problem

- The 4 models already exist, each with its own repository and CSV. Answering "how much will we bill, and where is the risk?" meant opening 4 files and joining them by hand.
- A dashboard built on models inherits their errors. A swapped or broken file can become a wrong number in front of leadership, with no warning.
- A rep must not see a colleague's book, and a manager must not see another region. A UI filter is not enough, because it can be changed through the URL.

## Solution

- **Sources.** The v1.1.0 releases of the forecasting (16), lead scoring (14), churn (15) and cross-sell (18) projects, plus the pipeline and owners from the data generator, without personal data.
- **Data contracts.** Each release file is checked against its SHA-256 hash, columns and value ranges. A file that fails is kept out, and its panel says why.
- **Row-level access, in the data layer.** Scope is applied before any screen. Sidebar filters and the `?vendedor=` URL parameter can only narrow it.
- **Login.** Passwords are stored only as bcrypt hashes. 5 failures in a row lock the user for 15 minutes, counted per server process rather than per tab.
- **Honest panels.** Every panel shows the model version and date, what it guarantees and what it does not, and a yellow badge after 45 days.
- **Observability.** One JSON line per login and per page view, with timing, and no passwords or table data.
- **Deploy.**
  - Streamlit Community Cloud.
  - A non-root Dockerfile with a healthcheck, tested in CI.
  - Terraform for App Runner with a budget alarm, validated but not applied, because the series' AWS account has no card.

## Results

Data as of 2026-11-30:

| Leadership question | Answer |
| --- | --- |
| Next-quarter revenue? | **R$ 2.91M**, 80% interval R$ 2.80M to R$ 3.13M |
| Open pipeline, and how much will close? | **R$ 2.29M** in 94 deals; **R$ 1.29M** at each stage's historical win rate |
| Hot leads in the queue? | **20** of 697 open leads; the score already discounts time open |
| Monthly revenue at risk? | **R$ 539k** MRR across 165 customers flagged for contact |
| Upsell potential? | **R$ 510k/month** if 385 customers accept, 121 backed by a confirmed rule |
| Who needs attention? | the rep with the most hot leads in the queue (3) and the least weighted pipeline |

| Requirement | Measured |
| --- | --- |
| Contracts | 4 of 4 files pass, and a single changed byte is rejected |
| Access | 0 rows from another owner, across 15 reps, 4 regions and 4 tables |
| Filter and URL | another rep's id returns 0 rows |
| Speed | worst p95 of **0.58 s** (target 1.5 s) |

There are 66 tests in CI.

**Upgrading the models to v1.1.0.** Hot leads went from 89 to 20, MRR at risk from R$ 263k to R$ 539k, and rule-backed offers from 194 to 121. The upgrade also broke the attention ranking: its first key, "stalled hot leads", became 0 for all 15 reps. A strict xfail test recorded it, and the next commit ranks by hot leads in the queue.

## Provoked failures

Seven scenarios were run: a missing file, a renamed column, an altered value, a truncated file, all four files missing, and a release 60 days old.

- **0 exceptions.** The affected panels show a warning, and the others keep working.
- **The first run found a bug.** Without the lead-score file, the overview showed "Hot leads: 0" instead of a warning. It was fixed and is now covered by a test (see commit `eba08be` and the one after it).

## Limits

- **Not live data:** each release has its own date, which the app shows.
- **Company-level forecast only.**
- **Each model's own limits apply,** and each panel states them.
- **Login lockout lives in process memory.**
- **On Streamlit Community Cloud, logs are lost on restart.**
- **Timing is measured server-side.**
- **The Docker image is 913 MB.**

## Run it

```bash
pip install -r requirements-dev.txt && streamlit run app.py
```

Demo users (synthetic data): `diretoria` / `demo-diretoria`, `gerente.norte` / `demo-gerente`, `vendedor.lunna` / `demo-vendedor`.

## License

MIT
