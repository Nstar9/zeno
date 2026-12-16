<p align="center">
  <img src="docs/images/hero.png" alt="Zeno: your books, closed every month" width="100%">
</p>

<h1 align="center">Zeno</h1>

<p align="center">
  <b>The open-source AI finance team for freelancers and small businesses.</b><br>
  Receipts read by AI. Every bank charge matched. Invoices tracked until they're paid.<br>
  And a month-end close agent that only asks you about what it can't work out.
</p>

<p align="center">
  <a href="https://github.com/Nstar9/zeno/actions/workflows/ci.yml"><img src="https://github.com/Nstar9/zeno/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-14b8a6" alt="MIT licence"></a>
  <img src="https://img.shields.io/badge/tests-705%20passing-14b8a6" alt="705 tests passing">
  <img src="https://img.shields.io/badge/python-3.11-3776ab" alt="Python 3.11">
  <img src="https://img.shields.io/badge/react-19-61dafb" alt="React 19">
  <img src="https://img.shields.io/badge/expo-57-000020" alt="Expo 57">
  <a href="CONTRIBUTING.md"><img src="https://img.shields.io/badge/PRs-welcome-14b8a6" alt="PRs welcome"></a>
</p>

<p align="center">
  <a href="#-see-it">Screenshots</a> ·
  <a href="#-what-zeno-does">Features</a> ·
  <a href="#-run-it-in-one-command">Quick start</a> ·
  <a href="#-under-the-hood">Architecture</a> ·
  <a href="#-contributing">Contributing</a>
</p>

---

Most expense apps stop at "we scanned your receipt". **Zeno goes all the way to closed books.**
It reads the receipt, finds the matching bank charge, and notices the charge that has no
receipt behind it. It recognises the client payment that settles an invoice, even when tax
was withheld from it. And at month end it hands you a short list of questions instead of a
spreadsheet.

Zeno was built and run as a real product for a year: web, iOS and Android on one API, with
billing, bank feeds in two countries, a measured AI pipeline and 705 tests guarding the
money. **Now all of it is open source.**

<table align="center">
  <tr>
    <td align="center"><b>55,000+</b><br><sub>lines of code</sub></td>
    <td align="center"><b>705</b><br><sub>tests</sub></td>
    <td align="center"><b>161</b><br><sub>API endpoints</sub></td>
    <td align="center"><b>35</b><br><sub>data models</sub></td>
    <td align="center"><b>3</b><br><sub>apps: web, iOS, Android</sub></td>
    <td align="center"><b>2</b><br><sub>countries' bank rails</sub></td>
  </tr>
</table>

## 👀 See it

<p align="center"><img src="docs/images/dashboard.png" alt="Zeno dashboard" width="100%"></p>

<table>
  <tr>
    <td width="50%"><img src="docs/images/expenses.png" alt="Expenses read by AI"><br><sub><b>Every receipt, read by AI</b>, with a category and a confidence score.</sub></td>
    <td width="50%"><img src="docs/images/banks.png" alt="Bank feed"><br><sub><b>Bank feeds</b> cross-check every charge and catch recurring subscriptions.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/invoices.png" alt="Invoices"><br><sub><b>Invoices</b> that mark themselves paid when the deposit lands.</sub></td>
    <td width="50%"><img src="docs/images/books.png" alt="Month-end close"><br><sub><b>The close agent</b> lists exactly what stands between you and a closed month.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/tax.png" alt="Tax set-aside"><br><sub><b>Tax set-aside</b> and deadlines, plus a private link for your accountant.</sub></td>
    <td width="50%"><img src="docs/images/analytics.png" alt="Analytics"><br><sub><b>Analytics and cash runway</b> from your real spending.</sub></td>
  </tr>
</table>

### On your phone

<p align="center"><img src="docs/images/mobile.png" alt="Zeno on iOS and Android" width="100%"></p>
<p align="center"><sub>One TypeScript codebase (Expo / React Native) for iOS and Android, on the same API as the web app.</sub></p>

<sub>All data in the screenshots is fictional.</sub>

## ✨ What Zeno does

### 🧾 Reads every receipt
Photo, PDF or forwarded email. Claude extracts the vendor, amount, date, currency, tax and
category, with a confidence score. Uploads return instantly and the reading happens in the
background. **A fast model reads first, and a strong model double-checks only the uncertain
ones.** The cut-off between them is set by a measured evaluation, not a guess.

### 🏦 Matches every bank charge
**Plaid** for the US and EU, India's **Account Aggregator network (via Setu)**, and CSV or
statement upload for any bank in the world. Each charge is matched to its receipt.
Duplicates, subscriptions and charges with no receipt behind them are flagged.

### 💸 Tracks invoices until they're paid
Numbered invoices, PDFs and public share links. When a client pays, Zeno finds the deposit
and marks the invoice paid, **even when the amount is short because tax was withheld at
source**. It works out the rate and records the tax credit you're owed.

### ✅ Closes your month
At month end the close agent checks everything: missing receipts, uncategorised spend,
unexplained deposits and overdue invoices. Then it sends **one short list of questions**
by email or WhatsApp. Your answers flow straight into the books, a reviewer signs the
month off, and the period locks.

### 💬 Ask Zeno
Chat with your own numbers: *"How much did I spend on software in Q2?"* or
*"What can I deduct this year?"*

### 👥 Built for teams
Invite staff and your accountant into your books, each with their own permissions. Or send
your accountant a private, time-limited link to a whole year.

### And more
- Budgets, savings goals and cash runway
- CSV, Excel and PDF exports, plus an accountant package
- Stripe subscriptions with free and paid tiers
- Sign-in with Google, Apple and Microsoft
- US and India tax helpers: set-aside, estimated-tax deadlines, GST, TDS and UPI fees

## 🚀 Run it in one command

```bash
git clone https://github.com/Nstar9/zeno.git
cd zeno
echo "CLAUDE_API_KEY=your-anthropic-key" > .env   # for AI receipt reading
docker compose up
```

Open **http://localhost:5173** and sign up. That's it: Postgres, the API (migrated and
seeded) and the web app all start together. Everything except AI receipt reading works
without any keys at all.

<details>
<summary><b>Run without Docker</b></summary>

You need **Python 3.11**, **Node 20+** and **PostgreSQL 14+**.

```bash
# API
python3.11 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # set SECRET_KEY and JWT_SECRET_KEY
createdb zeno_dev
export FLASK_APP=app.py
flask db upgrade && flask seed-categories
python app.py                 # http://localhost:5001

# Web (in another terminal, from the repo root)
npm install
cp apps/zeno-web/.env.example apps/zeno-web/.env.local
npm run dev:web               # http://localhost:5173
```

Generate secrets with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
Each integration (Stripe, Plaid, Setu, email, WhatsApp, Sentry) switches itself on once
its keys are set. See [`.env.example`](.env.example).
</details>

<details>
<summary><b>Run the mobile app</b></summary>

```bash
cp apps/zeno-mobile/.env.example apps/zeno-mobile/.env
cd apps/zeno-mobile
npx expo start        # press i for iOS, a for Android, w for web
```

On a real phone, set `EXPO_PUBLIC_API_URL` to your computer's LAN IP. Before publishing to
the stores, change the bundle identifier (`com.example.zeno`) in `app.json`.
</details>

<details>
<summary><b>Become an admin</b></summary>

Put your email in `ADMIN_EMAILS` (and `VITE_ADMIN_EMAILS` for the sidebar link) to open
`/admin`: sign-ups, usage, model costs and close metrics. If it's empty, nobody is an admin.
</details>

## 🧠 Under the hood

```mermaid
flowchart LR
    W["Web · React 19"] --> C["@zeno/api-client"]
    M["iOS / Android · Expo"] --> C
    C --> API["Flask API · 161 endpoints"]
    API --> DB[("PostgreSQL · append-only ledger")]
    API --> Q["Task queue · Cloud Tasks or inline"]
    Q --> X["AI extraction · fast then strong model"]
    X --> S[("Private storage · GCS / S3")]
    API --> B["Bank rails · Plaid, Setu AA, CSV"]
    API --> A["Close agent · email, WhatsApp"]
    API --> P["Stripe billing"]
```

The parts that took the longest to get right:

- **An append-only ledger with provenance.** Every change to a money record says who made
  it: the customer, the model, a rule or a reviewer. Closed months are locked at the
  database-session level, so nothing can quietly rewrite history.
- **An asynchronous evidence pipeline.** An upload is just a storage write. Reading happens
  on an idempotent, retrying task queue with at-least-once delivery and deduplication, so
  a receipt is never lost and never counted twice.
- **An evaluation harness for the AI.** `flask eval-extraction` scores extraction against a
  labelled corpus. `flask eval-routing` finds the cheapest model mix that keeps accuracy.
  `flask model-costs` shows what every feature costs.
- **Exact money.** `Decimal` everywhere, invoice numbers that can never collide (one series
  per year, under a row lock), masked card numbers, no PII in logs, and bank tokens
  encrypted at rest.
- **Real-world banking.** One provider interface over Plaid, India's consent-based Account
  Aggregator network and plain statement files, with sync throttling and per-fetch cost
  tracking.

The full write-up is in **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

### Repository layout

```
app.py, config.py, models.py   Flask app factory, settings, data models
routes/                        HTTP endpoints, one blueprint per area
utils/                         Business logic: extraction, ledger, invoices,
                               bank providers, tax, storage, tasks
utils/agents/                  The month-end close agent
utils/evaluation/              AI evaluation and model routing
migrations/                    Alembic migrations (the schema lives here)
tests/                         705 pytest tests
apps/zeno-web/                 React web app
apps/zeno-mobile/              Expo app for iOS and Android
packages/                      Shared API client and design tokens
```

### Tech stack

| | |
|---|---|
| **API** | Python 3.11 · Flask · SQLAlchemy · Alembic · PostgreSQL · JWT · gunicorn |
| **Web** | React 19 · Vite · React Router |
| **Mobile** | Expo SDK 57 · React Native · TypeScript · expo-router |
| **AI** | Anthropic Claude (fast and strong models, measured routing) |
| **Integrations** | Stripe · Plaid · Setu Account Aggregator · Google Cloud Storage / S3 · Cloud Tasks · Resend / SendGrid / SES · WhatsApp Cloud API · Sentry |
| **Quality** | Every pull request: 705 tests, migrations on an empty database, Docker build, secret scan |

## 🧪 Tests

```bash
createdb zeno_test
pytest tests -q
```

CI runs on every pull request. It runs the full test suite, builds the web app,
type-checks the mobile app, builds the Docker image, applies every migration to an empty
database and scans for secrets.

## ☁️ Deploy

- **API:** the `Dockerfile` builds a gunicorn image that binds to `$PORT`. It runs on Cloud
  Run, Fly.io, Render, Railway or any container host. Run `flask db upgrade` once per
  release.
- **Web:** `vercel.json` builds `apps/zeno-web` from the repo root. Point `VITE_API_URL`
  at your API.
- **Mobile:** EAS Build, configured in `apps/zeno-mobile/eas.json`.

In production, set `FLASK_ENV=production`, strong `SECRET_KEY` and `JWT_SECRET_KEY` values,
and `FRONTEND_URL`. Use `STORAGE_BACKEND=gcs` with a private bucket.

## ⚖️ A note on money and tax

Zeno organises records. It never holds or moves anyone's money. Its tax features are
helpers, **not tax advice**. The rates and thresholds in `utils/tax.py` and `utils/upi.py`
are dated, and the unconfirmed ones are marked. Check them with a qualified professional
before relying on them.

If you run Zeno for other people, treat the Privacy, Terms and Refunds pages in
`apps/zeno-web/src/pages/marketing/` as a starting point only, and rewrite them for your
own business.

## 🤝 Contributing

Zeno is big, and there's room for you in it. Good places to start:

- **New bank providers:** add a class under `utils/bank_providers/` (GoCardless, Teller,
  UK Open Banking and others)
- **New countries:** tax helpers beyond the US and India
- **Better AI:** add labelled cases to `eval-corpus/` and beat the current scores
- **Mobile:** bring more of the web app's screens to iOS and Android

Read [CONTRIBUTING.md](CONTRIBUTING.md), then open an issue or a pull request.
Found a security problem? Please follow [SECURITY.md](SECURITY.md) instead of opening an
issue.

## ⭐ Support the project

If Zeno is useful to you, or you like seeing a real product built in the open, **give it a
star**. It helps more people find it.

## 📄 Licence

[MIT](LICENSE). Use it, fork it, ship it.

<p align="center">Designed and built by <b>Niraj Patil</b>.</p>
