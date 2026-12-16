# Security policy

## Reporting a vulnerability

Please **do not open a public issue** for security problems.

Report it privately through GitHub: on this repository, open the **Security**
tab and choose **Report a vulnerability**. Include the steps to reproduce it and
what an attacker could do with it.

You'll get a reply as soon as possible, and credit in the fix if you want it.

## Scope

This repository is the source code. There is no official hosted service: if
you find a problem in someone's deployment of Zeno, report it to whoever runs
that deployment.

## Running Zeno safely

- Use long, random values for `SECRET_KEY`, `JWT_SECRET_KEY` and
  `PLAID_TOKEN_KEY`, and keep them out of version control.
- Keep storage buckets private. Zeno only ever hands out signed URLs.
- Set `ADMIN_EMAILS` to the accounts you trust. Left empty, nobody is an admin.
- Rotate any key you think has been exposed.
