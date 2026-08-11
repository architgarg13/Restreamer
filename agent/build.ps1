# Build restreamer.exe locally on a Windows machine (one-time; reused for all clients).
# Requires: Python 3.12+ on PATH. Run from the agent\ folder:
#   powershell -ExecutionPolicy Bypass -File build.ps1
$ErrorActionPreference = 'Stop'

python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller

if (-not (Test-Path ffmpeg.exe)) {
    Write-Host "Downloading static ffmpeg + ffprobe ..."
    $url = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
    Invoke-WebRequest -Uri $url -OutFile ffmpeg.zip
    Expand-Archive ffmpeg.zip -DestinationPath ffdir -Force
    $bin = Get-ChildItem ffdir -Recurse -Filter ffmpeg.exe | Select-Object -First 1 | ForEach-Object { $_.DirectoryName }
    Copy-Item "$bin\ffmpeg.exe"  ffmpeg.exe  -Force
    Copy-Item "$bin\ffprobe.exe" ffprobe.exe -Force
}

pyinstaller --onefile --windowed --name restreamer main.py `
    --icon restreamer.ico `
    --add-binary "ffmpeg.exe;." `
    --add-binary "ffprobe.exe;." `
    --collect-all uvicorn `
    --collect-all fastapi `
    --collect-all starlette `
    --collect-all anyio `
    --collect-all webview

Write-Host ""
Write-Host "Built: dist\restreamer.exe"
Write-Host "To build the installer: download installer\MicrosoftEdgeWebview2Setup.exe, then run"
Write-Host '  & "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" ..\installer\restreamer.iss'
