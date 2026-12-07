#!/usr/bin/env bash
# 数据库备份：pg_dump 压缩后落盘，默认保留在 backups/
# 用法：POSTGRES_PASSWORD=xxx ./scripts/backup_db.sh [输出文件]
set -euo pipefail

STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="${1:-backups/laundry-${STAMP}.sql.gz}"
mkdir -p "$(dirname "$OUT")"

docker compose -f deploy/prod/docker-compose.yml exec -T postgres \
  pg_dump -U laundry -d laundry --no-owner --clean --if-exists \
  | gzip > "$OUT"

echo "backup written: $OUT ($(du -h "$OUT" | cut -f1))"
