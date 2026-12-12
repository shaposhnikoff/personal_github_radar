# Daily GitHub Radar publishing

```mermaid
flowchart TD
  Start[Schedule, manual run or configuration push] --> Settings[Read topics and sources from radar.toml]
  Settings --> Discover[Verify public GitHub sources]
  Discover --> Draft[Generate and validate the DeepSeek draft]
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
