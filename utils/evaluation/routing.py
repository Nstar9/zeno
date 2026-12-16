"""Choosing where the fast model stops and the strong one starts.

The fast model and the strong model are each run once over the corpus. Every
routing threshold can then be replayed from those two runs without calling a
model again: for each document, would the fast reading have been escalated at
this threshold, and if so, was the strong reading right, and what did the pair
cost?

The recommendation is the cheapest threshold whose accuracy is within half a
point of using the strong model for everything. That is the trade the plan
wants: the strong model's quality at as close to the fast model's price as the
corpus can justify.
"""

DEFAULT_THRESHOLDS = (0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95)

#: How much accuracy may be given up against strong-only for the savings.
ACCURACY_TOLERANCE = 0.005


def _escalates(fast, threshold):
    if fast.get('error') or fast.get('checks'):
        return True
    confidence = fast.get('confidence')
    return confidence is None or confidence < threshold


def routing_table(fast_report, strong_report, thresholds=DEFAULT_THRESHOLDS):
    fast = {r['id']: r for r in fast_report['results']}
    strong = {r['id']: r for r in strong_report['results']}
    ids = [i for i in fast if i in strong and (fast[i]['fields'] or strong[i]['fields'])]
    if not ids:
        return {'documents': 0, 'rows': [], 'recommended': None}

    def policy(label, choose, threshold=None):
        correct, cost, escalated = 0, 0.0, 0
        for i in ids:
            reading, spent, used_strong = choose(i)
            correct += bool(reading['all_correct'])
            cost += spent
            escalated += used_strong
        return {
            'policy': label,
            'threshold': threshold,
            'document_accuracy': round(correct / len(ids), 4),
            'strong_share': round(escalated / len(ids), 4),
            'cost_per_document_usd': round(cost / len(ids), 6),
        }

    rows = [
        policy('fast only', lambda i: (fast[i], fast[i]['cost_usd'], 0)),
        policy('strong only', lambda i: (strong[i], strong[i]['cost_usd'], 1)),
    ]
    for t in thresholds:
        rows.append(policy(
            f'escalate below {t:.2f}',
            lambda i, t=t: (strong[i], fast[i]['cost_usd'] + strong[i]['cost_usd'], 1)
            if _escalates(fast[i], t) else (fast[i], fast[i]['cost_usd'], 0),
            threshold=t,
        ))

    target = rows[1]['document_accuracy'] - ACCURACY_TOLERANCE
    candidates = [r for r in rows[2:] if r['document_accuracy'] >= target]
    recommended = min(candidates, key=lambda r: (r['cost_per_document_usd'], -r['threshold'])) if candidates else None
    return {'documents': len(ids), 'rows': rows, 'recommended': recommended}


def format_routing_table(table):
    if not table['documents']:
        return 'No documents both models could be scored on.'
    lines = [
        f"Routing over {table['documents']} documents",
        '',
        f"{'Policy':<22}{'Every field':>12}{'Strong':>9}{'Per doc':>11}",
        '-' * 54,
    ]
    for row in table['rows']:
        lines.append(
            f"{row['policy']:<22}{row['document_accuracy'] * 100:>11.1f}%"
            f"{row['strong_share'] * 100:>8.0f}%{'$' + format(row['cost_per_document_usd'], '.4f'):>11}"
        )
    lines.append('')
    rec = table['recommended']
    if rec:
        lines.append(
            f"Recommended: escalate below {rec['threshold']:.2f} -- "
            f"{rec['document_accuracy'] * 100:.1f}% at ${rec['cost_per_document_usd']:.4f} per document."
        )
    else:
        lines.append('No threshold keeps the strong model\'s accuracy. Improve the fast reading before routing.')
    return '\n'.join(lines)
