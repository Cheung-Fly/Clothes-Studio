#!/usr/bin/env bash
# 数据库恢复：从 pg_dump 压缩文件恢复到本地 compose 的 postgres
# 用法：POSTGRES_PASSWORD=xxx ./scripts/restore_db.sh backups/laundry-xxx.sql.gz
set -euo pipefail

FILE="${1:?usage: restore_db.sh <backup.sql.gz>}"
test -f "$FILE" || { echo "file not found: $FILE" >&2; exit 1; }

gunzip -c "$FILE" | docker compose -f deploy/prod/docker-compose.yml exec -T postgres \
  psql -U laundry -d laundry -v ON_ERROR_STOP=1

echo "restore finished from: $FILE"
