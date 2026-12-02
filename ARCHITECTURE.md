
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
            NG["Nginx<br/>Reverse Proxy, Round Robin"]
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
            GRAFANA["Grafana"]
        end

        GW -->|REST| AUTH
        GW -->|REST| NG

        NG -->|JWT validation| JWT
        NG -->|Round Robin| CAT1
        NG -->|Round Robin| CAT2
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

        CONSUL -.->|Health Check| ORD
        CONSUL -.->|Health Check| PAY
        CONSUL -.->|Health Check| NOTIFY
        CONSUL -.->|Health Check| GRPC
        CONSUL -.->|Health Check| READ
        CONSUL -.->|Health Check| WRITE
        CONSUL -.->|Health Check| ANALYTICS
        CONSUL -.->|Health Check| GW
        CONSUL -.->|Health Check| GQL
        CONSUL -.->|Health Check| JWT
        CONSUL -.->|Health Check| NG

        PROM -.->|Scrape metrics| GW
        PROM -.->|Scrape metrics| AUTH
        PROM -.->|Scrape metrics| CAT1
        PROM -.->|Scrape metrics| CAT2
        PROM -.->|Scrape metrics| ORD
        PROM -.->|Scrape metrics| PAY
        PROM -.->|Scrape metrics| NOTIFY
        PROM -.->|Scrape metrics| GRPC
        PROM -.->|Scrape metrics| READ
        PROM -.->|Scrape metrics| WRITE
        PROM -.->|Scrape metrics| ANALYTICS
        PROM -.->|Scrape metrics| GQL
        PROM -.->|Scrape metrics| JWT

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

        GRAFANA -->|PromQL| PROM
        GRAFANA -->|LogQL| LOKI
        GRAFANA -->|Trace queries| JAEGER
    end

    USER -->|HTTP REST| GW

    DEV --> PROM
    DEV --> JAEGER
    DEV --> LOKI
    DEV --> KUI
    DEV --> CONSUL
    DEV --> GRAFANA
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

Рекомендуемые улучшения при масштабировании:

- Репликация базы данных и брокеров.
- Пул соединений с PostgreSQL.
- Масштабирование потребителей Kafka.
- Надёжная публикация событий RabbitMQ.
- Постоянное хранение CQRS-проекций.
- Расширение мониторинга и алертинга.


## 13. Финальная интеграция инфраструктуры

После интеграции изменений ЛР9 система включает
24 Docker-контейнера.

Для всех контейнеров настроены Health Checks.

```mermaid
flowchart TD
    CONSUL["Consul"] --> AUTH["Auth Service"]
    CONSUL --> CAT1["Catalog-1"]
    CONSUL --> CAT2["Catalog-2"]

    PG["PostgreSQL"] --> ORDER["Order Service"]
    KAFKA["Kafka"] --> ORDER
    RMQ["RabbitMQ"] --> ORDER

    RMQ --> PAY["Payment Service"]
    RMQ --> NOTIFY["Notification Service"]

    AUTH --> NG["Nginx"]
    CAT1 --> NG
    CAT2 --> NG
    JWT["JWT Validator"] --> NG
    ORDER --> NG

    NG --> GW["API Gateway"]

    KAFKA --> READ["Order Read Service"]
    KAFKA --> WRITE["Order Write Service"]
    KAFKA --> ANALYTICS["Analytics Service"]

    LOKI["Loki"] --> PT["Promtail"]

    PROM["Prometheus"] --> GRAFANA["Grafana"]
    LOKI --> GRAFANA
    JAEGER["Jaeger"] --> GRAFANA
```

Стрелки на диаграмме обозначают зависимости
при запуске, а не направление бизнес-запросов.

Готовность зависимостей проверяется через
depends_on с условием service_healthy.

## 14. Проверки состояния сервисов

| Компонент | Способ проверки |
|---|---|
| HTTP-микросервисы | GET /health/live |
| PostgreSQL | pg_isready |
| RabbitMQ | check_running и check_port_connectivity |
| Kafka | kafka-topics.sh --list |
| Consul | consul operator raft list-peers |
| Payment и Notification | GET /metrics |
| Payment gRPC | Проверка готовности gRPC-канала |
| Nginx | GET /health/live |
| Prometheus | GET /-/ready |
| Grafana | GET /api/health |
| Loki | GET /ready |
| Promtail | GET /ready |
| Jaeger | GET /status |
| Kafka UI | GET /actuator/health |

Payment и Notification используют повторные
попытки подключения к RabbitMQ.

Параметры Retry:

- Максимум 15 попыток.
- Интервал между попытками: 2 секунды.
- Socket timeout: 5 секунд.
- Stack timeout: 10 секунд.

Серверы метрик обработчиков запускаются после
успешной регистрации потребителей сообщений.

Для Promtail создан расширенный Docker-образ
с утилитой BusyBox.

## 15. Service Discovery

В Consul зарегистрированы 14 экземпляров
прикладных сервисов.

Auth и Catalog регистрируются программно.
Остальные экземпляры регистрируются через
конфигурационный файл consul/services.json.

```mermaid
flowchart TD
    CONSUL["Consul: реестр сервисов"]

    CONSUL -->|HTTP Health Check| AUTH["Auth"]
    CONSUL -->|HTTP Health Check| CAT1["Catalog-1"]
    CONSUL -->|HTTP Health Check| CAT2["Catalog-2"]
    CONSUL -->|HTTP Health Check| ORDER["Order"]
    CONSUL -->|HTTP /metrics| PAY["Payment"]
    CONSUL -->|HTTP /metrics| NOTIFY["Notification"]
    CONSUL -->|TCP Check| GRPC["Payment gRPC"]
    CONSUL -->|HTTP Health Check| OTHER["Остальные сервисы"]
```

Интервал проверок Consul составляет 10 секунд,
тайм-аут — 3 секунды.

При отказе экземпляра Catalog-1 Consul переводит
его проверку в состояние critical.

Запрос:

GET /v1/health/service/catalog?passing=true

возвращает только доступные экземпляры.

После восстановления сервиса его проверка
снова переходит в состояние passing.

## 16. Балансировка и отказоустойчивость

```mermaid
flowchart LR
    CLIENT["Клиент / k6"] --> GW["API Gateway"]
    GW --> NG["Nginx"]
    NG --> JWT["JWT Validator"]

    NG -->|Round Robin| CAT1["Catalog-1"]
    NG -->|Round Robin| CAT2["Catalog-2"]

    DNS["Docker DNS: 127.0.0.11"]

    NG -.->|Dynamic resolve| DNS
```

Nginx использует Round Robin для распределения
запросов между двумя репликами Catalog.

Динамическое разрешение адресов настроено
через resolver, resolve и upstream zone.

При сетевой ошибке Nginx может переключить
запрос на другую доступную реплику.

Consul контролирует состояние экземпляров,
но Nginx использует Docker DNS непосредственно.

При ручном испытании с отключением Catalog-1
все 20 запросов успешно обработал Catalog-2.

После восстановления Catalog-1 обе реплики
снова начали обслуживать запросы.

Пересоздание JWT Validator также проверено
без перезапуска Nginx.

Однако IP-адрес JWT Validator не изменился,
поэтому обновление фактически изменившегося
IP требует отдельного подтверждения.

## 17. Мониторинг и визуализация

```mermaid
flowchart LR
    SERVICES["Микросервисы"] -->|JSON logs| PT["Promtail"]
    PT --> LOKI["Loki"]

    PROM["Prometheus"] -->|Pull /metrics| SERVICES

    SERVICES -->|OTLP traces| JAEGER["Jaeger"]

    GRAFANA["Grafana"] -->|PromQL| PROM
    GRAFANA -->|LogQL| LOKI
    GRAFANA -->|Trace queries| JAEGER

    DEV["Разработчик"] --> GRAFANA
```

Prometheus собирает метрики с 14 источников
каждые 5 секунд.

Используются Counter и Histogram,
а также автоматически формируемая метрика up.

В Grafana реализованы три дашборда:

| Dashboard | Назначение |
|---|---|
| Technical Monitoring | Технические метрики |
| Business Monitoring | Бизнес-метрики заказов |
| Load Testing | Анализ производительности |

Нагрузочный дашборд содержит восемь панелей:

1. Request Rate (RPS).
2. HTTP Error Rate.
3. HTTP Latency (p50, p95, p99).
4. Latency by Endpoint (p95).
5. Orders per Second.
6. Service Availability.
7. Catalog Load Distribution.
8. Payment Rate.

Для анализа динамики используется окно 30 секунд.

HTTP-метрики Gateway позволяют избежать
повторного подсчёта пользовательского запроса
при его прохождении через несколько сервисов.

Служебные запросы /health/live исключены
из HTTP-метрик и Rate Limiting.

## 18. Нагрузочное тестирование

Нагрузочный сценарий реализован на JavaScript
с использованием k6.

```mermaid
sequenceDiagram
    participant K as k6
    participant G as API Gateway
    participant A as Auth Service
    participant C as Catalog
    participant O as Order Service

    loop Business scenario
        K->>G: POST /auth/login
        G->>A: Login
        A-->>G: JWT
        G-->>K: JWT

        K->>G: GET /catalog/products
        G->>C: Get products via Nginx
        C-->>G: Products
        G-->>K: HTTP 200

        K->>G: POST /orders
        G->>O: Create order via Nginx
        O-->>G: Order created
        G-->>K: HTTP 201

        Note over K: Sleep 1 second
    end
```

Для нагрузочных испытаний предусмотрена
отдельная конфигурация docker-compose.load.yml.

Она повышает значения Rate Limiting,
не отключая JWT и RBAC.

### Результаты испытаний

| Показатель | Baseline | Failover | Stable |
|---|---:|---:|---:|
| Максимум VU | 100 | 100 | 20 |
| Реплик Catalog | 2 | 1 | 2 |
| RPS | 21,22 | 22,36 | 20,60 |
| p50, мс | 3198,58 | 2990,51 | 488,83 |
| p95, мс | 4656,93 | 4845,96 | 1398,17 |
| p99, мс | 5572,11 | 5778,68 | 1961,31 |
| Error Rate | 0% | 0% | 0% |
| Создано заказов | 1007 | 1062 | 846 |

Максимальный наблюдаемый RPS в Baseline
за десятисекундный интервал составил 27,5.

При постоянной нагрузке 20 VU система
в течение двух минут соблюдала выбранные
пороги производительности.

При высокой нагрузке обнаружен рост
задержек без увеличения доли HTTP-ошибок.

Наиболее медленной операцией оказалась
авторизация пользователя.

Возможные причины:

- Вычислительная стоимость bcrypt.
- Конкуренция за ресурсы CPU.
- Ожидание обработки запросов.
- Создание HTTP-соединений при проксировании.
- Отсутствие пула соединений PostgreSQL.

Точная причина требует дополнительного
профилирования.

## 19. Автоматические проверки инфраструктуры

| Группа | Проверок | Успешно |
|---|---:|---:|
| Retry RabbitMQ | 6 | 6 |
| Инфраструктура | 20 | 20 |
| Consul | 6 | 6 |
| Nginx Failover | 11 | 11 |
| Rate Limiting | 7 | 7 |
| Load Dashboard | 16 | 16 |
| Всего | 66 | 66 |

Результаты получены в ходе последовательной
разработки и тестирования компонентов.

## 20. Итоговое состояние системы

- 24 контейнера с настроенными Health Checks.
- 14 зарегистрированных экземпляров в Consul.
- 14 источников метрик Prometheus.
- 3 дашборда Grafana.
- 66 успешных автоматических проверок
  инфраструктурной части ЛР9.
- Подтверждена работа каталога при отказе
  одной реплики, включая нагрузочные испытания.
- После испытаний восстановлены штатные
  ограничения Rate Limiting.

Consul работает в dev-режиме.
При отдельном пересоздании Consul программно
зарегистрированные сервисы могут потребовать
повторной регистрации.

Проверки состояния не заменяют полноценные
End-to-End испытания бизнес-процессов.
