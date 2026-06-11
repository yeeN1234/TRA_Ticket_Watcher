# Kill the background pythonw running run.py.

$ROOT = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$PIDFILE = Join-Path $ROOT "data\server.pid"

$killed = $false

if (Test-Path $PIDFILE) {
    $procId = Get-Content $PIDFILE
    $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($proc) {
        Stop-Process -Id $procId -Force
        Write-Host "Stopped PID $procId." -ForegroundColor Green
        $killed = $true
    } else {
        Write-Host "PID $procId no longer alive (stale pidfile)." -ForegroundColor Yellow
    }
    Remove-Item $PIDFILE -ErrorAction SilentlyContinue
}

# Fallback: anyone holding port 8001 — covers the case where the pidfile
# went missing but pythonw is still alive (e.g. crash mid-shutdown).
$port = 8001
Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped lingering PID $($_.OwningProcess) on port $port." -ForegroundColor Green
    $killed = $true
}

if (-not $killed) {
    Write-Host "Nothing to stop." -ForegroundColor Gray
}
