# VAAHINI - run all automatic tests in one go
# Run:  powershell -ExecutionPolicy Bypass -File demo\run_all.ps1

Set-Location D:\VAAHINI
& .\.venv\Scripts\Activate.ps1

Write-Host ""
Write-Host "=== Part 1: Healthcheck (Docker, Odoo, Mailpit, backend, frontend build, robots) ===" -ForegroundColor Cyan
powershell -ExecutionPolicy Bypass -File demo\healthcheck.ps1

Write-Host ""
Write-Host "=== Part 2: Every API for every role ===" -ForegroundColor Cyan
python demo\smoke_all.py

Write-Host ""
Write-Host "All automatic tests finished." -ForegroundColor Green
