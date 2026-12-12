# Daily GitHub Radar publishing

```mermaid
flowchart TD
  Start[Schedule or manual run] --> Mode{Run mode}
  Mode -->|Pages only| Build[Build GitHub Pages]
  Mode -->|Publish| Existing{Both archive files exist}
  Existing -->|Yes| Build
  Existing -->|No| Discover[Verify public GitHub sources]
  Mode -->|Preview| Discover
  Discover --> Draft[Generate and validate the DeepSeek draft]
  Draft --> Artifact[Upload article and evidence]
  Artifact --> Publish{Publish mode}
  Publish -->|No| Review[Preview in GitHub Actions]
  Publish -->|Yes| Save[Check current main and commit the pair]
  Save --> Build
  Build --> Site[Deploy the index and dated articles]
```
