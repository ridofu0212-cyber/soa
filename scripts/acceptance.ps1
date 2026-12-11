[CmdletBinding()]
param(
    [ValidateRange(0, 65535)]
    [int]$Port = 0,
    [ValidateSet('Phase3', 'Phase4', 'Phase5', 'Phase51', 'Phase52', 'Gmail')]
    [string]$Mode = 'Phase4'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$project = 'f168_' + $Mode.ToLowerInvariant() + '_test_' + [guid]::NewGuid().ToString('N').Substring(0, 12)
$results = [ordered]@{}
$pytestPassed = @{}
$groups = @('Docker', 'Compose / 7 Healthy', 'Seed / fixtures', 'User regression',
                  'Loan schema / schedule / rollback / C3', 'Payment regression', 'Gateway regression',
                  'Loan HTTP / C1-C2-C3', 'Request-ID across Gateway-Loan-User', 'User outage / recovery',
                  'Test project cleanup')
if ($Mode -in 'Phase4', 'Phase5', 'Phase51', 'Phase52') {
    $groups = @($groups[0..9]) + @('Payment PostgreSQL', 'Payment fixtures', 'Payment HTTP C4/C5',
        'Payment User outage', 'Payment Loan outage', 'Loan DB audit', 'Request-ID across four services', 'Test project cleanup')
} elseif ($Mode -eq 'Gmail') {
    $groups = @('Docker', 'Compose / 7 Healthy', 'Payment fixtures', 'Gmail delivery', 'Payment and replay',
                'Loan DB audit', 'Test project cleanup')
}
if ($Mode -in 'Phase5', 'Phase51', 'Phase52') {
    $groups = @($groups[0..($groups.Length - 2)]) + @('Demo seed repeat', 'SPA routes and demo APIs', 'Test project cleanup')
}
if ($Mode -in 'Phase51', 'Phase52') {
    $groups = @($groups[0..($groups.Length - 2)]) + @('BR-01 fixed loan terms', 'Test project cleanup')
}
if ($Mode -eq 'Phase52') {
    $groups = @($groups[0..($groups.Length - 2)]) + @('User Profile API', 'User schema upgrade', 'Financial SVG assets',
        'Test project cleanup')
}
foreach ($name in $groups) {
    $results[$name] = [pscustomobject]@{ Status = 'SKIP'; Detail = 'Dependency not ready' }
}
$envFile = $null
$ownedProject = $false
$oldEnv = @{}

function Set-Result([string]$Name, [string]$Status, [string]$Detail) {
    $results[$Name] = [pscustomobject]@{ Status = $Status; Detail = $Detail }
}

function Invoke-Docker([string[]]$Arguments) {
    # Capture raw output. Only allowlisted counts/labels are printed below.
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    $lines = @(& docker @Arguments 2>&1 | ForEach-Object { $_.ToString() })
    $code = $LASTEXITCODE
    return [pscustomobject]@{ ExitCode = $code; Lines = $lines; Output = ($lines -join "`n") }
}

function Set-PrivateEnv([string]$Name, [string]$Value) {
    if (-not $oldEnv.ContainsKey($Name)) {
        $oldEnv[$Name] = [Environment]::GetEnvironmentVariable($Name, 'Process')
    }
    [Environment]::SetEnvironmentVariable($Name, $Value, 'Process')
}

function New-Secret {
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $bytes = New-Object byte[] 32
        $random.GetBytes($bytes)
        return [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
    } finally { $random.Dispose() }
}

function Run-Pytest([string]$Name, [int]$Minimum, [string[]]$DockerArgs, [string[]]$Targets) {
    $pytest = @('python', '-m', 'pytest', '-q', '-rN', '--tb=no', '-p', 'no:cacheprovider')
    $run = Invoke-Docker ($compose + $DockerArgs + $pytest + $Targets)
    $counts = @([regex]::Matches($run.Output, '\b\d+ (?:passed|failed|skipped|errors?|deselected)\b') |
        ForEach-Object { $_.Value })
    $detail = if ($counts.Count) { $counts -join ', ' } else { "pytest exit=$($run.ExitCode)" }
    $passed = [regex]::Match($run.Output, '\b(\d+) passed\b')
    if ($passed.Success) { $pytestPassed[$Name] = [int]$passed.Groups[1].Value }
    if ($run.ExitCode -eq 0 -and $passed.Success -and [int]$passed.Groups[1].Value -ge $Minimum -and
        $run.Output -notmatch '\b[1-9]\d* (?:failed|skipped|errors?)\b') {
        Set-Result $Name PASS $detail
        return $true
    }
    Set-Result $Name FAIL $detail
    return $false
}

function Read-Private([string]$Prompt) {
    $secret = Read-Host -Prompt $Prompt -AsSecureString
    try { return [Net.NetworkCredential]::new('', $secret).Password } finally { $secret.Dispose() }
}

function Get-SmokeSetting([string]$Name) {
    $value = [Environment]::GetEnvironmentVariable($Name, 'Process')
    if ($value) { return $value }
    $dotenv = Join-Path $root '.env'
    if (Test-Path -LiteralPath $dotenv) {
        foreach ($line in [IO.File]::ReadAllLines($dotenv)) {
            if ($line -match ('^\s*' + $Name + '\s*=\s*(.*?)\s*$')) {
                return $Matches[1].Trim('"').Trim("'")
            }
        }
    }
    return ''
}

function Invoke-Fixture([string]$Service, [string]$Module, [string[]]$Steps) {
    $call = @('exec', '-T', '-e', 'F168_PHASE4_ISOLATED=1', '-e', 'F168_TEST_PASSWORD',
              '-e', 'F168_SMOKE_EMAIL', $Service, 'python', '-m', $Module) + $Steps
    return Invoke-Docker ($compose + $call)
}

Push-Location $root
try {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Set-Result 'Docker' BLOCKED 'docker CLI is unavailable'
        throw 'Preflight'
    }
    $server = Invoke-Docker @('version', '--format', '{{.Server.Os}}')
    $composeVersion = Invoke-Docker @('compose', 'version', '--short')
    $composeHelp = Invoke-Docker @('compose', 'up', '--help')
    if ($server.ExitCode -ne 0 -or $server.Output.Trim() -ne 'linux' -or
        $composeVersion.ExitCode -ne 0 -or $composeVersion.Output.Trim() -notmatch '^v?(?:[2-9]|[1-9][0-9]+)\.' -or
        $composeHelp.ExitCode -ne 0 -or $composeHelp.Output -notmatch '--wait') {
        Set-Result 'Docker' BLOCKED 'Start Docker Desktop Linux Engine and use Compose >=2 with --wait'
        throw 'Preflight'
    }
    Set-Result 'Docker' PASS ('Linux Engine; Compose ' + $composeVersion.Output.Trim())

    if ($Port -eq 0) {
        $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
        try {
            $listener.Start()
            $Port = $listener.LocalEndpoint.Port
        } finally { $listener.Stop() }
    }

    $envFile = [IO.Path]::GetTempFileName()
    foreach ($name in 'USER_DB_PASSWORD', 'LOAN_DB_PASSWORD', 'PAYMENT_DB_PASSWORD', 'JWT_SECRET_KEY', 'INTERNAL_TOKEN') {
        Set-PrivateEnv $name (New-Secret)
    }
    Set-PrivateEnv 'SMTP_HOST' 'smtp.gmail.com'
    Set-PrivateEnv 'SMTP_PORT' '465'
    Set-PrivateEnv 'SMTP_TIMEOUT_SECONDS' '10'
    if ($Mode -eq 'Gmail') {
        $senderAddress = Get-SmokeSetting 'SMTP_USERNAME'
        $appPassword = Get-SmokeSetting 'SMTP_APP_PASSWORD'
        $recipient = Get-SmokeSetting 'DEMO_CUSTOMER_EMAIL'
        if (-not $senderAddress) { $senderAddress = Read-Private 'Gmail SMTP address' }
        if (-not $appPassword) { $appPassword = Read-Private 'Gmail App Password' }
        if (-not $recipient) { $recipient = Read-Private 'Customer mailbox you control' }
        if (-not $senderAddress -or -not $recipient -or -not $appPassword) {
            Set-Result 'Gmail delivery' BLOCKED 'Local Gmail settings are incomplete'
            throw 'Gmail configuration'
        }
        Set-PrivateEnv 'SMTP_USERNAME' $senderAddress
        Set-PrivateEnv 'SMTP_APP_PASSWORD' ($appPassword.Replace(' ', ''))
        Set-PrivateEnv 'F168_SMOKE_EMAIL' ($recipient.Trim().ToLowerInvariant())
    } else {
        Set-PrivateEnv 'SMTP_USERNAME' ''
        Set-PrivateEnv 'SMTP_APP_PASSWORD' ''
        Set-PrivateEnv 'F168_SMOKE_EMAIL' ''
    }
    Set-PrivateEnv 'ADMIN_EMAIL' 'f168-p3-admin@example.com'
    Set-PrivateEnv 'ADMIN_PASSWORD' (New-Secret)
    Set-PrivateEnv 'F168_TEST_PASSWORD' $env:ADMIN_PASSWORD
    Set-PrivateEnv 'F168_TRACE_ID' ([guid]::NewGuid().ToString())
    Set-PrivateEnv 'USER_SERVICE_URL' 'http://user-service:8000'
    Set-PrivateEnv 'LOAN_SERVICE_URL' 'http://loan-service:8000'
    Set-PrivateEnv 'MAX_ACTIVE_LOANS' '1'
    Set-PrivateEnv 'F168_GATEWAY_PORT' ([string]$Port)

    $compose = @('compose', '--project-directory', $root, '-f', (Join-Path $root 'docker-compose.yml'),
                 '--env-file', $envFile, '-p', $project)
    if ($Mode -in 'Phase4', 'Phase5', 'Phase51', 'Phase52') {
        $compose += @('-f', (Join-Path $PSScriptRoot 'compose.phase4-test.yml'))
    }
    if ($Mode -in 'Phase5', 'Phase51', 'Phase52') {
        $compose += @('-f', (Join-Path $PSScriptRoot 'compose.phase5-demo.yml'))
        Set-PrivateEnv 'DEMO_CUSTOMER_EMAIL' 'f168-p5-demo@example.com'
        Set-PrivateEnv 'DEMO_CUSTOMER_PASSWORD' (New-Secret)
    }
    # Verify the unique namespace is empty before claiming ownership of its resources.
    foreach ($resource in 'container', 'volume', 'network') {
        $argsForList = @($resource, 'ls', '-q', '--filter', "label=com.docker.compose.project=$project")
        if ($resource -eq 'container') { $argsForList += '-a' }
        $existing = Invoke-Docker $argsForList
        if ($existing.ExitCode -ne 0 -or $existing.Output.Trim()) {
            Set-Result 'Compose / 7 Healthy' BLOCKED 'Could not confirm an empty test project'
            throw 'Isolation'
        }
    }
    $config = Invoke-Docker ($compose + @('config', '-q'))
    if ($config.ExitCode -ne 0) {
        Set-Result 'Compose / 7 Healthy' FAIL 'Compose config validation failed'
        throw 'Compose configuration'
    }
    $ownedProject = $true
    Write-Host "Testing $project on localhost:$Port. This can take several minutes."
    $started = Invoke-Docker ($compose + @('up', '--build', '-d', '--wait', '--wait-timeout', '180'))
    $running = Invoke-Docker ($compose + @('ps', '--status', 'running', '-q'))
    if ($started.ExitCode -ne 0 -or $running.ExitCode -ne 0 -or $running.Lines.Count -ne 7) {
        Set-Result 'Compose / 7 Healthy' FAIL 'Build/start did not reach 7 running healthy services'
        throw 'Compose startup'
    }
    Set-Result 'Compose / 7 Healthy' PASS '7/7 running and healthy'

    if ($Mode -in 'Phase5', 'Phase51', 'Phase52') {
        $demoReady = $true
        foreach ($created in 1, 0) {
            $userDemo = Invoke-Docker ($compose + @('exec', '-T', '-e', 'F168_DEMO_SEED=1', 'user-service', 'python', 'seed_demo.py'))
            $loanDemo = Invoke-Docker ($compose + @('exec', '-T', '-e', 'F168_DEMO_SEED=1', 'loan-service', 'python', 'seed_demo.py'))
            if ($userDemo.ExitCode -ne 0 -or $loanDemo.ExitCode -ne 0 -or $userDemo.Output -notmatch "Demo Customer: created=$created" -or
                $loanDemo.Output -notmatch "Demo loan: created=$created") { $demoReady = $false }
        }
        if (-not $demoReady) {
            Set-Result 'Demo seed repeat' FAIL 'Demo creation or idempotent re-run failed'
            throw 'Demo seed'
        }
        Set-Result 'Demo seed repeat' PASS 'Customer/loan created once'
        $null = Run-Pytest 'SPA routes and demo APIs' 9 @('run', '--rm', '--no-deps', '-T',
            '-e', 'F168_GATEWAY_URL=http://gateway:8080', '-v', './tests:/checks:ro', 'user-service'
        ) @('/checks/test_frontend_delivery.py')
    }

    if ($Mode -ne 'Gmail') {
        $seed1 = Invoke-Docker ($compose + @('exec', '-T', 'loan-service', 'python', 'seed.py'))
        $seed2 = Invoke-Docker ($compose + @('exec', '-T', 'loan-service', 'python', 'seed.py'))
        $fixtures = Invoke-Docker ($compose + @('exec', '-T', '-e', 'F168_PHASE3_ISOLATED=1',
                                              'user-service', 'python', '-m', 'tests.phase3_fixture'))
        $firstSeed = if ($Mode -in 'Phase5', 'Phase51', 'Phase52') { 'created=0' } else { 'created=2' }
        $seedReady = $seed1.ExitCode -eq 0 -and $seed2.ExitCode -eq 0 -and $fixtures.ExitCode -eq 0 -and
                     $seed1.Output -match $firstSeed -and $seed2.Output -match 'created=0'
        if ($seedReady) {
            $seedDetail = if ($Mode -in 'Phase5', 'Phase51', 'Phase52') { 'Existing demo products retained; Phase 3 fixtures ready' } else { 'Loan seed 2 then 0; verified test Customers and Admin ready' }
            Set-Result 'Seed / fixtures' PASS $seedDetail
        } else {
            Set-Result 'Seed / fixtures' FAIL 'Loan seed or User fixtures failed'
        }

        $null = Run-Pytest 'User regression' 35 @('exec', '-T', 'user-service') @('tests/test_foundation.py', 'tests/test_phase2.py')
        $null = Run-Pytest 'Loan schema / schedule / rollback / C3' 26 @(
            'exec', '-T', '-e', 'F168_PHASE3_ISOLATED=1', 'loan-service'
        ) @('tests/test_foundation.py', 'tests/test_schedule.py', 'tests/test_transactions.py')
        $null = Run-Pytest 'Payment regression' 5 @('exec', '-T', 'payment-service') @('tests/test_foundation.py')
        $null = Run-Pytest 'Gateway regression' 34 @(
            'run', '--rm', '--no-deps', '-T', '-e', 'F168_GATEWAY_URL=http://gateway:8080',
            '-v', './tests:/checks:ro', 'user-service'
        ) @('/checks/test_gateway.py')

        if ($seedReady) {
            $liveOk = Run-Pytest 'Loan HTTP / C1-C2-C3' 7 @(
                'exec', '-T', '-e', 'F168_PHASE3_LIVE=1', '-e', 'F168_TEST_PASSWORD',
                '-e', 'F168_TRACE_ID', 'loan-service'
            ) @('tests/test_live.py')
            if ($liveOk) {
                $traceFound = $true
                foreach ($service in 'gateway', 'loan-service', 'user-service') {
                    $logs = Invoke-Docker ($compose + @('logs', '--no-color', $service))
                    if ($logs.ExitCode -ne 0 -or -not $logs.Output.Contains($env:F168_TRACE_ID)) {
                        $traceFound = $false
                    }
                }
                if ($traceFound) {
                    Set-Result 'Request-ID across Gateway-Loan-User' PASS 'Same request ID in all three logs'
                } else {
                    Set-Result 'Request-ID across Gateway-Loan-User' FAIL 'Request ID missing from one or more logs'
                }
            }

            $stop = Invoke-Docker ($compose + @('stop', 'user-service'))
            if ($stop.ExitCode -eq 0) {
                $outageOk = Run-Pytest 'User outage / recovery' 1 @(
                    'exec', '-T', '-e', 'F168_EXPECT_USER_DOWN=1', 'loan-service'
                ) @('tests/test_user_down_live.py')
                $start = Invoke-Docker ($compose + @('up', '-d', '--wait', '--wait-timeout', '90', 'user-service'))
                if ($start.ExitCode -ne 0) {
                    Set-Result 'User outage / recovery' FAIL 'User Service did not return to healthy'
                } elseif ($outageOk) {
                    Set-Result 'User outage / recovery' PASS '1 passed; HTTP 503, no application write, User healthy again'
                }
            } else {
                Set-Result 'User outage / recovery' FAIL 'Could not stop isolated User Service'
            }
        }
    }
    if ($Mode -ne 'Phase3') {
        if ($Mode -in 'Phase4', 'Phase5', 'Phase51', 'Phase52') {
            $null = Run-Pytest 'Payment PostgreSQL' 23 @('exec', '-T', 'payment-service') @('tests/test_payment.py')
        } else {
            $seed = Invoke-Docker ($compose + @('exec', '-T', 'loan-service', 'python', 'seed.py'))
            if ($seed.ExitCode -ne 0) {
                Set-Result 'Payment fixtures' FAIL 'Loan seed failed'
                throw 'Seed'
            }
        }
        $userFixture = Invoke-Fixture 'user-service' 'tests.phase4_fixture' @()
        $loanFixture = Invoke-Fixture 'loan-service' 'tests.phase4_fixture' @('prepare')
        if ($userFixture.ExitCode -ne 0 -or $loanFixture.ExitCode -ne 0) {
            Set-Result 'Payment fixtures' FAIL 'Could not prepare verified customers and due loans'
            throw 'Fixtures'
        }
        Set-Result 'Payment fixtures' PASS 'Verified customer accounts and three due installments per loan'
        if ($Mode -eq 'Gmail') {
            $sent = Invoke-Fixture 'payment-service' 'tests.smoke' @('send')
            if ($sent.ExitCode -ne 0) {
                if ($sent.ExitCode -eq 2) { Set-Result 'Gmail delivery' BLOCKED 'SMTP delivery failed; check Gmail settings and connectivity' }
                else { Set-Result 'Gmail delivery' FAIL 'OTP request or fixture assertion failed' }
                throw 'SMTP'
            }
            $otpInput = Read-Private 'Enter the six-digit payment OTP from Gmail'
            if ($otpInput -notmatch '^[0-9]{6}$') {
                Set-Result 'Gmail delivery' BLOCKED 'No six-digit code supplied'
                throw 'OTP'
            }
            # Send via stdin, never argv. Suppress raw command output.
            $call = $compose + @('exec', '-T', '-e', 'F168_PHASE4_ISOLATED=1', '-e', 'F168_TEST_PASSWORD',
                                 '-e', 'F168_SMOKE_EMAIL', 'payment-service', 'python', '-m', 'tests.smoke', 'verify')
            $verifyResult = & {
                $ErrorActionPreference = 'Continue'
                $PSNativeCommandUseErrorActionPreference = $false

                $lines = @(
                    $otpInput | & docker @call 2>&1 |
                    ForEach-Object { $_.ToString() }
                )

                $code = $LASTEXITCODE

                [pscustomobject]@{
                    ExitCode = $code
                    Lines = $lines
                }
            }
            $verifyExit = $verifyResult.ExitCode
            $otpInput = $null
            if ($verifyExit -ne 0) {
                Set-Result 'Payment and replay' FAIL 'OTP verification, settlement, history or replay assertion failed'
                throw 'Smoke'
            }
            Set-Result 'Gmail delivery' PASS 'Received code verified via Gateway'
            Set-Result 'Payment and replay' PASS 'One transaction, one successful attempt, correct balance and history'
        } else {
            foreach ($dep in 'user', 'loan') {
                $label = if ($dep -eq 'user') { 'Payment User outage' } else { 'Payment Loan outage' }
                $serviceName = "$dep-service"
                $stopDependency = Invoke-Docker ($compose + @('stop', $serviceName))
                if ($stopDependency.ExitCode -ne 0) {
                    Set-Result $label FAIL 'Could not stop isolated dependency'
                    throw 'Outage setup'
                }
                $null = Run-Pytest $label 1 @('exec', '-T', '-e', "F168_DOWN=$dep", '-e',
                    'F168_TEST_PASSWORD', 'payment-service') @('tests/test_outage.py')
                $restore = Invoke-Docker ($compose + @('up', '-d', '--wait', '--wait-timeout', '90', $serviceName))
                if ($restore.ExitCode -ne 0) {
                    Set-Result $label FAIL 'Dependency did not recover'
                    throw 'Recovery'
                }
                # Compose health does not guarantee that the Gateway has refreshed its route.
                # Wait for the public health endpoint before running dependent HTTP tests.
                $gatewayReady = $false
                for ($i = 0; $i -lt 15; $i++) {
                    $probeStatus = 0
                    try {
                        $probe = Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 -Uri "http://127.0.0.1:$Port/health/$dep"
                        $probeStatus = [int]$probe.StatusCode
                    } catch {
                        if ($_.Exception.Response) {
                            $probeStatus = [int]$_.Exception.Response.StatusCode
                        }
                    }
                    Write-Host "$serviceName via Gateway: HTTP $probeStatus"
                    if ($probeStatus -eq 200) {
                        $gatewayReady = $true
                        break
                    }
                    if ($i -lt 14) { Start-Sleep -Seconds 1 }
                }
                if (-not $gatewayReady) {
                    Set-Result $label FAIL 'Dependency healthy but Gateway recovery check did not reach HTTP 200'
                    throw 'Gateway recovery'
                }
            }
            Set-PrivateEnv 'F168_TRACE_ID' ([guid]::NewGuid().ToString())
            $liveOk = Run-Pytest 'Payment HTTP C4/C5' 4 @('exec', '-T', '-e', 'F168_TEST_PASSWORD',
                '-e', 'F168_TRACE_ID', 'payment-service') @('tests/test_live_payment.py')
            if (-not $liveOk) { throw 'Payment live' }
            $traceFound = $true
            foreach ($service in 'gateway', 'payment-service', 'user-service', 'loan-service') {
                $logs = Invoke-Docker ($compose + @('logs', '--no-color', $service))
                if ($logs.ExitCode -ne 0 -or -not $logs.Output.Contains($env:F168_TRACE_ID)) { $traceFound = $false }
            }
            if ($traceFound) { Set-Result 'Request-ID across four services' PASS 'Matched a Payment OTP request in all four logs' }
            else { Set-Result 'Request-ID across four services' FAIL 'Payment request ID missing' }
        }
        $audit = Invoke-Fixture 'loan-service' 'tests.phase4_fixture' @('audit')
        if ($audit.ExitCode -eq 0) { Set-Result 'Loan DB audit' PASS 'One operation per fixture; paid amounts and balance verified' }
        else { Set-Result 'Loan DB audit' FAIL 'Loan snapshot or balance assertion failed' }
    }
    if ($Mode -in 'Phase51', 'Phase52' -and $seedReady) {
        $null = Run-Pytest 'BR-01 fixed loan terms' 22 @('exec', '-T', '-e', 'F168_PHASE51_ISOLATED=1',
            '-e', 'F168_TEST_PASSWORD', 'loan-service') @('tests/test_phase5_1_terms.py')
    }
    if ($Mode -eq 'Phase52') {
        $null = Run-Pytest 'User Profile API' 26 @('exec', '-T', '-e', 'F168_PHASE52_ISOLATED=1',
            '-e', 'F168_GATEWAY_URL=http://gateway:8080', 'user-service') @('tests/test_phase5_2_profile.py')
        $null = Run-Pytest 'User schema upgrade' 11 @('exec', '-T', '-e', 'F168_PHASE52_ISOLATED=1',
            'user-service') @('tests/test_phase5_2_schema.py')
        $null = Run-Pytest 'Financial SVG assets' 4 @('run', '--rm', '--no-deps', '-T',
            '-e', 'F168_GATEWAY_URL=http://gateway:8080', '-v', './tests:/checks:ro', 'user-service'
        ) @('/checks/test_phase5_2_assets.py')
    }
} catch {
    $reported = @($results.Values | Where-Object { $_.Status -in 'FAIL', 'BLOCKED' })
    if ($reported.Count -eq 0) {
        Set-Result 'Compose / 7 Healthy' FAIL 'Unexpected runner error. Check Docker status and local port.'
    }
} finally {
    if ($ownedProject -and $project -match '^f168_(phase3|phase4|phase5|phase51|phase52|gmail)_test_[0-9a-f]{12}$') {
        $removed = Invoke-Docker ($compose + @('down', '--volumes', '--remove-orphans'))
        if ($removed.ExitCode -eq 0) {
            Set-Result 'Test project cleanup' PASS 'Removed only resources of this new test project'
        } else {
            Set-Result 'Test project cleanup' FAIL "Could not clean the isolated project $project"
        }
    }
    foreach ($name in $oldEnv.Keys) {
        [Environment]::SetEnvironmentVariable($name, $oldEnv[$name], 'Process')
    }
    if ($envFile) { Remove-Item -LiteralPath $envFile -Force -ErrorAction SilentlyContinue }
    Pop-Location
}

Write-Host ''
Write-Host "F168 $Mode acceptance"
foreach ($row in $results.GetEnumerator()) {
    Write-Host ("{0,-7} {1}  |  {2}" -f $row.Value.Status, $row.Key, $row.Value.Detail)
}
$counts = @()
foreach ($status in 'PASS', 'FAIL', 'SKIP', 'BLOCKED') {
    $number = @($results.Values | Where-Object Status -eq $status).Count
    $counts += "$status=$number"
}
if ($pytestPassed.Count -gt 0) {
    $total = ($pytestPassed.Values | Measure-Object -Sum).Sum
    Write-Host "Pytest passed: $total"
}
Write-Host ('Groups: ' + ($counts -join ' '))
if ($Mode -in 'Phase5', 'Phase51', 'Phase52') { Write-Host 'Windows browser checklist is separate. See README.md.' }
if (@($results.Values | Where-Object Status -eq 'FAIL').Count) { exit 1 }
if (@($results.Values | Where-Object { $_.Status -in 'BLOCKED', 'SKIP' }).Count) { exit 2 }
exit 0
