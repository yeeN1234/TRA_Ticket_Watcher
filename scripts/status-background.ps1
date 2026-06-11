# Quick health check for the background server.

$ROOT = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$LOG = Join-Path $ROOT "data\server.log"
$PIDFILE = Join-Path $ROOT "data\server.pid"

if (Test-Path $PIDFILE) {
    $procId = Get-Content $PIDFILE
    $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
    if ($proc) {
        $elapsed = (Get-Date) - $proc.StartTime
        Write-Host "RUNNING" -ForegroundColor Green
        Write-Host "  PID    : $procId"
        Write-Host "  Uptime : $($elapsed.ToString('dd\.hh\:mm\:ss'))"
        Write-Host "  Memory : $([math]::Round($proc.WorkingSet64/1MB, 1)) MB"
    } else {
        Write-Host "STALE PID FILE — PID $procId is gone." -ForegroundColor Yellow
    }
} else {
    Write-Host "NOT RUNNING (no pidfile)." -ForegroundColor Gray
}

$conn = Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue
if ($conn) {
    Write-Host "  Listen : 127.0.0.1:8001  (PID $($conn.OwningProcess))"
}

if (Test-Path $LOG) {
    Write-Host ""
    Write-Host "--- last 8 log lines ($LOG) ---" -ForegroundColor Cyan
    Get-Content $LOG -Tail 8
}
