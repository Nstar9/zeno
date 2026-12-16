# Contributing to Zeno

Thanks for helping. A few things keep the project healthy.

## Before you start

- For anything bigger than a small fix, open an issue first so we can agree on
  the approach.
- Keep each pull request to one change.

## Setting up

Follow the Quick start in the [README](README.md). You need a local PostgreSQL
for the tests.

## The bar for a pull request

- **Tests.** New behaviour comes with tests. Run `pytest tests -q` before
  pushing; the whole suite must pass.
- **Migrations.** A model change ships with an Alembic migration
  (`flask db migrate -m "..."`), and the migration must apply to an empty
  database (`flask db upgrade`).
- **Web and mobile.** `npm run build:web` and, in `apps/zeno-mobile`,
  `npx tsc --noEmit` must pass.
- **No secrets.** Never commit keys, tokens or `.env` files. CI scans every
  pull request.
- **Money is exact.** Use `Decimal` for amounts, never floats in new code.
- **Customer data stays private.** No real receipts, bank data or personal
  details in fixtures, logs or screenshots.

## Style

Match the code around you. Prefer plain names and short functions, and leave a
comment wherever the *why* isn't obvious.

## Licence

By contributing, you agree that your contributions are licensed under the
[MIT licence](LICENSE).
