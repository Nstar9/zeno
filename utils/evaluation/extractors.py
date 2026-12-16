"""The extractors the harness can score.

    auto      production: fast model first, strong when the reading is doubtful
    fast      the fast model alone
    strong    the strong model alone
    recorded  what production already said when it read the document -- free,
              and the honest baseline, because it is what customers actually saw

Synthetic fixtures carry their own prediction and no document; those are
returned as they are, whatever the route, so the harness runs in CI with no
model and no cost.
"""

ROUTES = ('auto', 'fast', 'strong', 'recorded')


def make_extractor(route):
    if route not in ROUTES:
        raise ValueError(f'unknown route: {route!r}')

    def extractor(entry):
        if route == 'recorded':
            recorded = entry.get('recorded_prediction') or entry.get('prediction')
            if recorded is None:
                raise ValueError('No recorded prediction for this document.')
            return recorded
        if entry.get('prediction') and not entry.get('image'):
            return entry['prediction']

        from utils.ai_extractor import extract_receipt_data

        return extract_receipt_data(entry['image'], route=route)

    return extractor
