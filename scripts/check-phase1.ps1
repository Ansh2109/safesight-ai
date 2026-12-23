# Run the seven foundation checks without starting camera capture.
. "$PSScriptRoot\env.ps1"
$previousDb = $env:SS_TEST_DB
$env:SS_TEST_DB = Join-Path $env:TEMP ("browser-" + [guid]::NewGuid().ToString('N'))
$log = Join-Path $Cache 'phase1-check.log'
"SafeSight Phase 1 | $(Get-Date -Format s)" | Out-File -LiteralPath $log -Encoding utf8
function Invoke-FoundationCheck {
    param([int]$Number, [string]$Description, [scriptblock]$Check)
    $label = "[$Number/7] $Description"
    Write-Host "$label ... " -NoNewline
    $label | Out-File -LiteralPath $log -Encoding utf8 -Append
    try {
        & $Check | Out-File -LiteralPath $log -Encoding utf8 -Append
        "$label PASSED" | Out-File -LiteralPath $log -Encoding utf8 -Append
        Write-Host 'PASSED' -ForegroundColor Green
    } catch {
        "$label FAILED. $_" | Out-File -LiteralPath $log -Encoding utf8 -Append
        Write-Host 'FAILED' -ForegroundColor Red
        throw
    }
}
function Invoke-CheckedProgram {
    param([string]$File, [string[]]$Parameters)
    $program = (Get-Command $File -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    # Windows PowerShell 5.1 treats native progress written on stderr as errors.
    # Capture both streams and use the program's exit code as the test result.
    $ErrorActionPreference = 'Continue'
    & $program @Parameters 2>&1 | ForEach-Object { $_.ToString() }
    if ($LASTEXITCODE -ne 0) { throw "$File returned $LASTEXITCODE" }
}
Write-Host 'SafeSight AI | Phase 1 | Camera stays off'
Push-Location $Root
try {
    Invoke-FoundationCheck 1 'Project folders and startup files' {
        foreach ($file in 'backend\app\main.py','backend\migrations','frontend\src\App.tsx','backend\uv.lock','frontend\package-lock.json','SafeSight.cmd') {
            if (-not (Test-Path -LiteralPath $file)) { throw "Missing $file" }
        }
    }
    Invoke-FoundationCheck 2 'Separate Python 3.12 environment' {
        Invoke-CheckedProgram $Python @('-c','import sys; sys.exit(0 if sys.prefix != sys.base_prefix and sys.version_info[:2] == (3,12) else 1)')
    }
    Invoke-FoundationCheck 3 'Installed Python and web packages' {
        Invoke-CheckedProgram uv @('pip','check','--python',$Python)
        Invoke-CheckedProgram npm.cmd @('--prefix','frontend','ls','--depth=0')
    }
    Invoke-FoundationCheck 4 'React dashboard build' {
        Invoke-CheckedProgram npm.cmd @('--prefix','frontend','run','build')
    }
    Set-Location "$Root\backend"
    Invoke-FoundationCheck 5 'Database setup and account after restart' {
        Invoke-CheckedProgram $Python @('-m','pytest','-q','tests/test_app.py::test_database_reopens_after_startup')
    }
    Invoke-FoundationCheck 6 'Server health, login and sign-out' {
        Invoke-CheckedProgram $Python @('-m','pytest','-q','tests/test_app.py::test_foundation')
    }
    Set-Location "$Root\frontend"
    Invoke-FoundationCheck 7 'Dashboard connected to the server in Chrome' {
        Invoke-CheckedProgram npm.cmd @('run','test:e2e','--','dashboard.spec.ts')
    }
    Write-Host '7/7 passed. Phase 1 is complete. This check does not assess live PPE accuracy.' -ForegroundColor Green
} catch {
    Write-Host "Check stopped. $_" -ForegroundColor Red
    exit 1
} finally {
    Pop-Location
    $env:SS_TEST_DB = $previousDb
    Write-Host "Details: $log"
}
