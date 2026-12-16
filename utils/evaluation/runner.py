"""Run an extractor over the corpus and report what it got right.

Parameterised by the extractor rather than importing one, so comparing two
models -- or a cheap model against an escalation path -- is passing a
different callable. That is the seam the routing decision in
docs/ARCHITECTURE.md §3 depends on.

The report is designed to be read and acted on, not just recorded:

  * per-field accuracy, because "88% accurate" hides that dates are fine and
    categories are the problem, and those need different fixes;
  * the all-fields-correct rate, which is what a customer actually feels,
    since one wrong field means they edit the receipt anyway;
  * confidence calibration, which decides whether the review-queue threshold
    can be trusted;
  * cost and latency per document, because cost per document is the
    denominator of the flywheel in the Operating Note.
"""

import time
from datetime import datetime

from utils.evaluation.corpus import LABELLED_FIELDS, corpus_summary, load_corpus
from utils.evaluation.scoring import calibration_buckets, compare_field


def _extract_confidence(prediction):
    for key in ('confidence', 'extraction_confidence'):
        value = (prediction or {}).get(key)
        if value is not None:
            try:
                return float(value)
            except (TypeError, ValueError):
                return None
    return None


def _costs(meta):
    """Tokens and dollars for one document, from the calls it took."""
    from utils.model_costs import cost_usd

    calls = (meta or {}).get('calls') or []
    total, unpriced, tokens_in, tokens_out = 0.0, 0, 0, 0
    for call in calls:
        used_in = int(call.get('input_tokens') or 0)
        used_out = int(call.get('output_tokens') or 0)
        tokens_in += used_in
        tokens_out += used_out
        cost = cost_usd(call.get('model'), used_in, used_out)
        if cost is None:
            unpriced += 1
        else:
            total += cost
    return {
        'calls': len(calls), 'cost_usd': round(total, 6), 'unpriced_calls': unpriced,
        'input_tokens': tokens_in, 'output_tokens': tokens_out,
    }


def evaluate(extractor, entries=None, corpus_dir=None, on_progress=None, keep_results=False):
    """Score one extractor against the corpus.

    `extractor` takes a corpus entry and returns a prediction dict using the
    same keys as utils/ai_extractor: vendor, amount, date, category,
    currency, confidence.
    """
    entries = entries if entries is not None else load_corpus(corpus_dir)

    results = []
    failures = 0
    started = time.time()

    for index, entry in enumerate(entries):
        began = time.time()
        error = None
        try:
            prediction = extractor(entry) or {}
            meta = prediction.get('_meta') if isinstance(prediction, dict) else None
        except Exception as exc:
            # A crashed extraction is a failure, not a skipped row. Counting
            # it as "not scored" would let a model that errors on hard
            # documents look better than one that answers badly.
            prediction, error = {}, str(exc)[:200]
            meta = {'calls': getattr(exc, 'calls', None) or []}
            failures += 1

        fields = {}
        for field in LABELLED_FIELDS:
            if field not in entry['expected']:
                continue
            correct, detail = compare_field(field, prediction.get(field), entry['expected'][field])
            if correct is None:
                continue
            fields[field] = {'correct': bool(correct), 'detail': detail}

        results.append({
            'id': entry['id'],
            'fields': fields,
            'all_correct': bool(fields) and all(f['correct'] for f in fields.values()),
            'confidence': _extract_confidence(prediction),
            'seconds': round(time.time() - began, 3),
            'error': error,
            'route': (meta or {}).get('route'),
            'escalated': (meta or {}).get('route') == 'escalated',
            # What was wrong with this reading apart from its confidence --
            # routing.py needs it to replay any threshold without re-running.
            'checks': (meta or {}).get('checks') or [],
            **_costs(meta),
        })

        if on_progress:
            on_progress(index + 1, len(entries))

    return _report(entries, results, failures, time.time() - started, keep_results)


def _report(entries, results, failures, elapsed, keep_results=False):
    per_field = {}
    for field in LABELLED_FIELDS:
        scored = [r['fields'][field] for r in results if field in r['fields']]
        if not scored:
            continue
        correct = sum(1 for f in scored if f['correct'])
        per_field[field] = {
            'scored': len(scored),
            'correct': correct,
            'accuracy': round(correct / len(scored), 4),
        }

    scored_docs = [r for r in results if r['fields']]
    all_correct = sum(1 for r in scored_docs if r['all_correct'])

    report = {
        'generated_at': datetime.utcnow().isoformat() + 'Z',
        'corpus': corpus_summary(entries),
        'per_field': per_field,
        # What a customer feels: one wrong field still means editing it.
        'document_accuracy': round(all_correct / len(scored_docs), 4) if scored_docs else 0.0,
        'documents_scored': len(scored_docs),
        'extraction_failures': failures,
        'calibration': calibration_buckets(scored_docs),
        'seconds_total': round(elapsed, 2),
        'seconds_per_document': round(elapsed / len(results), 3) if results else 0.0,
        # Every document that was not perfect, so a bad score can be
        # investigated rather than just noted.
        'misses': [
            {
                'id': r['id'],
                'error': r['error'],
                'wrong': {k: v['detail'] for k, v in r['fields'].items() if not v['correct']},
            }
            for r in results if not r['all_correct']
        ],
    }

    if any(r['calls'] for r in results):
        total = sum(r['cost_usd'] for r in results)
        report['cost'] = {
            'total_usd': round(total, 4),
            'per_document_usd': round(total / len(results), 6),
            'unpriced_calls': sum(r['unpriced_calls'] for r in results),
            'escalation_rate': round(sum(1 for r in results if r['escalated']) / len(results), 4),
        }
    if keep_results:
        report['results'] = results
    return report


def format_report(report):
    """The human-readable version, for a terminal."""
    lines = []
    corpus = report['corpus']
    lines.append(f"Extraction eval — {report['generated_at'][:19]}Z")
    lines.append(f"{corpus['documents']} documents, {report['documents_scored']} scored")
    lines.append('')

    lines.append(f"{'Field':<12}{'Correct':>12}{'Accuracy':>12}")
    lines.append('-' * 36)
    for field, stats in report['per_field'].items():
        fraction = f"{stats['correct']}/{stats['scored']}"
        lines.append(f"{field:<12}{fraction:>12}{stats['accuracy'] * 100:>11.1f}%")
    lines.append('-' * 36)
    scored = report['documents_scored']
    perfect = int(round(report['document_accuracy'] * scored))
    fraction = f'{perfect}/{scored}'
    lines.append(
        f"{'every field':<12}{fraction:>12}{report['document_accuracy'] * 100:>11.1f}%"
    )

    if report['extraction_failures']:
        lines.append('')
        lines.append(f"{report['extraction_failures']} extraction(s) raised an error")

    if report['calibration']:
        lines.append('')
        lines.append('Confidence calibration')
        for bucket in report['calibration']:
            lines.append(
                f"  {bucket['range']:<10} n={bucket['count']:<5} "
                f"claimed {bucket['claimed'] * 100:>5.1f}%  "
                f"actual {bucket['actual'] * 100:>5.1f}%   {bucket['verdict']}"
            )

    lines.append('')
    lines.append(
        f"{report['seconds_per_document']}s per document, "
        f"{report['seconds_total']}s total"
    )
    cost = report.get('cost')
    if cost:
        lines.append(
            f"${cost['per_document_usd']:.4f} per document, ${cost['total_usd']:.2f} total, "
            f"{cost['escalation_rate'] * 100:.1f}% escalated to the strong model"
        )
        if cost['unpriced_calls']:
            lines.append(f"{cost['unpriced_calls']} call(s) used a model with no price in utils/model_costs.py")
    return '\n'.join(lines)


def compare_reports(baseline, candidate):
    """Did a change help? Per field, so a mixed result is visible.

    A model that gains four points on vendor and loses six on date is worse
    for a tax product, and a single headline number would call it a wash.
    """
    deltas = {}
    for field in set(baseline['per_field']) | set(candidate['per_field']):
        before = baseline['per_field'].get(field, {}).get('accuracy')
        after = candidate['per_field'].get(field, {}).get('accuracy')
        if before is None or after is None:
            continue
        deltas[field] = round(after - before, 4)

    return {
        'per_field': deltas,
        'document_accuracy': round(
            candidate['document_accuracy'] - baseline['document_accuracy'], 4
        ),
        'regressions': sorted(f for f, d in deltas.items() if d < -0.005),
        'improvements': sorted(f for f, d in deltas.items() if d > 0.005),
    }
