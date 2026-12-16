"""The labelled documents the harness scores against.

A corpus entry is a document plus the fields a human confirmed it says. The
format is deliberately plain JSON so that labelling can be done by anyone,
including by exporting corrections customers have already made -- which is
where the corpus should eventually come from, because every human correction
in Zeno is a labelled example we already paid for.

**Real receipts are personal financial documents.** The corpus therefore lives
outside the repository by default (a Cloud Storage prefix, or a local path
that is gitignored), and only synthetic examples are committed. Nothing here
should ever put a customer's receipt into git.
"""

import json
import os
import pathlib

#: Fields a corpus entry may label. Anything else is ignored rather than
#: failing, so the format can grow without breaking old files.
LABELLED_FIELDS = ('vendor', 'amount', 'date', 'category', 'currency', 'tax_amount')

DEFAULT_CORPUS_DIR = os.environ.get(
    'ZENO_EVAL_CORPUS',
    str(pathlib.Path(__file__).resolve().parents[2] / 'eval-corpus'),
)


class CorpusError(Exception):
    pass


def _entry_from(payload, path):
    missing = [k for k in ('id', 'expected') if k not in payload]
    if missing:
        raise CorpusError(f'{path}: missing {", ".join(missing)}')

    expected = {k: v for k, v in payload['expected'].items() if k in LABELLED_FIELDS}
    if not expected:
        raise CorpusError(f'{path}: no labelled fields, so nothing to score')

    return {
        'id': payload['id'],
        'expected': expected,
        # Either an image to run extraction against, or pre-extracted text
        # for a fixture that needs no model call.
        'image': payload.get('image'),
        'text': payload.get('text'),
        # A recorded prediction. Lets the harness be exercised end to end with
        # no model call and no cost -- which is how it runs in CI, and how the
        # scoring rules themselves get tested.
        'prediction': payload.get('prediction'),
        'notes': payload.get('notes', ''),
        'source': str(path),
    }


def load_corpus(directory=None):
    """Every labelled example under a directory, sorted for stable reports."""
    directory = pathlib.Path(directory or DEFAULT_CORPUS_DIR)
    if not directory.exists():
        raise CorpusError(
            f'No corpus at {directory}. Set ZENO_EVAL_CORPUS, or create the '
            f'directory with one JSON file per labelled document.'
        )

    entries = []
    for path in sorted(directory.rglob('*.json')):
        try:
            payload = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            raise CorpusError(f'{path}: invalid JSON ({exc})') from exc

        # One file may hold a single entry or a list of them.
        for item in (payload if isinstance(payload, list) else [payload]):
            entries.append(_entry_from(item, path))

    if not entries:
        raise CorpusError(f'No labelled documents found in {directory}.')

    ids = [e['id'] for e in entries]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        # A duplicated id would be scored twice and silently weight the
        # result toward whatever it is.
        raise CorpusError(f'Duplicate corpus ids: {", ".join(sorted(duplicates))}')

    return entries


def corpus_summary(entries):
    """What the corpus covers, so a score can be read in context.

    A number from 12 documents means something different from a number from
    500, and coverage per field matters: 98% on amount is not impressive if
    only nine entries label an amount.
    """
    coverage = {field: 0 for field in LABELLED_FIELDS}
    for entry in entries:
        for field in entry['expected']:
            coverage[field] += 1

    return {
        'documents': len(entries),
        'labelled_per_field': coverage,
        'categories': sorted({
            e['expected'].get('category') for e in entries if e['expected'].get('category')
        }),
    }
