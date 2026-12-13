# GitHub Radar

[Читать выпуски GitHub Radar](https://github-radar.shaposhnikoff.dev/)

Ежедневная сводка о DevOps, платформенной инженерии и AI Infrastructure. Даты выпусков указаны по часовому поясу Europe/Kyiv.

- `docs/_posts/YYYY-MM-DD-radar.md` и `evidence/YYYY-MM-DD.json` содержат последнюю версию за дату.
- `docs/versions/YYYY-MM-DD/vN.md` и `evidence/YYYY-MM-DD/vN.json` хранят статью и источники каждой версии.

GitHub Actions собирает сайт из `main:/docs` и публикует его на GitHub Pages. Главная страница автоматически включает новую статью по дате. Статья и её данные добавляются одним коммитом.

## Ежедневный запуск

Workflow **Publish GitHub Radar** работает в GitHub Actions в 08:00 по `Europe/Kyiv`.
Сборщик проверяет GitHub Trending, результаты GitHub Search, топики GitHub, README и релизы.
DeepSeek `deepseek-flash` получает проверенные открытые данные и подготавливает текст.
Ключ берётся из секрета GitHub Actions `DEEPSEEK_API_KEY`.

Кнопка **Run workflow** на ветке `main` запускает тот же цикл.
Каждый новый запуск сохраняет следующую версию дня и публикует сайт.
Адрес `/issues/YYYY-MM-DD/` показывает последнюю версию, а `/issues/YYYY-MM-DD/vN/` открывает выбранную версию.
При первой повторной публикации старый выпуск за эту дату сохраняется как `v1`.
Повтор задания после сбоя использует версию того же запуска.

## Настройка поиска

Темы и источники задаются в [radar.toml](radar.toml) в корне репозитория.
Изменение файла в ветке `main` запускает новую сборку.

- `trending.daily` и `trending.weekly` задают языки на соответствующих страницах GitHub Trending. `all` означает общую подборку.
- Каждый блок `[[topics]]` задаёт имя темы, запросы `queries` и репозитории `repositories` в формате `owner/repo`. Репозитории из всех блоков проверяются в каждом выпуске.
- `always_search = true` добавляет поисковые запросы темы к каждому выпуску. Остальные темы участвуют в ротации фокуса.
- `search.min_stars` и `search.results_per_query` управляют отбором кандидатов GitHub Search. Например, `stars:>=3` в отдельном запросе задаёт свой порог для него.
- `github_topics.names` задаёт топики GitHub, например [awesome](https://github.com/topics/awesome) и [python](https://github.com/topics/python). В каждом выпуске проверяются `github_topics.results_per_topic` самых популярных репозиториев топика, созданных за последние 7 дней, с порогом `search.min_stars`. Такой репозиторий получает сигнал «Новый проект в топике», пример в README для него не требуется.

Для ESP32 уже настроен ежедневный поиск по ESP-IDF, ESPHome, Matter и GNSS/GPS.
В статью попадают проекты со свежим подтверждённым сигналом и понятным сценарием применения.

[Схема ежедневной публикации](docs/diagrams/daily-publishing-flow.md)
