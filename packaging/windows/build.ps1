# Builds the Windows version of ByteBell Code: dist\ByteBellCode\ByteBellCode.exe (+ portable zip, + installer when Inno Setup is installed).
# Usage (PowerShell, from anywhere):  packaging\windows\build.ps1
# Needs: Python 3.10+ on PATH. Everything else is installed into build\venv. Inno Setup 6 is optional (winget install JRSoftware.InnoSetup).
param([string]$Python = "python")
$ErrorActionPreference = "Stop"
$root = Split-Path (Split-Path $PSScriptRoot)
Set-Location $root

$version = (Select-String -Path "bytebellcode\__init__.py" -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value
Write-Host "==> ByteBell Code $version"

if (-not (Test-Path "build\venv")) { & $Python -m venv build\venv }
$py = Join-Path $root "build\venv\Scripts\python.exe"
& $py -m pip install --quiet --upgrade pip
& $py -m pip install --quiet PyQt6 pyinstaller
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

& $py packaging\make_icon.py
if (Test-Path "dist\ByteBellCode") { Remove-Item "dist\ByteBellCode" -Recurse -Force }
& $py -m PyInstaller --noconfirm --windowed --name ByteBellCode `
    --icon "$root\packaging\windows\icon.ico" `
    --add-data "$root\bytebellcode\examples;bytebellcode\examples" `
    --add-data "$root\bytebellcode\assets;bytebellcode\assets" `
    --paths . --distpath dist --workpath build\pyi --specpath build `
    "$root\packaging\launch.py"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$zip = "dist\ByteBellCode-$version-windows-portable.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path "dist\ByteBellCode\*" -DestinationPath $zip
Write-Host "==> portable: $zip"

$iscc = @("$env:ProgramFiles (x86)\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) {
    & $iscc "/DAppVersion=$version" packaging\windows\installer.iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
    Write-Host "==> installer: dist\ByteBellCode-Setup-$version.exe"
} else {
    Write-Host "==> Inno Setup not found: no installer built (winget install JRSoftware.InnoSetup), the portable zip is ready"
}
