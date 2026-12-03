# TravelDash · Лабораторная работа № 3

Бэкенд учебного турагентства на Python, Django и PostgreSQL. Интерфейс основан на TravelDash: боковое меню, синие акценты, карточки и фотографии прежних туров. Каталог и цены загружаются из базы.

Для лабораторной № 4: [заливка на GitHub, запуск на хостинге и тестирование](LAB4.md). Ссылки и результаты своего стенда запиши в [заготовку отчёта](LAB4-REPORT.md).

## Как запустить в Windows

Нужен Python 3.10 или новее. Для базы можно использовать Docker Desktop или уже установленный PostgreSQL.

**Быстро с Docker Desktop:** распакуй архив, запусти Docker Desktop, открой папку `traveldash-django` и запусти `start.cmd`. Скрипт подготовит окружение, поднимет PostgreSQL при необходимости, применит миграции, добавит шесть туров и запустит Django. Открой [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Окно скрипта оставь открытым.

**Вручную в PowerShell** из папки с `manage.py`:

```powershell
Copy-Item .env.example .env
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d --wait db
.\.venv\Scripts\python.exe manage.py check_db
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

Если `.env` уже есть, не выполняй первую команду. Для Python без команды `py` используй `python -m venv .venv`. Linux/macOS: `cp .env.example .env`, `python3 -m venv .venv`, вместо `.\.venv\Scripts\python.exe` — `.venv/bin/python`.

**Без Docker:** в pgAdmin или `psql` подключись к установленному PostgreSQL под администратором и выполни:

```sql
CREATE ROLE traveldash WITH LOGIN PASSWORD 'traveldash_local';
CREATE DATABASE traveldash OWNER traveldash;
```

Открой `.env` и укажи фактические параметры базы, обычно `POSTGRES_PORT=5432`. Пропусти `docker compose up`, остальные команды те же. `check_db` выводит название и версию PostgreSQL, а при ошибке — какие параметры проверить. Также есть `GET /api/health`: при недоступной БД он возвращает 503. SQLite не используется.

Создай администратора в отдельном терминале:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Затем войди на [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/) с созданными почтой и паролем. Обычный аккаунт создаётся через «Регистрация» на сайте. Чтобы остановить Django, нажми Ctrl+C; чтобы остановить контейнер PostgreSQL с сохранением данных, выполни `docker compose stop db`.

## Что показать на защите

1. На главной переключи три слайда. Введи «Босфор» в поиск — результат будет найден по описанию. Открой карточку и добавь тур в корзину.
2. Зарегистрируйся с тестовой почтой. На форме есть отдельное согласие; политика открывается в новой вкладке и скачивается как HTML. При ошибке поля Django вернёт сообщение, которое покажет форма.
3. Войди. В кабинете видны последний вход и действия, в истории сессии — поиск и просмотренный тур. Измени имя или почту, отправь обращение с оценкой. Смени пароль с проверкой текущего.
4. Открой корзину: выбранный до входа тур уже привязан к аккаунту. Измени число туристов, оформи учебный заказ и проверь историю заказов и журнал в кабинете.
5. В админке добавь или отредактируй тур, отсортируй список по цене, измени статус обращения. Новый статус будет виден пользователю в кабинете.

## Структура и хранение данных

| Таблицы PostgreSQL | Назначение |
| --- | --- |
| `products`, `categories`, `manufacturers` | Туры с ценой, описанием, обложкой, доступностью и метаданными; ссылки на категорию и туроператора |
| `product_properties`, `product_images` | Свойства и галерея тура; удаляются при удалении тура через Django |
| `users`, `feedback` | Пользователи и отзывы/обращения; почта уникальна без учёта регистра, оценка от 1 до 5 |
| `django_session`, `user_actions` | Сессии Django в PostgreSQL и постоянный журнал действий пользователя |
| `cart_items`, `orders`, `order_items` | Корзина аккаунта и история заказов; название и цена хранятся на момент заказа |

- `travel_project/settings.py` — настройки базы из `.env`, серверных сессий и Argon2. В SQL столбец называется `password_hash`, а Django обращается к нему через поле `password`. При входе Django обновляет `last_login`.
- `agency/models.py`, `agency/migrations/` — модели, внешние ключи и ограничения. `agency/forms.py` — серверные проверки. HTML и JavaScript проверяют поля до отправки.
- `agency/views.py`, `agency/urls.py` — обработка форм, поиск, кабинет и JSON API. Кабинет защищён `login_required`; защищённые API возвращают 401 без сессии. Изменяющие запросы требуют CSRF-токен.
- `agency/admin.py` — добавление, редактирование, удаление и сортировка туров, управление пользователями и модерация обращений.
- `agency/templates/`, `agency/static/` — страницы, стили и `fetch`. Корзина гостя находится в сессии, корзина вошедшего пользователя — в БД. `localStorage` содержит копию номеров туров и количеств для браузера; после входа сервер объединяет гостевую корзину с корзиной аккаунта.

## Маршруты API

Изменяющие запросы отправляются в JSON. Браузер передаёт cookie сессии и заголовок `X-CSRFToken` из страницы.

| Метод и путь | Действие |
| --- | --- |
| `POST /api/register` | `name`, `email`, `password`, `confirm_password`, `consent` |
| `POST /api/login`, `POST /api/logout` | Вход по `email`, `password` и выход |
| `GET /api/profile`, `PUT /api/profile` | Прочитать профиль или обновить `name`, `email` |
| `POST /api/password` | `old_password`, `new_password1`, `new_password2` |
| `GET /api/feedback`, `POST /api/feedback` | Свои обращения или новое: `subject`, `message`, необязательный `rating` |
| `GET /api/search?q=...` | Поиск по названию и описанию доступных туров |
| `GET /api/actions`, `GET /api/session` | Долгосрочный журнал и краткосрочная история в сессии |
| `GET /api/cart`, `POST /api/cart`, `PUT /api/cart` | Посмотреть корзину, добавить места или установить количество; `product_id`, `quantity` |
| `POST /api/cart/restore` | Восстановить гостевую корзину из браузера при отсутствии корзины в сессии |
| `GET /api/orders`, `POST /api/orders` | История или оформление заказа из текущей корзины |

Для повторной проверки: `python manage.py check`, `python manage.py check_db`, `python manage.py test` (Django создаёт отдельную тестовую БД, для этого роли нужно право `CREATEDB`; у роли из Docker Compose оно есть).

Ссылки: [настройка PostgreSQL в Django](https://docs.djangoproject.com/en/5.2/ref/databases/#postgresql-notes), [аутентификация](https://docs.djangoproject.com/en/5.2/topics/auth/default/), [сессии](https://docs.djangoproject.com/en/5.2/topics/http/sessions/). Использованы фотографии и шрифт Inter из прежней вёрстки TravelDash, а также [фотография Каппадокии — Igor Sporynin, Unsplash](https://unsplash.com/photos/a-bunch-of-hot-air-balloons-flying-in-the-sky--L9fzXH_nrg). Лицензия шрифта включена в архив.
