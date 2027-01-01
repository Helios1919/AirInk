param(
    [string]$Python = "py -3.11",
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
Write-Host "Working directory: $(Get-Location)"

if ($Clean) {
    Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue
}

& $Python -m pip install -U pip
& $Python -m pip install pyinstaller
& $Python -m PyInstaller `
    --noconfirm --clean --windowed --onedir --name AirInk `
    --icon "assets\icon.ico" `
    --add-data "models;models" `
    --add-data "configs;configs" `
    --add-data "assets;assets" `
    --collect-all mediapipe `
    --collect-all cv2 `
    main.py

Copy-Item README.md, LICENSE, THIRD_PARTY_NOTICES.md "dist\AirInk\" -ErrorAction SilentlyContinue
Copy-Item "models" "dist\AirInk\models" -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "Build finished: dist\AirInk"
Write-Host "请在干净 Windows 机器上运行 dist\AirInk\AirInk.exe 验证摄像头/模型/热键/管理员窗口限制。"
