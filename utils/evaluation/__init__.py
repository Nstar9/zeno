"""Measuring extraction, so it can be improved and so a model can be changed.

Extraction accuracy is the product: a receipt read wrong is a deduction
claimed wrong. Before this, it was unmeasured -- which meant no way to tell
whether a prompt change helped, no way to swap models safely, no way to route
ordinary receipts to a cheap model and escalate only the hard ones, and no
accuracy claim we could put in front of an accountant.

See docs/ARCHITECTURE.md §3.
"""

from utils.evaluation.corpus import (  # noqa: F401
    CorpusError,
    LABELLED_FIELDS,
    corpus_summary,
    load_corpus,
)
from utils.evaluation.extractors import make_extractor  # noqa: F401
from utils.evaluation.harvest import harvest_eval_cases, load_db_corpus  # noqa: F401
from utils.evaluation.routing import format_routing_table, routing_table  # noqa: F401
from utils.evaluation.runner import (  # noqa: F401
    compare_reports,
    evaluate,
    format_report,
)
from utils.evaluation.scoring import (  # noqa: F401
    VENDOR_MATCH_THRESHOLD,
    calibration_buckets,
    compare_field,
    normalize_vendor,
    vendor_similarity,
)
