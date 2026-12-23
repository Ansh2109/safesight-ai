# Explicit opt-in local evaluation of AGPL-3.0 SafetyVision v2 by Ayush Gupta.
. "$PSScriptRoot\env.ps1"
$folder=Join-Path $Root 'ml\weights'
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$file=Join-Path $folder 'safetyvision-v2-640.onnx'
$expected='ea18ae903a566e8fa76f3ee1c503075522dca269269315e9c862efa170430b35'
if (-not (Test-Path -LiteralPath $file)) {
    $ProgressPreference='SilentlyContinue'
    $url='https://huggingface.co/ayushgupta7777/safetyvision-yolov8/resolve/56a71758b55f0e9f2b4b2d6b51a779a1f882da10/v2/best_640.onnx'
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile "$file.part" -TimeoutSec 240
    if ((Get-FileHash -LiteralPath "$file.part").Hash -ne $expected) { throw 'Rejected model checksum' }
    Move-Item -LiteralPath "$file.part" -Destination $file
}
if ((Get-FileHash -LiteralPath $file).Hash -ne $expected) { throw 'Model changed on disk' }
Get-FileHash -LiteralPath $file | Format-List
$pose=Join-Path $folder 'yolov8n-pose.onnx'
$checksum='6e9dd5921b13b9d1bc41effe46ce6e6b33ea342cd501ed7481c6ffe148958eb6'
if (-not (Test-Path -LiteralPath $pose)) {
    $ProgressPreference='SilentlyContinue'
    $url='https://huggingface.co/undeadrewrite/tessera-models/resolve/dce41fb15452eeec1bc965c62fc319aff3646ff2/yolov8n-pose.onnx'
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile "$pose.part" -TimeoutSec 180
    if ((Get-FileHash -LiteralPath "$pose.part").Hash -ne $checksum) { throw 'Rejected pose checksum' }
    Move-Item -LiteralPath "$pose.part" -Destination $pose
}
if ((Get-FileHash -LiteralPath $pose).Hash -ne $checksum) { throw 'Pose model changed on disk' }
Get-FileHash -LiteralPath $pose | Format-List
$helmet=Join-Path $folder 'nd-ppe.onnx'
$digest='f3d600afc077aac988a25f6f51a04f80a81857fa30943fc91fb11eebc0afe1e4'
if (-not (Test-Path -LiteralPath $helmet)) {
    $ProgressPreference='SilentlyContinue'
    $url='https://huggingface.co/nduka1999/nd_ppe_yolo11s/resolve/90f3e8915ef403dbbc77bb6ba713916321e2970f/best.onnx'
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile "$helmet.part" -TimeoutSec 180
    if ((Get-FileHash -LiteralPath "$helmet.part").Hash -ne $digest) { throw 'Helmet checksum mismatch' }
    Move-Item -LiteralPath "$helmet.part" -Destination $helmet
}
if ((Get-FileHash -LiteralPath $helmet).Hash -ne $digest) { throw 'Helmet model changed on disk' }
Get-FileHash -LiteralPath $helmet | Format-List
