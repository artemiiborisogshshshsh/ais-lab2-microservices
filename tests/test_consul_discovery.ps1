Write-Host "`n=== AIS LAB 9 CONSUL DISCOVERY TEST ===" -ForegroundColor Cyan

$ErrorActionPreference = "Stop"

function Pass($message) {
    Write-Host "[PASS] $message" -ForegroundColor Green
}

function Fail($message) {
    Write-Host "[FAIL] $message" -ForegroundColor Red
    exit 1
}

try {
    docker compose config --quiet
    Pass "Docker Compose configuration is valid"
}
catch {
    Fail "Docker Compose configuration is invalid"
}

try {
    $services = Invoke-RestMethod "http://localhost:8500/v1/agent/services"
    Pass "Consul API /v1/agent/services is available"
}
catch {
    Fail "Consul API is unavailable"
}

$serviceValues = $services.PSObject.Properties.Value

$catalogInstances = $serviceValues | Where-Object { $_.Service -eq "catalog" }

if ($catalogInstances.Count -eq 2) {
    Pass "Catalog service has 2 registered instances"
}
else {
    Fail "Expected 2 catalog instances, got $($catalogInstances.Count)"
}

$catalogIds = $catalogInstances | Select-Object -ExpandProperty ID

Write-Host "`nRegistered catalog instances:" -ForegroundColor Cyan
$catalogInstances | Select-Object ID, Service, Address, Port | Format-Table -AutoSize

try {
    $checks = Invoke-RestMethod "http://localhost:8500/v1/agent/checks"
    Pass "Consul API /v1/agent/checks is available"
}
catch {
    Fail "Failed to get Consul checks"
}

$checkValues = $checks.PSObject.Properties.Value

foreach ($catalogId in $catalogIds) {
    $check = $checkValues | Where-Object { $_.ServiceID -eq $catalogId }

    if (-not $check) {
        Fail "No health check found for $catalogId"
    }

    if ($check.Status -eq "passing") {
        Pass "$catalogId health check is passing"
    }
    else {
        Fail "$catalogId health check status is $($check.Status)"
    }
}

Write-Host "`nAll Consul discovery checks passed." -ForegroundColor Green