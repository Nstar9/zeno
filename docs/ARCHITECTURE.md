# Zeno architecture

How the interesting parts of Zeno work and why they were built that way.
For setup, see the [README](../README.md).

## At a glance

| Part | What it is |
|---|---|
| API | Python 3.11, Flask, SQLAlchemy, Alembic migrations, PostgreSQL |
| Web | React 19 + Vite (`apps/zeno-web`) |
| Mobile | Expo / React Native, one codebase for iOS and Android (`apps/zeno-mobile`) |
| Shared | `packages/api-client` (one HTTP client for web and mobile), design tokens |
| AI | Anthropic Claude for receipt extraction, categorisation and the close agents |
| Money rails | Stripe (billing), Plaid (US/EU banks), Setu Account Aggregator (India), statement import |
| Files | S3 or Google Cloud Storage, private, signed URLs only |
| Background work | Cloud Tasks–style HTTP task endpoints under `/internal/tasks`, with an inline fallback for local dev |

## 1. An immutable ledger with provenance

Today a `Receipt` is a mutable row. When a category changes, the old value is
gone. That is acceptable for an expense tracker and disqualifying for a
bookkeeping service — you cannot close a month you cannot prove, and you cannot
answer "who changed this and why" three months later when an accountant asks.

The change is not a rewrite. It is an append-only companion:

```text
Receipt / BankTransaction        the current state, as today
        │
        └── LedgerEvent          append-only, never updated or deleted
              ├── what changed (field, old value, new value)
              ├── who changed it (customer | model | rule | reviewer)
              ├── why (model + confidence, or rule id, or reviewer note)
              ├── evidence (document id, transaction id)
              └── when (immutable timestamp, immutable id)
```

Corrections are new events, never mutations of old ones. Categorization becomes
a claim with an author and a confidence rather than a bare string. This gives us,
in one structure: the audit trail Zeno Books needs, the "why does Zeno think
this?" answer the Operating Note demands, the labelled data that feeds §4.3, and
the switching cost that makes Zeno the customer's financial memory.

Build it when the close workflow is designed (Phase 2/3), not before — but do
not build the close workflow on mutable rows.

## 2. An asynchronous evidence pipeline

This is the most important engineering change in this document.

Today: `POST /api/receipts/upload` uploads to S3, then calls Claude, then
returns. The customer waits several seconds staring at a spinner, and a gunicorn
worker thread is held for the entire model call. At 8 workers × 8 threads, one
instance tops out around ten uploads a second in the best case, and in a filing
season burst the whole API degrades — not just uploads. A single slow model
response makes login slow. That is not a scale problem to solve later; it is a
design that cannot reach the goal.

Target:

```text
POST /upload  →  store file in S3  →  enqueue job  →  202 with a receipt id
                                            ↓
                              Cloud Tasks → worker service
                                            ↓
                              extraction → categorization → matching
                                            ↓
                          write result + LedgerEvent → notify the client
```

The upload returns in the time of an S3 write. The customer sees the row appear
immediately in a "reading…" state and fill in as extraction completes. Workers
scale independently of web traffic, retries and dead-letter handling become
possible for the first time, and a model outage stops taking the product down
with it.

Two properties are non-negotiable: **idempotency** (same file, same user, same
job — no duplicate receipts from a double tap or a retry), and **at-least-once
with deduplication** rather than at-most-once, because losing a customer's
receipt is worse than processing it twice.

The UX improvement here is larger than the scale improvement, which is why this
is Phase 1 work and not deferred infrastructure.

## 2b. India: the Account Aggregator framework

Recorded because it changes an architectural assumption, not just a roadmap
line.

India has no scraping route and no Plaid equivalent. Financial data moves
through the RBI's **Account Aggregator** framework, and Zeno would operate as
a **Financial Information User (FIU)** under an agreement with a licensed
NBFC-AA. Candidates: **Setu** (now part of Pine Labs), **Decentro**
(full-stack: AA plus KYC and UPI rails), **Finvu** and **OneMoney** (pure-play
AAs). Setu and Decentro ship Python SDKs, so they drop into this backend.

The flow is shaped like Plaid Link — the customer picks a bank, authenticates
by OTP, and approves an explicit scope and duration — which is why the
`BankProvider` contract already has `begin_connection` returning a redirect
rather than assuming a token.

**The consequence that matters: pricing is pay-per-fetch, not per-account.**
Setu bills roughly ₹0.01 to ₹25 per fetch depending on depth; Decentro ₹2–50
per call. Plaid charges per connected account per month and lets us sync as
often as we like. An AA does not.

That breaks an assumption baked into the current sync design, which polls
freely. Before India ships, `BankProvider` needs:

- a per-provider sync policy (how often is it *worth* fetching?),
- fetch accounting, so cost per customer per month is visible rather than
  discovered on an invoice,
- and consent expiry handling — AA consent is time-bound and must be renewed,
  which Plaid's access tokens do not require.

None of that is hard. All of it is invisible until someone assumes every
provider behaves like Plaid, which is exactly the assumption an interface
built around one provider would bake in.

**Built 2026-09-15** as `utils/bank_providers/setu_aa.py`, against Setu's
FIU API (consents → approval redirect → sessions → FI data), behind the
same `BankProvider` contract. The three consequences above are now in the
contract rather than in a note: `min_sync_interval` (a day for the AA, none
for Plaid) is honoured by the sync path unless the customer asks;
`fetch_cost`/`fetch_currency` are written to `bank_fetches` on every fetch
(the admin view `/api/admin/bank-fetches` sums them per provider and per
customer); and `ConsentExpired` marks the connection `consent_expired` so
the Banks page asks for a new approval instead of retrying forever. A
session still pending is kept on the cursor and collected next time, not
paid for twice. The provider is hidden until `SETU_AA_CLIENT_ID` and
`SETU_AA_CLIENT_SECRET` are set, which needs the FIU agreement; the web
flow (mobile number → aggregator page → back to /banks) is in place.

## 3. An extraction and categorization eval harness

We cannot improve what we do not measure, and right now extraction accuracy is
measured by whether a receipt looked right when someone last tried one.

Build a labelled corpus — a few hundred real receipts and bank transactions with
verified correct vendor, amount, date, currency, and category — and a scoring run
that reports per-field accuracy and calibration (when the model says 0.9
confident, is it right 90% of the time?).

This unlocks three things a lean team cannot otherwise have:

1. **Safe model changes.** Swap models or prompts on evidence, not vibes.
2. **Cost engineering.** Route the ordinary receipt to a small fast model and
   escalate only low-confidence documents to a larger one. Cost per document is
   the denominator of the Operating Note's flywheel — every cent off it is
   margin at scale and a lower price we can offer.
3. **A defensible accuracy claim.** "97.3% on 500 real receipts" is a sentence
   competitors cannot say and accountants will care about.

The corpus grows for free once §4.1 exists: every human correction is a labelled
example. That is the flywheel, made concrete.

**Built (2026-09-13).**

- *The corpus harvests itself* (`utils/evaluation/harvest.py`). The ledger
  records which model set each field and which person changed or verified it
  afterwards. A field a person set after the model read the document is a
  label; a verified receipt labels everything the model filled in. An
  unchecked reading is never a label, a hand-typed receipt is never an
  extraction example, and cases point at receipts rather than copying them, so
  a deleted receipt or account drops out on the next harvest. Test accounts are
  excluded.
- *Production is scored for free.* `flask eval-extraction --source db --route
  recorded` scores what the model actually told customers, with no model calls.
  That is the baseline every change is compared against.
- *Routing* (`utils/ai_extractor.py`). Every document is read by
  `claude-haiku-4-5` first and escalated to `claude-sonnet-5` when a required
  field is missing, the reading failed, or confidence is below
  `ESCALATE_BELOW`. The route, model and escalation reason go into the ledger
  with each field. The extractor no longer invents a date or a category when it
  cannot read one.
- *Choosing the threshold.* `flask eval-routing` runs both models over the
  corpus once and replays every threshold from those two runs: accuracy, share
  sent to the strong model, cost per document, and a recommendation -- the
  cheapest threshold within half a point of strong-only accuracy. Re-run it as
  the corpus grows; 0.85 is a starting point, not a finding.
- *Cost per document is measured* (`models.ModelCall`, `utils/model_costs.py`).
  Every call is stored with its tokens, including failures. Dollars are
  computed at report time from a price table, so a corrected price re-prices
  history. Shown on the founder admin page and by `flask model-costs`.

Running the eval against production data: connect through the Cloud SQL proxy
with `DATABASE_URL` set, `STORAGE_BACKEND=gcs` and application-default
credentials that can read the receipts bucket, then run the commands above.
Receipt images stay in the bucket; nothing is copied out.

---

## 4. The India tax layer

Built 2026-09-13, as the second entry in `utils/tax.JURISDICTIONS`. What
differs from the US in kind, not just in numbers:

- **The tax year** runs April to March. `tax_year_bounds`, `tax_year_for` and
  `current_tax_year` take a jurisdiction; a year is named by the calendar
  year it starts in (2026 = FY 2026-27). Every function resolves the
  customer's jurisdiction from `BusinessProfile.country` when not given, so
  old callers stayed correct.
- **Presumptive schemes.** Under 44ADA half of a professional's receipts is
  deemed profit; under 44AD 6% of a business's bank receipts (8% of cash).
  Above the limits (₹75L / ₹3Cr for digital receipts) profit is income
  minus expenses and books are required. Which scheme applies comes from what
  the business said it does (`BusinessProfile.nature`); when unanswered,
  professional is assumed and the estimate says so.
- **Slab tax**, not a flat rate. `IN_SLABS` holds the new-regime slabs per
  fiscal year with a `confirmed` flag; an unconfirmed year reuses the last
  confirmed one and every estimate says which slabs were used. The 87A rebate
  (nil tax within ₹12L, marginal relief above) and the 4% cess are applied.
  Companies pay 25% and LLPs 30%, plus cess.
- **Advance tax** in four instalments with cumulative shares (15/45/75/100%),
  or one instalment by 15 March for presumptive taxpayers. The reminder sweep
  works out each customer's own calendar.
- **GST.** Receipts carry `tax_amount`, `supplier_tax_id` and
  `invoice_number`, read by the extractor; input credit counts only invoices
  with a valid GSTIN. GSTR-3B is due on the 20th.
- **Bank statements.** HDFC, ICICI, SBI, Axis and Kotak headings are
  recognised, including a single amount column with a Dr/Cr column beside it.
  The country settles day-first dates the data cannot; the profile's currency
  fills in the one the file never states; and `payee_from_narration` turns
  "UPI-SWIGGY-swiggy@icici-ICIC0DC0099-1234-Food" into Swiggy.
- **Pricing per market**, never converted: `PRICING_BY_MARKET`.

- **TDS** (`utils/tds.py`). Form 26AS Text/CSV exports are read
  tolerantly -- a TAN line sets the deductor, a line with a section and two
  amounts is an entry -- and imports are idempotent by fingerprint. Deposits
  are grossed up by the credit before a scheme is applied, and the credit
  comes off the estimated tax; the set-aside is never negative.

What it does not do yet: old-regime comparison, and Account Aggregator
(§4.2b, needs the entity). And none of the rates are a filing position until an
Indian Chartered Accountant has confirmed them.

## 5. Invoices and deposit matching

Built 2026-09-15 (`utils/invoices.py`, `routes/invoices.py`). Until then Zeno
inferred income from bank deposits and asked "is this money business
income?". The invoice is where that truth lives, so it is now an object in
the books:

- **Numbering.** A draft has no number. Issuing assigns the next in one
  consecutive series per tax year (`INV/2026-27/0007` in India,
  `INV-2026-0007` in the US) under a row lock on the user, and freezes the
  lines. A wrong invoice is voided, kept and never renumbered; a void with
  money against it is refused (that is a credit note, not yet written).
- **GST** applies only when the business is registered and the customer is
  in India: the seller's own state means CGST + SGST half each, another
  state IGST, an export nothing. The split is kept per line, so an invoice
  always shows the figures it was issued with. `gst_output` per month plus
  the input credit already read off receipts gives the GSTR-3B figures.
- **Matching.** `match_deposits` runs after every sync, statement import and
  issue. A deposit is tied to an invoice on its own only when it is
  unambiguous: the amount is the outstanding balance (or that balance net of
  a standard TDS rate -- 10/5/2/1%), and either nothing else comes close or
  the narration names this client and no other. The deposit is then income
  with `flow_source='invoice'`, which no rule reclassifies. Anything less
  certain becomes an `invoice_match` question in the month's close, with the
  candidates as the choices and "none of these" always offered; the answer
  records the payment or marks the deposit so Zeno stops asking.
- **TDS expected.** A payment short by a TDS rate creates a `TdsCredit` with
  `source='invoice'`. The estimate counts it and labels it expected; a Form
  26AS import that confirms it (same year, same tax) takes the row over
  instead of adding a second one.
- **Overdue** invoices are a warning on the month for the reviewer, never a
  question to the customer.
- **The public link** (`/invoice#token`) follows the accountant-share rules:
  fragment + header, hashed at rest, no-store, noindex, shown once at issue.
  It carries a UPI intent and a QR (in the PDF) when the business has a UPI
  id -- the first, licence-free step of "move money".

## 6. Business accounts: staff and accountants

Built 2026-09-15 (`utils/team.py`, `routes/team.py`). An account is a
business; other people now act *in* it as themselves:

- **Roles.** `staff` put evidence in and answer Zeno's questions (receipts,
  invoices, customers, the month's request) and see nothing of the bank,
  the tax estimate, billing or settings. `accountant` reads everything
  financial, exports it and records TDS credits; nothing else changes by
  their hand. The owner is the account itself.
- **Acting.** The JWT identity stays the person. The `X-Business` header
  names whose books a request is in; a `before_request` hook checks an
  active membership and `permits(role, endpoint, method)`, then
  `current_business_id()` gives every route the business to read and
  write. Routes that used `get_jwt_identity()` for data now use it; the
  identity-only blueprints (auth, admin, tasks, shared links) are untouched.
  The hook clears any acting state first, so nothing is inherited between
  requests even when an app context is shared.
- **The ledger** keeps the person as the actor and adds `business_id` and
  `role` to the event detail, so "who changed this" has a full answer.
- **Invites** go to an email address; the link (`/join#token`, hashed at
  rest, 14 days) can only be accepted by an account signed in as that
  address. Re-inviting replaces the link; removing a member locks them out
  on their next request. The owner always gets the link to send themselves,
  because email is not yet configured on the new domain.
- **Clients** send the header from a remembered choice: a switcher in the
  web sidebar (nav filtered by role) and on the mobile Settings tab.

## 7. UPI: what the rail costs an Indian merchant

Built 2026-09-20 (`utils/upi.py`). From 15 October 2026 a merchant discount
rate applies to person-to-merchant UPI above ₹2,000, paid by the merchant.
Three things made this worth building rather than noting:

- **The exemption is a cliff.** Under ₹1 lakh received in a calendar month,
  nothing is charged at all; a rupee over and every qualifying payment that
  month carries a fee. Nobody can feel that boundary from a bank app.
  `month_cost` reports the headroom while the month is still running, and
  `_headline` turns it into one sentence.
- **Someone else computes the fee.** It is deducted by the bank or the
  aggregator, which makes it the kind of charge nobody ever checks.
  `reconcile` holds what the rule says the month cost against the charges
  actually seen in the statement, within a tolerance.
- **The months before it starts still matter.** `rule_ahead` costs a month
  against the *upcoming* rule so September can be told what October will
  cost, while `estimated_fee` stays zero because nothing was charged. The
  two are separate fields on purpose; a forecast presented as a bill would
  be a lie.

The fee base — whole payment, not the excess — is inferred from the stated
cap rather than assumed: 0.4% of ₹75,000 is exactly the ₹300 cap, and 0.4%
of the excess would be ₹292. That reasoning is in `fee_for`, and the review
sheet asks a CA to confirm it.

P2M is not labelled by the bank, so Zeno does not guess it from a VPA: a
credit counts as person-to-merchant when the customer's own classification
already says it is business income. `split_suspects` points out one payer
paying in parts that each sit under the threshold — reported plainly,
never suggested, because the department reads the same UPI data.
