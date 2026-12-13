"""Check date, source and output rules before enabling scheduled publication."""

import base64
from datetime import UTC, datetime

import pytest

from radar import sources
from radar.__main__ import render, validate
from radar.sources import GITHUB, parse_trending, verified_release

NOW = datetime(2026, 12, 12, 22, 30, tzinfo=UTC)


def test_trending_does_not_confuse_periods():
    page = """
    <article class="Box-row">
      <h2 class="h3"><a href="/owner/radar">Radar</a></h2>
      <span>1,234 stars this week</span>
    </article>
    """
    week = parse_trending(page, GITHUB + "trending?since=weekly", "weekly", NOW.isoformat())
    day = parse_trending(page, GITHUB + "trending?since=daily", "daily", NOW.isoformat())
    assert week["owner/radar"]["star_gain"] == 1234
    assert day["owner/radar"]["star_gain"] is None


def test_release_must_have_a_fresh_published_date_and_a_new_link():
    fresh = {
        "published_at": "2026-12-12T20:00:00Z",
        "tag_name": "v1.0.1",
        "body": "Fixes the live request counter for the Prometheus endpoint.",
        "prerelease": False,
    }
    stale = {**fresh, "published_at": "2026-12-01T20:00:00Z", "tag_name": "v1.0.0"}
    release = verified_release([stale, fresh], "owner/radar", NOW, set())
    assert release["version"] == "v1.0.1"
    assert release["within_24_hours"]
    assert verified_release([fresh, stale], "owner/radar", NOW, {release["url"]}) is None


def test_new_repository_in_a_configured_github_topic_needs_no_readme_example(monkeypatch):
    readme = "A curated list of platform engineering resources and reading. " * 3
    responses = {
        "repos/owner/list": {
            "full_name": "owner/list",
            "created_at": "2026-12-10T10:00:00Z",
            "stargazers_count": 1250,
            "topics": ["awesome", "devops"],
        },
        "repos/owner/list/readme": {
            "encoding": "base64",
            "content": base64.b64encode(readme.encode()).decode(),
        },
        "repos/owner/list/releases?per_page=5": [],
    }
    monkeypatch.setattr(sources, "api", responses.get)
    project = sources.verify("owner/list", [], set(), NOW, ("python", "awesome"))
    assert project["signals"] == [
        {
            "kind": "topic",
            "url": GITHUB + "topics/awesome",
            "date": "2026-12-10T10:00:00Z",
            "topic": "awesome",
            "stars": 1250,
            "within_24_hours": False,
        }
    ]
    assert sources.verify("owner/list", [], set(), NOW, ("python",)) is None
    assert sources.verify("owner/list", [], {GITHUB + "owner/list"}, NOW, ("awesome",)) is None


def sample() -> tuple[dict, dict]:
    """Provide a verified trend and a minimal editorial response."""
    project = {
        "repository": "owner/radar",
        "signals": [
            {
                "kind": "trend",
                "period": "daily",
                "star_gain": 14,
                "observed_at": NOW.isoformat(),
                "url": GITHUB + "trending?since=daily",
            }
        ],
        "stars_total": 350,
        "license": "MIT",
    }
    draft = {
        "description": "Мониторинг inference",
        "focus": "",
        "focus_repositories": [],
        "projects": [
            {
                "repository": "owner/radar",
                "signal_index": 0,
                "category": "Observability",
                "summary": "Собирает метрики inference.",
                "change": "",
                "use_case": "Сравнить очередь запросов в двух стендах.",
            }
        ],
        "trials": [],
    }
    return project, draft


def test_render_includes_only_verified_links_and_uses_kyiv_date():
    project, draft = sample()
    article, evidence = render(
        NOW,
        {
            "verified": [project],
            "limitations": [],
            "candidate_count": 1,
            "checked_trending": [],
            "queries": [],
        },
        validate(draft, [project]),
        "deepseek-flash",
    )
    assert 'date: "2026-12-13"' in article
    assert "+14 звёзд за день" in article and "350 звёзд" not in article
    assert evidence["editions"][0]["projects"][0]["verified_signal"]["star_gain"] == 14
    assert "[GitHub Trending](https://github.com/trending?since=daily)" in article


def test_render_links_the_github_topic_and_reports_stars_since_creation():
    project, draft = sample()
    project["signals"] = [
        {
            "kind": "topic",
            "url": GITHUB + "topics/awesome",
            "date": "2026-12-10T10:00:00Z",
            "topic": "awesome",
            "stars": 1250,
            "within_24_hours": False,
        }
    ]
    research = {
        "verified": [project],
        "limitations": [],
        "candidate_count": 1,
        "checked_trending": [],
        "queries": [],
        "github_topic_queries": ["topic:awesome stars:>=15 created:>=2026-12-06"],
    }
    article, evidence = render(NOW, research, validate(draft, [project]), "deepseek-flash")
    assert (
        "Новый проект в топике `awesome` · 10.12.2026, 1 250 звёзд с момента создания." in article
    )
    assert "[Топик awesome](https://github.com/topics/awesome)" in article
    assert evidence["editions"][0]["github_topic_queries"] == research["github_topic_queries"]


@pytest.mark.parametrize("value", ["https://example.org", "{{ site.data }}", "<script>"])
def test_model_cannot_add_unverified_markup_or_links(value):
    project, draft = sample()
    draft["projects"][0]["summary"] = value
    with pytest.raises(ValueError):
        validate(draft, [project])


def test_index_description_excludes_projects_dropped_after_validation():
    project, draft = sample()
    discarded = {**draft["projects"][0], "repository": "unverified/project"}
    draft["projects"].append(discarded)
    draft["description"] = "Radar и unverified/project"
    assert validate(draft, [project])["description"] == "owner/radar"
