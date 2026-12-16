# Extraction eval corpus

One JSON file per labelled document (or a list of them in one file).

```json
{
  "id": "blue-bottle-2026-03",
  "image": "gs://zeno-eval/receipts/blue-bottle-2026-03.jpg",
  "expected": {
    "vendor": "Blue Bottle Coffee",
    "amount": 10.62,
    "date": "2026-03-04",
    "category": "Meals & Entertainment",
    "currency": "USD"
  },
  "notes": "faded thermal print, angled photo"
}
```

Only fields present in `expected` are scored. A field left out is skipped, not
counted correct, so a sparse corpus cannot inflate the number.

## Real receipts do not go in git

These are personal financial documents. The committed corpus holds **synthetic
fixtures only** — enough to test the harness and run it in CI.

The real corpus lives outside the repository. Point at it with:

```bash
ZENO_EVAL_CORPUS=/path/to/real-corpus flask eval-extraction
```

## Where the real corpus should come from

Not from hand-labelling. **Every correction a customer makes in Zeno is a
labelled example we already paid for** — they looked at the document and told
us the right answer.

That is now built. The real corpus lives in the database, not in files:

```bash
flask harvest-eval-cases                                  # rebuild cases from the ledger
flask eval-extraction --source db --route recorded        # what production told customers, no model calls
flask eval-extraction --source db --route auto            # today's routing, re-run
flask eval-routing                                        # accuracy and cost at each escalation threshold
```

See docs/ARCHITECTURE.md §3 for what counts as a label and what does not.

That is also why `flow_source` and human-correction tracking exist elsewhere in
the codebase: the correction loop and the eval corpus are the same data.

## Running it

```bash
flask eval-extraction                              # score the current extractor
flask eval-extraction --out reports/today.json     # keep the full report
flask eval-extraction --baseline reports/last.json # did a change help?
```

Comparing against a baseline exits non-zero on any per-field regression, so a
model or prompt change can gate a deploy rather than being judged by eye.
