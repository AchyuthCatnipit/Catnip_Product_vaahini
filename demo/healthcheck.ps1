# VAAHINI health check - read-only, changes nothing.  Run: powershell -ExecutionPolicy Bypass -File demo\healthcheck.ps1
$ErrorActionPreference = "Continue"
Set-Location D:\VAAHINI
. .\.venv\Scripts\Activate.ps1
$script:fails = 0
function Check($name, $ok, $info = "") {
    if ($ok) { Write-Host ("PASS  {0,-34} {1}" -f $name, $info) -ForegroundColor Green }
    else     { Write-Host ("FAIL  {0,-34} {1}" -f $name, $info) -ForegroundColor Red; $script:fails++ }
}
function Up($url) {
    try { return (Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 8).StatusCode -lt 500 }
    catch { return ($_.Exception.Response -ne $null) -and ([int]$_.Exception.Response.StatusCode -lt 500) }
}
Write-Host "`n=== VAAHINI health check $(Get-Date -Format 'dd-MM-yyyy HH:mm') ===`n" -ForegroundColor Cyan

# 1. Docker containers
$states = docker compose ps --format "{{.Service}}={{.State}}" 2>$null
if (-not $states) { Check "Docker containers" $false "Docker Desktop not running?  -> start it, then: docker compose up -d" }
else { foreach ($s in $states) { $n, $st = $s -split "="; Check "Docker: $n" ($st -eq "running") $st } }

# 2. Services answering
Check "Odoo       http://localhost:8069" (Up "http://localhost:8069/web/login")
Check "Mailpit    http://localhost:8025" (Up "http://localhost:8025")
Check "Backend    http://localhost:8000" (Up "http://localhost:8000/openapi.json") "(start uvicorn if FAIL)"
Check "Frontend   http://localhost:5173" (Up "http://localhost:5173")                "(npm run dev if FAIL)"

# 3. Odoo bot login through the API
$out = python -c "import sys; sys.path[:0]=['.']; from shared.odoo_client import OdooClient as C; o=C(); print('uid', o.uid, '| purchase orders:', o.call('purchase.order','search_count',[]))" 2>&1 | Select-Object -Last 1
Check "Odoo bot login (XML-RPC)" ($LASTEXITCODE -eq 0) "$out"

# 4. .env settings present (values are never printed)
$out = python -c "import sys; sys.path[:0]=['.']; from dotenv import dotenv_values; v=dotenv_values('.env'); need=['BEDROCK_MODEL_SMART']; miss=[k for k in need if not v.get(k)]; print(f'{len(v)} settings in .env' + (f' | MISSING: {miss}' if miss else '')); sys.exit(1 if miss else 0)" 2>&1 | Select-Object -Last 1
Check ".env settings" ($LASTEXITCODE -eq 0) "$out"

# 5. Python code compiles
$out = python -m compileall -q portal\backend vaahini-po vaahini-grn shared demo 2>&1
Check "Python code compiles" ($LASTEXITCODE -eq 0) ($(if ($LASTEXITCODE) { ($out | Select-Object -First 3) -join " " } else { "backend, UC1, UC2, shared" }))

# 6. Backend app and routers load
$out = python -c "import portal.backend.main as m; print(len([r for r in m.app.routes if str(getattr(r, 'path', '')).startswith('/api')]) or 'app loaded', 'API routes')" 2>&1 | Select-Object -Last 1
Check "Backend app loads" ($LASTEXITCODE -eq 0) "$out"

# 7. RPA robots - dry run (checks syntax, keywords, libraries; runs nothing)
$env:PYTHONPATH = "D:\VAAHINI"
$out = python -m robot --dryrun --output NONE --report NONE --log NONE --console dotted vaahini-po vaahini-grn 2>&1
$tests = ($out | Select-String "tests, \d+ passed, \d+ failed" | Select-Object -Last 1)
Check "RPA robots (dry run)" ($LASTEXITCODE -eq 0) "$tests"
if ($LASTEXITCODE) { $out | Select-String "FAIL|Error|No keyword" | Select-Object -First 5 | ForEach-Object { Write-Host "      $_" -ForegroundColor Yellow } }

# 8. Frontend builds (all pages and imports)
Push-Location portal\frontend
$out = npm run build --silent 2>&1
$ok = $LASTEXITCODE -eq 0
Pop-Location
Check "Frontend build" $ok ($(if ($ok) { "all pages compile" } else { ($out | Select-String "error|Error" | Select-Object -First 2) -join " " }))

# 9. Recent bot runs (trigger log)
$out = python -c "import json,pathlib,sys; p=pathlib.Path('logs/trigger_runs.jsonl'); rows=[json.loads(x) for x in p.read_text(encoding='utf-8').splitlines()[-40:] if x.strip()] if p.exists() else []; bad=[r for r in rows if r.get('result')=='failed']; last=(' | latest failure: ' + bad[-1].get('trigger','') + ' - ' + bad[-1].get('message','')[:90]) if bad else ''; print(f'last {len(rows)} runs: {len(bad)} failed' + last); sys.exit(1 if bad and bad[-1] is rows[-1] else 0)" 2>&1 | Select-Object -Last 1
Check "Bot runs (last 40)" ($LASTEXITCODE -eq 0) "$out"

Write-Host ""
if ($script:fails -eq 0) { Write-Host "ALL CHECKS PASSED" -ForegroundColor Green }
else { Write-Host "$($script:fails) CHECK(S) FAILED - see the red lines above" -ForegroundColor Red }