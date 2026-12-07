# 运维手册

配套：[架构 v0.2](architecture-v0.2.md)、[工程化手册](engineering-handbook-v0.1.md)。

## 1. 生产拓扑

```text
Internet
  │
  ▼
Nginx (web 容器 :80/:443)
  ├─ /           学生端静态资源 (/usr/share/nginx/html/student)
  ├─ /admin/     管理后台静态资源 (/usr/share/nginx/html/admin)
  ├─ /api/       → api:8000
  └─ /healthz    → api:8000

api (uvicorn × 2 workers)  ←→ PostgreSQL 16
  │                        ←→ Redis 7
  └─ /metrics (内网白名单)
```

启动：

```bash
cp deploy/prod/.env.example deploy/prod/.env   # 填强密码
docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env up -d --build
docker compose -f deploy/prod/docker-compose.yml exec api alembic upgrade head
```

## 2. 指标与告警

`GET /metrics` 暴露 Prometheus 指标（Nginx 仅放行内网网段）：

| 指标 | 用途 | 建议告警 |
| --- | --- | --- |
| `http_requests_total{status}` | 错误率 | 5xx 比例 > 1%（5 分钟） |
| `http_request_duration_seconds` | P95 / P99 | 下单接口 P95 > 1s |
| `slot_capacity_mismatch` | 对账差异 | > 0 立即 P1 |
| `orders_created_total` | 业务量 | 环比骤降 50% |
| `slot_full_total` | 时段约满 | 持续增长说明容量不足 |

限制：`prometheus_client` 默认单进程。多 worker 时指标按进程各自计数，需要精确聚合时改用 multiprocess 模式（`PROMETHEUS_MULTIPROC_DIR`）。

## 3. 每日对账

```bash
cd services/api
python scripts/reconcile.py                 # 全量
python scripts/reconcile.py --date 2026-12-07
```

- 退出码 0 = 一致，1 = 存在差异，便于 cron / 告警接入。
- 检查项：`slot_capacities.used` 与未取消/未退款订单数是否一致（取件腿与送回腿分别统计）。
- 发现差异：先暂停对应时段预约（`PUT /admin/stores/{id}/slots` 置 0），再人工核对订单，最后修正 `used`。

## 4. 备份与恢复

```bash
export POSTGRES_PASSWORD=***
./scripts/backup_db.sh                  # → backups/laundry-<ts>.sql.gz
./scripts/restore_db.sh backups/laundry-<ts>.sql.gz
```

| 项 | 目标 | 做法 |
| --- | --- | --- |
| RPO | ≤ 5 分钟 | 每日全量 + WAL 归档（托管库开启 PITR） |
| RTO | ≤ 30 分钟 | 恢复全量 + 重放 WAL + 冒烟 |
| 演练 | 每季度 | 恢复到独立实例，跑 `alembic upgrade head` 与对账脚本 |

恢复后必做：`/readyz` 通过、登录冒烟、`scripts/reconcile.py` 通过。

## 5. 发布与回滚

1. 打 tag 前的检查由 `scripts/release.ps1` 完成（版本号、发布说明、CHANGELOG、工作区）。
2. 推送 tag 触发 Release 工作流，校验通过后自动创建 GitHub Release。
3. 生产发布：`docker compose ... pull` 或本地构建 → `up -d` → 观察 4 个黄金信号 10 分钟。
4. 回滚：切回上一个镜像 tag 重新 `up -d`；数据库变更必须向后兼容（Expand-Contract）。

## 6. 多实例

```bash
docker compose -f deploy/prod/docker-compose.yml up -d --scale api=2
```

- API 无状态，JWT 无服务端会话，可直接水平扩展。
- Nginx 的 `proxy_pass http://api:8000` 依赖 Docker DNS 轮询；如需精细负载均衡，改为 upstream + `resolver 127.0.0.11`。
- 指标为单进程口径，多实例请接 Prometheus 多目标抓取。

## 7. 故障处置

| 现象 | 判断 | 处置 |
| --- | --- | --- |
| `/readyz` 503 | 数据库不可达 | 检查 postgres 容器、连接池、磁盘 |
| 5xx 飙升 | 看日志 `trace_id` 与最新发布 | 先回滚，再定位 |
| 时段超卖告警 | `slot_capacity_mismatch > 0` | 暂停该时段预约，核对订单，修 `used` |
| 登录大面积失败 | Redis 不可用 / 密钥轮换 | 检查 Redis 与 `APP_JWT_SECRET` 一致性 |
| 管理端空白页 | Nginx `/admin/` 配置或 `ADMIN_BASE` | 确认构建参数与静态目录 |

## 8. SLO

| SLI | 目标 |
| --- | --- |
| API 可用性 | 99.9% / 月 |
| 下单成功率 | ≥ 99.5% |
| 下单 P95 | < 300ms |
| 时段超卖 | 0 |
| 数据恢复 | RPO ≤ 5min / RTO ≤ 30min |
