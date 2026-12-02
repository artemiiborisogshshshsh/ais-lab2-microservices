
$ErrorActionPreference = "Stop"
$script:passed = 0

function Assert-Check {
    param(
        [bool]$Condition,
        [string]$Name
    )

    if (-not $Condition) {
        Write-Host "[FAIL] $Name" -ForegroundColor Red
        throw $Name
    }

    $script:passed++
    Write-Host "[PASS] $Name" -ForegroundColor Green
}

Write-Host "`n=== AIS LAB 9 LOAD DASHBOARD TESTS ===" `
    -ForegroundColor Cyan

# 1. Grafana availability

$health = Invoke-RestMethod `
    "http://localhost:3000/api/health"

Assert-Check ($health.database -eq "ok") `
    "Grafana is available"

# 2. Dashboard configuration inside container

$content = docker compose exec -T grafana `
    cat /var/lib/grafana/dashboards/load-testing.json

Assert-Check ($LASTEXITCODE -eq 0) `
    "Dashboard file exists inside Grafana container"

$dashboard = ($content -join "`n") | ConvertFrom-Json

Assert-Check ($dashboard.uid -eq "ais-load-testing") `
    "Dashboard UID is correct"

Assert-Check ($dashboard.panels.Count -eq 8) `
    "Dashboard contains 8 panels"

# 3. Check all PromQL expressions

foreach ($panel in $dashboard.panels) {

    foreach ($target in $panel.targets) {

        $query = [uri]::EscapeDataString(
            $target.expr
        )

        $result = Invoke-RestMethod `
            -Uri "http://localhost:9090/api/v1/query?query=$query" `
            -TimeoutSec 15

        Assert-Check (
            $result.status -eq "success" -and
            $result.data.resultType -eq "vector"
        ) "$($panel.title) - query $($target.refId)"
    }
}

# 4. Summary

Write-Host "`n================================" `
    -ForegroundColor Cyan

Write-Host "PASSED: $script:passed" `
    -ForegroundColor Green

Write-Host "ALL LOAD DASHBOARD TESTS PASSED" `
    -ForegroundColor Green
