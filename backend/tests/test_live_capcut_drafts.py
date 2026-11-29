import os
from collections import Counter

import pytest

from app.core.config import settings
from app.integrations.capcut.discovery import discover_drafts_root, list_drafts
from app.integrations.capcut.draft_reader import analyze, load_draft

pytestmark = pytest.mark.skipif(
    os.environ.get("OCCB_LIVE_CAPCUT") != "1", reason="set OCCB_LIVE_CAPCUT=1 to inspect live CapCut drafts"
)


def test_live_capcut_drafts_analyze_without_exception():
    root = discover_drafts_root(settings)
    listing = list_drafts(root)
    assert listing.state == "available", listing.reason
    counts: Counter[str] = Counter()
    for draft in listing.drafts:
        if draft.empty:
            continue
        counts[analyze(load_draft(draft.path), config=settings).status] += 1
    statuses = ("ready", "needs_mapping", "incompatible", "needs_materialization")
    summary = {status: counts[status] for status in statuses}
    print(f"Live CapCut drafts analyzed by status: {summary}")
