param([Parameter(Mandatory=$true)][ValidateSet(2,3,4,5,6,7,8)][int]$Phase)
. "$PSScriptRoot\env.ps1"
$log=Join-Path $Cache "phase$Phase-check.log"
$oldEnvironment=@{}
foreach ($key in 'SS_DEVICE','SS_CAMERA','SS_ANALYSIS','SS_DATASET','SS_TEST_DB','SS_MOTION') {
    $oldEnvironment[$key]=[Environment]::GetEnvironmentVariable($key)
}
"SafeSight Phase $Phase | $(Get-Date -Format s)" | Out-File -LiteralPath $log -Encoding utf8
function Invoke-VisionCheck {
    param([string]$Label,[string]$Tool,[string[]]$Arguments)
    Write-Host "$Label ... " -NoNewline
    $Label | Out-File -LiteralPath $log -Encoding utf8 -Append
    $exe=(Get-Command $Tool -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    # PowerShell 5 can interpret progress messages on stderr as errors.
    $ErrorActionPreference='Continue'
    & $exe @Arguments 2>&1 | ForEach-Object { $_.ToString() } | Out-File -LiteralPath $log -Encoding utf8 -Append
    if ($LASTEXITCODE -ne 0) { throw "$Label failed. Check the log for details." }
    Write-Host 'PASSED' -ForegroundColor Green
}
Push-Location $Root
try {
    $env:SS_TEST_DB=Join-Path $env:TEMP ("browser-" + [guid]::NewGuid().ToString('N'))
    $env:SS_CAMERA='0'
    $env:SS_ANALYSIS='0'
    if ($Phase -eq 2) {
        Write-Host 'Phase 2 | Local webcam | Preview only'
        Set-Location "$Root\backend"
        Invoke-VisionCheck '[1/3] Camera loss, retry, release and stale frames' $Python @('-m','pytest','-q','tests/test_capture.py')
        Set-Location "$Root\frontend"
        Invoke-VisionCheck '[2/3] Build dashboard' npm.cmd @('run','build')
        $env:SS_CAMERA='1'
        Invoke-VisionCheck '[3/3] Two Chrome viewers, stop and reopen the webcam' npm.cmd @('run','test:e2e','--','preview.spec.ts')
        Write-Host 'Preview checks passed. The camera has stopped.'
    } elseif ($Phase -eq 3) {
        Write-Host 'Phase 3 | Local models | Webcam stays off'
        Set-Location "$Root\backend"
        Invoke-VisionCheck '[1/5] Model verification, coordinates and failure handling' $Python @('-m','pytest','-q','tests/test_detection.py')
        $env:SS_DEVICE='cpu'
        Invoke-VisionCheck '[2/5] Verify CPU execution for all three models' $Python @('-m','app.inference')
        $env:SS_DEVICE='auto'
        Invoke-VisionCheck '[3/5] Verify CUDA execution for all three models' $Python @('-m','app.inference')
        if (-not (Test-Path -LiteralPath "$Cache\construction-ppe.zip")) {
            throw 'Steps 4 and 5 require the local public dataset described in docs\TESTING.md. No download was made.'
        }
        $env:SS_DATASET='1'
        Invoke-VisionCheck '[4/5] Check repeatability on labelled photographs' $Python @('-m','pytest','-q','-s','tests/test_models.py')
        Invoke-VisionCheck '[5/5] Compare thresholds on the validation split' $Python @('evaluate.py','--profile','sensitive')
        $report=Get-Content -Raw -LiteralPath "$Cache\ppe-val-sensitive.json" | ConvertFrom-Json
        Write-Host "Validation images: $($report.images). Object matches by class:"
        foreach ($property in $report.comparison.manual.PSObject.Properties) {
            $name=$property.Name
            $baseline=$property.Value
            $other=$report.comparison.sensitive.$name
            Write-Host "$name | standard $($baseline.matched)/$($baseline.labels) | sensitive $($other.matched)/$($other.labels)"
        }
        Write-Host 'These checks verify execution. Review missed objects and false detections before using any result.'
    } else {
        Write-Host "Phase $Phase | Isolated tests | Webcam stays off"
        $env:SS_DEVICE='auto'
        $env:SS_MOTION='1'
        $env:SS_DATASET='1'
        Set-Location "$Root\backend"
        if ($Phase -eq 4) {
            Invoke-VisionCheck '[1/3] Temporary IDs, occlusion, pose and carried helmet geometry' $Python @('-m','pytest','-q','tests/test_tracking.py','tests/test_detection.py')
            Invoke-VisionCheck '[2/3] Actual models on public PPE photographs' $Python @('-m','pytest','-q','-s','tests/test_models.py')
            Invoke-VisionCheck '[3/3] ByteTrack on a public street recording' $Python @('-m','pytest','-q','-s','tests/test_motion.py')
        } elseif ($Phase -eq 5) {
            Invoke-VisionCheck '[1/4] Polygon validation, resizing and overlapping rules' $Python @('-m','pytest','-q','tests/test_zones.py')
            Invoke-VisionCheck '[2/4] Recorded entry, exit and clearance' $Python @('-m','pytest','-q','-s','tests/test_motion.py')
            Set-Location "$Root\frontend"
            Invoke-VisionCheck '[3/4] Build dashboard' npm.cmd @('run','build')
            Invoke-VisionCheck '[4/4] Resize, full screen, undo and save in Chrome' npm.cmd @('run','test:e2e','--','zones.spec.ts')
        } elseif ($Phase -eq 7) {
            Set-Location "$Root\frontend"
            Invoke-VisionCheck '[1/3] Alert ordering and reminder rules' npm.cmd @('run','test:unit')
            Invoke-VisionCheck '[2/3] Build dashboard' npm.cmd @('run','build')
            Invoke-VisionCheck '[3/3] Dashboard, review, alert volume and recovery in Chrome' npm.cmd @('run','test:e2e','--','dashboard.spec.ts','evidence.spec.ts')
        } elseif ($Phase -eq 8) {
            if (-not (Test-Path -LiteralPath "$Cache\street.webm")) {
                throw 'Requires the public sample in docs\TESTING.md. No download was made.'
            }
            Invoke-VisionCheck '[1/3] Import, playback, local RTSP and MJPEG reconnect' $Python @('-m','pytest','-q','tests/test_inputs.py')
            Set-Location "$Root\frontend"
            Invoke-VisionCheck '[2/3] Build dashboard' npm.cmd @('run','build')
            Invoke-VisionCheck '[3/3] Recording, real analysis and separate reports in Chrome' npm.cmd @('run','test:e2e','--','recording.spec.ts')
        } else {
            Invoke-VisionCheck '[1/4] Episodes, migration, evidence failures, access and restart' $Python @('-m','pytest','-q','tests/test_safety.py','tests/test_incidents.py','tests/test_capture.py')
            Set-Location "$Root\frontend"
            Invoke-VisionCheck '[2/4] Reminder and event rules' npm.cmd @('run','test:unit')
            Invoke-VisionCheck '[3/4] Build dashboard' npm.cmd @('run','build')
            Invoke-VisionCheck '[4/4] Public image alert, snapshot, review and closure' npm.cmd @('run','test:e2e','--','evidence.spec.ts')
        }
        Write-Host 'Automated checks passed. Physical PPE and entry scenarios still require a supervised exercise.'
    }
} catch {
    Write-Host "$_" -ForegroundColor Red
    exit 1
} finally {
    Pop-Location
    foreach ($key in $oldEnvironment.Keys) { [Environment]::SetEnvironmentVariable($key,$oldEnvironment[$key]) }
    Write-Host "Details: $log"
}
