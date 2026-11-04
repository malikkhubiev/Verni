# С локальной Windows-машины: залить проект на VPS и поднять docker compose.
# Пример:
#   .\deploy\push_to_vps.ps1 -Host root@1.2.3.4
#   .\deploy\push_to_vps.ps1 -Host root@1.2.3.4 -WithHttps -Domain api.example.com

param(
    [Parameter(Mandatory = $true)]
    [string]$Vps,
    [string]$RemoteDir = "/opt/life",
    [switch]$WithHttps,
    [string]$Domain = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path "backend\.env")) {
    throw "Нет backend\.env — сначала заполните секреты."
}

Write-Host "→ rsync/scp на ${Host}:${RemoteDir}"

# Предпочитаем tar+ssh (без зависимости от rsync на Windows)
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$archive = Join-Path $env:TEMP "life_deploy_$stamp.tgz"

Write-Host "Упаковываю…"
tar -czf $archive `
    --exclude=.git `
    --exclude=.local_run `
    --exclude=backend/.venv `
    --exclude=backend/data `
    --exclude=**/__pycache__ `
    --exclude=**/.pytest_cache `
    --exclude=max_bot/inbox `
    --exclude=max_bot/history `
    backend max_bot deploy docker-compose.yml README.md

ssh $Host "mkdir -p $RemoteDir"
scp $archive "${Host}:/tmp/life_deploy.tgz"
ssh $Host "mkdir -p $RemoteDir && tar -xzf /tmp/life_deploy.tgz -C $RemoteDir && rm /tmp/life_deploy.tgz"

if ($Domain) {
    $vpsEnv = @"
APP_BASE_URL=https://$Domain
APP_ENV=production
TELEGRAM_MODE=webhook
SITE_DOMAIN=$Domain
API_PORT=8000
"@
    $vpsEnv | ssh $Host "cat > $RemoteDir/deploy/vps.env"
}

$setupArgs = ""
if ($WithHttps) { $setupArgs = "--with-https" }

Write-Host "→ setup_vps.sh $setupArgs"
ssh $Host "cd $RemoteDir && bash deploy/setup_vps.sh $setupArgs"

Remove-Item $archive -Force -ErrorAction SilentlyContinue
Write-Host "Готово."
