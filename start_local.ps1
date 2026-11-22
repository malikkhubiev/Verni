# Запуск backend (TG polling). Пример:
#   .\start_local.ps1
#   .\start_local.ps1 -Reload
param(
    [switch]$Reload
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$argsList = @()
if ($Reload) { $argsList += "--reload" }
python start_local.py @argsList
