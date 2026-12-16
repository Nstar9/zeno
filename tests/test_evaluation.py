"""The eval harness itself.

A measuring instrument that is wrong is worse than none: it produces
confident numbers people act on. So the harness is tested with known inputs
and known answers, including the comparisons that are easy to get subtly
wrong.
"""

import json
from datetime import date

import pytest

from utils.evaluation import (
    VENDOR_MATCH_THRESHOLD,
    CorpusError,
    calibration_buckets,
    compare_field,
    compare_reports,
    corpus_summary,
    evaluate,
    format_report,
    load_corpus,
    normalize_vendor,
    vendor_similarity,
)


# --- vendor comparison -----------------------------------------------------

@pytest.mark.parametrize('predicted,expected', [
    ('BLUE BOTTLE COFFEE', 'Blue Bottle Coffee'),
    ('WHOLE FOODS MARKET #10312', 'Whole Foods Market'),
    ('Adobe Inc.', 'Adobe'),
    ('UNITED AIRLINES 0162345678', 'United Airlines'),
    ('Blue Bottle Coffee San Francisco', 'Blue Bottle Coffee'),
])
def test_the_same_merchant_written_differently_still_matches(predicted, expected):
    """Scoring these as failures would bury the fields that actually matter
    under noise nobody can act on."""
    assert vendor_similarity(predicted, expected) >= VENDOR_MATCH_THRESHOLD


@pytest.mark.parametrize('predicted,expected', [
    ('Starbucks', 'Blue Bottle Coffee'),
    ('United Airlines', 'Delta Air Lines'),
    ('Adobe', 'Autodesk'),
])
def test_different_merchants_do_not_match(predicted, expected):
    assert vendor_similarity(predicted, expected) < VENDOR_MATCH_THRESHOLD


def test_store_numbers_and_suffixes_are_stripped():
    assert normalize_vendor('WHOLE FOODS MARKET #10312 LLC') == 'whole foods market'


# --- field comparison ------------------------------------------------------

def test_money_must_be_exact():
    """A deduction a penny out is still a deduction someone has to fix."""
    assert compare_field('amount', 54.99, 54.99)[0] is True
    assert compare_field('amount', 54.98, 54.99)[0] is False


def test_a_date_one_day_out_is_wrong():
    """Invisible in a demo; the wrong tax quarter at a boundary."""
    assert compare_field('date', '2026-04-01', '2026-04-01')[0] is True
    assert compare_field('date', '2026-03-31', '2026-04-01')[0] is False


def test_dates_compare_across_representations():
    assert compare_field('date', date(2026, 4, 1), '2026-04-01')[0] is True


def test_categories_get_no_partial_credit():
    """"Other" instead of "Travel" is a different Schedule C line."""
    assert compare_field('category', 'Other', 'Travel')[0] is False


def test_an_unlabelled_field_is_skipped_not_counted_correct():
    """Otherwise a sparse corpus inflates every score it touches."""
    correct, detail = compare_field('amount', 12.0, None)
    assert correct is None
    assert detail == 'not labelled'


def test_a_missing_prediction_is_wrong_not_skipped():
    assert compare_field('amount', None, 54.99)[0] is False


# --- calibration -----------------------------------------------------------

def test_an_overconfident_model_is_named_as_such():
    """The dangerous direction: wrong receipts skip review."""
    results = [{'confidence': 0.95, 'all_correct': i < 6} for i in range(10)]
    bucket = calibration_buckets(results)[0]
    assert bucket['actual'] == 0.6
    assert bucket['verdict'] == 'overconfident'


def test_an_underconfident_model_is_named_too():
    """Only wastes attention, but it means the review queue is full of
    receipts that were already right."""
    results = [{'confidence': 0.72, 'all_correct': True} for _ in range(10)]
    assert calibration_buckets(results)[0]['verdict'] == 'underconfident'


def test_a_well_calibrated_model_is_recognised():
    results = [{'confidence': 0.9, 'all_correct': i < 9} for i in range(10)]
    assert calibration_buckets(results)[0]['verdict'] == 'well calibrated'


def test_predictions_without_confidence_are_left_out():
    assert calibration_buckets([{'confidence': None, 'all_correct': True}]) == []


# --- the corpus ------------------------------------------------------------

def _write(tmp_path, name, payload):
    (tmp_path / name).write_text(json.dumps(payload))


def test_the_committed_fixtures_load():
    entries = load_corpus('eval-corpus')
    assert len(entries) == 5
    assert corpus_summary(entries)['documents'] == 5


def test_a_duplicate_id_is_refused(tmp_path):
    """It would be scored twice and silently weight the result."""
    _write(tmp_path, 'a.json', {'id': 'x', 'expected': {'amount': 1}})
    _write(tmp_path, 'b.json', {'id': 'x', 'expected': {'amount': 2}})
    with pytest.raises(CorpusError, match='Duplicate corpus ids'):
        load_corpus(tmp_path)


def test_an_entry_with_nothing_labelled_is_refused(tmp_path):
    _write(tmp_path, 'a.json', {'id': 'x', 'expected': {}})
    with pytest.raises(CorpusError, match='no labelled fields'):
        load_corpus(tmp_path)


def test_a_missing_corpus_says_how_to_fix_it(tmp_path):
    with pytest.raises(CorpusError, match='ZENO_EVAL_CORPUS'):
        load_corpus(tmp_path / 'nope')


def test_coverage_per_field_is_reported(tmp_path):
    """98% on amount means little if nine entries label an amount."""
    _write(tmp_path, 'a.json', [
        {'id': '1', 'expected': {'amount': 1, 'vendor': 'A'}},
        {'id': '2', 'expected': {'amount': 2}},
    ])
    summary = corpus_summary(load_corpus(tmp_path))
    assert summary['labelled_per_field']['amount'] == 2
    assert summary['labelled_per_field']['vendor'] == 1


# --- the run ---------------------------------------------------------------

def _fixture_extractor(entry):
    return entry.get('prediction') or {}


def test_a_run_scores_the_committed_fixtures():
    report = evaluate(_fixture_extractor, entries=load_corpus('eval-corpus'))

    assert report['documents_scored'] == 5
    # Three fixtures are deliberately wrong in one field each.
    assert report['per_field']['amount']['correct'] == 4
    assert report['per_field']['date']['correct'] == 4
    assert report['per_field']['category']['correct'] == 4
    assert report['per_field']['vendor']['correct'] == 5
    assert report['document_accuracy'] == 0.4


def test_every_miss_is_listed_so_it_can_be_investigated():
    report = evaluate(_fixture_extractor, entries=load_corpus('eval-corpus'))
    missed = {m['id'] for m in report['misses']}
    assert 'fixture-wrong-category' in missed
    assert 'fixture-off-by-one-day' in missed
    assert 'fixture-cents-wrong' in missed
    assert 'fixture-clean-cafe' not in missed


def test_a_crashing_extractor_counts_as_a_failure_not_a_skip():
    """A model that errors on hard documents must not outscore one that
    answers them badly."""
    def broken(entry):
        raise RuntimeError('model timeout')

    report = evaluate(broken, entries=load_corpus('eval-corpus'))
    assert report['extraction_failures'] == 5
    assert report['document_accuracy'] == 0.0
    assert all(m['error'] for m in report['misses'])


def test_the_report_renders():
    report = evaluate(_fixture_extractor, entries=load_corpus('eval-corpus'))
    text = format_report(report)
    assert 'Extraction eval' in text
    assert 'every field' in text
    assert 'Confidence calibration' in text


# --- comparing runs --------------------------------------------------------

def test_a_mixed_result_is_reported_as_mixed():
    """A model that gains on vendor and loses on date is worse for a tax
    product, and one headline number would call it a wash."""
    baseline = {
        'per_field': {'vendor': {'accuracy': 0.90}, 'date': {'accuracy': 0.95}},
        'document_accuracy': 0.80,
    }
    candidate = {
        'per_field': {'vendor': {'accuracy': 0.94}, 'date': {'accuracy': 0.89}},
        'document_accuracy': 0.80,
    }
    delta = compare_reports(baseline, candidate)

    assert delta['improvements'] == ['vendor']
    assert delta['regressions'] == ['date']
    assert delta['document_accuracy'] == 0.0


def test_a_clean_improvement_has_no_regressions():
    baseline = {'per_field': {'vendor': {'accuracy': 0.90}}, 'document_accuracy': 0.70}
    candidate = {'per_field': {'vendor': {'accuracy': 0.95}}, 'document_accuracy': 0.78}
    delta = compare_reports(baseline, candidate)

    assert delta['regressions'] == []
    assert delta['document_accuracy'] == 0.08
