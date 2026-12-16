$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$exe = "$PSScriptRoot\Pagevoice.exe"
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /out:Pagevoice.new.exe Launcher.cs
if ($LASTEXITCODE) {throw 'Shortcut helper build failed'}
Get-Process Pagevoice -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $exe} | Stop-Process -PassThru | Wait-Process
Move-Item -LiteralPath "$PSScriptRoot\Pagevoice.new.exe" -Destination $exe -Force
$wsh = New-Object -ComObject WScript.Shell
function Set-PagevoiceLink($path) {
    $link = $wsh.CreateShortcut($path)
    $link.TargetPath = $exe
    $link.WorkingDirectory = $PSScriptRoot
    $link.Save()
}
Set-PagevoiceLink (Join-Path ([Environment]::GetFolderPath('Programs')) 'Pagevoice.lnk')
$startup = Join-Path ([Environment]::GetFolderPath('Startup')) 'Pagevoice.lnk'
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$task = "Pagevoice-$env:USERNAME"
try {
    $action = New-ScheduledTaskAction -Execute $exe -WorkingDirectory $PSScriptRoot
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
    Register-ScheduledTask -TaskName $task -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null
    Start-ScheduledTask -TaskName $task
    Start-Sleep -Seconds 2
    if (!(Get-Process Pagevoice -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $exe})) { throw "Task did not start" }
    if ((Test-Path $startup) -and ($wsh.CreateShortcut($startup).TargetPath -eq $exe)) {
        Remove-Item -LiteralPath $startup
    }
    Write-Output "Started $task through Task Scheduler"
} catch {
    Write-Warning "Using Startup folder instead. $($_.Exception.Message)"
    Set-PagevoiceLink $startup
    Start-Process -WindowStyle Hidden -FilePath $exe
}
