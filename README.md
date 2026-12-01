# SupplierAI

MVP поиска оптовых продуктовых магазинов Москвы по официальному **2GIS Places API v3.0**. React + Mantine, FastAPI + httpx.AsyncClient; стек и существующий Docker Compose сохранены. Нет LLM, импорта прайсов, скрейпинга или фиктивных организаций.

## Реализовано

- `GET /api/v1/suppliers/search?category=meat&city=Москва`: `meat`, `dairy`, `produce`, `grocery`; другой город отклоняется до обращения к источнику.
- Поиск оптовых/мелкооптовых продуктовых точек, продуктовых баз и гипермаркетов — кандидатов для закупки. Гипермаркет не считается автоматически оптовым: условия нужно уточнять.
- Карточки с адресом, исходными рубриками, подтверждаемым типом торговли, доступными телефоном/сайтом, ссылкой «Открыть в 2ГИС» и объяснением соответствия.
- Сохранён дизайн и форма; добавлены состояния загрузки, отсутствия результатов и ошибок, сортировка по соответствию.
- Поиск не читает и не записывает каталог в БД. В PostgreSQL отдельно хранятся пользовательские условия и заметки в `supplier_notes` (миграция `0002`).
- Автотесты используют mock HTTP; реальный smoke check запускается отдельно и расходует квоту ключа.

## Условия сотрудничества и заметки

В карточке магазина раскрывается блок «Условия сотрудничества». Данные загружаются только при первом открытии блока. Кнопка «Редактировать» открывает шесть полей; «Сохранить» обновляет карточку, «Отмена» отменяет несохранённый ввод. При ошибке сохранения введённый текст остаётся в форме. После обновления страницы снова выполните поиск и раскройте ту же организацию — условия будут загружены из PostgreSQL.

API:

- `GET /api/v1/suppliers/{supplier_id}/notes` — сохранённая запись или структура с null-полями; GET не создаёт строку.
- `PUT /api/v1/suppliers/{supplier_id}/notes` — атомарное создание/обновление по ID филиала 2ГИС. PUT заменяет все шесть пользовательских полей: пропущенное поле, пустая строка и null очищают значение.

Поля и лимиты: `minimum_order` — 500, `approximate_price` — 500, `certificates` — 2000, `delivery_terms` — 2000, `service_region` — 500, `comment` — 5000 символов. Все необязательны. Лишние поля (название, адрес и другие сведения каталога), нестроковые значения и превышение лимитов отклоняются с 422. Ошибки БД возвращают 503 без текста заметок или SQL.

Миграция `0002_supplier_notes.py` создаёт только `supplier_notes`: UUID, уникальный строковый `supplier_id`, шесть nullable текстовых полей и UTC timestamps `created_at`/`updated_at`. Название, адрес, рубрики и другие данные каталога 2ГИС не копируются. Существующий Docker startup применяет миграцию командой `alembic upgrade head`.

**Это однопользовательский MVP без авторизации:** записи общие для всех, кто имеет доступ к приложению; последнее сохранение заменяет предыдущие значения. Условия и заметки внесены пользователем, не предоставлены и не проверены 2ГИС. Они не влияют на поиск и скоринг.

Тесты заметок с БД используют отдельную мигрированную PostgreSQL через `TEST_DATABASE_URL`. CRUD-тесты откатываются транзакцией; проверка перезапуска создаёт запись с уникальным тестовым ID и удаляет её после проверки. Перед тестами примените миграции к тестовой БД, передав её URL как `DATABASE_URL`; основную БД для этих тестов использовать не следует. Браузерные автоматические тесты перехватывают HTTP и не расходуют квоту 2ГИС.

Файлы этапа заметок:

- `backend/app/models/supplier_note.py`, `backend/app/models/__init__.py`, `backend/alembic/versions/0002_supplier_notes.py`.
- `backend/app/schemas/supplier_notes.py`, `backend/app/db/supplier_notes.py`, `backend/app/api/supplier_notes.py`, `backend/app/api/router.py`.
- `backend/app/core/errors.py`, `backend/app/main.py` (обработка ошибок БД и CORS PUT).
- `frontend/src/SupplierNotes.tsx`, `frontend/src/SupplierCard.tsx`, `frontend/src/api.ts`, `frontend/src/styles.css`.
- `backend/tests/test_supplier_notes.py`, `frontend/tests/notes.spec.ts`, `README.md`, `AGENTS.md`.

Проверено: 83 backend-теста с отдельной PostgreSQL, 7 браузерных тестов, typecheck, production build и Docker Compose. Живой сценарий на карточке Samra: поиск 2ГИС → сохранение пользовательской заметки → обновление страницы и повторный поиск → чтение заметки; после перезапуска backend запись также сохранилась. Созданная для проверки служебная заметка удалена с проверкой её UUID, текста и времени обновления; пользовательские записи не затронуты.

## Ограничения источника

Endpoint: `https://catalog.api.2gis.com/3.0/items`; фиксированные `city_id=4504222397630173`, `type=branch`, `page=1`, `page_size=10`. Используются `items.rubrics`, `items.full_address_name`, `items.contact_groups`. Контакты требуют дополнительных разрешений ключа и могут отсутствовать даже в успешном ответе.

Начальные фразы: «продукты оптом», «оптовый продуктовый магазин», «продуктовая база». Категория уточняет первые две фразы; последняя — общий поиск базы. Категория запроса не является утверждением об ассортименте. Обычная розничная продуктовая точка не принимается только на основании поисковой фразы: нужны признаки опта/базы в названии/рубриках либо подтверждённая рубрика «Гипермаркеты».

На поиск — **не больше трёх HTTP-запросов**, без пагинации и автоматических повторов 429/5xx. При достаточном числе результатов поиск заканчивается раньше. Если запрос закрытых контактов отклонён с 403, допускается одна попытка текущей фразы без контактов, внутри того же бюджета; второй отказ возвращает ошибку доступа. Последующие запросы процесса не запрашивают отклонённые поля. На процесс допускается один поиск одновременно и один старт за две секунды. HTTP timeout — 8 секунд, общий поиск — до 26 секунд, ответ источника — до 2 МБ.

Текущий ключ при живой проверке разрешил `page_size` только от 1 до 10, хотя общий справочник API описывает максимум 50. Поэтому MVP использует 10: до 30 исходных записей на поиск. Выдача — до 20 уникальных карточек по умолчанию (`SUPPLIER_RESULT_LIMIT`, максимум 30). `total` — число показанных магазинов, не размер каталога Москвы; при ограничениях или частичном результате возвращаются `truncated` и `warnings`.

Ошибки проверяются и по HTTP status, и по `meta.code`: 2ГИС может вернуть HTTP 200 с ошибкой внутри JSON. Обрабатываются отсутствие/отказ ключа, квота 429 с Retry-After, timeout, 5xx и некорректные данные. Только `meta.code=404` с `itemNotFound` означает пустой успешный поиск. При ошибке дополнительного запроса уже полученные карточки могут быть показаны как явно частичная выдача.

Дубли удаляются **только по ID филиала 2ГИС** (`source_id`). Разные ID сохраняются даже при совпадающем названии, бренде, адресе или телефоне. Карточка открывается по `https://2gis.ru/moscow/firm/{id}`.

## Данные и оценка

В ответе остаются `name`, `category` (параметр поиска), `city`, nullable `phone`/`website`/`address`, `source_url`, `relevance_score`, `relevance_reasons`. Добавлены `source_id`, `source_categories` (исходные рубрики), `store_type` (если есть основание) и `category_match`: `rubric`, `name`, `unconfirmed`.

Оценка — соответствие запросу и полнота карточки, **не надёжность, рейтинг компании или наличие товаров**:

- 55 — оптовый формат/база в рубриках; иначе 45 — в названии; иначе 35 — рубрика «Гипермаркеты», оптовые условия неизвестны.
- 30 — категория упоминается в рубриках; иначе 15 — в названии; иначе 0 и явное предупреждение о неподтверждённом ассортименте.
- По 5 — предоставленные API телефон, сайт и адрес. Максимум — 100.

Цена, наличие товаров, доставка, сертификаты и MOQ не выводятся из названия, рубрик или бренда. Совместимые поля `price`, `min_order_quantity`, `certificates`, `delivery` возвращаются как null; интерфейс не выдумывает их. Отсутствие телефона/сайта обозначено «Не предоставлен API 2ГИС», а не как отсутствие контактов у компании.

**Лицензия:** каталог не сохраняется в PostgreSQL, файлах или кэше между запросами. Есть только обработка ответа и отображение текущей выдачи. До добавления хранения, выгрузок или кэширования нужно проверить договор и условия лицензии 2ГИС.

## Настройка ключа

Добавьте в локальный `.env` реальный `2GIS_API_KEY` с доступом к Places API. Ключ не включён в `.env.example`, не передаётся во frontend/VITE и не используется как build argument. Backend хранит его как SecretStr; HTTP-логи httpx/httpcore подавлены, сырые сообщения ошибок источника не пересылаются клиенту.

Не публикуйте `.env`, вывод `docker compose config`, Docker inspect или отладочные дампы окружения — они могут содержать ключ. В Compose используется прямой passthrough `- 2GIS_API_KEY`: `${2GIS_API_KEY}` не поддерживается интерполяцией Compose из-за цифры в начале имени.

Стартовая команда backend запускается через Python, выполняет `alembic upgrade head` и заменяет процесс на Uvicorn. Обёртка `sh -c` не используется: POSIX shell удаляет переменные окружения, начинающиеся с цифры, включая `2GIS_API_KEY`.

## Запуск через Docker

Нужны Docker Engine / Docker Desktop и Docker Compose v2.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build
```

В `.env` задайте пароль БД. Пример предназначен только для локальной разработки, реальных секретов в репозитории нет. В пароле для connection URL используйте URL-safe символы; специальные символы требуют percent-encoding в URL. Compose формирует URL внутри сети с хостом `postgres`; корневой `DATABASE_URL` предназначен для локального запуска Python. Данные не удаляются командой `docker compose down`; `down -v` удалит volume и все данные БД.

- Интерфейс: http://localhost:5173
- Backend health: http://localhost:8000/api/v1/health
- API docs: http://localhost:8000/docs

`health` проверяет только доступность процесса, а не соединение с БД и не готовность поиска. При старте Compose backend ожидает healthy PostgreSQL и успешную миграцию. Ошибка проверки backend в UI не заменяется фиктивными результатами.

```powershell
docker compose exec backend alembic current
docker compose exec backend alembic upgrade head
docker compose exec backend alembic revision --autogenerate -m "describe schema change"
```

Для разработки миграций используйте локальный backend: файлы, созданные внутри контейнера, не синхронизируются с хостом. Проверяйте autogenerated миграции вручную до применения. Модели должны быть импортированы из `app/models/__init__.py` для autogenerate.

## Локальная разработка

Нужны Python 3.11+ и Node.js 22.12+ с npm. Команды ниже для PowerShell из корня проекта.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d postgres
py -m venv backend/.venv
backend/.venv/Scripts/Activate.ps1
python -m pip install -e './backend[test]'
# Settings читает .env относительно текущей директории.
alembic -c backend/alembic.ini upgrade head
uvicorn app.main:create_app --factory --reload --no-access-log
```

В отдельном терминале:

```powershell
cd frontend
npm ci
npm run dev
```

Vite проксирует `/api` на `127.0.0.1:8000`. `VITE_API_BASE_URL` по умолчанию `/api/v1`; это публичная настройка времени сборки, не место для секретов. При изменении frontend-порта обновите CORS_ORIGINS (JSON-массив строк). По умолчанию credentials в CORS отключены.

## Проверки

```powershell
# Активируйте backend/.venv, затем из корня:
python -m pytest -c backend/pyproject.toml backend/tests
# Опционально: отдельная тестовая БД, без внешних API и без изменения данных:
$env:TEST_DATABASE_URL = 'postgresql+asyncpg://user:password@localhost:5432/supplierai_test'
python -m pytest backend/tests/test_database.py
cd frontend
npm run typecheck
npm run build
# Браузерные тесты, mock HTTP; Chromium устанавливается один раз:
npx playwright install chromium
npm run test:e2e
# На Windows можно использовать установленный Edge:
# $env:PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
```

Проверки в контейнерах:

```powershell
docker compose exec backend python -m pytest
docker compose exec -e TEST_DATABASE_URL=postgresql+asyncpg://supplierai:local-development-only@postgres:5432/supplierai backend python -m pytest tests/test_database.py
```

Последняя команда — read-only `SELECT 1` для локального smoke test; подставьте свои credentials. Для дальнейших интеграционных тестов создавайте отдельную тестовую БД. Без TEST_DATABASE_URL тест подключения пропускается. Backend-образ включает test-зависимости для проверки MVP; позже стоит выделить отдельный test target.

Отдельная живая проверка: до трёх запросов в общем бюджете, до пяти карточек, без фиктивной подмены ответа:

```powershell
# Из корня, с активным backend/.venv:
python backend/scripts/check_two_gis.py --category grocery
# Или после Docker-сборки:
docker compose exec backend python scripts/check_two_gis.py --category grocery
```

При недоступности источника команда выводит код/сообщение ошибки и завершается с ненулевым кодом. Автоматический pytest не обращается к 2ГИС и не расходует квоту.

## Архитектура и структура

Модульный монолит. API → SupplierService → TwoGISAdapter → 2GIS Places API. HTTP-клиент создаётся на lifespan FastAPI и закрывается при остановке. Adapter отвечает за ограниченный запрос, валидацию и ошибки; service — за отбор организаций, дедупликацию и прозрачную оценку; React — за форму и представление результатов. Слой БД остаётся фундаментом, поиск его не использует.

```text
backend/
  app/
    api/           HTTP маршруты
    core/          конфигурация, ошибки, логи
    db/            Base, engine, session dependency
    models/        SupplierNote — пользовательские условия по внешнему ID
    schemas/       контракты API
    services/      SupplierService: фильтрация, дедупликация, оценка
    integrations/  TwoGISAdapter
  alembic/         окружение и миграции
  tests/
  scripts/         явная живая проверка 2ГИС
  Dockerfile
  pyproject.toml
frontend/
  src/             интерфейс, API client, стили
  Dockerfile
  nginx.conf
docker-compose.yml
.env.example
AGENTS.md
```

Технологии: Python, FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy async, asyncpg, Alembic, PostgreSQL 16, pytest; React, TypeScript, Vite, Mantine; Docker Compose, nginx. Frontend зависимости зафиксированы в package-lock.json. Backend зависимости ограничены совместимыми диапазонами; для воспроизводимого релиза следующим шагом следует зафиксировать разрешённые версии backend и образы.

## Следующий этап

Проверять качество отбора на реальных результатах Москвы и уточнять правила категорий по обратной связи. Любое расширение источников, городов, хранения, LLM или импорта — отдельный этап; сейчас это вне scope.

Рекомендации реализации сверены с официальными руководствами [SQLAlchemy asyncio](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html) и [Mantine + Vite](https://mantine.dev/guides/vite/).
Справка источника: [2GIS Places API v3.0](https://docs.2gis.com/en/api/search/places/reference/3.0/items), [контакты и дополнительные поля](https://docs.2gis.com/en/api/search/places/examples/additional), [ошибки meta.code](https://docs.2gis.com/en/api/search/places/troubleshooting).

## Файлы перехода на 2ГИС

- Backend: `backend/app/integrations/two_gis.py`, `backend/app/services/supplier.py`, `backend/app/schemas/supplier.py`, `backend/app/api/router.py`, `backend/app/main.py`.
- Конфигурация и безопасность: `backend/app/core/config.py`, `backend/app/core/errors.py`, `backend/app/core/logging.py`, `docker-compose.yml`, `.env.example`.
- Интерфейс: `frontend/src/App.tsx`, `frontend/src/SupplierCard.tsx`, `frontend/src/api.ts`. Существующие CSS и форма сохранены.
- Проверки: `backend/scripts/check_two_gis.py`, `backend/tests/test_supplier_search.py`, `backend/tests/test_config.py`, `frontend/tests/search.spec.ts`.
- Документация: `README.md`, `AGENTS.md`.
- Удалены из приложения: `backend/app/integrations/overpass.py`, `backend/scripts/check_overpass.py` и настройки Overpass. Пользовательский отдельный `test.py` оставлен без изменений.

Проверка перехода: 64 backend-теста, 3 браузерных mock HTTP теста, TypeScript typecheck, production build и Docker Compose. Живой сценарий через собранный интерфейс вернул 11 карточек Москвы (включая Samra, «Продуктовая база №1» и отдельные филиалы METRO). Точное число результатов может меняться вместе с каталогом. Ключ проверен на отсутствие в frontend-сборке и backend-логах после живого поиска. Контакты в проверенной живой выдаче API не предоставил.
