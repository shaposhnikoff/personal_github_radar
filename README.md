# GitHub Radar

[Читать выпуски на GitHub Pages](https://shaposhnikoff.github.io/personal_github_radar/)

Ежедневная сводка о DevOps, платформенной инженерии и AI Infrastructure. Даты выпусков указаны по часовому поясу Europe/Kyiv.

- `docs/_posts/YYYY-MM-DD-radar.md` — статья дня. В YAML-заголовке укажите `title` в формате `GitHub Radar • ДД.ММ.ГГГГ`, `date` в формате `YYYY-MM-DD` и `description` с главными темами в одной строке. Заголовок статьи выводится из `title`.
- `evidence/YYYY-MM-DD.json` — проверенные сигналы и ссылки на открытые источники. У архивных выпусков данные восстановлены из текста опубликованной сводки.

GitHub Actions собирает сайт из `main:/docs` и публикует его на GitHub Pages. Главная страница автоматически включает новую статью по дате. Статья и её данные добавляются одним коммитом.

## Ежедневный запуск

Workflow **Publish GitHub Radar** работает в GitHub Actions в 08:00 по `Europe/Kyiv`.
Сборщик проверяет GitHub Trending, результаты GitHub Search, README и релизы.
DeepSeek `deepseek-flash` получает проверенные открытые данные и подготавливает текст.
Ключ берётся из секрета GitHub Actions `DEEPSEEK_API_KEY`.

- **preview** собирает выпуск и прикладывает статью и JSON к запуску в Actions.
- **publish** сохраняет сегодняшний выпуск и публикует сайт. Если оба файла за эту дату уже есть, workflow публикует существующую статью.
- **pages** пересобирает сайт из сохранённых статей.

[Схема ежедневной публикации](docs/diagrams/daily-publishing-flow.md)
