# Launch run.py as a hidden background process. Uses pythonw.exe (no
# console window) so closing VS Code / the terminal does NOT kill it.
# All stdout/stderr go to data\server.log.

$ROOT = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$LOG = Join-Path $ROOT "data\server.log"
$PIDFILE = Join-Path $ROOT "data\server.pid"

# Refuse to start a second copy if one is already alive.
if (Test-Path $PIDFILE) {
    $existing = Get-Content $PIDFILE
    if (Get-Process -Id $existing -ErrorAction SilentlyContinue) {
        Write-Host "Already running (PID $existing). Stop it first with stop-background.ps1." -ForegroundColor Yellow
        exit 1
    } else {
        Remove-Item $PIDFILE
    }
}

# Ensure the data directory exists for the log + pid files.
New-Item -ItemType Directory -Force -Path (Join-Path $ROOT "data") | Out-Null

# Headless = no Playwright window. Required for unattended background mode.
$env:TRA_HEADLESS = "1"

$proc = Start-Process -FilePath "pythonw" `
    -ArgumentList "run.py" `
    -WorkingDirectory $ROOT `
    -RedirectStandardOutput $LOG `
    -RedirectStandardError "$LOG.err" `
    -WindowStyle Hidden `
    -PassThru

$proc.Id | Out-File -FilePath $PIDFILE -Encoding ascii

Write-Host "Started in background." -ForegroundColor Green
Write-Host "  PID : $($proc.Id)"
Write-Host "  Log : $LOG"
Write-Host "  URL : http://127.0.0.1:8001/"
Write-Host ""
Write-Host "Tail the log with:" -ForegroundColor Cyan
Write-Host "  Get-Content `"$LOG`" -Wait -Tail 30"
