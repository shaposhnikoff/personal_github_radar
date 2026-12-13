"""Check that configured topics drive discovery with or without the rotating focus."""

from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import pytest

from radar import sources
from radar.config import load_config

SETTINGS = """
[trending]
daily = ["go"]
weekly = ["all"]
[search]
min_stars = 12
results_per_query = 7
[github_topics]
names = ["Awesome"]
results_per_topic = 4
[[topics]]
name = "Platform"
queries = ["Kubernetes GitOps"]
repositories = ["example/platform"]
[[topics]]
name = "ESP32"
always_search = true
queries = ["ESP32 GNSS stars:>=3"]
repositories = ["example/firmware"]
"""


def test_discovery_uses_configured_feeds_daily_topics_and_watch_list(tmp_path, monkeypatch):
    settings = tmp_path / "radar.toml"
    settings.write_text(SETTINGS, encoding="utf-8")
    config = load_config(settings)
    feeds = []
    searches = []

    def fetch(url):
        feeds.append(url)
        return '<article class="Box-row"><h2><a href="/example/trending">Project</a></h2></article>'

    checked_topics = set()

    def search(endpoint):
        params = parse_qs(urlsplit(endpoint).query)
        searches.append(params)
        query = params["q"][0]
        repository = (
            "example/gnss"
            if query.startswith("ESP32")
            else "example/list"
            if query.startswith("topic:")
            else "example/gitops"
        )
        return {"items": [{"full_name": repository}]}

    def verify(name, trends, seen, now, github_topics):
        checked_topics.add(github_topics)
        return {"repository": name}

    monkeypatch.setattr(sources, "fetch", fetch)
    monkeypatch.setattr(sources, "api", search)
    monkeypatch.setattr(sources, "verify", verify)
    now = datetime(2026, 12, 12, 19, 30, tzinfo=UTC)
    result = sources.discover(now, now.date(), tmp_path, config)

    assert feeds == [
        "https://github.com/trending/go?since=daily",
        "https://github.com/trending?since=weekly",
    ]
    assert result["focus_direction"] == "Platform"
    assert result["search_topics"] == ["Platform", "ESP32"]
    assert result["priority_topics"] == ["ESP32"]
    assert [query.split(" stars:", 1)[0] for query in result["queries"]] == [
        "Kubernetes GitOps in:name,description,readme",
        "ESP32 GNSS",
    ]
    assert "stars:>=12" in result["queries"][0]
    assert "stars:>=3" in result["queries"][1] and "stars:>=12" not in result["queries"][1]
    assert result["github_topic_queries"] == ["topic:awesome stars:>=12 created:>=2026-12-05"]
    topic_search, *query_searches = sorted(searches, key=lambda params: params["sort"][0])
    assert topic_search["sort"] == ["stars"] and topic_search["per_page"] == ["4"]
    assert all(params["per_page"] == ["7"] for params in query_searches)
    assert checked_topics == {("awesome",)}
    projects = {project["repository"]: project["radar_topics"] for project in result["verified"]}
    assert projects["example/firmware"] == projects["example/gnss"] == ["ESP32"]
    assert projects["example/platform"] == projects["example/gitops"] == ["Platform"]
    assert projects["example/list"] == []


def test_invalid_watch_entry_reports_its_topic(tmp_path):
    settings = tmp_path / "radar.toml"
    settings.write_text(
        SETTINGS.replace("example/firmware", "invalid repository"), encoding="utf-8"
    )
    with pytest.raises(ValueError, match=r"ESP32\.repositories"):
        load_config(settings)


def test_github_topic_must_be_a_topic_name(tmp_path):
    settings = tmp_path / "radar.toml"
    settings.write_text(SETTINGS.replace('"Awesome"', '"topics/awesome"'), encoding="utf-8")
    with pytest.raises(ValueError, match=r"github_topics\.names"):
        load_config(settings)
