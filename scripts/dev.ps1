param(
  [switch]$NoFrontend
)

$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$python = Join-Path $backend ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
  Write-Error "Backend venv not found. Run: cd backend; py -3.12 -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt"
  exit 1
}

Start-Process powershell -ArgumentList @(
  "-NoExit",
  "-Command",
  "Set-Location -LiteralPath '$backend'; & '$python' -m uvicorn app.main:app --reload --port 8000"
)

if (-not $NoFrontend) {
  Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location -LiteralPath '$frontend'; npm run dev"
  )
}

Write-Output "Backend:  http://localhost:8000/docs"
Write-Output "Frontend: http://localhost:5173"
