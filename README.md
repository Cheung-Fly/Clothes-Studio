# 校园洗衣服务系统

面向高校的「线上下单 + 定时段上门取送 + 网点集中洗涤」平台。学生在线选网点、选时段下单，网点员工按取件清单上门取衣、洗涤、送回。

> 企业级生产项目：FastAPI + PostgreSQL + Redis + RabbitMQ 后端，Vue 3 双端（学生 H5 / 管理后台）。
> 当前阶段：**v2.2.0 统一账号（既是学生也是商家）**，详见 [路线图](#路线图)。

## 技术栈

| 层 | 选型 |
| --- | --- |
| 后端 | Python 3.12+ / FastAPI / Pydantic v2 / SQLAlchemy 2 (async) / Alembic |
| 数据 | PostgreSQL 16 / Redis 7 / RabbitMQ 3.13 |
| 前端 | Vue 3 + TypeScript + Vite；学生端 Vant 4，管理端 Element Plus |
| 工程 | Ruff / mypy strict / pytest / GitHub Actions / Docker / Helm |

## 目录结构

```text
.
├─ services/api/            # FastAPI 后端
│  ├─ app/
│  │  ├─ api/               # HTTP 边界：路由、鉴权、校验
│  │  ├─ core/              # 配置、日志、错误、安全
│  │  ├─ domain/            # 纯业务：状态机、计价、容量（不依赖框架）
│  │  ├─ models/            # ORM（v0.2.0 接入）
│  │  ├─ repositories/      # 数据访问（v0.2.0 接入）
│  │  └─ services/          # 用例编排（v0.2.0 接入）
│  └─ tests/
├─ apps/
│  ├─ student/              # 学生端 H5（Vue 3 + Vant）
│  └─ admin/                # 管理后台（Vue 3 + Element Plus）
├─ deploy/compose/          # 本地与单机部署
├─ docs/                    # PRD、架构、ADR、发布说明
└─ .github/workflows/       # CI 与自动发布
```

## 快速开始（后端）

```powershell
cd services/api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe scripts\seed_dev.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

打开 <http://127.0.0.1:8000/docs> 查看接口文档。演示账号 `20230001` / `staff01` / `admin`，密码 `Passw0rd!`。

```powershell
# 质量门禁（与 CI 一致）
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\mypy.exe app
.\.venv\Scripts\pytest.exe --cov=app
```

## 快速开始（前端）

```powershell
# 仓库根目录，先确保后端已启动
npm install
npm run dev:student   # http://localhost:5173  学生端
npm run dev:admin     # http://localhost:5174  管理后台（staff01 / Passw0rd!）
```

学生端用 `20230001 / Passw0rd!` 登录；管理后台员工用 `staff01`、管理员用 `admin`，密码相同。

## Docker

```powershell
# 本地依赖栈（开发）
docker compose -f deploy/compose/docker-compose.yml up --build

# 生产编排（API + Web + PostgreSQL + Redis）
cp deploy/prod/.env.example deploy/prod/.env   # 填写强密码
docker compose -f deploy/prod/docker-compose.yml --env-file deploy/prod/.env up -d --build
```

生产部署、指标告警、对账、备份恢复与故障处置见 [运维手册](docs/operations.md)。

## 文档

| 文档 | 说明 |
| --- | --- |
| [PRD v0.3](docs/prd-campus-laundry-v0.2.md) | 需求、流程、功能清单、决策记录 |
| [架构 v0.2](docs/architecture-v0.2.md) | 企业级架构、SLO、可靠性、可观测、安全 |
| [工程化手册](docs/engineering-handbook-v0.1.md) | 分支、CI、DoD、测试、发布、事故响应 |
| [运维手册](docs/operations.md) | 生产拓扑、指标、对账、备份恢复、故障处置 |
| [ADR](docs/adr/) | 架构决策记录 |
| [发布说明](docs/releases/) | 每个版本的变更与升级指引 |

## 版本与发布

- 语义化版本：`vMAJOR.MINOR.PATCH`，`-rc.N` 为预发布。
- 开发流程：`feat/*` → PR → squash 合入 `main` → 打 annotated tag → 推送触发自动 Release。
- 详细步骤见 [CONTRIBUTING.md](CONTRIBUTING.md#发布流程)。

## 路线图

| 版本 | 内容 | 状态 |
| --- | --- | --- |
| v0.1.0 | 工程骨架、领域核心（状态机 / 计价 / 容量）、CI、发布流水线 | ✅ 已发布 |
| v0.2.0 | 数据库模型与迁移、账号体系、JWT 鉴权、RBAC、PII 加密 | ✅ 已发布 |
| v0.3.0 | 网点 / 服务 / 时段查询、报价与下单、Mock 支付、防超卖 | ✅ 已发布 |
| v0.4.0 | 员工端履约接口、取件批次、门店数据域 | ✅ 已发布 |
| v0.5.0 | 学生端 H5（登录 / 网点 / 下单 / 订单 / 支付） | ✅ 已发布 |
| v0.6.0 | 管理后台（员工接单 / 批次 / 状态操作）、token 自动刷新 | ✅ 已发布 |
| v0.7.0 | 管理配置接口、批次楼栋分组、容量保护 | ✅ 已发布 |
| v1.0.0 | 企业基线：指标、OTel、对账、生产编排、备份恢复 | ✅ 已发布 |
| v1.1.0 | 门口拍照、按取送方式裁剪动作、管理配置界面、批次路线 | ✅ 已发布 |
| v1.2.0 | 站内通知、评价与差评筛选 | ✅ 已发布 |
| v1.3.0 | 支付流水与网关适配器、优惠券、经营报表 | ✅ 已发布 |
| v1.4.0 | 退款闭环、支付发起与回调验签 | ✅ 已发布 |
| v2.0.0 | 校园内务整理：广场接单、商家资质、聊天、直选商家 | ✅ 已发布 |
| v2.1.0 | 内务支付托管、完成评价与商家服务套餐 | ✅ 已发布 |
| v2.2.0 | 统一账号：同一学生既可发单接单，也可认证商家经营 | ✅ 当前 |
| v2.3.0 | 真实支付渠道与提现、WebSocket 聊天与未读 | 计划中 |
