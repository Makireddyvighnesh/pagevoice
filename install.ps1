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
$super = 'https://huggingface.co/csukuangfj2/sherpa-onnx-supertonic-3-tts-int8-2026-05-11/resolve/cca5a0e6c96e1d2c720986bf7e75fcc81dee3ae4'
New-Item -ItemType Directory -Force models/supertonic | Out-Null
Save-VoiceFile 'supertonic/duration_predictor.int8.onnx' "$super/duration_predictor.int8.onnx" 'C3EB91414D5FF8A7A239B7FE9E34E7E2BF8A8140D8375FFB14718B1C639325DB'
Save-VoiceFile 'supertonic/text_encoder.int8.onnx' "$super/text_encoder.int8.onnx" 'C7BEFD5EA8C3119769E8A6C1486C4EDC6A3BC8365C67621C881BBB774B9902FF'
Save-VoiceFile 'supertonic/unicode_indexer.bin' "$super/unicode_indexer.bin" '8402CA48E5189A8950138580B0FFF64DB6F072F24AC07CD54BA8B2FBB9883B30'
Save-VoiceFile 'supertonic/vector_estimator.int8.onnx' "$super/vector_estimator.int8.onnx" '20CD86FA5C6EFFEDFDA0E7CFFE5B0569CA401C440A0C3A1D72BF39286C0DB3FD'
Save-VoiceFile 'supertonic/vocoder.int8.onnx' "$super/vocoder.int8.onnx" 'E923D60F53F95EB1CE235F1DC33EC56D9C057823C96FA6F8ACF98F32B0DA6152'
Save-VoiceFile 'supertonic/voice.bin' "$super/voice.bin" '67D5209B0EE8CE6C74105FFBE12FE6A7628AEA3B4BA2FCB308A4A67938A93CE8'
& "$PSScriptRoot\shortcuts.ps1"
