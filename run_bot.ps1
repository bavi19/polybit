$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvDir = Join-Path $root ".venv"
$pythonExe = Join-Path $venvDir "Scripts\python.exe"

if (-not (Test-Path $pythonExe)) {
    Write-Host "Creating virtual environment in .venv..."
    py -3 -m venv $venvDir
}

$needsInstall = $true
if (Test-Path $pythonExe) {
    $check = & $pythonExe -c "import telegram, dotenv, requests" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $needsInstall = $false
    }
}

if ($needsInstall) {
    Write-Host "Installing Python dependencies..."
    & $pythonExe -m pip install -r (Join-Path $root "requirements.txt")
}

Write-Host "Starting polyBit..."
& $pythonExe -m bot.main
