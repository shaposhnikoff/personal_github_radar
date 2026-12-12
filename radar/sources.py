"""Discover GitHub repositories and verify the facts used in each edition."""

import base64
import html
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

GITHUB = "https://github.com/"
REPOSITORY = r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+"
TOPICS = (
    ("Kubernetes и GitOps", ("GitOps Kubernetes", "OCI Helm controller")),
    ("CI/CD и supply chain", ("runner build cache", "SBOM artifact signing")),
    ("IaC и FinOps", ("OpenTofu Terraform", "Kubernetes FinOps cost")),
    ("Observability и Linux", ("OpenTelemetry collector", "eBPF observability")),
    ("GPU и inference", ("GPU inference serving", "LLM inference benchmark")),
    ("MCP и инженерные агенты", ("MCP inspector", "agent evaluation infrastructure")),
    ("Homelab и edge", ("homelab self-hosted", "ESP32 Home Assistant")),
)
WATCH = (
    "argoproj/argo-cd",
    "fluxcd/flux2",
    "helm/helm",
    "kubernetes/kubernetes",
    "opentofu/opentofu",
    "pulumi/pulumi",
    "aws/karpenter-provider-aws",
    "opencost/opencost",
    "grafana/alloy",
    "prometheus/prometheus",
    "open-telemetry/opentelemetry-collector",
    "cilium/cilium",
    "bpftrace/bpftrace",
    "actions/runner",
    "moby/buildkit",
    "renovatebot/renovate",
    "sigstore/cosign",
    "anchore/syft",
    "vllm-project/vllm",
    "sgl-project/sglang",
    "ggml-org/llama.cpp",
    "modelcontextprotocol/inspector",
    "kagent-dev/kagent",
    "langfuse/langfuse",
    "home-assistant/core",
    "esphome/esphome",
)
SECRET = re.compile(r"gh[pousr]_[\w]{12,}|sk-[\w-]{12,}|-----BEGIN .*PRIVATE KEY-----")
EXAMPLE = re.compile(
    r"quick[ -]?start|getting started|usage|installation|docker run|kubectl |\bexample",
    re.IGNORECASE,
)


def api(path: str) -> Any:
    """Read a GitHub endpoint using the runner's read-only token."""
    result = subprocess.run(["gh", "api", path], capture_output=True, timeout=22, check=False)
    if result.returncode == 0:
        return json.loads(result.stdout)
    if b"HTTP 404" in result.stderr:
        return None
    raise RuntimeError(f"GitHub API request failed for {path.split('?')[0]}")


def fetch(url: str) -> str:
    """Download a public Trending page without transmitting credentials."""
    request = Request(url, headers={"User-Agent": "personal-github-radar/1.0"})
    with urlopen(request, timeout=12) as response:
        return response.read().decode("utf-8")


def parse_trending(page: str, url: str, period: str, captured: str) -> dict:
    """Extract the repository name and, when present, GitHub's period-specific gain."""
    result = {}
    articles = re.findall(
        r'<article\b[^>]*class="[^"]*\bBox-row\b[^"]*"[^>]*>(.*?)</article>', page, re.DOTALL
    )
    for article in articles:
        heading = re.search(r"<h2\b[^>]*>(.*?)</h2>", article, re.DOTALL)
        if not heading:
            continue
        repository = re.search(rf'href="/({REPOSITORY})"', heading[1])
        if not repository:
            continue
        gain = re.search(r"([\d,]+)\s+stars?\s+(today|this week)", article)
        expected = {"daily": "today", "weekly": "this week"}[period]
        result[repository[1].lower()] = {
            "kind": "trend",
            "url": url,
            "observed_at": captured,
            "period": period,
            "star_gain": int(gain[1].replace(",", "")) if gain and gain[2] == expected else None,
        }
    return result


def prior_signals(archive: Path, today: date) -> dict[str, set[str]]:
    """Read signal links from every archived revision in the last fourteen days."""
    seen: dict[str, set[str]] = {}
    for offset in range(1, 15):
        day = today - timedelta(days=offset)
        paths = list((archive / str(day)).glob("v*.json")) or [archive / f"{day}.json"]
        for path in paths:
            if not path.is_file():
                continue
            for edition in json.loads(path.read_text(encoding="utf-8"))["editions"]:
                for project in edition["projects"]:
                    repo = project["repository"].lower()
                    links = seen.setdefault(repo, set())
                    links.update(source["url"] for source in project["sources"])
                    signal = project.get("verified_signal", {})
                    links.update(signal[key] for key in ("url", "date") if key in signal)
    return seen


def timestamp(value: str) -> datetime:
    """Parse GitHub's ISO 8601 timestamps."""
    return datetime.fromisoformat(value)


def excerpts(text: str, limit: int) -> str:
    """Keep a bounded public excerpt for the model and omit credential-like strings."""
    cleaned = html.unescape(re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL))
    lines = [
        line.strip()
        for line in cleaned.splitlines()
        if not SECRET.search(line) and not line.lstrip().startswith(("!", "<", "[!"))
    ]
    return "\n".join(line for line in lines if line)[:limit]


def verified_release(releases: list[dict], name: str, now: datetime, seen: set[str]) -> dict | None:
    """Select the newest documented release that fits the seven-day lookback."""
    published = [
        release
        for release in releases
        if release.get("published_at") and not release.get("draft") and release.get("tag_name")
    ]
    for release in sorted(
        published, key=lambda item: timestamp(item["published_at"]), reverse=True
    ):
        when = timestamp(release["published_at"])
        url = GITHUB + name + "/releases/tag/" + quote(release["tag_name"], safe="/")
        notes = excerpts(release.get("body") or "", 1_900)
        if now - timedelta(days=7) <= when <= now and url not in seen and len(notes) >= 45:
            return {
                "kind": "release",
                "url": url,
                "date": release["published_at"],
                "version": release["tag_name"],
                "prerelease": release["prerelease"],
                "notes": notes,
                "within_24_hours": now - when <= timedelta(hours=24),
            }
    return None


def verify(
    name: str, trends: list[dict], seen: set[str], now: datetime, is_focus: bool
) -> dict | None:
    """Verify repository metadata, README and at least one dated signal."""
    repo = api(f"repos/{name}")
    if (
        not repo
        or repo.get("archived")
        or repo.get("fork")
        or repo.get("mirror_url")
        or repo.get("private")
    ):
        return None
    name = repo["full_name"]
    if not re.fullmatch(REPOSITORY, name):
        return None
    readme = api(f"repos/{name}/readme")
    if not readme or readme.get("encoding") != "base64" or not readme.get("content"):
        return None
    document = excerpts(base64.b64decode(readme["content"]).decode("utf-8", "replace"), 4_000)
    if len(document) < 80:
        return None
    releases = api(f"repos/{name}/releases?per_page=5") or []
    release = verified_release(releases, name, now, seen)
    fresh_trends = [trend for trend in trends if trend["url"] not in seen] if not seen else []
    signals = ([release] if release else []) + fresh_trends
    created = timestamp(repo["created_at"])
    if not seen and now - timedelta(days=7) <= created <= now and EXAMPLE.search(document):
        signals.append(
            {
                "kind": "new",
                "url": GITHUB + name,
                "date": repo["created_at"],
                "within_24_hours": now - created <= timedelta(hours=24),
                "example_url": GITHUB + name + "#readme",
            }
        )
    if not signals:
        return None
    return {
        "repository": name,
        "description": excerpts(repo.get("description") or "", 320),
        "topics": repo.get("topics", [])[:12],
        "license": (repo.get("license") or {}).get("spdx_id"),
        "stars_total": repo["stargazers_count"],
        "readme": document[:1_050],
        "focus_search": is_focus,
        "signals": signals,
    }


def discover(now: datetime, day: date, archive: Path) -> dict:
    """Query Trending, GitHub Search and release feeds, then verify each candidate."""
    limitations = []
    trends: dict[str, list[dict]] = {}
    checked_trending = []
    for language, period in (("", "daily"), ("", "weekly"), ("/go", "daily")):
        url = f"{GITHUB}trending{language}?since={period}"
        try:
            found = parse_trending(fetch(url), url, period, now.isoformat())
        except (OSError, ValueError):
            found = {}
        if not found:
            limitations.append(f"GitHub Trending {language or 'all'} ({period}) недоступен.")
            continue
        checked_trending.append(url)
        for name, signal in list(found.items())[:12]:
            trends.setdefault(name, []).append(signal)

    focus, synonyms = TOPICS[(day.toordinal() // 2) % len(TOPICS)]
    queries = [
        f"{term} in:name,description,readme stars:>=15 pushed:>={day - timedelta(days=7)}"
        for term in synonyms
    ]
    focus_repos = set()
    for query in queries:
        try:
            result = api(
                "search/repositories?" + urlencode({"q": query, "sort": "updated", "per_page": 5})
            )
        except (RuntimeError, subprocess.TimeoutExpired):
            result = None
        if result is None:
            limitations.append("Один запрос GitHub Search недоступен.")
            continue
        focus_repos.update(item["full_name"].lower() for item in result["items"])

    seen = prior_signals(archive, day)
    names = list(dict.fromkeys([*trends, *sorted(focus_repos), *(name.lower() for name in WATCH)]))

    def check(name: str) -> tuple[dict | None, bool]:
        try:
            return verify(
                name, trends.get(name, []), seen.get(name, set()), now, name in focus_repos
            ), False
        except (RuntimeError, subprocess.TimeoutExpired, ValueError):
            return None, True

    with ThreadPoolExecutor(max_workers=7) as pool:
        checked = list(pool.map(check, names))
    unavailable = sum(error for _, error in checked)
    if unavailable:
        limitations.append(
            f"GitHub API не позволил проверить {unavailable} из {len(names)} кандидатов."
        )
    return {
        "focus_direction": focus,
        "queries": queries,
        "checked_trending": checked_trending,
        "candidate_count": len(names),
        "verified": [project for project, _ in checked if project],
        "limitations": limitations,
        "verification_unavailable": not checked_trending and unavailable == len(names),
    }
