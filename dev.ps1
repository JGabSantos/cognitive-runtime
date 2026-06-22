# Starts uvicorn (with --reload) and Celery (with watchmedo auto-restart)
# in separate terminal windows. Run from the project root.

$root = $PSScriptRoot
$activate = "$root\.venv\Scripts\Activate.ps1"

Start-Process powershell -ArgumentList @(
    '-NoExit',
    '-Command',
    "cd '$root'; & '$activate'; uvicorn app.api.main:app --reload"
) -WindowStyle Normal

Start-Process powershell -ArgumentList @(
    '-NoExit',
    '-Command',
    "cd '$root'; & '$activate'; python -m watchdog.watchmedo auto-restart --directory=./app --pattern='*.py' --recursive -- celery -A app.workers.celery_app worker --pool=solo --loglevel=info"
) -WindowStyle Normal

Write-Host "Dev environment started." -ForegroundColor Green
Write-Host "  API  -> http://localhost:8000" -ForegroundColor Cyan
Write-Host "  Logs -> see the two terminal windows" -ForegroundColor Cyan
