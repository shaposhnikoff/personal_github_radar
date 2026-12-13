# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

GitHub Radar: a daily Russian-language digest of DevOps / platform / AI-infra repositories, published to
GitHub Pages at https://github-radar.shaposhnikoff.dev/. A GitHub Actions workflow discovers and verifies
repositories, asks DeepSeek for editorial text, commits the issue to `main`, and deploys the Jekyll site
in `docs/`. User-facing docs (README, article text, the model prompt) are in Russian; code is in English.

## Commands

Python 3.12, managed with uv. Runtime dependencies are intentionally empty (stdlib only); GitHub is
reached through the `gh` CLI (`gh api`), other HTTP through `urllib`.

```bash
uv sync                                   # create .venv with dev tools
uv run pytest                             # all tests
uv run pytest tests/test_publish.py::test_partial_issue_is_rejected_before_any_write   # one test
uv run ruff check . && uv run ruff format --check .   # line length 100

# Discovery only (no DeepSeek key needed; needs an authenticated `gh`). Writes sources.json.
uv run python -m radar --sources-only --output "$TMPDIR/radar"
# Full draft (article + evidence) into a scratch dir; needs DEEPSEEK_API_KEY, optional DEEPSEEK_MODEL.
uv run python -m radar --output "$TMPDIR/radar" [--as-of 2026-12-12T08:00:00Z] [--config radar.toml]
```

Do not run `python -m radar.publish` locally: it commits straight to `main` on GitHub through the GraphQL
API and expects `GITHUB_REPOSITORY`, `GITHUB_RUN_ID` and `GITHUB_STEP_SUMMARY` from Actions.

## Pipeline

`.github/workflows/pages.yml` runs `generate → save → build → deploy` on a daily schedule (08:00
Europe/Kyiv), on manual dispatch, and on **any push to `main` touching `docs/`, `radar/`, `radar.toml`,
the workflow, `pyproject.toml`, `uv.lock` or `.python-version`**. So merging a code or docs change to
`main` also generates and publishes a new version of today's issue (and spends a DeepSeek call). The
publish commit itself is made with `GITHUB_TOKEN`, which does not retrigger the workflow.

1. **Config** (`radar/config.py`): `radar.toml` → frozen `RadarConfig`/`Topic` with strict validation.
2. **Discovery** (`radar/sources.py::discover`): scrapes GitHub Trending pages (regex HTML parsing in
   `parse_trending`), runs GitHub Search queries, then `verify()`s every candidate in a thread pool:
   repo metadata, README, and at least one dated *signal* (`release` within 7 days, `trend`, `new`
   repo with a usage example, or `topic`). Topic selection: topics with `always_search = true` search
   every run; exactly one other topic is the rotating focus, chosen by
   `(day.toordinal() // 2) % len(rotating)` (changes every two days); `repositories` from all topics
   are checked every run.
   Two different "topic" notions exist: `[[topics]]` are Radar themes (search queries + watch lists),
   while `[github_topics]` names GitHub topic pages (`topic:awesome`). Each GitHub topic is searched
   for the most-starred repos created in the last 7 days; `verify()` emits a `topic` signal only if
   the repo's own `topics` (from `repos/{name}`) contain a configured name, with no README-example
   requirement.
3. **De-duplication**: `prior_signals()` reads the last 14 days of `evidence/` (every version file) and
   drops signals whose URL was already published. Historical evidence is therefore live input, not
   just an archive.
4. **Editorial draft** (`radar/__main__.py`): `deepseek()` sends verified candidates with the Russian
   `PROMPT`, retries once, and passes the reply through `validate()`.
5. **Render**: `render()` builds the Markdown post and the evidence JSON from the same selected facts.
6. **Publish** (`radar/publish.py`): see versioning below.
7. **Site**: `actions/jekyll-build-pages` builds `docs/`; `deploy-pages` publishes it.

## Model output is untrusted

This is the core design constraint; tests in `tests/test_radar.py` enforce it.

- `validate()` keeps only repositories from the verified candidate list, checks `signal_index` bounds,
  caps counts (≤7 projects, ≤2 older/weekly signals, ≤2 trials of 15–30 min, ≤3 focus repos) and
  drops entries individually instead of failing the whole issue.
- `editorial_text()` enforces length limits and rejects URLs, HTML, `[]{}<>` and secret-like strings;
  `EXPLOIT_CHECK` filters exploit-style "try today" checks.
- Links, dates, versions, licenses and star counts are inserted by the program from verified data,
  never taken from the model. `safe()` escapes HTML and Liquid braces before text reaches Jekyll.
- README/release text sent to the model is trimmed by `excerpts()`, which strips HTML comments and
  credential-like lines. The `--sources-only` output also drops raw README text.

When changing the prompt's JSON shape or limits, update `validate()` and the limits in `PROMPT` together
(several validator limits are looser than the ones stated in the prompt, leaving the model some slack).

## Issue versioning and file layout

Dates are always the Europe/Kyiv calendar day of the run (`--as-of` is a UTC timestamp).

- `docs/_posts/YYYY-MM-DD-radar.md` + `evidence/YYYY-MM-DD.json`: latest version for the day; served at
  `/issues/YYYY-MM-DD/` via the `_config.yml` permalink.
- `docs/versions/YYYY-MM-DD/vN.md` + `evidence/YYYY-MM-DD/vN.json`: every version; snapshot front matter
  adds `layout: issue` and `permalink: /issues/YYYY-MM-DD/vN/`. Both carry `issue_day`/`issue_version`,
  which the Liquid templates (`_layouts/issue.html`, `_includes/issue-version-links.html`) use to list
  versions via `site.pages | where: 'issue_day', ...`.
- `prepare_revision()` is pure (takes a path set and a reader) and is what the tests cover. It migrates a
  pre-versioning day to `v1` on first republish, refuses incomplete archives, and is idempotent per
  `workflow_run_id` so a retried job reuses its version.
- `publish()` writes all files in one `createCommitOnBranch` mutation with `expectedHeadOid`
  (compare-and-swap against `main`, 3 attempts).
- `docs/_posts`, `docs/versions` and `evidence/` are generated by CI; don't hand-edit them unless fixing
  data on purpose. CI commit headline: `docs: publish GitHub Radar for <day> v<N>`.

## Conventions

- When the runtime flow changes, update `docs/diagrams/daily-publishing-flow.md` (Mermaid; linked from
  the README).
- Keep the README's `radar.toml` section in sync with `config.py` semantics.
- Entry points catch `RuntimeError`/`OSError`/`TypeError`/`ValueError` and exit 1 with a short
  message; errors must not echo tokens or API payloads.
- GitHub Actions are pinned to commit SHAs; uv is pinned in the workflow (`setup-uv` `version`).
