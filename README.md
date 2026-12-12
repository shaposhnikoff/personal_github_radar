# GitHub Radar

[Читать выпуски GitHub Radar](https://github-radar.shaposhnikoff.dev/)

Ежедневная сводка о DevOps, платформенной инженерии и AI Infrastructure. Даты выпусков указаны по часовому поясу Europe/Kyiv.

- `docs/_posts/YYYY-MM-DD-radar.md` и `evidence/YYYY-MM-DD.json` содержат последнюю версию за дату.
- `docs/versions/YYYY-MM-DD/vN.md` и `evidence/YYYY-MM-DD/vN.json` хранят статью и источники каждой версии.

GitHub Actions собирает сайт из `main:/docs` и публикует его на GitHub Pages. Главная страница автоматически включает новую статью по дате. Статья и её данные добавляются одним коммитом.

## Ежедневный запуск

Workflow **Publish GitHub Radar** работает в GitHub Actions в 08:00 по `Europe/Kyiv`.
Сборщик проверяет GitHub Trending, результаты GitHub Search, README и релизы.
DeepSeek `deepseek-flash` получает проверенные открытые данные и подготавливает текст.
Ключ берётся из секрета GitHub Actions `DEEPSEEK_API_KEY`.

Кнопка **Run workflow** на ветке `main` запускает тот же цикл.
Каждый новый запуск сохраняет следующую версию дня и публикует сайт.
Адрес `/issues/YYYY-MM-DD/` показывает последнюю версию, а `/issues/YYYY-MM-DD/vN/` открывает выбранную версию.
При первой повторной публикации старый выпуск за эту дату сохраняется как `v1`.
Повтор задания после сбоя использует версию того же запуска.

[Схема ежедневной публикации](docs/diagrams/daily-publishing-flow.md)
