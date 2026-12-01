
$ErrorActionPreference = "Stop"

$baseUrl = "http://localhost:8090"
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

function Invoke-CatalogRequests {
    param(
        [int]$Count,
        [hashtable]$Headers
    )

    for ($i = 1; $i -le $Count; $i++) {
        $timer = [System.Diagnostics.Stopwatch]::StartNew()

        try {
            $response = Invoke-RestMethod `
                -Uri "$baseUrl/catalog/products" `
                -Headers $Headers `
                -TimeoutSec 10

            $timer.Stop()

            [PSCustomObject]@{
                Request = $i
                Status = 200
                Instance = $response.instance_id
                LatencyMs = $timer.ElapsedMilliseconds
            }
        }
        catch {
            $timer.Stop()

            [PSCustomObject]@{
                Request = $i
                Status = "ERROR"
                Instance = "-"
                LatencyMs = $timer.ElapsedMilliseconds
            }
        }

        Start-Sleep -Milliseconds 300
    }
}

Write-Host "`n=== AIS LAB 9 NGINX FAILOVER TESTS ===" `
    -ForegroundColor Cyan

# Registration and authentication

$stamp = [guid]::NewGuid().ToString("N").Substring(0, 12)
$email = "failover_$stamp@example.com"
$password = "Lab9Test123!"

$registerBody = @{
    username = "failover_$stamp"
    email = $email
    password = $password
    phone = "+79$(Get-Random -Minimum 100000000 -Maximum 999999999)"
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "$baseUrl/auth/register" `
    -Method Post `
    -ContentType "application/json" `
    -Body $registerBody | Out-Null

$loginBody = @{
    email = $email
    password = $password
} | ConvertTo-Json

$login = Invoke-RestMethod `
    -Uri "$baseUrl/auth/login" `
    -Method Post `
    -ContentType "application/json" `
    -Body $loginBody

Assert-Check (
    -not [string]::IsNullOrWhiteSpace($login.access_token)
) "JWT token received"

$headers = @{
    Authorization = "Bearer $($login.access_token)"
}

# Save Nginx state

$nginxIdBefore = docker compose ps -q nginx

$nginxStartedBefore = docker inspect `
    --format '{{.State.StartedAt}}' `
    $nginxIdBefore

# Test 1. Normal balancing

Write-Host "`n=== NORMAL OPERATION ===" `
    -ForegroundColor Cyan

$normal = @(Invoke-CatalogRequests `
    -Count 10 `
    -Headers $headers)

$normal | Format-Table -AutoSize

Assert-Check (
    @($normal | Where-Object {
        $_.Status -eq 200
    }).Count -eq 10
) "All normal requests succeeded"

$normalInstances = @(
    $normal.Instance | Sort-Object -Unique
)

Assert-Check (
    ($normalInstances.Count -eq 2) -and
    ($normalInstances -contains "catalog-1") -and
    ($normalInstances -contains "catalog-2")
) "Both Catalog replicas serve requests"

# Test 2. Catalog failure

try {
    Write-Host "`n=== CATALOG FAILURE ===" `
        -ForegroundColor Cyan

    docker compose stop catalog-1

    if ($LASTEXITCODE -ne 0) {
        throw "Failed to stop catalog-1"
    }

    $failure = @(Invoke-CatalogRequests `
        -Count 20 `
        -Headers $headers)

    $failure | Format-Table -AutoSize

    Assert-Check (
        @($failure | Where-Object {
            $_.Status -eq 200
        }).Count -eq 20
    ) "All requests succeeded during Catalog failure"

    Assert-Check (
        @($failure | Where-Object {
            $_.Instance -eq "catalog-2"
        }).Count -eq 20
    ) "Catalog-2 handled all requests"
}
finally {
    Write-Host "`n=== RESTORING CATALOG-1 ===" `
        -ForegroundColor Cyan

    docker compose up -d --no-deps --wait `
        --wait-timeout 120 catalog-1

    if ($LASTEXITCODE -ne 0) {
        throw "Failed to restore catalog-1"
    }

    Start-Sleep -Seconds 15
}

# Test 3. Catalog recovery

Write-Host "`n=== CATALOG RECOVERY ===" `
    -ForegroundColor Cyan

$recovery = @(Invoke-CatalogRequests `
    -Count 10 `
    -Headers $headers)

$recovery | Format-Table -AutoSize

Assert-Check (
    @($recovery | Where-Object {
        $_.Status -eq 200
    }).Count -eq 10
) "All requests succeeded after recovery"

$recoveryInstances = @(
    $recovery.Instance | Sort-Object -Unique
)

Assert-Check (
    ($recoveryInstances.Count -eq 2) -and
    ($recoveryInstances -contains "catalog-1") -and
    ($recoveryInstances -contains "catalog-2")
) "Both Catalog replicas recovered"

# Test 4. JWT Validator recreation

Write-Host "`n=== JWT VALIDATOR RECREATION ===" `
    -ForegroundColor Cyan

$jwtIdBefore = docker compose ps -q jwt-validator

$jwtIpBefore = docker inspect `
    --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' `
    $jwtIdBefore

docker compose up -d --no-deps --force-recreate `
    --wait --wait-timeout 120 jwt-validator

if ($LASTEXITCODE -ne 0) {
    throw "Failed to recreate JWT Validator"
}

Start-Sleep -Seconds 15

$jwtIdAfter = docker compose ps -q jwt-validator

$jwtIpAfter = docker inspect `
    --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' `
    $jwtIdAfter

Assert-Check (
    $jwtIdBefore -ne $jwtIdAfter
) "JWT Validator container was recreated"

Write-Host "JWT IP before: $jwtIpBefore"
Write-Host "JWT IP after:  $jwtIpAfter"

if ($jwtIpBefore -eq $jwtIpAfter) {
    Write-Host "[INFO] IP address unchanged" `
        -ForegroundColor Yellow
}
else {
    Write-Host "[INFO] IP address changed" `
        -ForegroundColor Cyan
}

$jwtResults = @(Invoke-CatalogRequests `
    -Count 10 `
    -Headers $headers)

$jwtResults | Format-Table -AutoSize

Assert-Check (
    @($jwtResults | Where-Object {
        $_.Status -eq 200
    }).Count -eq 10
) "Protected requests work after JWT recreation"

# Test 5. Nginx was not restarted

$nginxIdAfter = docker compose ps -q nginx

$nginxStartedAfter = docker inspect `
    --format '{{.State.StartedAt}}' `
    $nginxIdAfter

Assert-Check (
    ($nginxIdBefore -eq $nginxIdAfter) -and
    ($nginxStartedBefore -eq $nginxStartedAfter)
) "Nginx was not restarted during tests"

# Test 6. JWT security regression

$statusCode = 0

try {
    $response = Invoke-WebRequest `
        -Uri "$baseUrl/catalog/products" `
        -UseBasicParsing `
        -TimeoutSec 10

    $statusCode = [int]$response.StatusCode
}
catch {
    if ($null -eq $_.Exception.Response) {
        throw
    }

    $statusCode = [int]$_.Exception.Response.StatusCode
}

Assert-Check (
    $statusCode -eq 401
) "Requests without JWT are rejected"

# Summary

Write-Host "`n================================" `
    -ForegroundColor Cyan

Write-Host "PASSED: $script:passed" `
    -ForegroundColor Green

Write-Host "ALL NGINX FAILOVER TESTS PASSED" `
    -ForegroundColor Green
