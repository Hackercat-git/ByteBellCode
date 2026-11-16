# Signs the Windows build and the installer so SmartScreen does not warn. Needs a code signing certificate (a .pfx file, bought from a
# certificate authority, or Azure Trusted Signing) and signtool.exe (Windows SDK). The password never goes in this file or in git:
# put it in the environment variable BBC_SIGN_PASSWORD for this session only.
#   $env:BBC_SIGN_PASSWORD = Read-Host "Certificate password"
#   packaging\windows\sign.ps1 -Pfx C:\keys\bytebell.pfx
param([Parameter(Mandatory = $true)][string]$Pfx, [string]$TimestampUrl = "http://timestamp.digicert.com")
$ErrorActionPreference = "Stop"
$root = Split-Path (Split-Path $PSScriptRoot)
if (-not $env:BBC_SIGN_PASSWORD) { throw "Set BBC_SIGN_PASSWORD first (see the top of this file)." }
$signtool = (Get-Command signtool.exe -ErrorAction SilentlyContinue).Source
if (-not $signtool) {
    $signtool = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue | Sort-Object FullName | Select-Object -Last 1 -ExpandProperty FullName
}
if (-not $signtool) { throw "signtool.exe not found. Install the Windows SDK (winget install Microsoft.WindowsSDK.10.0.22621)." }
$files = @("$root\dist\ByteBellCode\ByteBellCode.exe") + (Get-ChildItem "$root\dist\ByteBellCode-Setup-*.exe" | ForEach-Object FullName)
foreach ($f in $files) {
    & $signtool sign /f $Pfx /p $env:BBC_SIGN_PASSWORD /fd SHA256 /tr $TimestampUrl /td SHA256 /d "ByteBell Code" $f
    if ($LASTEXITCODE -ne 0) { throw "Signing failed for $f" }
    & $signtool verify /pa $f
    Write-Host "signed: $f"
}
Write-Host "Rebuild the zip afterwards if you ship it: it holds the unsigned exe."
