# Reconcile — Data Quality & Reconciliation Workbench 🧩

A complete local Python application for comparing two CSV datasets, validating their records, investigating differences, and saving the resulting evidence.

Example: compare orders against payments to identify missing payments, unexpected references, duplicate IDs, invalid records, and amount mismatches.

### Tech Stack

| Component | Tech |
| --- | --- |
| Local Run | [![Local Setup](https://img.shields.io/badge/Local_Setup-555555?style=for-the-badge)](#quick-start-ubuntu--pycharm) |
| Frontend | ![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=for-the-badge&logo=html5&logoColor=white) ![CSS](https://img.shields.io/badge/CSS-663399?style=for-the-badge&logo=css&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=323330) |
| Backend | ![Python 3.11+](https://img.shields.io/badge/Python_3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white) |
| ASGI Server | ![Uvicorn](https://img.shields.io/badge/Uvicorn-364F6B?style=for-the-badge) |
| Database | ![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white) |
| Testing | ![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white) |
| CI | ![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white) |
| Container | [![Docker Compose](https://img.shields.io/badge/Docker_Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](#docker-alternative) |
| Repo Size | ![Repo Size](https://img.shields.io/github/repo-size/Lylio/data-quality-workbench?style=for-the-badge) |

## Quick start (Ubuntu / PyCharm)

Requires **Python 3.11 or newer**. No Node.js, database server, API keys, or paid services are needed.

Open a terminal in the extracted `data-quality-workbench` directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8765
```

Open **http://localhost:8765** and click **Try sample reconciliation**. Stop with Ctrl+C.

If Ubuntu reports that `venv` is unavailable, install your distribution's `python3-venv` package. In PyCharm, open this folder as a project and select `.venv/bin/python` as the interpreter. A Python run configuration can use module `uvicorn`, parameters `app.main:app --reload --host 127.0.0.1 --port 8765`, and this project root as its working directory.

To start again later:

```bash
source .venv/bin/activate
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8765
```

Port occupied? Change `8765` and use the new port in your browser.

## Features

- Responsive browser interface, all UI assets served locally without CDN dependencies.
- Two CSV uploads with configurable ID, amount, and optional date columns.
- Exact decimal amount comparison with configurable inclusive tolerance.
- Missing ID, duplicate ID, invalid amount, and invalid date findings.
- Six reconciliation outcomes with a distribution chart and summary cards.
- Search, status filters, and 50-row result pagination.
- SQLite saved comparisons; reopen or delete reports.
- CSV results export, CSV findings export, and full JSON report.
- Sample datasets demonstrating every outcome.
- FastAPI API with interactive documentation at `/docs` (the default documentation UI uses a CDN).
- Automated tests, GitHub Actions CI, Dockerfile, and Docker Compose.

## Use your own data

1. Select two CSV files.
2. Enter their exact header names for ID and amount columns.
3. Set a date column to validate it, or leave blank to skip date validation.
4. Set a tolerance such as `0.01`, then run the comparison.
5. Review outcomes and findings; download reports as needed.

### Matching rules

- UTF-8 (with or without BOM), comma-separated CSV with headers and at least one data record. Quoted commas and multiline fields are supported.
- Column names must be non-empty, unique, and free of surrounding whitespace. Mapped columns must be distinct.
- Values are trimmed. IDs remain strings: `001` differs from `1`. IDs are case-sensitive.
- Amounts must use the **same currency and unit** on both sides. No currency conversion.
- Amounts must be finite decimals, at most two decimal places, within ±1 trillion. No currency symbols or thousands separators. Negative amounts and zero are valid. Scientific notation is accepted if it meets the limits.
- Dates must be real dates in exact `YYYY-MM-DD` form. Dates are validated independently, not compared between datasets.
- No implicit aggregation: split payments and repeated IDs are ambiguous rather than summed.
- A difference equal to the tolerance is matched. Difference means **left minus right**.
- Each distinct non-empty ID produces one outcome. Each row with an empty ID adds an invalid outcome. Outcome counts therefore do not equal input row counts.
- Precedence: duplicate ID → ambiguous; validation failure → invalid; missing counterpart → left/right only; otherwise compare amounts.
- Findings count individual validation failures, which may overlap on a record. Record numbers are 1-based data record numbers, excluding the header, not physical line numbers.
- Invalid/ambiguous/missing records are excluded from matched outcomes. No global financial total is calculated over them.

| Outcome | Meaning |
| --- | --- |
| matched | Unique ID on both sides, valid records, amounts within tolerance |
| mismatch | Unique ID on both sides, valid records, amounts outside tolerance |
| left_only | Valid ID present only in the left dataset |
| right_only | Valid ID present only in the right dataset |
| ambiguous | ID repeats on either side |
| invalid | A record fails ID, amount, or configured date validation |

### Expected sample report

10 left records and 8 right records produce 10 outcomes:

| Outcome | Count |
| --- | ---: |
| matched | 3 |
| mismatch | 1 |
| left_only | 1 |
| right_only | 1 |
| ambiguous | 1 |
| invalid | 3 |

There are 5 findings. `ORD-008` matches because its difference is exactly `0.01`.

## Architecture

| File | Responsibility |
| --- | --- |
| `app/main.py` | HTTP endpoints, uploads, exports, static UI |
| `app/engine.py` | Pure CSV validation and reconciliation logic |
| `app/store.py` | Parameterised SQLite persistence |
| `app/static/` | HTML, CSS, browser JavaScript |
| `samples/` | Demonstration datasets |
| `tests/` | Engine and API lifecycle tests |

The core uses Python's standard library: csv, decimal, datetime, and collections. Keyed grouping makes matching approximately O(n + m), plus sorting the union of IDs. Decimal preserves exact money arithmetic. A dataframe dependency is unnecessary for this bounded one-to-one workflow; pandas would suit broader exploratory transformations.

Raw uploaded CSV bytes are processed in memory and not persisted. Saved reports **do contain IDs, amounts, findings, mappings, and timestamps**. SQLite stores each report as JSON. The UI loads the complete report and paginates locally: this is a bounded local workbench.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Health check |
| POST | `/api/runs` | Multipart left/right CSVs, JSON config string, optional name |
| GET | `/api/runs` | Latest 100 run summaries |
| GET | `/api/runs/{id}` | Complete saved report |
| DELETE | `/api/runs/{id}` | Delete a report |
| GET | `/api/runs/{id}/export/results` | Results CSV |
| GET | `/api/runs/{id}/export/findings` | Findings CSV |
| GET | `/api/runs/{id}/export/json` | Full JSON |
| GET | `/api/samples/orders` | Orders sample |
| GET | `/api/samples/payments` | Payments sample |

Example from the project root while running:

```bash
curl -X POST http://localhost:8765/api/runs \
  -F 'name=Orders vs payments' \
  -F 'left=@samples/orders.csv' \
  -F 'right=@samples/payments.csv' \
  -F 'config={"left":{"key":"order_id","amount":"amount","date":"order_date"},"right":{"key":"reference","amount":"total","date":"paid_date"},"tolerance":"0.01"}'
```

Malformed CSV/configuration returns 422 without saving a run. Invalid record values create findings within a successful run. Unknown runs return 404.

## Tests

```bash
python -m pytest -q
```

Tests cover decimal boundaries, duplicate ambiguity, missing records, invalid dates/amounts, malformed CSV, leading-zero IDs, upload limits, spreadsheet formula escaping, persistence, exports, and deletion. CI runs on Python 3.11, 3.12, and 3.13. Local validation used Python 3.12; other matrix versions run when pushed. JavaScript syntax was checked. A browser smoke test could not run because the build environment blocked Chromium startup; browser layout and interactions still need a local visual check.

For the exact dependency versions used during validation, install `requirements-lock.txt` instead of `requirements-dev.txt`. The lock snapshot targets Python 3.12 on Linux.

## Docker alternative

```bash
docker compose up --build
```

Open http://localhost:8765. Reports persist in the named `workbench-data` volume. Use `docker compose down` to stop. Requires Docker with Compose. Docker execution was not verified in the build environment.

## Storage and limits

- Database: `data/workbench.sqlite3`, relative to the working directory; created automatically and excluded from Git.
- Override with `WORKBENCH_DB`, for example `WORKBENCH_DB=/path/workbench.sqlite3`.
- Per file: 5 MiB / 50,000 records. FastAPI's multipart parser may spool uploads to temporary storage before application-level size validation; hosted deployments need an ingress request limit.
- For one trusted local user. Authentication and multi-tenant isolation are not included. Keep the loopback binding. Public hosting needs access controls and request limits.
- Uploaded text is inserted using `textContent`. CSV exports prefix potentially executable spreadsheet values with an apostrophe; JSON retains original values. Negative exported numbers may appear as text in spreadsheet software.
- No automatic correction, fuzzy matching, split-payment aggregation, currency conversion, or external database connectors.

## Future milestones

Extra validation rules, saved mapping templates, background jobs, migrations, and server-side report pagination can be added independently. Version 1 is usable without them.
