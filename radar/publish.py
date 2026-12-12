"""Archive a numbered Radar revision and update the daily page atomically."""

import argparse
import base64
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path


def article_version(article: str, day: date, version: int, *, snapshot: bool) -> str:
    """Add revision metadata and, for snapshots, a permanent version URL."""
    if not article.startswith("---\n"):
        raise ValueError("Issue article has no front matter")
    header, body = article.split("\n---\n", 1)
    if re.search(r"(?m)^(?:issue_day|issue_version|permalink|layout):", header):
        raise ValueError("The input article already contains publication metadata")
    extra = f'\nissue_day: "{day}"\nissue_version: {version}'
    if snapshot:
        extra += f'\nlayout: issue\npermalink: "/issues/{day}/v{version}/"'
    return f"{header}{extra}\n---\n{body}"


def prepare_revision(
    day: date,
    paths: set[str],
    read: Callable[[str], str],
    article: str,
    evidence: dict,
    run_id: str,
) -> tuple[int, dict[str, str]]:
    """Preserve the legacy v1 on first use and stage the full next revision."""
    post = f"docs/_posts/{day}-radar.md"
    data = f"evidence/{day}.json"
    version_data = re.compile(rf"evidence/{day}/v([1-9][0-9]*)\.json")
    versions = sorted(
        (int(match[1]), path) for path in paths if (match := version_data.fullmatch(path))
    )
    if evidence.get("date") != str(day) or evidence.get("timezone") != "Europe/Kyiv":
        raise ValueError("Incoming issue date or timezone does not match")
    if (post in paths) != (data in paths) or (versions and post not in paths):
        raise ValueError("The date has an incomplete archive")

    def snapshot_post(number: int) -> str:
        return f"docs/versions/{day}/v{number}.md"

    for number, path in versions:
        if snapshot_post(number) not in paths:
            raise ValueError("A saved version is missing its article")
        if json.loads(read(path)).get("workflow_run_id") == run_id:
            return number, {}

    files: dict[str, str] = {}
    if versions:
        latest = versions[-1][0]
        if json.loads(read(data)).get("version") != latest:
            raise ValueError("The daily page does not match its latest revision")
    elif post in paths:
        latest = 1
        files[snapshot_post(1)] = article_version(read(post), day, 1, snapshot=True)
        files[f"evidence/{day}/v1.json"] = encode({**json.loads(read(data)), "version": 1})
    else:
        latest = 0

    version = latest + 1
    archived_data = encode({**evidence, "version": version, "workflow_run_id": run_id})
    files.update(
        {
            post: article_version(article, day, version, snapshot=False),
            data: archived_data,
            snapshot_post(version): article_version(article, day, version, snapshot=True),
            f"evidence/{day}/v{version}.json": archived_data,
        }
    )
    return version, files


def encode(value: dict) -> str:
    """Serialize evidence in the archive's UTF-8 format."""
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def command(*args: str, payload: str | None = None) -> str:
    """Run a check or API request without exposing the authentication token."""
    return subprocess.run(
        args, input=payload, capture_output=True, text=True, check=True, timeout=25
    ).stdout


def publish(day: date, directory: Path, repo: str, run_id: str) -> int:
    """Publish all version files with a compare-and-swap against main."""
    article = (directory / f"{day}-radar.md").read_text(encoding="utf-8")
    evidence = json.loads((directory / f"{day}.json").read_text(encoding="utf-8"))
    for attempt in range(3):
        command("git", "fetch", "--quiet", "--depth=1", "origin", "main")
        head = command("git", "rev-parse", "FETCH_HEAD").strip()
        paths = set(command("git", "ls-tree", "-r", "--name-only", head).splitlines())

        def read(path: str, ref: str = head) -> str:
            return command("git", "show", f"{ref}:{path}")

        version, files = prepare_revision(day, paths, read, article, evidence, run_id)
        if not files:
            return version
        payload = encode(
            {
                "query": "mutation($input: CreateCommitOnBranchInput!) "
                "{ createCommitOnBranch(input: $input) { commit { oid } } }",
                "variables": {
                    "input": {
                        "branch": {"repositoryNameWithOwner": repo, "branchName": "main"},
                        "expectedHeadOid": head,
                        "message": {"headline": f"docs: publish GitHub Radar for {day} v{version}"},
                        "fileChanges": {
                            "additions": [
                                {
                                    "path": path,
                                    "contents": base64.b64encode(content.encode("utf-8")).decode(
                                        "ascii"
                                    ),
                                }
                                for path, content in files.items()
                            ]
                        },
                    }
                },
            }
        )
        try:
            command("gh", "api", "graphql", "--input", "-", payload=payload)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            print(
                f"Commit attempt {attempt + 1} failed. Checking main before retrying.",
                file=sys.stderr,
            )
        else:
            return version
    raise RuntimeError("Could not commit the issue version on main")


def main() -> None:
    """Publish the workflow artifact for its Kyiv date."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    version = publish(
        args.date, args.input, os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_RUN_ID"]
    )
    print(f"Archived {args.date} v{version}")
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as summary:
        url = f"https://github-radar.shaposhnikoff.dev/issues/{args.date}/v{version}/"
        summary.write(f"Archived [GitHub Radar {args.date} v{version}]({url}).\n")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"Radar publication failed: {error}", file=sys.stderr)
        sys.exit(1)
