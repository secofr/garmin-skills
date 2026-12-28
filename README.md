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




## Запуск garmin-run-tracks-video


Установи навык в Codex, передав `$skill-installer` [ссылку на папку навыка](https://github.com/secofr/garmin-skills/tree/main/skills/garmin-run-tracks-video). Установщик копирует инструкцию навыка. Для запуска также клонируй репозиторий и открой его корень в Codex.


Нужны Git, Python 3.12, `curl` и FFmpeg с кодировщиком `libx264` в `PATH`. На macOS FFmpeg можно установить командой `brew install ffmpeg`.


```sh
git clone https://github.com/secofr/garmin-skills.git
cd garmin-skills
python3.12 -m venv .venv
.venv/bin/python -m pip install garmin-connect-personal-api-python==1.0.0 fitparse Pillow
mkdir -p fonts
curl -fL "https://raw.githubusercontent.com/google/fonts/main/ofl/ibmplexsans/IBMPlexSans%5Bwdth%2Cwght%5D.ttf" -o fonts/IBMPlexSans-SemiBold.ttf
curl -fL https://raw.githubusercontent.com/google/fonts/main/ofl/ibmplexmono/IBMPlexMono-Bold.ttf -o fonts/IBMPlexMono-Bold.ttf
```


Для выгрузки настрой ключ по [инструкции Garmin Personal API](skills/garmin-data-sync/SKILL.md). Затем укажи свой диапазон дат. Даты в примере условные.


```sh
umask 077
start=2026-01-01
end=2026-01-31
tracks="data/raw/run-tracks-${start}_${end}.json"
.venv/bin/python scripts/sync_run_tracks.py --start-date "$start" --end-date "$end" --output "$tracks"
.venv/bin/python scripts/render_run_tracks_video.py --input "$tracks" --output output/run-tracks.mp4 --finale-year 2027
```


Рендер принимает готовый JSON и работает локально без ключа Garmin. Для проверки без аккаунта можно использовать синтетические данные:


```sh
mkdir -p data/raw
cat > data/raw/demo-tracks.json <<'JSON'
{"startDate":"2026-01-01","endDate":"2026-01-01","activities":[{"distanceM":2400,"route":[{"lat":0,"lon":0},{"lat":0.01,"lon":0},{"lat":0.01,"lon":0.01},{"lat":0,"lon":0}]}]}
JSON
.venv/bin/python scripts/render_run_tracks_video.py --input data/raw/demo-tracks.json --output output/demo-tracks.mp4 --finale-year 2027
```


Ключ, кэш токена, GPS-выгрузки и готовые ролики храни локально. Каталоги `data/` и `output/` исключены из Git.



## Пресет «Год одной линией»

Светящаяся точка соединяет забеги в хронологическом порядке, камера движется между маршрутами в 3D-перспективе, а цвет линии отражает темп из FIT. Финал собирает треки в цифры года. Подробнее в [инструкции пресета](skills/garmin-run-tracks-video/references/year-one-line.md).

После установки зависимостей и шрифтов из предыдущего раздела выгрузи нужный период. Сохрани свою оригинальную 30-секундную музыку как `music.wav` в папке `data/`. FFmpeg и ffprobe должны быть доступны в `PATH`.

```sh
umask 077
start=2025-01-01
end=2025-12-31
period="${start}_${end}"
.venv/bin/python -m pip install numpy
.venv/bin/python scripts/sync_run_tracks.py --start-date "$start" --end-date "$end"
mkdir -p output
.venv/bin/python scripts/render_year_one_line.py \
  "data/raw/run-tracks-${period}.json" \
  "data/raw/run-fit-${period}" \
  data/music.wav \
  output/year-one-line.mp4
```

### Пример «Год одной линией»

[Смотреть в Instagram Reels](https://www.instagram.com/vadim.y.malinovskii/reel/Dhf5-huBMR4/) · [Смотреть в Threads](https://www.threads.com/@vadim.y.malinovskii/post/Dhf54NTDKBV)

[![Финальный кадр «Год одной линией» с цифрами 2026](garmin-year-one-line-2026-preview.jpg)](https://www.instagram.com/vadim.y.malinovskii/reel/Dhf5-huBMR4/)

## Платная версия Garmin Run Tracks Video

[Garmin Run Tracks Video на Agensi — $19, разовая покупка](https://www.agensi.io/skills/garmin-run-tracks-video). В комплекте установщик с отдельным окружением Python, проверка зависимостей, синтетическое демо без аккаунта Garmin и три пресета оформления: Ledger, Ice и Trail.
