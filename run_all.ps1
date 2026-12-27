# Robot Core v35 — Windows Birleşik Başlatıcı (PowerShell)
param(
    [switch]$Check,
    [switch]$SelfTest,
    [switch]$OledOnly
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

$env:PYTHONIOENCODING = "utf-8"

if ($Check) {
    python run_all.py --check
    exit $LASTEXITCODE
}

if ($SelfTest) {
    python run_all.py --self-test
    exit $LASTEXITCODE
}

if ($OledOnly) {
    python run_all.py --oled-only
    exit $LASTEXITCODE
}

python run_all.py
exit $LASTEXITCODE
