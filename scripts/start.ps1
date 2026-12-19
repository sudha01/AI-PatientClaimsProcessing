# Starts the claims backend locally: checks Floci + Ollama, seeds policies, runs API and worker.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\start.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$env:PYTHONPATH = Join-Path $root "src"

$notifyCfg = Join-Path $PSScriptRoot "notify.local.ps1"
if (Test-Path $notifyCfg) { . $notifyCfg }

function Test-Port($port) {
    try { (New-Object Net.Sockets.TcpClient).Connect("127.0.0.1", $port); $true } catch { $false }
}

if (-not (Test-Port 4577)) { Write-Error "Floci is not listening on :4577. Start it first (see README)." }
try { Invoke-RestMethod http://127.0.0.1:11434/api/tags | Out-Null }
catch { Write-Error "Ollama is not reachable on :11434. Run 'ollama serve' and pull llama3.2 + nomic-embed-text." }

Write-Host "Seeding policy rules..."
py -m claims.seed_policies

Write-Host "Starting worker in a new window..."
Start-Process py -ArgumentList "-m", "claims.worker" -WorkingDirectory $root

Write-Host "Starting API on http://127.0.0.1:8000 (docs at /docs)..."
py -m uvicorn claims.app:create_app --factory --host 127.0.0.1 --port 8000
