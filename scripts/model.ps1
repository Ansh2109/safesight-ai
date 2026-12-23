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
