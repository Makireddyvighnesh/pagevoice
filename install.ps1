$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path .venv\Scripts\python.exe)) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE) {throw "Install Python 3.11 first"}
}
if (!(Test-Path .venv\Scripts\pip.exe)) { .venv\Scripts\python.exe -m ensurepip }
.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE) {throw 'Package installation failed'}
$kokoro = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0'
$piper = 'https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium'
New-Item -ItemType Directory -Force models | Out-Null
function Save-VoiceFile($file,$url,$hash) {
    $dest = Join-Path 'models' $file
    if ((Test-Path $dest) -and ((Get-FileHash $dest).Hash -eq $hash)) {return}
    curl.exe -fsSL --retry 3 $url -o "$dest.part"
    if ($LASTEXITCODE -or ((Get-FileHash "$dest.part").Hash -ne $hash)) {throw "Download failed for $file"}
    Move-Item -LiteralPath "$dest.part" -Destination $dest -Force
}
Save-VoiceFile 'kokoro.onnx' "$kokoro/kokoro-v1.0.int8.onnx" '6E742170D309016E5891A994E1CE1559C702A2CCD0075E67EF7157974F6406CB'
Save-VoiceFile 'voices.bin' "$kokoro/voices-v1.0.bin" 'BCA610B8308E8D99F32E6FE4197E7EC01679264EFED0CAC9140FE9C29F1FBF7D'
Save-VoiceFile 'lessac.onnx' "$piper.onnx" '5EFE09E69902187827AF646E1A6E9D269DEE769F9877D17B16B1B46EEAAF019F'
Save-VoiceFile 'lessac.onnx.json' "$piper.onnx.json" 'EFE19C417BED055F2D69908248C6BA650FA135BC868B0E6ABB3DA181DAB690A0'
$amy = 'https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium'
Save-VoiceFile 'amy.onnx' "$amy.onnx" 'CF9CCDEC59F05ADEE47173F6FB4D89E8B0C5F30C178748D2572FE4EFD1D2724C'
Save-VoiceFile 'amy.onnx.json' "$amy.onnx.json" '27490C2197E3E7B566B051FC0B1DAE21200E72B44C209731419EFFDBBE0789E5'
& "$PSScriptRoot\shortcuts.ps1"
