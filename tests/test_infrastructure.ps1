
$ErrorActionPreference = "Stop"

$script:passed = 0

function Assert-Check {
    param(
        [bool]$Condition,
        [string]$Name
    )

    if (-not $Condition) {
        Write-Host "[FAIL] $Name" -ForegroundColor Red
        throw "Infrastructure test failed"
    }

    $script:passed++
    Write-Host "[PASS] $Name" -ForegroundColor Green
}

Write-Host "`n=== AIS LAB 9 INFRASTRUCTURE TESTS ===" `
    -ForegroundColor Cyan

# 1. Docker Compose configuration

docker compose config --quiet

Assert-Check ($LASTEXITCODE -eq 0) `
    "Docker Compose configuration is valid"

# 2. Container status

$containers = @(
    docker compose ps -a --format json |
        ForEach-Object { $_ | ConvertFrom-Json }
)

Assert-Check ($containers.Count -eq 24) `
    "All 24 containers exist"

$running = @(
    $containers | Where-Object {
        $_.State -eq "running"
    }
)

Assert-Check ($running.Count -eq 24) `
    "All 24 containers are running"

$healthy = @(
    $containers | Where-Object {
        $_.Health -eq "healthy"
    }
)

Assert-Check ($healthy.Count -eq 24) `
    "All 24 containers are healthy"

# 3. API Gateway

$gateway = Invoke-RestMethod `
    "http://localhost:8090/health/live"

Assert-Check ($gateway.status -eq "ok") `
    "API Gateway health endpoint"

Assert-Check ($gateway.service -eq "api-gateway") `
    "API Gateway service identification"

# 4. PostgreSQL

docker compose exec -T postgres `
    pg_isready -U orders_app -d orders_db

Assert-Check ($LASTEXITCODE -eq 0) `
    "PostgreSQL accepts connections"

# 5. RabbitMQ

docker compose exec -T rabbitmq `
    rabbitmq-diagnostics -q check_running

Assert-Check ($LASTEXITCODE -eq 0) `
    "RabbitMQ application is running"

docker compose exec -T rabbitmq `
    rabbitmq-diagnostics -q check_port_connectivity

Assert-Check ($LASTEXITCODE -eq 0) `
    "RabbitMQ ports are available"

$queues = docker compose exec -T rabbitmq `
    rabbitmqctl list_queues name consumers

Assert-Check ($LASTEXITCODE -eq 0) `
    "RabbitMQ queues can be inspected"

$queueText = $queues -join "`n"

foreach ($queue in @(
    "lab4.payment",
    "lab4.notification",
    "lab4.order"
)) {
    $pattern = "(?m)^" +
        [regex]::Escape($queue) +
        "\s+[1-9]\d*\s*$"

    Assert-Check ($queueText -match $pattern) `
        "Active consumer: $queue"
}

# 6. Consul

$leader = Invoke-RestMethod `
    "http://localhost:8500/v1/status/leader"

Assert-Check (-not [string]::IsNullOrWhiteSpace($leader)) `
    "Consul leader is available"

# 7. Prometheus

$targets = Invoke-RestMethod `
    "http://localhost:9090/api/v1/targets"

$active = @($targets.data.activeTargets)

Assert-Check ($active.Count -eq 14) `
    "Prometheus contains 14 targets"

$up = @(
    $active | Where-Object {
        $_.health -eq "up"
    }
)

Assert-Check ($up.Count -eq 14) `
    "All Prometheus targets are UP"

# 8. Grafana

$grafana = Invoke-RestMethod `
    "http://localhost:3000/api/health"

Assert-Check ($grafana.database -eq "ok") `
    "Grafana database is available"

# 9. Loki

$loki = Invoke-WebRequest `
    -Uri "http://localhost:3100/ready" `
    -UseBasicParsing

Assert-Check ($loki.StatusCode -eq 200) `
    "Loki is ready"

# 10. Rate Limiting

$response = Invoke-WebRequest `
    -Uri "http://localhost:8090/health/live" `
    -UseBasicParsing

Assert-Check (
    $null -eq $response.Headers["X-RateLimit-Limit"]
) "Health checks bypass Rate Limiting"

# 11. HTTP metrics

$metrics = Invoke-WebRequest `
    -Uri "http://localhost:8090/metrics" `
    -UseBasicParsing

Assert-Check (
    $metrics.Content -notmatch 'endpoint="/health/live"'
) "Health checks are excluded from HTTP metrics"

Write-Host "`n==============================" `
    -ForegroundColor Cyan

Write-Host "PASSED: $script:passed" `
    -ForegroundColor Green

Write-Host "ALL INFRASTRUCTURE TESTS PASSED" `
    -ForegroundColor Green
