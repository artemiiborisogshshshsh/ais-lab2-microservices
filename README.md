
# AIS — Microservices Architecture

Микросервисная система интернет-магазина,
разработанная в рамках лабораторных работ №2–9
по дисциплине «Архитектура информационных систем».

## 1. Авторы

- Артемий Борисов
- Никита Олицкий

Группа: 8И41.

## 2. Возможности системы

- Регистрация и авторизация пользователей.
- JWT-аутентификация и RBAC.
- Управление каталогом товаров.
- Балансировка между двумя экземплярами Catalog Service.
- Создание и асинхронная обработка заказов.
- Имитация успешной и неуспешной оплаты.
- Отправка уведомлений.
- Постоянное хранение заказов в PostgreSQL.
- Saga, CQRS, Event Sourcing и Transactional Outbox.
- Service Discovery через Consul.
- Rate Limiting.
- Централизованное логирование и трассировка.
- Мониторинг производительности.
- Автоматическое и нагрузочное тестирование.

## 3. Технологический стек

| Компонент | Технология |
|---|---|
| Язык программирования | Python 3.12 |
| REST API | FastAPI |
| GraphQL | Strawberry |
| RPC | gRPC, Protocol Buffers |
| Авторизация | JWT, PyJWT, bcrypt |
| API Gateway | FastAPI, Nginx |
| База данных | PostgreSQL |
| Брокеры сообщений | RabbitMQ, Kafka |
| Service Discovery | Consul |
| Метрики | Prometheus |
| Визуализация | Grafana |
| Логирование | Loki, Promtail |
| Трассировка | OpenTelemetry, Jaeger |
| Контейнеризация | Docker Compose |
| Автоматические тесты | pytest, unittest, PowerShell |
| Нагрузочное тестирование | k6 |

## 4. Архитектура

Подробное описание архитектуры, диаграммы C4,
модель данных и последовательность бизнес-операций:

[ARCHITECTURE.md](ARCHITECTURE.md)

## 5. Требования для запуска

- Git.
- Docker Desktop или Docker Engine.
- Docker Compose V2.
- Доступ к Docker Hub и используемым реестрам образов.
- PowerShell для выполнения приведённых ниже тестовых скриптов.

Для запуска Python-тестов на хосте дополнительно
понадобится Python и зависимости для разработки.

## 6. Установка и запуск

### Клонирование репозитория

```powershell
git clone https://github.com/artemiiborisogshshshsh/ais-lab2-microservices.git
cd ais-lab2-microservices
```

### Настройка окружения

```powershell
Copy-Item .env.example .env
```

В файле `.env` необходимо задать собственные значения:

```dotenv
JWT_SECRET_KEY=replace_with_random_secret
POSTGRES_PASSWORD=replace_with_random_password
GRAFANA_ADMIN_PASSWORD=replace_with_random_password
```

При необходимости создания администратора
заполнить все три переменные:

```dotenv
BOOTSTRAP_ADMIN_USERNAME=
BOOTSTRAP_ADMIN_EMAIL=
BOOTSTRAP_ADMIN_PASSWORD=
```

Файл `.env` не должен попадать в Git.

### Запуск системы

```powershell
docker compose up -d
```

Запуск с ожиданием готовности контейнеров:

```powershell
docker compose up -d --wait --wait-timeout 300
```

При изменении исходного кода:

```powershell
docker compose up -d --build --wait --wait-timeout 300
```

### Проверка состояния

```powershell
docker compose ps --format "table {{.Service}}\t{{.Status}}"
```

Ожидаемый результат:
24 запущенных контейнера в состоянии healthy.

```powershell
Invoke-RestMethod http://localhost:8090/health/live
```

### Остановка

```powershell
docker compose down
```

Именованные Docker volumes при этом сохраняются.

Команда `docker compose down -v` удаляет
именованные volumes проекта, включая данные PostgreSQL,
Kafka, Prometheus и Grafana.

## 7. Интерфейсы системы

| Компонент | Адрес |
|---|---|
| API Gateway | http://localhost:8090 |
| Gateway Swagger | http://localhost:8090/docs |
| Consul | http://localhost:8500/ui/dc1/services |
| RabbitMQ Management | http://localhost:15672 |
| Kafka UI | http://localhost:8085 |
| Analytics | http://localhost:8006 |
| Prometheus | http://localhost:9090 |
| Prometheus Targets | http://localhost:9090/targets |
| Grafana | http://localhost:3000 |
| Jaeger | http://localhost:16686 |
| Loki API | http://localhost:3100 |

Grafana использует имя пользователя admin.
Начальный пароль задаётся через
GRAFANA_ADMIN_PASSWORD.

При использовании существующего Grafana volume
изменение переменной не сбрасывает сохранённый пароль.

## 8. Основные REST-эндпоинты

| Метод | Маршрут | Назначение |
|---|---|---|
| POST | /auth/register | Регистрация |
| POST | /auth/login | Получение JWT |
| GET | /auth/me | Данные пользователя |
| GET | /catalog/products | Получение каталога |
| GET | /catalog/products/{id} | Получение товара |
| POST | /orders | Создание заказа |
| GET | /orders?userId={id} | Заказы пользователя |
| GET | /orders/{id} | Получение состояния заказа |
| GET | /health/live | Проверка состояния Gateway |
| GET | /metrics | Экспорт метрик Gateway |

Для защищённых маршрутов необходимо передавать:

```http
Authorization: Bearer <JWT>
```

Статистика аналитики доступна отдельно:

```http
GET http://localhost:8006/analytics/summary
```

## 9. Health Checks и Service Discovery

В Docker Compose настроены проверки состояния
всех 24 контейнеров.

Зависимости сервисов определены через
depends_on и service_healthy.

Для HTTP-сервисов используется общий эндпоинт:

```http
GET /health/live
```

Для инфраструктурных компонентов используются
соответствующие HTTP, TCP и CLI-проверки.

Payment и Notification используют повторные
попытки подключения к RabbitMQ.

В Consul зарегистрированы 14 экземпляров
прикладных сервисов.

Список зарегистрированных сервисов:

```powershell
Invoke-RestMethod http://localhost:8500/v1/agent/services
```

Получение доступных экземпляров Catalog:

```powershell
Invoke-RestMethod "http://localhost:8500/v1/health/service/catalog?passing=true"
```

Nginx использует Docker DNS для динамического
разрешения адресов upstream-сервисов.

Consul контролирует доступность зарегистрированных
экземпляров, но не используется Nginx непосредственно
для маршрутизации трафика.

## 10. Наблюдаемость

В Grafana доступны три автоматически
загружаемых дашборда.

### Technical Monitoring

http://localhost:3000/d/ais-technical

- Доступность сервисов.
- HTTP Request Rate.
- HTTP Latency p95.
- HTTP Errors.
- Операции RabbitMQ.

### Business Monitoring

http://localhost:3000/d/ais-business

- Созданные заказы.
- Оплаченные заказы.
- Отменённые заказы.
- Процент успешных оплат.
- Динамика бизнес-операций.

### Load Testing

http://localhost:3000/d/ais-load-testing

- RPS.
- HTTP Error Rate.
- p50, p95, p99.
- Задержки отдельных эндпоинтов.
- Скорость создания заказов.
- Доступность источников метрик.
- Распределение нагрузки между репликами Catalog.
- Скорость обработки оплат.

Prometheus опрашивает 14 источников
метрик каждые 5 секунд.

## 11. Автоматическое тестирование

Перед запуском интеграционных тестов
необходимо запустить Docker Compose.

### Модульные тесты подключения RabbitMQ

```powershell
Get-Content -Raw tests/test_rabbitmq_connection.py |
    docker compose exec -T payment-service python -
```

### Интеграционное тестирование инфраструктуры

```powershell
powershell -ExecutionPolicy Bypass -File tests/test_infrastructure.ps1
```

### Проверка Service Discovery

```powershell
powershell -ExecutionPolicy Bypass -File tests/test_consul_discovery.ps1
```

### Проверка отказоустойчивости Nginx

Внимание: тест временно останавливает Catalog-1
и пересоздаёт JWT Validator.

Перед запуском необходимо убедиться,
что другие испытания не выполняются.

Перезапуск Gateway сбрасывает счётчики
Rate Limiting в памяти.

```powershell
docker compose restart api-gateway
Start-Sleep -Seconds 10

powershell -ExecutionPolicy Bypass -File tests/test_nginx_failover.ps1
```

### Проверка конфигурации Rate Limiting

```powershell
Get-Content -Raw tests/test_rate_limit_config.py |
    docker compose exec -T api-gateway python -
```

### Проверка нагрузочного дашборда

```powershell
powershell -ExecutionPolicy Bypass -File tests/test_load_dashboard.ps1
```

### End-to-End тестирование

Установка зависимостей для тестирования:

```powershell
python -m pip install -r requirements-dev.txt
```

Запуск E2E-тестов:

```powershell
$env:RUN_LAB9_E2E = "1"

python -m pytest tests/test_lab9_e2e.py -v -s

Remove-Item Env:RUN_LAB9_E2E
```

E2E-сценарии проверяют:

1. Регистрацию пользователя.
2. Получение JWT.
3. Просмотр каталога.
4. Создание заказа.
5. Обработку успешной и неуспешной оплаты.
6. Получение статуса CONFIRMED или CANCELLED.
7. Сохранение заказа в PostgreSQL.
8. Публикацию событий через Transactional Outbox.
9. Обновление CQRS-проекции.
10. Отправку уведомления.
11. Обновление аналитики.
12. Наличие распределённой трассы Jaeger.

E2E-тесты необходимо выполнять отдельно
от нагрузочных испытаний, поскольку они проверяют
точное изменение бизнес-статистики.

## 12. Нагрузочное тестирование k6

Сценарий:

[load-tests/business-flow.js](load-tests/business-flow.js)

Виртуальные пользователи выполняют:

1. Авторизацию.
2. Получение списка товаров.
3. Создание заказа.
4. Паузу продолжительностью 1 секунду.

Регистрация тестового аккаунта выполняется
перед началом основной нагрузки.

Все VU используют один тестовый аккаунт.

### Режимы тестирования

| Режим | Нагрузка |
|---|---|
| smoke | 1 VU, 3 итерации |
| baseline | Возрастание нагрузки до 100 VU, 140 секунд |
| failover | Аналогичная нагрузка с отключённым Catalog-1 |
| stable | Постоянная нагрузка 20 VU, 120 секунд |

### Подготовка

```powershell
docker pull grafana/k6:1.0.0

New-Item -ItemType Directory -Force load-tests/results
```

Включение нагрузочного режима API Gateway:

```powershell
docker compose -f docker-compose.yml -f docker-compose.load.yml up -d --wait --wait-timeout 300
```

В этом режиме повышаются только лимиты
количества запросов.

JWT-аутентификация и RBAC остаются включёнными.

### Определение Docker-сети

```powershell
$root = (Get-Location).Path

$gatewayId = docker compose ps -q api-gateway

$network = docker inspect --format '{{range $name, $network := .NetworkSettings.Networks}}{{$name}}{{end}}' $gatewayId
```

### Smoke Test

```powershell
docker run --rm `
    --network $network `
    --mount "type=bind,source=$root\load-tests,target=/scripts,readonly" `
    -e MODE=smoke `
    -e BASE_URL=http://api-gateway:8000 `
    grafana/k6:1.0.0 run `
    /scripts/business-flow.js
```

### Запуск основного испытания

```powershell
$mode = "baseline"

docker run --name "ais-k6-$mode" `
    --network $network `
    --mount "type=bind,source=$root\load-tests,target=/scripts,readonly" `
    -e "MODE=$mode" `
    -e BASE_URL=http://api-gateway:8000 `
    grafana/k6:1.0.0 run `
    "--summary-export=/tmp/$mode-summary.json" `
    --out "json=/tmp/$mode-metrics.json" `
    /scripts/business-flow.js
```

### Экспорт результатов

```powershell
docker cp "ais-k6-${mode}:/tmp/$mode-summary.json" "./load-tests/results/$mode-summary.json"

docker cp "ais-k6-${mode}:/tmp/$mode-metrics.json" "./load-tests/results/$mode-metrics.json"
```

После сохранения файлов:

```powershell
docker rm "ais-k6-$mode"
```

Для испытания постоянной нагрузки
используется `$mode = "stable"`.

Для испытания при отказе используется
`$mode = "failover"`.

### Испытание отказоустойчивости

Перед запуском теста failover:

```powershell
docker compose stop catalog-1
```

В течение испытания не следует запускать
всю инфраструктуру повторно.

После завершения теста:

```powershell
docker compose up -d --no-deps --wait catalog-1
```

### Возврат штатного режима

После завершения нагрузочных испытаний:

```powershell
docker compose up -d --no-deps --wait api-gateway
```

Штатные лимиты:

- 100 общих запросов за 15 минут.
- 5 попыток входа за 15 минут.

## 13. Результаты нагрузочного тестирования

| Показатель | Baseline | Failover | Stable |
|---|---:|---:|---:|
| Максимум VU | 100 | 100 | 20 |
| Реплик Catalog | 2 | 1 | 2 |
| HTTP-запросов основной нагрузки | 3021 | 3186 | 2538 |
| Средний RPS | 21,22 | 22,36 | 20,60 |
| p50, мс | 3198,58 | 2990,51 | 488,83 |
| p95, мс | 4656,93 | 4845,96 | 1398,17 |
| p99, мс | 5572,11 | 5778,68 | 1961,31 |
| Error Rate | 0% | 0% | 0% |
| Создано заказов | 1007 | 1062 | 846 |
| Business Success | 100% | 100% | 100% |
| Exit Code | 99 | 99 | 0 |

Итоговые JSON-результаты:

- [Baseline](load-tests/results/baseline-summary.json)
- [Failover](load-tests/results/failover-summary.json)
- [Stable](load-tests/results/stable-summary.json)
- [Smoke Test](load-tests/results/smoke-summary.json)

### Выводы

При отключении Catalog-1 система продолжила
обрабатывать запросы через Catalog-2.

В двух испытаниях до 100 VU успешно выполнено
6207 HTTP-запросов основной нагрузки.

Все 2069 созданных заказов были оплачены,
что подтверждено бизнес-метриками Grafana.

Однако при высокой нагрузке был превышен
выбранный порог p95 в 2000 мс.

При постоянной нагрузке 20 VU получены:

- 20,60 RPS.
- p95 = 1398,17 мс.
- Error Rate = 0%.
- Business Success = 100%.

Все установленные пороги режима stable
успешно пройдены.

Максимальный наблюдаемый RPS в десятисекундном
интервале Baseline составил 27,5.

Абсолютный предел устойчивой производительности
не установлен.

## 14. Результаты автоматических проверок ЛР9

| Группа проверок | Результат |
|---|---:|
| Retry RabbitMQ | 6/6 |
| Инфраструктура | 20/20 |
| Service Discovery | 6/6 |
| Nginx Failover | 11/11 |
| Конфигурация Rate Limiting | 7/7 |
| Нагрузочный дашборд | 16/16 |
| Всего | 66/66 |

Результаты получены при последовательном
выполнении наборов тестов в ходе разработки.

Общий прогон всех тестов после объединения
изменений выполняется отдельно.

## 15. Ограничения и дальнейшее развитие

- Auth и Catalog используют In-Memory хранилища.
- PostgreSQL не имеет репликации.
- Kafka и RabbitMQ развёрнуты в одном экземпляре.
- Оплата и уведомления имитируются.
- При высокой нагрузке наблюдается рост задержек.
- Rate Limiting использует локальные счётчики.
- Проверки состояния не гарантируют выполнение
  каждой бизнес-операции.
- Consul работает в учебном dev-режиме.
- Динамическое DNS-разрешение Nginx настроено,
  но изменение IP JWT Validator в проведённых
  испытаниях не наблюдалось.

Возможные направления оптимизации:

- Профилирование CPU и задержек Auth Service.
- Масштабирование Auth Service.
- Повторное использование HTTP-соединений.
- Пул соединений PostgreSQL.
- Репликация базы данных и брокеров.
- Расширение мониторинга ресурсов.
- Дополнительные нагрузочные испытания.



## 16. Финальная интеграционная проверка

После объединения разработанных компонентов
выполнены сквозные E2E-тесты:

- Успешная оплата — CONFIRMED.
- Неуспешная оплата — CANCELLED.
- Результат: 2 passed in 34.38s.
- Jaeger: 30 и 31 спан соответственно.

Проверено развёртывание системы в отдельном
Docker Compose проекте с новыми контейнерами,
сетью и именованными volumes.

Результат: 24/24 контейнера в состоянии healthy.

Испытание проведено на текущем компьютере
с возможным использованием кэша Docker-образов.
