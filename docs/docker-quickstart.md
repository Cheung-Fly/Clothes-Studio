# Docker 全栈启动与验证指南

> 适用版本：v1.4.0
> 说明：本文命令在仓库根目录执行；v1.1.0 起 API 镜像已内置 `alembic` 与 `scripts`，无需再 `docker cp`。

## 0. 前置条件

- Docker Desktop 已安装并运行（Engine running）。
- 端口 `80` 空闲；被占用时见第 2 步的替代方案。
- 首次构建需拉取 `python:3.13-slim`、`node:22-alpine`、`postgres:16-alpine`、`redis:7-alpine`、`nginx:1.27-alpine`。

## 1. 启动 Docker Desktop 并确认

```powershell
docker info --format "server={{.ServerVersion}}"
```

输出服务端版本即就绪。

## 2. 准备环境变量

```powershell
Copy-Item deploy\prod\.env.example deploy\prod\.env
```

编辑 `deploy/prod/.env`，替换以下三项为强随机值（生产模式会校验，示例值会被拒绝启动）：

| 变量 | 要求 |
| --- | --- |
| `POSTGRES_PASSWORD` | 数据库密码 |
| `APP_JWT_SECRET` | ≥32 字符 |
| `APP_PII_KEY` | ≥32 字符 |

> 端口 80 被占用：把 `deploy/prod/docker-compose.yml` 中 web 的 `- "80:80"` 改为 `- "8080:80"`，并把 `.env` 的 `APP_CORS_ORIGINS` 改为 `["http://localhost:8080"]`；下文 URL 相应加 `:8080`。

## 3. 构建并启动

```powershell
docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env up -d --build
```

首次构建约 3–8 分钟。等待就绪：

```powershell
Invoke-RestMethod http://localhost/readyz
```

返回 `status : ready`。

> `$c` 变量只在当前 PowerShell 会话有效，新开窗口请改用完整 `-f ... --env-file ...` 命令。

## 4. 初始化数据库

**迁移**（首次与每次升级后都要执行）：

```powershell
docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env exec api alembic upgrade head
```

v1.4.0 会看到 `0001_initial`、`0002_order_idempotency`、`0003_door_photo`、`0004_notifications_reviews`、`0005_payments_coupons`、`0006_refunds`。

**种子数据**（仅演示环境）：

```powershell
docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env exec api python scripts/seed_dev.py
```

期望输出 `seed ok`。

## 5. 验证

### 5.1 浏览器

| 入口 | 地址 | 账号 |
| --- | --- | --- |
| 学生端 | <http://localhost/> | `20230001` / `Passw0rd!` |
| 管理后台（员工） | <http://localhost/admin/> | `staff01` / `Passw0rd!` |
| 管理后台（管理员） | <http://localhost/admin/> | `admin` / `Passw0rd!` |

员工登录看到订单管理与取件批次；管理员登录看到网点 / 服务 / 时段配置。

### 5.2 接口冒烟

```powershell
$base = "http://localhost/api/v1"
$login = Invoke-RestMethod -Method Post -Uri "$base/auth/login" -ContentType "application/json" -Body '{"account":"20230001","password":"Passw0rd!"}'
$h = @{ Authorization = "Bearer $($login.access_token)" }
$stores = Invoke-RestMethod "$base/stores" -Headers $h
$store = $stores[0]
$detail = Invoke-RestMethod "$base/stores/$($store.id)" -Headers $h
$today = Get-Date -Format "yyyy-MM-dd"
$slots = Invoke-RestMethod "$base/stores/$($store.id)/slots?date=$today&leg=PICKUP" -Headers $h
$items = @(@{ service_id = $detail.services[0].id; quantity = 2 })
$quote = Invoke-RestMethod -Method Post -Uri "$base/orders/quote" -Headers $h -ContentType "application/json" -Body (@{ store_id = $store.id; delivery_mode = "DOOR_BOTH"; items = $items } | ConvertTo-Json -Depth 6)
$order = Invoke-RestMethod -Method Post -Uri "$base/orders" -Headers @{ Authorization = $h.Authorization; "Idempotency-Key" = [guid]::NewGuid().ToString() } -ContentType "application/json" -Body (@{ store_id = $store.id; delivery_mode = "DOOR_BOTH"; items = $items; pickup_slot_id = $slots[0].id; quote_token = $quote.quote_token } | ConvertTo-Json -Depth 6)
Invoke-RestMethod -Method Post -Uri "$base/orders/$($order.order_no)/pay" -Headers $h | Out-Null
"order=$($order.order_no) total=$($quote.total_cents)"
```

### 5.3 门口拍照

1. 学生端打开该订单详情 → 「拍照标记放门口」上传一张图。
2. 员工登录 → 订单管理 → 该订单「门口照」列点「查看」。

## 6. 常用命令

```powershell
docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env ps
docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env logs -f api
docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env down
docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env down -v   # 清空数据与照片
```

## 7. 排障

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `docker info` 报 pipe 不存在 | Docker Desktop 未启动 | 启动并等 Engine running |
| api 反复重启 | 生产密钥校验失败 | 检查 `.env` 中 JWT/PII 密钥长度与示例值 |
| 订单接口 500 | 未执行迁移 | `exec api alembic upgrade head` |
| 登录 401 | 未灌种子 | 执行第 4 步种子命令 |
| `/admin/` 空白 | 旧镜像 / 缓存 | 重建 web 镜像并强制刷新（v1.1.0 已修复路由 base） |
| 照片 404 | `media` 卷未挂载或照片已清 | 检查 compose 的 `media:/app/media` 与卷是否被 `down -v` 删除 |
| 下单 40901 | 时段容量占满 | 调整容量或换时段 |
| `/metrics` 从宿主机 403 | Nginx 仅放行内网 | 预期行为，从内网抓取或用 `exec api` 访问 |

## 8. 数据与卷

| 卷 | 内容 | 清理影响 |
| --- | --- | --- |
| `pgdata` | 业务数据 | `down -v` 会清空 |
| `redisdata` | Redis AOF | 可清 |
| `media` | 门口照片 | `down -v` 会清空 |

## 9. 离线重建（registry 不可达时）

若 Docker Hub 无法访问、但本机已有上一版镜像，可用「层叠」方式只替换代码与静态资源：

```powershell
docker build -f deploy/offline/Dockerfile.api -t campus-laundry-prod-api:latest .

npm run build:student
$env:ADMIN_BASE = "/admin/"
npm run build:admin
New-Item -ItemType Directory -Force .tmp/web-context | Out-Null
Copy-Item apps/student/dist .tmp/web-context/student -Recurse
Copy-Item apps/admin/dist .tmp/web-context/admin -Recurse
docker build -f deploy/offline/Dockerfile.web -t campus-laundry-prod-web:latest .tmp/web-context

docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env up -d
```

注意：

- 离线镜像以旧镜像为底座，只替换 `app/`、`alembic/`、`scripts/` 与静态资源；
- **若新增了 Python / Node 依赖，必须恢复 registry 访问并使用正常 `docker compose build`**；
- 该方式适合临时验证，不作为正式发布流程。
