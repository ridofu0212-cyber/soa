[CmdletBinding()]
param(
    [ValidateRange(1, 65535)][int]$Port = 8085,
    [ValidatePattern('^f168_demo_[a-z0-9][a-z0-9_-]*$')][string]$Project = 'f168_demo_phase5'
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$root = Split-Path $PSScriptRoot -Parent
$savedPort = [Environment]::GetEnvironmentVariable('F168_GATEWAY_PORT', 'Process')
Push-Location $root
try {
    if (-not (Test-Path -LiteralPath '.env')) { throw 'Create the local .env with init-env.ps1 and fill ADMIN_*, DEMO_CUSTOMER_* and SMTP_*.' }
    $engine = @(& docker version --format '{{.Server.Os}}' 2>$null)
    if ($LASTEXITCODE -ne 0 -or ($engine -join '').Trim() -ne 'linux') { throw 'Start Docker Desktop with Linux containers.' }
    $version = @(& docker compose version --short 2>$null)
    if ($LASTEXITCODE -ne 0 -or ($version -join '').Trim() -notmatch '^v?(?:[2-9]|[1-9][0-9]+)\.') { throw 'Docker Compose major >= 2 is required.' }
    $help = @(& docker compose up --help 2>$null)
    if ($LASTEXITCODE -ne 0 -or ($help -join ' ') -notmatch '--wait') { throw 'Docker Compose must support up --wait.' }
    $env:F168_GATEWAY_PORT = [string]$Port
    $compose = @('compose', '-p', $Project, '--env-file', '.env', '-f', 'docker-compose.yml', '-f', 'scripts/compose.phase5-demo.yml')
    & docker @compose config -q
    if ($LASTEXITCODE -ne 0) { throw 'Check the local .env and Compose configuration.' }
    & docker @compose up --build -d --wait --wait-timeout 180
    if ($LASTEXITCODE -ne 0) { throw 'Demo stack did not become healthy. Check the port and Docker Desktop.' }
    foreach ($service in 'user-service', 'loan-service') {
        & docker @compose exec -T -e F168_DEMO_SEED=1 $service python seed_demo.py
        if ($LASTEXITCODE -ne 0) { throw "Demo seed failed in $service. See the configuration or conflict message above." }
    }
    Write-Host "Demo ready at http://localhost:$Port (project $Project). Sign in with the Admin or Customer configured in .env."
    Write-Host 'Demo volumes are kept for the next run.'
} finally {
    [Environment]::SetEnvironmentVariable('F168_GATEWAY_PORT', $savedPort, 'Process')
    Pop-Location
}
