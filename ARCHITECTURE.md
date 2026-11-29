
# Архитектура микросервисной системы

## 1. Назначение системы

Система реализует полный жизненный цикл заказа
в интернет-магазине: регистрацию пользователя,
авторизацию, просмотр каталога, оформление заказа,
обработку оплаты, уведомление и обновление аналитики.

Архитектура объединяет результаты лабораторных
работ №2–9.

## 2. C4 Level 1 — System Context

```mermaid
flowchart LR
    USER["Покупатель"]
    ADMIN["Администратор"]
    DEV["Разработчик / оператор"]

    SYSTEM["Микросервисная система<br/>интернет-магазина"]

    USER -->|Регистрация, каталог, заказы| SYSTEM
    ADMIN -->|Управление каталогом| SYSTEM
    DEV -->|Мониторинг и тестирование| SYSTEM
```

## 3. C4 Level 2 — Container Diagram

```mermaid
flowchart TB
    USER["Пользователь"]
    DEV["Разработчик / оператор"]

    subgraph SYSTEM["Микросервисная система"]

        subgraph ACCESS["Уровень доступа"]
            GW["API Gateway<br/>FastAPI, Rate Limiting"]
            NG["Nginx<br/>Reverse Proxy"]
            JWT["JWT Validator"]
            GQL["GraphQL Gateway"]
        end

        subgraph BUSINESS["Бизнес-сервисы"]
            AUTH["Auth Service"]
            CAT1["Catalog Service 1"]
            CAT2["Catalog Service 2"]
            ORD["Order Service<br/>Saga + Outbox Publisher"]
            PAY["Payment Service"]
            NOTIFY["Notification Service"]
            WRITE["Order Write Service"]
            READ["Order Read Service"]
            ANALYTICS["Analytics Service"]
            GRPC["Payment gRPC"]
        end

        subgraph INFRA["Инфраструктура"]
            PG[("PostgreSQL<br/>orders + outbox_events")]
            RMQ["RabbitMQ<br/>lab4.events"]
            KAFKA["Kafka<br/>orders-events"]
            CONSUL["Consul"]
            KUI["Kafka UI"]
        end

        subgraph OBS["Наблюдаемость"]
            PROM["Prometheus"]
            PROMTAIL["Promtail"]
            LOKI["Loki"]
            JAEGER["Jaeger"]
        end

        GW -->|REST| AUTH
        GW -->|REST| NG
        NG -->|JWT validation| JWT
        NG --> CAT1
        NG --> CAT2
        NG --> ORD

        GQL -->|REST| ORD
        GQL -->|REST| NG

        ORD -->|SQL| PG

        ORD -->|OrderCreated| RMQ
        RMQ --> PAY
        PAY -->|PaymentCompleted / Failed| RMQ
        RMQ --> ORD
        ORD -->|OrderCancelled| RMQ
        RMQ --> NOTIFY

        ORD -->|Outbox events| KAFKA
        WRITE -->|Domain events| KAFKA
        KAFKA --> READ
        KAFKA --> ANALYTICS
        KUI --> KAFKA

        AUTH -.->|Registration| CONSUL
        CAT1 -.->|Registration| CONSUL
        CAT2 -.->|Registration| CONSUL

        PROM -.->|Scrape metrics| GW
        PROM -.->|Scrape metrics| ORD
        PROM -.->|Scrape metrics| PAY
        PROM -.->|Scrape metrics| ANALYTICS

        PROMTAIL -->|Push logs| LOKI

        GW -.->|OTLP| JAEGER
        AUTH -.->|OTLP| JAEGER
        CAT1 -.->|OTLP| JAEGER
        CAT2 -.->|OTLP| JAEGER
        ORD -.->|OTLP| JAEGER
        PAY -.->|OTLP| JAEGER
        NOTIFY -.->|OTLP| JAEGER
        READ -.->|OTLP| JAEGER
        ANALYTICS -.->|OTLP| JAEGER
    end

    USER -->|HTTP REST| GW
    USER -->|GraphQL| GQL

    DEV --> PROM
    DEV --> JAEGER
    DEV --> LOKI
    DEV --> KUI
    DEV --> CONSUL
    DEV -->|gRPC client| GRPC
```

## 4. Назначение компонентов

| Компонент | Назначение |
|---|---|
| API Gateway | Единая точка входа REST, маршрутизация, ограничение запросов |
| Nginx | Обратный прокси, балансировка каталога |
| JWT Validator | Проверка JWT и получение роли пользователя |
| Auth Service | Регистрация и авторизация |
| Catalog Service 1/2 | Управление каталогом и получение товаров |
| Order Service | Создание заказов, Saga и интеграция с брокерами |
| Payment Service | Имитация асинхронной обработки оплаты |
| Notification Service | Имитация отправки уведомлений |
| Order Write Service | Отдельный контур Event Sourcing |
| Order Read Service | Проекция состояния заказов для CQRS |
| Analytics Service | Агрегация событий и финансовая статистика |
| GraphQL Gateway | Агрегация данных заказов и товаров |
| Payment gRPC | Отдельный интерфейс оплаты из ЛР5 |
| PostgreSQL | Постоянное хранение заказов и Outbox |
| RabbitMQ | Асинхронное выполнение Saga |
| Kafka | Поток событий для CQRS и аналитики |
| Kafka UI | Просмотр топиков и сообщений |
| Consul | Реестр сервисов и проверки доступности |
| Prometheus | Сбор метрик |
| Promtail | Сбор логов контейнеров |
| Loki | Хранение и поиск логов |
| Jaeger | Распределённая трассировка |

## 5. C4 Level 3 — Order Service

```mermaid
flowchart TB
    API["REST API<br/>main.py"]
    STORAGE["Storage<br/>storage.py"]
    DB["Database access<br/>database.py"]
    CONSUMER["RabbitMQ Consumer<br/>consumer.py"]
    EVENTS["RabbitMQ Publisher<br/>events.py"]
    OUTBOX["Outbox Publisher<br/>outbox_publisher.py"]

    PG[("PostgreSQL")]
    RMQ["RabbitMQ"]
    KAFKA["Kafka"]

    API --> STORAGE
    STORAGE --> DB
    DB --> PG

    API --> EVENTS
    EVENTS --> RMQ

    RMQ --> CONSUMER
    CONSUMER --> STORAGE
    CONSUMER --> EVENTS

    OUTBOX -->|Read pending events| PG
    OUTBOX -->|Publish events| KAFKA
    OUTBOX -->|Mark published| PG
```

Order Service использует два режима хранения:

- PostgreSQL при запуске в Docker Compose.
- In-memory storage при локальном модульном тестировании.

## 6. Сквозной бизнес-процесс

```mermaid
sequenceDiagram
    actor U as Пользователь
    participant G as API Gateway
    participant A as Auth Service
    participant C as Catalog Service
    participant O as Order Service
    participant DB as PostgreSQL
    participant R as RabbitMQ
    participant P as Payment Service
    participant N as Notification Service
    participant B as Outbox Publisher
    participant K as Kafka
    participant Q as Order Read Service
    participant AN as Analytics Service

    U->>G: POST /auth/register
    G->>A: Register
    A-->>U: HTTP 201

    U->>G: POST /auth/login
    G->>A: Login
    A-->>U: JWT

    U->>G: GET /catalog/products
    G->>C: Получить каталог
    C-->>U: Товары и цены

    U->>G: POST /orders
    G->>O: Создать заказ
    O->>DB: INSERT order + OrderCreated
    O->>R: OrderCreated
    O-->>U: HTTP 201

    R->>P: OrderCreated

    alt Успешная оплата
        P->>R: PaymentCompleted
        R->>O: PaymentCompleted
        O->>DB: CONFIRMED + OrderPaid
        R->>N: PaymentCompleted
    else Ошибка оплаты
        P->>R: PaymentFailed
        R->>O: PaymentFailed
        O->>DB: CANCELLED + OrderCancelled
        O->>R: OrderCancelled
        R->>N: OrderCancelled
    end

    B->>DB: Получить события Outbox
    B->>K: OrderCreated и итоговое событие
    K-->>B: Подтверждение доставки
    B->>DB: Установить published_at

    par CQRS
        K->>Q: Обновить read-модель
    and Аналитика
        K->>AN: Обновить статистику
    end

    U->>G: GET /orders/id
    G->>O: Получить состояние
    O->>DB: SELECT order
    O-->>U: Итоговый статус
```

Диаграмма показывает логическую последовательность
операций. Асинхронная публикация OrderCreated
может произойти до завершения оплаты.

Nginx и JWT Validator опущены на диаграмме
последовательности для упрощения.

## 7. Модель данных

### Таблица orders

- id — первичный ключ заказа.
- user_id — идентификатор пользователя.
- created_at — время создания.
- items — позиции заказа в формате JSONB.
- status — PENDING, CONFIRMED или CANCELLED.
- total_amount — общая сумма заказа.

### Таблица outbox_events

- sequence_id — последовательность публикации.
- event_id — уникальный идентификатор события.
- order_id — внешний ключ заказа.
- version — версия события.
- event — содержимое события в JSONB.
- trace_headers — контекст OpenTelemetry.
- created_at — время создания события.
- published_at — время подтверждённой публикации.

Ограничение UNIQUE (order_id, version)
предотвращает повторное сохранение одной версии.

## 8. Событийная архитектура

| Событие Kafka | Версия | Результат |
|---|---:|---|
| OrderCreated | 1 | CREATED |
| OrderPaid | 2 | PAID |
| OrderCancelled | 2 | CANCELLED |

Kafka topic: orders-events.

Ключ сообщения: orderId.

Transactional Outbox обеспечивает атомарное
сохранение состояния заказа и события Kafka
в одной транзакции PostgreSQL.

Publisher повторяет отправку неопубликованных
событий при временной недоступности брокера.

Доставка осуществляется по модели at-least-once.
Потребители проверяют eventId для дедупликации.

## 9. Используемые архитектурные паттерны

- Microservices.
- API Gateway.
- Reverse Proxy.
- Load Balancing.
- Service Discovery.
- RBAC.
- Rate Limiting.
- Saga Choreography.
- Event Sourcing.
- CQRS.
- Transactional Outbox.
- Idempotent Consumer.
- Circuit Breaker в отдельном контуре ЛР5.
- Distributed Tracing.

## 10. Наблюдаемость

Prometheus собирает HTTP-метрики и бизнес-метрики.

Promtail передаёт логи Docker-контейнеров в Loki.

OpenTelemetry передаёт контекст трассировки через:

- HTTP-заголовки;
- RabbitMQ headers;
- PostgreSQL Outbox;
- Kafka headers.

Jaeger объединяет операции восьми участвующих
сервисов и корневой span E2E-теста в одну трассу.

## 11. Результаты тестирования

Результаты ветки lab9/artemiy-integration:

- 118 автоматических тестов успешно пройдены.
- Время итогового тестирования — 15,58 секунды.
- 23 Docker-контейнера запущены.
- 41 заказ сохранён в PostgreSQL.
- 68 событий опубликованы в Kafka.
- Неопубликованных событий — 0.
- 34 заказа обработаны аналитикой.
- 17 заказов оплачены, 17 отменены.
- Успешный E2E: 34 спана в Jaeger.
- E2E с отменой: 35 спанов в Jaeger.

Проверено сохранение данных после пересоздания
контейнеров PostgreSQL и Order Service.

Проверено автоматическое восстановление
публикации после временного отключения Kafka.

## 12. Ограничения и дальнейшее развитие

- Используется один экземпляр PostgreSQL.
- Отсутствует пул соединений PostgreSQL.
- Используется один брокер Kafka.
- Read-модель и аналитика хранятся в памяти
  и восстанавливаются из событий Kafka.
- Outbox защищает публикацию в Kafka, но не
  обеспечивает Exactly Once для всей системы.
- Отказ RabbitMQ требует отдельной проверки.
- Оплата и уведомления имитируются.
- JWT Validator и SQL-запросы не имеют
  отдельных спанов OpenTelemetry.
- В Consul зарегистрированы Auth и Catalog.
- Настройки Grafana, нагрузочные тесты,
  дополнительные health checks и CI
  подлежат проверке после объединения веток.

Рекомендуемые улучшения при масштабировании:

- Репликация базы данных и брокеров.
- Пул соединений с PostgreSQL.
- Масштабирование потребителей Kafka.
- Надёжная публикация событий RabbitMQ.
- Постоянное хранение CQRS-проекций.
- Расширение мониторинга и алертинга.
