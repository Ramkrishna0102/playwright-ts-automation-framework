# API & UI Test Automation Framework

**Python · Pytest · Requests · Playwright · JSON Schema · SQL · JMeter · GitHub Actions · Docker**

A layered test automation framework that tests a REST API end to end: status
codes, JSON contracts, response time, auth/roles, negative and boundary cases,
and **database validation with SQL** that every API write really landed.
A Playwright UI layer (Page Object Model) and a JMeter load plan sit on the
same structure.

The repo ships its own System Under Test (a Flask + SQLite *Bookstore API*), so
the whole suite runs anywhere with no external setup — and the same framework is
also pointed at a real public API (restful-booker) and a public web app (saucedemo).

```
78 tests  ·  runs in ~16 s with 4 parallel workers  ·  HTML + Allure reports
```

## Architecture

```
tests/            -> WHAT is tested (readable, business-level test cases)
  api/            auth, CRUD, negative/boundary, data-driven, performance smoke
  external/       restful-booker public API (auto-skips if offline)
  ui/             Playwright tests on saucedemo.com
pages/            Page Objects (locators + user actions) for UI tests
framework/        HOW it is tested (reusable layer)
  api_client.py   BaseApiClient: session, retries, timeout, timing, logging
  clients.py      AuthClient / BooksClient / RestfulBookerClient
  assertions.py   status, response-time SLA, JSON-schema, subset asserts
  db.py           DBHelper: SQL queries to verify API writes
  data.py         Faker builders + CSV / Excel loaders
  config.py       env config (dev / staging) + env-var overrides
schemas/          JSON Schemas (contract tests)
test_data/        invalid_books.csv, valid_books.xlsx
config/           dev.yaml, staging.yaml
sut/app.py        Bookstore API under test (Flask + SQLite)
perf/             JMeter load test plan
.github/workflows CI: parallel API job + UI job, reports as artifacts
```

## What is covered

| Area | Examples |
|---|---|
| Auth & roles | token login, wrong/empty credentials, missing/invalid/expired token, wrong scheme, viewer gets 403 and **no DB write** |
| CRUD | create / get / put / patch / delete, full lifecycle with DB check after each step, audit-log rows |
| Contract | every response validated against JSON Schema (`additionalProperties: false`) |
| Negative & boundary | 14 invalid-field cases from CSV, missing fields, wrong types, non-JSON body, duplicate ISBN (409), unknown id (404), pagination limits |
| Data-driven | boundary-valid books from Excel (min/max price, 0/max stock, unicode, 200-char title) |
| Security | SQL-injection and XSS strings stored as plain text, tables intact |
| Performance | p95 response-time SLA, 10 concurrent creates with unique ids |
| UI (Playwright) | login + 4 error cases, price sort, 2-item checkout with total check |
| External API | restful-booker CRUD with cookie token, 403 without token |

## Run it

```bash
python -m venv .venv && .venv\Scripts\activate      # Windows
pip install -r requirements.txt
python -m playwright install chromium

pytest                                   # everything
pytest -m smoke                          # quick check
pytest -m "api and not external" -n 4    # API suite in parallel
pytest -m ui --headed                    # watch the browser
pytest --env staging                     # another environment
```

Reports: `reports/report.html` (pytest-html), `reports/allure-results`
(`allure serve reports/allure-results`), `reports/test_run.log` (every request
and response with time in ms), screenshots of failed UI tests in `reports/screenshots`.

Load test (needs JMeter): `python -m sut.app` then
`jmeter -n -t perf/books_load_test.jmx -Jusers=50 -l perf/results/r.jtl -e -o perf/results/html`.

Docker: `docker build -t api-tests . && docker run --rm api-tests`.

## Design choices

- **Layers**: tests never touch `requests` or locators directly → one change in the client/page fixes every test.
- **Independent tests**: each test creates its own data through fixtures and cleans it up → safe for `pytest -n auto`.
- **Isolated SUT per worker**: the API starts on a free port with its own SQLite file per xdist worker.
- **Verify at the source**: API responses are cross-checked against the DB, and rejected requests are checked to have written nothing.
- **Readable failures**: custom assertions print the body, the schema path that failed, or the field diff.
