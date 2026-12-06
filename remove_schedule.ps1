$ErrorActionPreference = 'Stop'
$task = Get-ScheduledTask -TaskName 'CivitHelper_Daily' -ErrorAction SilentlyContinue
if ($task) {
    $expectedPath = Join-Path $PSScriptRoot 'app.py'
    $owned = @($task.Actions | Where-Object { $_.Arguments -like ('*' + $expectedPath + '*') })
    if ($owned.Count -eq 0) { throw 'Task belongs to another program. No task changed.' }
    Unregister-ScheduledTask -TaskName 'CivitHelper_Daily' -Confirm:$false
}
# Native Messaging host (extension 「開啟 Civit Helper」 button); only removed if it points into this project.
$hostKey = 'HKCU:\Software\Google\Chrome\NativeMessagingHosts\com.cth.civit_helper'
if (Test-Path $hostKey) {
    $registered = (Get-ItemProperty -Path $hostKey).'(default)'
    if ($registered -and $registered.StartsWith($PSScriptRoot)) { Remove-Item -Path $hostKey -Recurse -Force }
}
