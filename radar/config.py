"""Read settings for GitHub Trending, search topics and tracked repositories."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

REPOSITORY = r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+"
LANGUAGE = r"[A-Za-z0-9+.#_-]+"
GITHUB_TOPIC = r"[a-z0-9][a-z0-9-]{0,49}"


@dataclass(frozen=True)
class Topic:
    """Search terms and tracked projects for one engineering topic."""

    name: str
    queries: tuple[str, ...]
    repositories: tuple[str, ...]
    always_search: bool


@dataclass(frozen=True)
class RadarConfig:
    """The user-editable inputs to discovery."""

    feeds: tuple[tuple[str, str], ...]
    topics: tuple[Topic, ...]
    results_per_query: int
    min_stars: int
    github_topics: tuple[str, ...] = ()
    results_per_topic: int = 10


def string_list(values: object, key: str) -> tuple[str, ...]:
    """Read a list of non-empty strings without repeated entries."""
    if not isinstance(values, list) or any(
        not isinstance(value, str) or not value.strip() for value in values
    ):
        raise ValueError(f"{key} must be a list of non-empty strings")
    return tuple(dict.fromkeys(value.strip() for value in values))


def load_config(path: Path) -> RadarConfig:
    """Load and validate the public Radar configuration file."""
    with path.open("rb") as stream:
        raw = tomllib.load(stream)
    trending = raw.get("trending", {})
    search = raw.get("search", {})
    github = raw.get("github_topics", {})
    if not all(isinstance(table, dict) for table in (trending, search, github)):
        raise TypeError("[trending], [search] and [github_topics] must be TOML tables")
    feeds = []
    for period in ("daily", "weekly"):
        for language in string_list(trending.get(period, ["all"]), f"trending.{period}"):
            if not re.fullmatch(LANGUAGE, language):
                raise ValueError(f"trending.{period} must use GitHub language names or all")
            feeds.append((period, language.lower()))
    results = search.get("results_per_query", 5)
    stars = search.get("min_stars", 15)
    if type(results) is not int or not 1 <= results <= 100:
        raise ValueError("search.results_per_query must be an integer from 1 to 100")
    if type(stars) is not int or stars < 0:
        raise ValueError("search.min_stars must be a non-negative integer")
    github_topics = tuple(
        dict.fromkeys(
            name.lower() for name in string_list(github.get("names", []), "github_topics.names")
        )
    )
    if any(not re.fullmatch(GITHUB_TOPIC, name) for name in github_topics):
        raise ValueError("github_topics.names must use GitHub topic names such as awesome")
    per_topic = github.get("results_per_topic", 10)
    if type(per_topic) is not int or not 1 <= per_topic <= 100:
        raise ValueError("github_topics.results_per_topic must be an integer from 1 to 100")
    blocks = raw.get("topics", [])
    if not isinstance(blocks, list) or any(not isinstance(block, dict) for block in blocks):
        raise ValueError("Each topic must be declared as a [[topics]] table")
    topics = []
    names: set[str] = set()
    for block in blocks:
        name = block.get("name")
        if not isinstance(name, str) or not name.strip() or name.strip().casefold() in names:
            raise ValueError("Each topic needs a unique, non-empty name")
        name = name.strip()
        names.add(name.casefold())
        queries = string_list(block.get("queries", []), f"{name}.queries")
        repositories = string_list(block.get("repositories", []), f"{name}.repositories")
        if any(not re.fullmatch(REPOSITORY, repository) for repository in repositories):
            raise ValueError(f"{name}.repositories must contain owner/repo names")
        always = block.get("always_search", False)
        if type(always) is not bool:
            raise ValueError(f"{name}.always_search must be true or false")
        topics.append(Topic(name, queries, repositories, always))
    return RadarConfig(
        tuple(dict.fromkeys(feeds)), tuple(topics), results, stars, github_topics, per_topic
    )
