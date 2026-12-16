# Zeno

**An open-source AI finance app for freelancers and small businesses.**
Snap a receipt and Zeno reads it. Connect a bank and it matches every charge.
Send invoices and it spots the deposit when you get paid. At month end, an AI
agent closes your books and only asks you about the few things it can't work out.

Web, iOS and Android, built on one API. MIT licensed.

> Zeno ran as a product and is now open source. Everything that powered it is
> here: the API, the web app, the mobile app, the tests and the AI evaluation
> harness. Bring your own keys and run it yourself.

---

## What it does

- **AI receipt scanning.** Upload a photo, PDF or forwarded email. Claude
  extracts the vendor, amount, date, currency and category, with a confidence
  score. Receipts are processed in the background, so uploads return instantly.
- **Bank feeds.** Plaid for the US and EU, Setu Account Aggregator for India,
  and CSV/statement import everywhere else. Charges are matched to receipts
  automatically, and duplicates are caught.
- **Invoices with deposit matching.** Numbered invoices, PDFs, public share
  links, GST for India. Incoming deposits are matched to the right invoice,
  including deposits short by tax withheld at source.
- **The monthly close agent.** Zeno works through the month on its own, then
  sends one short list of questions (by email or WhatsApp) for the things it
  can't resolve. Answers go straight back into the books.
- **Ask Zeno.** Chat with your own numbers ("what did I spend on software in
  Q2?").
- **Budgets, goals and analytics**, plus CSV / Excel / PDF exports.
- **Teams.** Invite staff and an accountant into your books, each with their
  own permissions.
- **Billing.** Stripe subscriptions with free and paid tiers, enforced on the
  server.
- **An append-only ledger.** Every change records who made it: the customer,
  the model, a rule or a reviewer.

## Tech stack

| Part | Built with |
|---|---|
| API | Python 3.11, Flask, SQLAlchemy, Alembic, PostgreSQL, JWT |
| Web | React 19, Vite (`apps/zeno-web`) |
| Mobile | Expo SDK 57, React Native, TypeScript (`apps/zeno-mobile`) |
| Shared | `packages/api-client`, `packages/design-tokens-zeno` |
| AI | Anthropic Claude |
| Integrations | Stripe, Plaid, Setu AA, Google Cloud Storage, Cloud Tasks, Resend / SendGrid / SES, WhatsApp Cloud API, Sentry |

How the interesting parts work: **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

## Repository layout

```
app.py, config.py, models.py   Flask app factory, settings, database models
routes/                        HTTP endpoints (one blueprint per area)
utils/                         Business logic: extraction, ledger, close agents,
                               bank providers, invoices, tax, storage, tasks
migrations/                    Alembic migrations (the schema lives here)
tests/                         700+ pytest tests
eval-corpus/                   Fixtures for the extraction eval harness
apps/zeno-web/                 React web app
apps/zeno-mobile/              Expo app for iOS and Android
packages/                      Shared API client and design tokens
```

## Quick start

You need **Python 3.11**, **Node 20+** and **PostgreSQL 14+**.

### 1. API

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Fill in SECRET_KEY and JWT_SECRET_KEY, e.g.:
#   python -c "import secrets; print(secrets.token_urlsafe(48))"

createdb zeno_dev
export FLASK_APP=app.py
flask db upgrade
flask seed-categories

python app.py            # http://localhost:5001
```

Everything except the database and the two secrets is optional. Receipt
reading needs `CLAUDE_API_KEY`; each other integration (Stripe, Plaid, email
and so on) switches itself on when its keys are set. See `.env.example`.

For local development, `STORAGE_BACKEND=memory` and `TASK_BACKEND=inline` run
without any cloud account.

### 2. Web

```bash
npm install                      # from the repo root (npm workspaces)
cp apps/zeno-web/.env.example apps/zeno-web/.env.local
npm run dev:web                  # http://localhost:5173
```

### 3. Mobile

```bash
cp apps/zeno-mobile/.env.example apps/zeno-mobile/.env
cd apps/zeno-mobile
npx expo start
```

On a real phone, set `EXPO_PUBLIC_API_URL` to your computer's LAN IP, not
`localhost`. Before publishing to the stores, change the bundle identifier
(`com.example.zeno`) in `app.json` and set your own EAS project ID.

### Make yourself an admin

Add your email to `ADMIN_EMAILS` in `.env` (and `VITE_ADMIN_EMAILS` for the
web sidebar link) to open `/admin`.

## Tests

```bash
createdb zeno_test
pytest tests -q
```

`TEST_DATABASE_URL` overrides the default
`postgresql://postgres:postgres@localhost:5432/zeno_test`. CI also builds the
web app, type-checks the mobile app, builds the Docker image, applies every
migration to an empty database and scans for secrets.

### Evaluating the AI

```bash
flask eval-extraction        # score receipt extraction against eval-corpus/
flask eval-routing           # compare models on the same cases
flask model-costs            # what the models cost, per feature
```

## Deploying

- **API:** the `Dockerfile` builds a gunicorn image that binds to `$PORT`.
  It runs on Cloud Run, Fly, Render, Railway or any container host. Run
  `flask db upgrade` on each release.
- **Web:** `vercel.json` builds `apps/zeno-web` from the repo root. Set
  `VITE_API_URL` to your API.
- **Mobile:** EAS Build (`apps/zeno-mobile/eas.json`).

Set `FLASK_ENV=production`, a strong `SECRET_KEY` and `JWT_SECRET_KEY`,
`FRONTEND_URL` and, if needed, `CORS_EXTRA_ORIGINS`.

## A note on money and tax

Zeno organises records. It does not hold or move anyone's money, and its tax
features (US estimates, India GST/TDS, UPI fees) are helpers, **not tax
advice**. Rates and thresholds in `utils/tax.py` and `utils/upi.py` are dated
and marked unconfirmed where they are. Check them with a qualified
professional before relying on them.

If you run Zeno for other people, the legal pages in
`apps/zeno-web/src/pages/marketing/` (Privacy, Terms, Refunds) are a starting
point only. Rewrite them for your own business and jurisdiction.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).
To report a security issue, see [SECURITY.md](SECURITY.md).

## Licence

[MIT](LICENSE) © 2026 Niraj Patil
