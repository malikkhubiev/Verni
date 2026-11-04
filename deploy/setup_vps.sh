#!/usr/bin/env bash
# Один раз на чистом VPS (Ubuntu 22.04+): ставит Docker и поднимает стек.
# Запуск из корня репозитория на сервере:
#   bash deploy/setup_vps.sh
#   bash deploy/setup_vps.sh --with-https   # + Caddy (нужен SITE_DOMAIN в .env)

set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

WITH_HTTPS=0
for arg in "$@"; do
  case "$arg" in
    --with-https) WITH_HTTPS=1 ;;
  esac
done

if [[ ! -f backend/.env ]]; then
  echo "Нет backend/.env — скопируйте с локальной машины и поправьте APP_BASE_URL / секреты."
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Ставлю Docker…"
  curl -fsSL https://get.docker.com | sh
  systemctl enable --now docker
fi

# docker compose plugin
if ! docker compose version >/dev/null 2>&1; then
  echo "Нужен Docker Compose v2 (plugin). Установите docker-compose-plugin."
  exit 1
fi

# Подтянуть переменные для compose (опциональный .env в корне)
if [[ -f deploy/vps.env ]]; then
  set -a
  # shellcheck disable=SC1091
  source deploy/vps.env
  set +a
  export APP_BASE_URL TELEGRAM_MODE APP_ENV API_PORT SITE_DOMAIN
  export POSTGRES_USER POSTGRES_PASSWORD POSTGRES_DB RESET_DATABASE
  export MAX_BOT_TOKEN MAX_CHAT_ID
fi

# На VPS всегда webhook + production, если не задано иное
export APP_ENV="${APP_ENV:-production}"
export TELEGRAM_MODE="${TELEGRAM_MODE:-webhook}"

echo "Сборка и запуск…"
if [[ "$WITH_HTTPS" -eq 1 ]]; then
  if [[ -z "${SITE_DOMAIN:-}" ]]; then
    echo "Для --with-https задайте SITE_DOMAIN в deploy/vps.env"
    exit 1
  fi
  # Caddyfile подставляет {$SITE_DOMAIN}
  export SITE_DOMAIN
  docker compose --profile web up -d --build
else
  docker compose up -d --build
fi

echo
echo "Жду health…"
for i in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:${API_PORT:-8000}/api/health" >/dev/null 2>&1; then
    echo "OK: http://127.0.0.1:${API_PORT:-8000}/api/health"
    docker compose ps
    echo
    echo "Дальше:"
    echo "  1) DNS A-запись → этот сервер"
    echo "  2) APP_BASE_URL в backend/.env = https://ваш-домен"
    echo "  3) ЮKassa webhook: {APP_BASE_URL}/api/yookassa/webhook"
    echo "  4) Telegram webhook выставится сам при старте api"
    exit 0
  fi
  sleep 2
done

echo "Health не поднялся — смотрите: docker compose logs api --tail=100"
exit 1
