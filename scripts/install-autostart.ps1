# Register a Scheduled Task that runs start-background.ps1 at logon.
# After install, the server starts automatically when you sign in to
# Windows — no need to manually launch from VS Code or a terminal.
#
# To remove later: Unregister-ScheduledTask -TaskName 'TRATicketWatcher' -Confirm:$false

$ROOT = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$START = Join-Path $ROOT "scripts\start-background.ps1"
$TASK = "TRATicketWatcher"

$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$START`""

$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME

$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -DontStopOnIdleEnd `
    -ExecutionTimeLimit (New-TimeSpan -Days 0) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 5)

$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $TASK -Action $action -Trigger $trigger `
    -Settings $settings -Principal $principal -Force | Out-Null

Write-Host "Scheduled task '$TASK' installed." -ForegroundColor Green
Write-Host "Run now with: Start-ScheduledTask -TaskName '$TASK'"
Write-Host "Uninstall   : Unregister-ScheduledTask -TaskName '$TASK' -Confirm:`$false"
