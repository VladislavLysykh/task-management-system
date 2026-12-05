# Task Management System

[![CI](https://github.com/VladislavLysykh/task-management-system/actions/workflows/ci.yml/badge.svg)](https://github.com/VladislavLysykh/task-management-system/actions/workflows/ci.yml)

## Описание проекта

Task Management System — серверное приложение для управления пользовательскими задачами, разработанное в ходе образовательного процесса

Приложение представляет собой REST API, обеспечивающий регистрацию и аутентификацию пользователей, создание и управление задачами, разграничение прав доступа и отправку электронных уведомлений.

## Основные возможности

- Регистрация пользователей.
- Аутентификация посредством JWT.
- Безопасное хранение паролей с использованием bcrypt.
- Создание, просмотр, изменение и удаление задач.
- Назначение приоритетов и сроков выполнения.
- Фильтрация и пагинация списка задач.
- Разграничение прав доступа на основе ролей (RBAC).
- Управление ролями пользователей.
- Фоновая отправка электронных уведомлений.
- Автоматическое применение миграций базы данных.
- Модульное и интеграционное тестирование.
- Автоматическое тестирование и сборка через GitHub Actions.

## Технологический стек

| Технология | Назначение |
|---|---|
| Python 3.11 | Язык программирования |
| FastAPI | REST API |
| Pydantic | Валидация данных |
| SQLAlchemy 2.0 | Работа с базой данных |
| asyncpg | Асинхронный драйвер PostgreSQL |
| PostgreSQL 15 | Хранение данных |
| Alembic | Миграции базы данных |
| PyJWT | JWT-аутентификация |
| bcrypt | Хеширование паролей |
| BackgroundTasks | Фоновые операции |
| SMTP | Отправка электронных писем |
| Mailpit | Тестирование почтовых уведомлений |
| pytest | Автоматизированное тестирование |
| pytest-asyncio | Асинхронное тестирование |
| httpx | Тестирование HTTP API |
| Testcontainers | Временная тестовая инфраструктура |
| pytest-cov | Измерение покрытия кода |
| Docker | Контейнеризация |
| Docker Compose | Управление контейнерами |
| GitHub Actions | Непрерывная интеграция |

## Архитектура приложения

Приложение реализовано в виде модульного монолита
с разделением ответственности между слоями.

При разработке использованы принципы Clean Architecture,
Dependency Injection и следующие архитектурные паттерны:

- Repository;
- Unit of Work;
- Service Layer.

Взаимодействие компонентов:

```mermaid
flowchart TD
    Client[HTTP Client / Swagger]
    API[API Layer]
    Service[Service Layer]
    Interfaces[Repository Interfaces]
    Repository[Repository Layer]
    UOW[Unit of Work]
    DB[(PostgreSQL)]
    Background[BackgroundTasks]
    SMTP[Mailpit / SMTP]

    Client --> API
    API --> Service
    Service --> Interfaces
    Service --> UOW
    Repository -. implements .-> Interfaces
    UOW --> Repository
    Repository --> DB
    API --> Background
    Background --> SMTP
```
Подробное описание архитектуры представлено
в документе [Архитектура приложения](docs/architecture.md).

## Структура проекта

```text
task-management-system/
├── .github/
│   └── workflows/
│       └── ci.yml
├── alembic/
│   └── versions/
├── scripts/
│   ├── check_api.py
│   └── create_admin.py
├── src/
│   ├── api/
│   │   ├── routes/
│   │   ├── schemas/
│   │   ├── dependencies.py
│   │   └── error_handlers.py
│   ├── core/
│   ├── interfaces/
│   ├── models/
│   ├── notifications/
│   ├── repositories/
│   ├── services/
│   ├── utils/
│   └── main.py
├── tests/
│   ├── unit/
│   └── integration/
├── .coveragerc
├── .dockerignore
├── .env.example
├── .gitignore
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── pytest.ini
├── requirements.in
├── requirements.txt
└── README.md
```

### Назначение основных компонентов

| Компонент | Ответственность |
|---|---|
| api | Обработка HTTP-запросов и формирование ответов |
| schemas | Валидация входных и выходных данных |
| core | Конфигурация, безопасность и подключение к БД |
| interfaces | Контракты взаимодействия компонентов |
| models | ORM-модели базы данных |
| repositories | Операции с базой данных |
| services | Бизнес-логика приложения |
| utils | Управление транзакциями |
| notifications | Отправка электронных уведомлений |
| tests | Автоматизированные проверки |

## Модель данных

В базе данных используются две основные сущности:
User и Task.

```mermaid
erDiagram
    USERS ||--o{ TASKS : owns

    USERS {
        int id PK
        varchar email UK
        varchar hashed_password
        varchar name
        enum role
        timestamptz created_at
    }

    TASKS {
        int id PK
        varchar title
        text description
        enum status
        enum priority
        timestamptz deadline
        int user_id FK
        timestamptz created_at
        timestamptz updated_at
    }
```

Один пользователь может иметь несколько задач.
Каждая задача принадлежит одному пользователю.

### Статусы задач

| Значение | Описание |
|---|---|
| pending | Ожидает выполнения |
| in_progress | Выполняется |
| done | Выполнена |

### Приоритеты задач

| Значение | Описание |
|---|---|
| low | Низкий |
| medium | Средний |
| high | Высокий |

## Разграничение прав доступа

В системе предусмотрены две роли:

- USER — обычный пользователь;
- ADMIN — администратор.

| Операция | USER | ADMIN |
|---|---|---|
| Создание собственных задач | Да | Да |
| Просмотр собственных задач | Да | Да |
| Изменение собственных задач | Да | Да |
| Удаление собственных задач | Да | Да |
| Просмотр чужих задач | Нет | Да |
| Изменение чужих задач | Нет | Да |
| Удаление чужих задач | Нет | Да |
| Просмотр списка пользователей | Нет | Да |
| Управление ролями | Нет | Да |

При регистрации пользователь автоматически получает
роль USER.

Права доступа проверяются на сервере. Актуальная роль
пользователя извлекается из базы данных при выполнении
защищённых запросов.

## Запуск приложения

### Системные требования

- Git.
- Docker.
- Docker Compose.

Для локального запуска через Docker отдельная установка
Python и PostgreSQL не требуется.

### 1. Клонирование репозитория

```bash
git clone https://github.com/VladislavLysykh/task-management-system.git
cd task-management-system
```

### 2. Настройка окружения

Создайте файл `.env` на основе `.env.example`.

Для Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Для Linux:

```bash
cp .env.example .env
```

Укажите собственный надёжный пароль PostgreSQL
и случайный секрет JWT длиной не менее 32 символов.

Не используйте демонстрационные значения
в рабочем окружении.

### 3. Запуск контейнеров

```bash
docker compose up -d --build --wait
```

Будут запущены три сервиса:

- app — приложение FastAPI;
- db — PostgreSQL;
- mailpit — тестовый почтовый сервер.

Миграции Alembic применяются автоматически
перед запуском приложения.

Для последующего запуска достаточно команды:

```bash
docker compose up -d
```

### 4. Проверка состояния

```bash
docker compose ps
```

### 5. Адреса приложения

| Ресурс | URL |
|---|---|
| REST API | http://127.0.0.1:8000 |
| Swagger UI | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |
| OpenAPI | http://127.0.0.1:8000/openapi.json |
| Health check | http://127.0.0.1:8000/health |
| Mailpit | http://127.0.0.1:8025 |

### 6. Создание администратора

```bash
docker compose exec app python -m scripts.create_admin
```

Введите запрашиваемые данные.

Создание первоначальной административной учётной записи
выполняется через отдельный CLI-скрипт.

### 7. Остановка приложения

```bash
docker compose down
```

Данные PostgreSQL сохраняются в постоянном Docker volume.

Использование команды `docker compose down -v`
приведёт к удалению тома базы данных.

## REST API

### Системные эндпоинты

| Метод | URL | Назначение |
|---|---|---|
| GET | / | Информация о приложении |
| GET | /health | Проверка работоспособности |

### Аутентификация

| Метод | URL | Назначение |
|---|---|---|
| POST | /auth/register | Регистрация |
| POST | /auth/login | Получение JWT |
| GET | /auth/profile | Профиль пользователя |

### Управление задачами

| Метод | URL | Назначение |
|---|---|---|
| POST | /tasks | Создание задачи |
| GET | /tasks | Получение списка задач |
| GET | /tasks/{task_id} | Получение задачи |
| PUT | /tasks/{task_id} | Частичное изменение задачи |
| DELETE | /tasks/{task_id} | Удаление задачи |

### Администрирование

| Метод | URL | Назначение |
|---|---|---|
| GET | /admin/users | Получение списка пользователей |
| PUT | /admin/users/{user_id}/role | Изменение роли |

## Примеры использования

Запросы можно выполнять через Swagger UI.

### Регистрация пользователя

POST /auth/register

```json
{
    "email": "user@example.com",
    "password": "ExamplePassword123!",
    "name": "Example User"
}
```

### Аутентификация

POST /auth/login

```json
{
    "email": "user@example.com",
    "password": "ExamplePassword123!"
}
```

Полученный access_token используется для обращения
к защищённым эндпоинтам:

```text
Authorization: Bearer <access_token>
```

В Swagger UI необходимо нажать Authorize
и вставить полученный токен.

### Создание задачи

POST /tasks

```json
{
    "title": "Подготовить отчёт",
    "description": "Сформировать итоговый отчёт",
    "status": "pending",
    "priority": "high",
    "deadline": "2030-12-31T18:00:00Z"
}
```

### Получение списка задач

```text
GET /tasks?page=1&page_size=20
```

### Фильтрация задач

```text
GET /tasks?status=pending&priority=high
```

### Изменение задачи

PUT /tasks/{task_id}

```json
{
    "status": "done"
}
```

Поля, отсутствующие в запросе на обновление,
сохраняют прежние значения.

### Удаление задачи

```text
DELETE /tasks/{task_id}
```

### Изменение роли пользователя

PUT /admin/users/{user_id}/role

```json
{
    "role": "ADMIN"
}
```

Операция доступна только администратору.

## Обработка ошибок

| HTTP-код | Назначение |
|---|---|
| 200 | Успешное выполнение запроса |
| 204 | Успешное удаление |
| 401 | Отсутствие действительной аутентификации |
| 403 | Недостаточно полномочий |
| 404 | Ресурс не найден или недоступен |
| 409 | Конфликт данных |
| 422 | Ошибка валидации |
| 500 | Внутренняя ошибка сервера |
| 503 | База данных недоступна |

## Электронные уведомления

После успешного сохранения новой задачи приложение
планирует отправку электронного письма пользователю.

Отправка выполняется посредством FastAPI BackgroundTasks
с использованием протокола SMTP.

Для проверки уведомлений используется Mailpit.

Ошибка отправки письма не отменяет уже подтверждённую
транзакцию создания задачи.

## Тестирование

В проекте предусмотрены:

- модульные тесты;
- интеграционные тесты;
- тесты аутентификации и авторизации;
- тесты CRUD-операций;
- тесты разграничения прав доступа;
- тесты транзакций и Rollback;
- тесты конкурентных операций;
- тесты миграций Alembic;
- тесты SMTP-уведомлений.

Интеграционные тесты используют отдельные временные
контейнеры PostgreSQL и Mailpit.

Основная база данных при этом не используется.

### Подготовка тестового окружения

Для запуска тестов необходимы Python 3.11,
Docker и корректно настроенный файл `.env`.

Создание виртуального окружения в Windows:

```powershell
py -3.11 -m venv .venv

.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Запуск модульных тестов

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit -q
```

### Запуск интеграционных тестов

```powershell
.\.venv\Scripts\python.exe -m pytest tests/integration -q
```

### Запуск всех тестов

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

### Измерение покрытия кода

```powershell
.\.venv\Scripts\python.exe -m pytest tests --cov=src --cov-report=term-missing --cov-report=html --cov-report=xml -q
```

HTML-отчёт формируется в папке `htmlcov`.

При локальном измерении покрытия получены
следующие результаты:

| Компонент | Покрытие |
|---|---:|
| Общее покрытие | 95,48 % |
| Безопасность и JWT | 96,43 % |
| API-эндпоинты | 100 % |
| Unit of Work | 100 % |
| Email-уведомления | 100 % |
| TaskService | 94,51 % |
| UserService | 93,98 % |

## Непрерывная интеграция

Для автоматизации тестирования и сборки используется
GitHub Actions.

Workflow запускается при push, pull request,
а также вручную.

Этапы непрерывной интеграции:

1. Получение исходного кода.
2. Установка Python и зависимостей.
3. Проверка доступности Docker.
4. Выполнение модульных и интеграционных тестов.
5. Контроль покрытия кода.
6. Формирование отчётов тестирования.
7. Сборка Docker-образа.
8. Проверка собранного образа.

Минимальное допустимое покрытие кода — 90 %.

Сборка выполняется только после успешного тестирования.

## Безопасность

При разработке предусмотрены следующие меры:
    
- хеширование паролей посредством bcrypt;
- проверка подписи и срока действия JWT;
- серверное разграничение прав доступа;
- валидация входных данных;
- исключение хешей паролей из HTTP-ответов;
- защита от повторной регистрации с одинаковым email;
- управление целостностью данных посредством транзакций;
- хранение секретов в переменных окружения;
- запуск приложения в Docker без прав root;
- отсутствие опубликованных портов PostgreSQL и SMTP.








