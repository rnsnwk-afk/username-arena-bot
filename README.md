<p align="center">
  <a id="top"></a>
  <picture>
    <source media="(max-width: 576px) and (prefers-color-scheme: light)" srcset="docs/readme/compact-light.svg">
    <source media="(max-width: 576px)" srcset="docs/readme/compact.svg">
    <source media="(prefers-color-scheme: light)" srcset="docs/readme/cover-light.svg">
    <img src="docs/readme/cover.svg" alt="Username Arena — Турниры юзернеймов" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://t.me/UsernameArena6653bot"><img src="docs/readme/demo-gold.svg" alt="Демо" width="105"></a> &nbsp;
  <a href="#start"><img src="docs/readme/start.svg" alt="Запуск" width="112"></a> &nbsp;
  <a href="https://rnsnwk-afk.github.io/username-arena-bot/"><img src="docs/showcase/site.svg" alt="Обзор" width="115"></a>
</p>

<p align="center"><strong>Турниры юзернеймов в каналах: сетка битв, голосование подписчиков, автопостинг итогов.</strong></p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/username-arena-bot/actions/workflows/tests.yml"><img src="https://github.com/rnsnwk-afk/username-arena-bot/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white" alt="aiogram 3">
  <img src="https://img.shields.io/badge/Telegram_Stars-F5B700?logo=telegram&logoColor=white" alt="Telegram Stars">
  <img src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white" alt="SQLite">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-View_and_Reference-lightgrey" alt="View and Reference License"></a>
</p>

<p align="center">
  <a href="#stats">Статистика</a> · <a href="https://github.com/rnsnwk-afk/username-arena-bot/discussions">Обсуждения</a> · <a href="https://github.com/rnsnwk-afk/username-arena-bot/releases">Релизы</a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/username-arena-bot/#flow"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/demo-light.svg"><img src="docs/showcase/demo.svg" alt="Участники → Голосование → Победитель" width="100%"></picture></a>
</p>

<p align="center"><b>Попробовать:</b> <a href="https://t.me/UsernameArena6653bot">@UsernameArena6653bot</a>. Подключи свой тестовый канал и создай турнир: бот сам опубликует сетку и голосования.</p>

## <a><img src="docs/readme/cup.svg" width="35" alt="" align="absmiddle"></a>Как выглядит

<p align="center"><img src="docs/chat.png" width="380" alt="чат с ботом"></p>

## <a><img src="docs/readme/cup.svg" width="35" alt="" align="absmiddle"></a>Описание

Бот проводит турниры на выбывание между юзернеймами прямо в канале: участники встречаются парами, подписчики голосуют инлайн-кнопками, победители проходят дальше до финала, а бот объявляет чемпиона и награду.

**Стек:** Python 3.11+, aiogram 3, aiosqlite, asyncio.

## <a><img src="docs/readme/star.svg" width="35" alt="" align="absmiddle"></a>Возможности

- **Подключение канала в один шаг.** Достаточно добавить бота админом. Бот ловит `my_chat_member`, проверяет права на публикацию и редактирование и записывает, кто его добавил: этот человек становится владельцем канала.
- **Мастер создания турнира:** канал → название → награда → длительность этапа (5 мин … 1 сутки или вручную).
- **Саморегистрация участников:** сразу после создания бот публикует в канале пост с кнопкой «✋ Участвовать», а организатор получает ссылку `t.me/<bot>?start=join_<id>`, которую можно кидать куда угодно. Участник жмёт её, и бот записывает его с его юзернеймом. Без юзернейма или подписки на канал записаться нельзя, второй раз тоже. Счётчик участников в посте обновляется сам.
- **Несколько этапов:** случайная сетка в первом раунде, дальше бот держит порядок сетки. При нечётном числе участников один проходит без боя. Этапы называются «Этап N → Четвертьфинал → Полуфинал → Финал».
- **Голосование инлайн-кнопками** `@alpha · 12 | @beta · 9` с защитой от накрутки (см. ниже). Ничья решается жребием, и это видно в итоговом посте.
- **Награда:** финальный пост в канале, личное поздравление победителю (если он регистрировался через бота) и уведомление организатору.
- **Таймер этапов** переживает рестарт: дедлайны хранятся в БД.

## <a><img src="docs/readme/post.svg" width="35" alt="" align="absmiddle"></a>Дизайн

- **Премиум-эмодзи в канале.** Telegram молча вырезает custom emoji из постов, которые бот публикует в канале (в личке они работают). Поэтому пост публикуется в два шага: бот ставит пост с кнопками, а *стилист* (Premium-аккаунт, админ канала с правом редактирования, `STYLER_SESSION`) сразу переписывает текст того же поста с эмодзи через MTProto. `reply_markup` при этом не отправляется, так что кнопки бота остаются. Если бот снова правит текст (итоги, счётчик регистрации), стилист повторяет правку. Свой HTML→entities парсер понимает `<tg-emoji>` и `<blockquote expandable>`. Если стилист не админ канала, бот подскажет это при подключении канала. Минус способа: под постами Telegram показывает пометку «изменено».
- **Анимированные премиум-эмодзи** (`<tg-emoji>`) во всех сообщениях, 40+ иконок. ID подобраны через `messages.searchCustomEmoji` по совпадению символа. Любую иконку можно заменить через `PREMIUM_EMOJI_JSON`.
- **Кнопки с премиум-иконками и цветом** (`icon_custom_emoji_id` + `style`): зелёные для действий, синие для навигации, красные для отмены. В битве синий угол против красного, счётчик голосов прямо на кнопке.
- **HTML-вёрстка:** заголовки капсом, факты собраны в `<blockquote>`, длинные списки свёрнуты в `<blockquote expandable>`, ссылка-приглашение в `<code>` (копируется в одно касание). Итог битвы показан полосами `▰▰▰▰▰▰▱▱▱▱` с процентами, проигравший зачёркнут. Всё, что вводят пользователи, экранируется.
- **Откат без ошибок:** если Telegram отклонит премиум-эмодзи, `PremiumFallbackMiddleware` переотправит запрос с обычными эмодзи и переключит бота на них. Пользователь ошибку не увидит.
- `python -m tests.preview <chat_id>` отправляет в чат все 18 шаблонов. Так удобно смотреть вёрстку, а Telegram заодно проверяет HTML.

## <a><img src="docs/readme/shield.svg" width="35" alt="" align="absmiddle"></a>Антинакрутка

| Правило | Как работает |
|---|---|
| Голос только после `/start` | Кто не запускал бота или заблокировал его, при нажатии кнопки попадает в бота по ссылке `?start=vote_<битва>_<сторона>` (через `answerCallbackQuery(url=…)`). Голос засчитывается сразу после START, бот присылает «🗳 Голос засчитан» и кнопку «Вернуться к битве» |
| Только подписчики | `getChatMember` при каждом голосе. Если API не ответил, голос не принимается, но и ничего не удаляется |
| Отписался — голос снят | Бот слушает `chat_member` канала: при отписке голоса в открытых битвах удаляются, счётчик на кнопке обновляется сразу |
| Заблокировал бота — голос снят | `my_chat_member` в личке. Чтобы снова голосовать, нужно заново нажать `/start` |
| Финальная перепроверка | Перед подсчётом все голоса битвы проверяются ещё раз (до 8 параллельных запросов). Это ловит отписки, пропущенные, пока бот был офлайн |
| Один голос, без переголосования | Первичный ключ `(match_id, user_id)`, `INSERT OR IGNORE` |
| Антиспам кнопок | `VOTE_COOLDOWN` между нажатиями одного пользователя |
| Стаж подписки (опция) | `MIN_SUB_MINUTES`: подписавшиеся у бота на глазах голосуют только через N минут |
| Прозрачность | В итоге битвы показано «🛡 снято N голосов», в логах записан каждый голос и каждое снятие |

## <a><img src="docs/readme/shield.svg" width="35" alt="" align="absmiddle"></a>Надёжность

| Проблема | Решение |
|---|---|
| Гонка таймера и кнопки «Завершить этап» | `asyncio.Lock` на турнир + атомарный `UPDATE … WHERE status='open'` (повторное закрытие ничего не делает) |
| Двойной голос / двойная регистрация | `INSERT OR IGNORE` по первичному ключу, без схемы «прочитал → записал» |
| Flood control при сотне голосов | Правки клавиатуры склеиваются (debounce 1.5 с) в одно `edit_message_reply_markup`; посты в канал идут с паузой 1.1 с |
| Ошибки Telegram API | `tg_call`: ретрай по `RetryAfter`, игнор «message is not modified», остальное в лог; организатор получает уведомление, если битву не удалось опубликовать |
| Падение посреди подведения итогов | Победители матчей записываются сразу, повторное «Завершить этап» доводит этап до конца |
| Случайная отмена | Отмена турнира только через подтверждение |

<a id="start"></a>

## <a><img src="docs/readme/terminal.svg" width="35" alt="" align="absmiddle"></a>Запуск

```bash
pip install -r requirements.txt
cp .env.example .env   # вписать BOT_TOKEN
python -m bot.main
```

## <a><img src="docs/readme/check.svg" width="35" alt="" align="absmiddle"></a>Тесты

```bash
python -m unittest -v tests.test_bracket      # логика сетки, без сети
# e2e на двух аккаунтах (локально): BOT_USERNAME=<bot> TEST_CHANNEL=<id> ./run_e2e.sh
# e2e через реальные аккаунты (бот должен быть запущен):
ADMIN_SESSION=admin.session VOTER_SESSION=voter.session API_ID=... API_HASH=... \
BOT_USERNAME=YourBot python -m tests.e2e_telethon
```

## <a><img src="docs/readme/folder.svg" width="35" alt="" align="absmiddle"></a>Структура

```
bot/
├── main.py              # Bot, Dispatcher, таймер этапов
├── config.py            # .env
├── db.py                # схема SQLite и атомарные запросы
├── texts.py             # все тексты (RU)
├── keyboards.py         # инлайн-клавиатуры (иконки + цвета)
├── ui.py                # премиум-эмодзи, кнопки, fallback-middleware
├── handlers/
│   ├── channel.py       # автоподключение канала
│   ├── user.py          # /start, регистрация по ссылке, голосование
│   └── admin.py         # мастер создания и карточка турнира
└── services/
    ├── bracket.py       # чистая логика сетки (юнит-тесты)
    ├── tournament.py    # движок: этапы, голоса, антинакрутка, финал
    ├── styler.py        # премиум-эмодзи в постах канала через Premium-аккаунт
    └── tg.py            # безопасные вызовы Telegram API
```

---

<p align="center">
  <a href="https://t.me/cunemu"><img src="docs/readme/dm-gold.svg" alt="Написать в Telegram" width="222"></a>
</p>

<p align="center">
  <img src="docs/showcase/line.svg" alt="" width="100%">
</p>

<a id="stats"></a>

<details>
<summary><strong>Статистика проекта · языки, коммиты и календарь</strong></summary>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/username-arena-bot/stargazers"><img src="https://img.shields.io/github/stars/rnsnwk-afk/username-arena-bot?style=flat&amp;label=%D0%B7%D0%B2%D1%91%D0%B7%D0%B4%D1%8B&amp;labelColor=202E3D&amp;color=ffcc65" alt="Звёзды GitHub"></a>
  <a href="https://github.com/rnsnwk-afk/username-arena-bot/forks"><img src="https://img.shields.io/github/forks/rnsnwk-afk/username-arena-bot?style=flat&amp;label=%D1%84%D0%BE%D1%80%D0%BA%D0%B8&amp;labelColor=202E3D&amp;color=ffcc65" alt="Форки GitHub"></a>
  <a href="https://github.com/rnsnwk-afk/username-arena-bot/commits/main/"><img src="https://img.shields.io/github/last-commit/rnsnwk-afk/username-arena-bot/main?style=flat&amp;label=%D0%BA%D0%BE%D0%BC%D0%BC%D0%B8%D1%82&amp;labelColor=202E3D&amp;color=ffcc65" alt="Последнее изменение в main"></a>
  <a href="https://github.com/rnsnwk-afk/username-arena-bot/tree/main"><img src="https://img.shields.io/github/repo-size/rnsnwk-afk/username-arena-bot?style=flat&amp;label=%D1%80%D0%B0%D0%B7%D0%BC%D0%B5%D1%80&amp;labelColor=202E3D&amp;color=ffcc65" alt="Размер репозитория"></a>
  <a href="https://github.com/rnsnwk-afk/username-arena-bot/releases"><img src="https://img.shields.io/github/downloads/rnsnwk-afk/username-arena-bot/total?style=flat&amp;label=%D0%B7%D0%B0%D0%B3%D1%80%D1%83%D0%B7%D0%BA%D0%B8&amp;labelColor=202E3D&amp;color=ffcc65" alt="Загрузки вложений релизов"></a>
  <a href="https://github.com/rnsnwk-afk/username-arena-bot/actions"><img src="https://github.com/rnsnwk-afk/username-arena-bot/actions/workflows/pages/pages-build-deployment/badge.svg" alt="Публикация сайта"></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/username-arena-bot/#stats"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/chart-light.svg"><img src="docs/showcase/chart.svg" alt="9 коммитов в main. Языки проекта — Python, Shell" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/username-arena-bot/#stats"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/grid-light.svg"><img src="docs/showcase/grid.svg" alt="Календарь активности. Активных дней — 2, рекорд подряд — 1" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/username-arena-bot/#stats"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/events-light.svg"><img src="docs/showcase/events.svg" alt="Коммиты за последние 30 дней — 9" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/username-arena-bot/tree/main"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/terminal-light.svg"><img src="docs/showcase/terminal.svg" alt="Клонировать username-arena-bot через Git" width="100%"></picture></a>
</p>

Данные на 19 декабря 2026 г. Учтены коммиты в [основной ветке](https://github.com/rnsnwk-afk/username-arena-bot/commits/main/). Доли языков рассчитаны по объёму кода в GitHub Linguist.

<p align="center">
  <a href="https://rnsnwk-afk.github.io/username-arena-bot/#stats">Статистика на сайте</a> · <a href="https://github.com/rnsnwk-afk/username-arena-bot/activity">Активность</a> · <a href="https://github.com/rnsnwk-afk/username-arena-bot/actions">Сборки</a> · <a href="https://github.com/rnsnwk-afk/username-arena-bot/releases">Релизы</a>
</p>

</details>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/rnsnwk-afk/"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/chase-light.svg"><img src="docs/showcase/chase.svg" alt="Все проекты severom" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/username-arena-bot/discussions"><img src="docs/showcase/discuss.svg" alt="Обсудить" width="133"></a> &nbsp; <a href="https://github.com/rnsnwk-afk/username-arena-bot/releases/tag/showcase-2026.12"><img src="docs/showcase/assets.svg" alt="Оформление" width="161"></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/rnsnwk-afk/">Портфолио</a> · <a href="https://github.com/rnsnwk-afk/username-arena-bot/releases">Релизы</a> · <a href="LICENSE">Лицензия</a> · <a href="docs/showcase/README.md">Об оформлении</a>
</p>

<p align="center">
  <a href="#top"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/footer-light.svg"><img src="docs/showcase/footer.svg" alt="Наверх" width="100%"></picture></a>
</p>
