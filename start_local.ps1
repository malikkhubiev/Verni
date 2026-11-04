# Запуск backend (TG polling) + MAX-бота. Пример:
#   .\start_local.ps1
#   .\start_local.ps1 -StatsOnce
param(
    [switch]$StatsOnce,
    [switch]$StatsLocal,
    [string]$Api = ""
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$argsList = @()
if ($StatsOnce) { $argsList += "--stats-once" }
if ($StatsLocal) { $argsList += "--stats-local" }
if ($Api) { $argsList += @("--api", $Api) }
python start_local.py @argsList
