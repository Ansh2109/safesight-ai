param([switch]$Cpu,[switch]$Models)
. "$PSScriptRoot\env.ps1"
function Invoke-BuildTask {
    param([string]$Tool,[string[]]$Arguments)
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Tool failed with code $LASTEXITCODE" }
}
$profileName=if ($Cpu) { 'cpu' } else { 'gpu' }
Push-Location "$Root\backend"
try {
    Invoke-BuildTask uv @('python','install','3.12.16','--no-bin')
    Invoke-BuildTask uv @('sync','--locked','--extra',$profileName,'--python','3.12.16')
} finally { Pop-Location }
Push-Location "$Root\frontend"
try {
    Invoke-BuildTask npm.cmd @('ci','--no-audit','--no-fund')
    Invoke-BuildTask npm.cmd @('run','build')
} finally { Pop-Location }
if ($Models) { & "$PSScriptRoot\model.ps1" }
else { Write-Host 'For AI, obtain the pinned ONNX weights separately with .\scripts\model.ps1' }
Write-Host 'Start with .\scripts\start.ps1'
