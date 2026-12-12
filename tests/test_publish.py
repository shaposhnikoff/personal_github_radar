"""Exercise versioning, legacy migration and retries of already committed workflow runs."""

import json
from datetime import date

import pytest

from radar.publish import prepare_revision

DAY = date(2026, 12, 12)
POST = f"docs/_posts/{DAY}-radar.md"
DATA = f"evidence/{DAY}.json"
INCOMING = {"date": str(DAY), "timezone": "Europe/Kyiv", "editions": [{"model": "deepseek-flash"}]}
ARTICLE = f'---\ntitle: "Radar"\ndate: "{DAY}"\n---\n\nNew issue.\n'
ORIGINAL = ARTICLE.replace("New issue.", "Original issue.")


def test_first_edition_has_a_stable_v1_url():
    version, files = prepare_revision(DAY, set(), {}.__getitem__, ARTICLE, INCOMING, "1")
    assert version == 1
    assert f'permalink: "/issues/{DAY}/v1/"' in files[f"docs/versions/{DAY}/v1.md"]
    assert "permalink:" not in files[POST]
    assert files[DATA] == files[f"evidence/{DAY}/v1.json"]


def test_same_day_build_preserves_original_and_archives_each_new_version():
    archive = {POST: ORIGINAL, DATA: json.dumps({**INCOMING, "editions": [{"model": None}]})}
    version, files = prepare_revision(
        DAY, set(archive), archive.__getitem__, ARTICLE, INCOMING, "2"
    )
    assert version == 2
    assert "Original issue." in files[f"docs/versions/{DAY}/v1.md"]
    assert json.loads(files[f"evidence/{DAY}/v1.json"])["editions"][0]["model"] is None
    assert "New issue." in files[POST]
    archive.update(files)

    version, files = prepare_revision(
        DAY, set(archive), archive.__getitem__, ARTICLE, INCOMING, "3"
    )
    assert version == 3
    assert f"evidence/{DAY}/v2.json" not in files
    archive.update(files)

    version, files = prepare_revision(
        DAY, set(archive), archive.__getitem__, ARTICLE, INCOMING, "2"
    )
    assert version == 2 and files == {}


def test_partial_issue_is_rejected_before_any_write():
    with pytest.raises(ValueError, match="incomplete archive"):
        prepare_revision(DAY, {POST}, {POST: ORIGINAL}.__getitem__, ARTICLE, INCOMING, "2")
