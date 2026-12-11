# 매일 09:00에 flrt_monitor.py 를 실행하는 작업을 등록합니다.
# 사용: powershell -ExecutionPolicy Bypass -File register_task.ps1 [-Time 09:00]
param([string]$Time = "09:00")

$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = (Get-Command python).Source
$action = New-ScheduledTaskAction -Execute $python -Argument "flrt_monitor.py" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -Daily -At $Time
Register-ScheduledTask -TaskName "FLRT Monitor" -Action $action -Trigger $trigger -Force | Out-Null
Write-Host "등록 완료: 매일 $Time 실행 (작업 이름: FLRT Monitor)"
