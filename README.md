# Навыки Garmin для Codex

Инструкции рассчитаны на проект Garmin и используют его локальные скрипты, оформление и настроенное подключение. Для примеров ниже открой проект в Codex и вызови нужный навык.

| Навык | Что делает | Пример запроса |
|---|---|---|
| `garmin-data-sync` | Получает и проверяет активности и показатели Garmin за заданный период. | «Используй $garmin-data-sync, чтобы проверить беговые активности с 1 по 7 декабря 2026 года». |
| `garmin-daily-instagram-carousel` | Готовит ежедневную карусель о тренировке или восстановлении для Instagram и Threads. | «Используй $garmin-daily-instagram-carousel и подготовь черновик карусели по сегодняшней тренировке». |
| `garmin-dashboard-site` | Обновляет Garmin-дашборды по проверенным данным часов. | «Используй $garmin-dashboard-site и собери локальное превью обновлённого дашборда». |
| `garmin-race-stories` | Собирает историю забега и адаптации для Instagram и Telegram. | «Используй $garmin-race-stories и подготовь черновики истории моего последнего забега на 10 км». |
| `garmin-run-tracks-video` | Создаёт вертикальный MP4 с прорисовкой GPS-треков, накопительными счётчиками и финалом с искрами. | «Используй $garmin-run-tracks-video и собери ролик за 23 августа — 23 декабря 2026 года с финалом 2027». |
| `race-calendar-2027-site` | Поддерживает календарь забегов 2027 года и проверяет карточки и фильтры. | «Используй $race-calendar-2027-site и проверь фильтры календаря 2027 года в локальном превью». |


## Файлы навыков

- [garmin-daily-instagram-carousel](skills/garmin-daily-instagram-carousel/SKILL.md)
- [garmin-dashboard-site](skills/garmin-dashboard-site/SKILL.md)
- [garmin-data-sync](skills/garmin-data-sync/SKILL.md)
- [garmin-race-stories](skills/garmin-race-stories/SKILL.md)
- [garmin-run-tracks-video](skills/garmin-run-tracks-video/SKILL.md)
- [race-calendar-2027-site](skills/race-calendar-2027-site/SKILL.md)

## Установка в Codex

1. Открой проект Garmin в Codex.
2. Для установки одного навыка отправь запрос: «Используй $skill-installer и установи навык из https://github.com/secofr/garmin-skills/tree/main/skills/garmin-run-tracks-video». Для установки всех шести попроси установить из этого репозитория все шесть папок, перечисленных выше.
3. В следующем запросе вызови установленный навык по имени, например `$garmin-run-tracks-video`.

Установщик помещает навыки в `$CODEX_HOME/skills` (по умолчанию `~/.codex/skills`). Для выполнения рабочих процессов понадобятся скрипты и настройки проекта Garmin. Подключение Garmin настраивается локально.


## Пример работы garmin-run-tracks-video

В ролике «Мой беговой 2026» 51 GPS-трек прорисовывается по очереди, а в финале следы складываются в 2027 и рассыпаются на искры.

- [Смотреть в Instagram Reels](https://www.instagram.com/vadim.y.malinovskii/reel/Dha9s1gBVcp/)
- [Смотреть в Threads](https://www.threads.com/@vadim.y.malinovskii/post/Dha9wk5jH7q)


[![Кадр из ролика: беговые треки складываются в 2027](garmin-run-tracks-2027-preview.jpg)](https://www.instagram.com/vadim.y.malinovskii/reel/Dha9s1gBVcp/)
