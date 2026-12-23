param([switch]$Cpu,[switch]$NoBrowser,[switch]$Check)
. "$PSScriptRoot\env.ps1"
if (-not (Test-Path -LiteralPath $Python) -or -not (Test-Path -LiteralPath "$Root\frontend\dist\index.html")) {
    throw 'First run .\scripts\setup.ps1 -Models'
}
$env:SS_DEVICE=if ($Cpu) { 'cpu' } else { 'auto' }
$env:SS_BROWSER=if ($NoBrowser -or $Check) { '0' } else { '1' }
Push-Location "$Root\backend"
try {
    Write-Host 'SafeSight AI pre-event build | http://127.0.0.1:8000 | Ctrl+C to exit'
    if ($Check) { & $Python -m app.serve --check }
    else { & $Python -m app.serve }
    if ($LASTEXITCODE -ne 0) { throw 'Server ended with an error. Read the messages above.' }
} finally { Pop-Location }
