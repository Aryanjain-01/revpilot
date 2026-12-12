# LedgerHeart

![LedgerHeart — The heartbeat of your business.](frontend/public/ledgerheart-logo.png)

LedgerHeart, formerly RevPilot, is a business management prototype for Indian SMEs. Its financial dashboard runs on synthetic retail records. Its PostgreSQL company workspace supports authentication, company administration APIs and financial-year selection.

## What works today

| Area | Available |
| --- | --- |
| Dashboard | April–March year and quarter filters, Indian currency formatting, net sales after recorded returns, gross profit on sales before return adjustments, monthly trends, top products and customers, inventory snapshots and recent sales and returns. |
| Intelligence | Period-specific briefing, Attention Centre, evidence and suggested questions over the demo records. The assistant supports deterministic sample analysis and an optional Groq-backed LangGraph workflow with specialist agents, verification and synthesis. |
| Navigation | Responsive sidebar, keyboard search, workspace and financial-year selectors, profile menu and dataset guide. Analytics opens the homepage performance section. |
| Company workspace | Sign in from the normal dashboard to select an authorized company and inspect its financial years and lock status. The core API supports memberships, roles, company settings, document numbering and audit history. |
| Static demo | The build script packages public sample data and deterministic analysis for a static host. Company sign-in is disabled in this build. |

## Business masters and unfinished modules

- Company financial reporting and company AI analysis are pending. Signed-in users can inspect their authorized periods. Financial widgets and insights use the separate demo workspace.
- Cash and bank balances, cash flows, receivables, payables, ageing and overdue-payment alerts need accounting and settlement records. The demo labels unsupported metrics as unavailable.
- Signed-in users can manage customers, suppliers, products, services, categories, brands, units, conversions, warehouses, stock locations, GST tax masters and the chart of accounts. Inventory and Accounting open their master registers.
- Invoices, purchases, opening balances, operational inventory movements, banking and expenses have no end-user transaction screens. Posting and reversal services are backend foundations.
- Standalone reports, forecasting, integrations, settings screens, the notification feed and quick-create actions are unfinished.

## Requirements

- Python 3.13+
- Node.js and npm
- A Groq API key only if you want to use LLM mode

## Run locally

1. Create and activate a Python environment, then install backend dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r backend/requirements.txt
   ```

2. Create local settings. Demo mode requires no API key. If you already have a `.env`, keep it and set `DEMO_MODE=true` there. If you do not have one, start from the example:

   ```bash
   cp .env.example .env
   ```

3. Start the API from the repository root:

   ```bash
   uvicorn backend.app.main:app --reload
   ```

   The API is at `http://127.0.0.1:8000`; check `http://127.0.0.1:8000/health`.

4. In another terminal, start the frontend:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

   Open the local URL printed by Vite. The default API URL is `http://localhost:8000`; set `VITE_API_BASE_URL` if the API is hosted elsewhere.

## Use LLM mode

Set `DEMO_MODE=false` and configure `GROQ_API_KEY` in `.env`. `GROQ_MODEL` can select a model supported by your Groq account. LLM mode makes external model calls and is subject to the provider's availability and usage limits.

## API

`POST /query` accepts JSON with a `question` and an optional `thread_id`:

```json
{
  "question": "How did revenue change between September and October 2023?",
  "thread_id": "browser-session-id"
}
```

The response includes `synthesis_result`, `errors`, and `execution_success`.

## Project scope and limitations

- The included data is a small demonstration dataset; it is not connected to a live business system or database.
- Demo mode supports common metric questions with deterministic calculations. It is not a general-purpose natural language analyst.
- Conversation memory is in process and is lost when the backend restarts.
- Configure allowed CORS origins and persistent conversation storage before deploying for multiple users.
- Docker Compose is not currently a supported run path.

For a production deployment of the legacy demo API, set `ENVIRONMENT=production` and provision
`LEDGERHEART_API_TOKEN` on the server. An authenticating reverse proxy must
authorize the user for the single retail-demo workspace, remove incoming
Authorization headers, and attach its server token to authorized API requests.
Keep the token out of frontend assets. Configure `LEDGERHEART_CORS_ORIGINS` for
any permitted cross-origin frontend. The static hosted demo contains public
synthetic data. The separate company deployment uses the infrastructure below.

## Company infrastructure

The FastAPI modular monolith hosts the authenticated company API under
`/api/core`. Deploy this mode against a dedicated PostgreSQL database. No demo
records are migrated. The database-backed deployment rejects the CSV dashboard
and AI routes. Run the CSV API separately. The normal frontend can connect to both APIs.

From the repository root, export `LEDGERHEART_DATABASE_URL` using a PostgreSQL
connection URL. Use a migration role with schema ownership for Alembic.

```sh
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/alembic upgrade head
.venv/bin/alembic current
.venv/bin/python -m backend.app.core.provision owner@example.com
```

Provisioning prints a single **user** bearer credential to the operator terminal.
Deliver it privately. It expires after 12 hours. Sign-out revokes it. Only
digests are stored. Use HTTPS for all remote access. Set the API process's
database URL to a restricted runtime role with SELECT/INSERT/UPDATE/DELETE on
the application tables and sequence usage; reserve DDL and TRUNCATE for the
migration role. Neither a shared demo proxy token nor a database password
belongs in the browser.

For the normal local dashboard, run the demo API and company API on separate ports. Start Vite with their public origins, for example

```sh
VITE_API_BASE_URL=http://127.0.0.1:8011 VITE_COMPANY_API_BASE_URL=http://127.0.0.1:8012 npm --prefix frontend run dev
```

Choose **User profile → Sign in** and enter an operator-issued user token. The company API must allow the frontend origin.

For the company-only entry screen, build the frontend with
`VITE_COMPANY_MODE=true npm --prefix frontend run build`; serve the API at the
same origin or supply `VITE_API_BASE_URL` and allow the exact frontend origin.
Sign in with the user credential. Company and April–March year selectors load
the signed-in user's memberships and persisted financial years.

Authenticated users can create an organization with `POST /api/core/organizations`
and a company with `POST /api/core/organizations/{id}/companies`, each with
a JSON `name`. Company creation grants Owner membership and creates the current
Indian financial year. Provision other users before granting company roles.
The API exposes settings, memberships, fiscal years, locks, number reservations
and audit history. List endpoints accept `limit` (1–100) and `offset`.
The organization owner creates companies; company membership grants access only
to the named company. Admin cannot grant Admin or alter Owner membership.

The internal posting service uses signed decimal lines (debit positive, credit
negative; inventory receipts positive, issues negative). One database transaction
checks the period, allocates a number, persists the immutable posting and appends
its audit event. Reversal posts equal and opposite lines to an open period.
Explicit number reservations consume their number even if later unused.

For integration tests, migrate a disposable PostgreSQL database and export
`LEDGERHEART_TEST_DATABASE_URL` pointing to it before running `pytest tests`.

## Static preview deployment

From the configured Python environment with frontend dependencies installed, run
`DEMO_MODE=true python scripts/build_pages.py /path/to/empty-output-directory`.
Publish the resulting directory as static files. The repository has a separate
`gh-pages` branch for published assets. There is no checked-in GitHub Actions
deployment workflow on `main`.
