$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$installWebgl = $env:INSTALL_WEBGL -ne '0'
$required = @('python', 'ffmpeg', 'ffprobe')
if ($installWebgl) { $required += @('node', 'npm') }
foreach ($name in $required) {
    if (-not (Get-Command $name -ErrorAction SilentlyContinue)) {
        throw "Perintah '$name' tidak ditemukan. Pasang dependensi sesuai README.md."
    }
}

function Assert-NativeExit([string]$label) {
    if ($LASTEXITCODE -ne 0) { throw "$label gagal (kode $LASTEXITCODE)." }
}

python -c "import sys; assert sys.version_info >= (3,10), 'Python 3.10+ diperlukan'"
Assert-NativeExit 'Pemeriksaan versi Python'
$encoders = (ffmpeg -hide_banner -encoders 2>&1 | Out-String)
Assert-NativeExit 'Pemeriksaan encoder FFmpeg'
$filters = (ffmpeg -hide_banner -filters 2>&1 | Out-String)
Assert-NativeExit 'Pemeriksaan filter FFmpeg'
if ($encoders -notmatch 'libx264') { throw "FFmpeg harus memiliki encoder libx264." }
if ($filters -notmatch '\sass\s') { throw "FFmpeg harus memiliki filter subtitle ass/libass." }

if (-not (Test-Path '.venv')) {
    python -m venv .venv
    Assert-NativeExit 'Pembuatan virtualenv'
}
.\.venv\Scripts\python.exe -m pip install --upgrade pip
Assert-NativeExit 'Pembaruan pip'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Assert-NativeExit 'Pemasangan paket Python'
if ($installWebgl) {
    npm install --no-audit --no-fund
    Assert-NativeExit 'Pemasangan paket Node.js'
}

$blender = $env:BLENDER_PATH
if (-not $blender) {
    $command = Get-Command 'blender' -ErrorAction SilentlyContinue
    if ($command) { $blender = $command.Source }
}
if ($installWebgl) {
    $browser = Get-Command 'chrome' -ErrorAction SilentlyContinue
    if (-not $browser) { $browser = Get-Command 'chrome.exe' -ErrorAction SilentlyContinue }
    if ($browser) {
        $env:CHROME_PATH = $browser.Source
    } else {
        npx playwright install chromium
        Assert-NativeExit 'Pemasangan Chromium Playwright'
    }
}
if ($blender) {
    & $blender --background --factory-startup --python scripts\blender_render.py -- --doctor
    Assert-NativeExit 'Pemeriksaan Blender'
} elseif ($installWebgl) {
    node scripts\render.mjs --doctor
    Assert-NativeExit 'Pemeriksaan renderer WebGL'
} else {
    throw "Blender tidak ditemukan. Set BLENDER_PATH atau instal Blender Desktop."
}
.\.venv\Scripts\python.exe scripts\validate_story.py examples\bobi-kue.json
Assert-NativeExit 'Validasi contoh story'
Write-Host "Setup selesai. Render: .\.venv\Scripts\python.exe scripts\make.py examples\bobi-kue.json"
