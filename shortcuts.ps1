$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$exe = "$PSScriptRoot\Pagevoice.exe"
Get-Process Pagevoice -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $exe} | Stop-Process
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /out:Pagevoice.exe Launcher.cs
if ($LASTEXITCODE) {throw 'Shortcut helper build failed'}
$wsh = New-Object -ComObject WScript.Shell
$link = $wsh.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Startup')) 'Pagevoice.lnk'))
$link.TargetPath = $exe
$link.WorkingDirectory = $PSScriptRoot
$link.Save()
Start-Process -WindowStyle Hidden -FilePath $exe
