# Daily GitHub Radar publishing

```mermaid
flowchart TD
  Start[Schedule, manual run or configuration push] --> Settings[Read topics and sources from radar.toml]
  Settings --> Trending[GitHub Trending pages]
  Settings --> Search[GitHub Search queries of the focus and daily topics]
  Settings --> GitHubTopics[GitHub topics: most-starred repositories created in 7 days]
  Settings --> Watch[Watched repositories]
  Trending --> Verify
  Search --> Verify
  GitHubTopics --> Verify
  Watch --> Verify
  Verify[Verify metadata, README and a dated signal] --> Signal{Signal found}
  Signal -->|Release, trend, new project or new topic repository| Draft[Generate and validate the DeepSeek draft]
  Signal -->|None| Skip[Drop the candidate]
  Draft --> Artifact[Upload article and evidence]
  Artifact --> Saved{This run already has a version}
  Saved -->|Yes| Build[Build GitHub Pages from main]
  Saved -->|No| Legacy{Existing article predates versions}
  Legacy -->|Yes| Preserve[Archive original article and data as v1]
  Legacy -->|No| Save[Commit next version and update the daily page]
  Preserve --> Save
  Save --> Build
  Build --> Site[Deploy the index, daily pages and all published versions]
  Site --> Index[Show each date and its version links]
  Index -->|Date| Latest[Open the latest version for the date]
  Index -->|Version link| Revision[Open the selected version]
```
