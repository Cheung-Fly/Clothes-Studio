# 校园洗衣服务系统 · 技术架构设计

| 项目 | 内容 |
| --- | --- |
| 版本 | v0.1 |
| 日期 | 2026-12-07 |
| 对应需求 | `prd-campus-laundry-v0.2.md` |
| 结论 | 单体模块化 + FastAPI + PostgreSQL + Redis + Vue 3 双端，Docker Compose 单机部署 |

---

## 1. 目标、约束与架构原则

**业务约束（来自 PRD）**

- 单校区、多网点，日订单 ≤ 500，峰值 20 单/分钟。
- 三角色（学生 / 网点员工 / 平台管理员）。
- 计价单位：件 / 桶 / 袋；取送方式 4 种组合 + 配送费。
- 核心难点：**时段容量防超卖**、**订单状态机**、**取送批次调度**。
- 团队 2–4 人，6–8 周交付，1 台云服务器预算。

**架构原则**

1. **单体优先，模块化边界清晰**：一个 FastAPI 应用，内部按领域分包，为将来拆分留下接缝。
2. **一致性优先于极限性能**：时段容量、订单金额必须强一致，宁可慢一点也不能超卖 / 少收钱。
3. **配置化**：服务、价格、配送费、时段、容量全部落库，不写死在代码里。
4. **契约先行**：后端 OpenAPI 自动生成前端 TypeScript 客户端，避免接口对不上。
5. **可观测**：结构化日志 + trace_id + 关键业务指标。
6. **不过度设计**：不引入微服务、K8s、Kafka、分库分表、CQRS；数据量级根本用不上。

## 2. 总体架构

```mermaid
flowchart LR
  subgraph Client["客户端"]
    S["学生端 H5<br/>Vue 3 + Vant"]
    A["管理后台<br/>Vue 3 + Element Plus"]
  end

  N["Nginx<br/>静态资源 + 反向代理 + TLS"]

  subgraph App["FastAPI 单体应用"]
    API["API 层 /api/v1<br/>鉴权 · 限流 · 校验"]
    DOM["领域层<br/>订单 · 时段 · 计价 · 调度 · 状态机"]
    REPO["仓储层<br/>SQLAlchemy 2.0"]
    WK["Worker<br/>APScheduler<br/>超时关单 · Outbox 投递"]
  end

  PG[("PostgreSQL 16<br/>主数据 + 订单 + 容量")]
  RD[("Redis 7<br/>缓存 · 限流 · 幂等 · 锁")]
  OSS[("对象存储<br/>MinIO / OSS<br/>取件照片")]
  LLM[["LLM 网关<br/>二期"]]

  S --> N
  A --> N
  N --> API
  API --> DOM
  DOM --> REPO
  REPO --> PG
  DOM --> RD
  WK --> PG
  WK --> RD
  API --> OSS
  WK -.-> LLM
```

**分层职责**

| 层 | 职责 | 禁止 |
| --- | --- | --- |
| API 层 | 路由、参数校验、鉴权、序列化、限流 | 写业务规则、直接拼 SQL |
| 领域层 | 状态机迁移、容量扣减、计价、批次生成 | 依赖 FastAPI 的 Request 对象 |
| 仓储层 | SQL 与事务边界、数据权限过滤 | 抛业务异常 |
| Worker | 定时扫单、Outbox 投递、缓存刷新 | 处理用户请求 |

## 3. 技术选型

### 3.1 选型总表

| 层 | 选型 | 版本 | 理由 |
| --- | --- | --- | --- |
| 学生端 | Vue 3 + TypeScript + Vite + Vant 4 | Vue 3.5 / Vite 6 | 移动端组件齐全，中文生态成熟，上手快 |
| 管理端 | Vue 3 + Element Plus + ECharts | EP 2.x | 表格 / 表单 / 图表开箱即用 |
| 状态管理 | Pinia | 2.x | 官方推荐，TS 友好 |
| HTTP 客户端 | openapi-fetch（由 OpenAPI 生成类型） | — | 契约驱动，改接口前端立刻报错 |
| 后端 | Python 3.12 + FastAPI + Pydantic v2 | 0.115+ | 异步、自动文档、类型校验、AI 生态 |
| ORM | SQLAlchemy 2.0 async + asyncpg | 2.0 | 擅长复杂查询与事务控制 |
| 迁移 | Alembic | 1.13+ | 版本化建表 / 改表 |
| 数据库 | PostgreSQL 16 | 16 | 行锁、`UPDATE ... RETURNING`、部分索引、JSONB、约束强 |
| 缓存 | Redis 7 | 7.x | 余量缓存、限流、幂等键、分布式锁 |
| 定时任务 | APScheduler（MVP） | 3.x | 单体内置，零额外依赖；量大后换 Celery / Arq |
| 对象存储 | MinIO（本地）/ 阿里云 OSS | — | 照片上传，预签名直传 |
| 部署 | Docker Compose + Nginx | — | 单机可运维，成本低 |
| CI | GitHub Actions | — | lint + test + build + 镜像 |
| 质量 | Ruff + mypy + pytest + Playwright | — | 静态检查、单测、E2E |
| 可观测 | structlog + Sentry + Prometheus/Grafana | — | 日志、异常、指标 |

### 3.2 关键取舍说明

**为什么 PostgreSQL 而不是 MySQL**

时段容量扣减依赖 `UPDATE ... SET used = used + 1 WHERE used < capacity RETURNING used`，PostgreSQL 的 `RETURNING` 与更强的约束 / 部分索引让并发控制更直接；`JSONB` 适合存订单快照与配置；`asyncpg` 性能优秀。MySQL 也能做，但需要额外查询才能拿到扣减后的值。

**为什么 Vue 3 而不是 React / Next.js**

学生端是 H5，管理端是后台，两者都**不需要 SSR / SEO**，用 Vite 打包成静态资源即可。Vant + Element Plus 覆盖了移动端与后台 90% 的组件，小团队交付最快。若团队已熟悉 React，可等价替换为 React + Ant Design Mobile + Ant Design，架构不变。

**为什么 MVP 不上 Celery**

500 单/日的规模，需要定时的只有"超时关单、提醒、Outbox 投递"三类任务，APScheduler + 数据库行锁（`FOR UPDATE SKIP LOCKED`）足够，且少一个中间件。任务量上来或需要多实例时，再切 Celery / Arq，接口不变。

**为什么不上微服务 / 消息队列**

单校区 500 单/日，峰值约 0.33 写 QPS。微服务带来的网络调用、分布式事务、运维成本远超收益。状态变更的副作用用 **Outbox 表 + 轮询投递** 保证不丢，不需要 Kafka。

## 4. 数据模型设计

### 4.1 核心表

```text
building          宿舍楼字典(id, name, lng, lat)
store             网点(id, name, address, lng, lat, business_hours, pickup_fee, return_fee, status)
store_building    网点服务楼栋(store_id, building_id, distance_m)   UNIQUE(store_id, building_id)

user              账号(id, phone, password_hash, role, status)
student_profile   学生(user_id, student_no, name, building_id, room, phone)
staff             员工(user_id, store_id)

service_item      服务项(id, store_id, category, name, unit_type, price, capacity_hint, status)
                   unit_type ∈ {PIECE 件, BUCKET 桶, BAG 袋}

time_slot         时段模板(id, store_id, weekday, start_time, end_time)
slot_capacity     容量(store_id, slot_date, start_time, leg_type, capacity, used, version)
                   UNIQUE(store_id, slot_date, start_time, leg_type)
                   leg_type ∈ {PICKUP 取件, RETURN 送回}

address           地址(id, user_id, building_id, room, contact, phone, is_default)

order             订单(id, order_no, user_id, store_id, status, delivery_mode,
                        pickup_slot_id, return_slot_id, expected_drop_at,
                        subtotal, delivery_fee, express_fee, discount, total,
                        pay_status, remark, version, created_at)
                   delivery_mode ∈ {DOOR_BOTH, DOOR_PICKUP, DOOR_RETURN, SELF}
order_item        明细(id, order_id, service_id, qty, unit_price, snapshot)
order_status_log  状态流水(id, order_id, from_status, to_status, operator_id, remark, created_at)

payment           支付(id, order_id, channel, trade_no, amount, status, raw)
refund            退款(id, order_id, amount, reason, status, operator_id)
outbox_event      事件(id, aggregate_type, aggregate_id, event_type, payload, status, retry, next_at)
notification      站内信(id, user_id, type, title, content, read_at)
audit_log         审计(id, operator_id, action, target, detail, ip, created_at)
review            评价(id, order_id, rating, tags, content, images)
```

### 4.2 关键约束与索引

| 对象 | 约束 / 索引 | 目的 |
| --- | --- | --- |
| `slot_capacity` | `UNIQUE(store_id, slot_date, start_time, leg_type)` | 容量行唯一，扣减不重复 |
| `order` | `UNIQUE(order_no)`、`(user_id, created_at DESC)`、`(store_id, status, created_at)` | 订单号幂等、我的订单、网点待办 |
| `order` | `(status, created_at)` 部分索引 `WHERE status='CREATED'` | 超时关单扫描快 |
| `outbox_event` | `(status, next_at)` 部分索引 | 投递扫描快 |
| `store_building` | `UNIQUE(store_id, building_id)` | 防重复配置 |
| `payment` | `UNIQUE(channel, trade_no)` | 回调幂等 |

### 4.3 约定

- **金额一律用整数「分」**（`BIGINT`），禁止浮点；展示时除 100。
- **时间统一 `timestamptz` 存 UTC**，接口层转 `Asia/Shanghai`。
- 订单项保存**价格快照**（服务名、单价、单位），后台改价不影响历史订单。
- 枚举用字符串 + 数据库 `CHECK` 约束，方便扩展与可读性。

## 5. 核心流程与算法

### 5.1 时段容量与防超卖（最关键）

**真相源放在数据库，Redis 只做展示缓存。** 这是本设计最重要的判断：500 单/日的量级下，数据库行锁足以支撑，引入 Redis 预扣反而要处理"缓存与库不一致"的对账问题。高并发场景下的 Redis 预扣方案作为扩展点保留。

```sql
-- 预占：原子扣减，返回 0 行 = 已满
UPDATE slot_capacity
   SET used = used + 1, version = version + 1
 WHERE store_id = :store
   AND slot_date = :date
   AND start_time = :start
   AND leg_type = :leg
   AND used < capacity
RETURNING used, capacity;
```

**下单事务边界**

```text
BEGIN
  1. 校验幂等键（Redis SETNX，24h）
  2. 校验报价 token（防篡改金额）
  3. UPDATE slot_capacity ... RETURNING   -- 0 行 → 409 SLOT_FULL
  4. INSERT order / order_item / order_status_log
  5. INSERT outbox_event(OrderCreated)
COMMIT
```

**释放（超时 / 取消）**：与状态迁移放在同一事务，用条件更新保证只释放一次：

```sql
UPDATE orders SET status = 'CANCELLED', version = version + 1
 WHERE id = :id AND status = 'CREATED';      -- 返回 1 行才继续
UPDATE slot_capacity SET used = used - 1
 WHERE id = :slot_id AND used > 0;
```

**超时关单**：APScheduler 每分钟扫描，`FOR UPDATE SKIP LOCKED` 取 100 条，避免多实例重复处理。

**余量读取**：`GET /stores/{id}/slots` 直接查库（带索引，毫秒级），Redis 缓存 5 秒，写入时删除相关 key。展示允许 5 秒延迟，扣减绝不允许。

### 5.2 附近网点匹配

```python
served = store_building where building_id = student.building_id
candidates = served or [s for s in stores if haversine(s, building) <= radius]
candidates = [s for s in candidates if s.status == ACTIVE]
candidates.sort(key=lambda s: (s.distance_m, -s.rating, -s.remaining_slots))
```

复杂度 O(n)，网点数在几十的量级，无需空间索引；楼栋坐标与网点坐标都用 `haversine` 计算球面距离。

### 5.3 计价引擎

```
小计   = Σ(服务项单价 × 数量)        # 件 / 桶 / 袋 由 unit_type 决定语义
加急费 = 规则表命中则加收             # P1
楼层费 = 无电梯且楼层 > N 加收        # P1
配送费 = pickup_fee(取送方式含上门取) + return_fee(含上门送)
优惠   = 券 / 满减 / 首单              # P2
应付   = 小计 + 加急 + 楼层 + 配送费 - 优惠
```

实现要点：

- 用**策略模式**按 `unit_type` 与费用类型分派，新增计价规则只加策略类。
- `POST /orders/quote` 返回明细 + `quote_token`（含金额哈希与过期时间）；`POST /orders` 重新计算并校验 token，**前端传来的金额一律不信任**。
- 所有金额整数分，舍入规则显式写死（四舍五入到分）。

### 5.4 订单状态机

表驱动，转换表是唯一入口：

```python
TRANSITIONS = {
  ("CREATED", "pay"):       ("PAID",     guard_paid),
  ("PAID", "accept"):       ("ACCEPTED", guard_staff_of_store),
  ("PAID", "reject"):       ("REFUNDING", guard_staff_of_store),
  ("ACCEPTED", "pick"):     ("PICKING",  guard_staff_of_store),
  ("PICKING", "picked"):    ("PICKED",   guard_staff_of_store),
  ("PICKED", "ready"):      ("READY",    guard_staff_of_store),
  ("READY", "deliver"):     ("DELIVERING", guard_staff_of_store),
  ("DELIVERING", "complete"): ("COMPLETED", guard_staff_of_store),
  ("ACCEPTED", "cancel"):   ("CANCELLED", guard_cancel_window),
  ...
}
```

- 每次迁移：`UPDATE orders SET status=:to, version=version+1 WHERE id=:id AND status=:from AND version=:v`，影响行数为 0 即并发冲突，返回 409。
- 副作用（通知、积分、报表）不写在迁移里，改为写 `outbox_event`，提交后由 Worker 投递，保证「状态改了但通知没发」不会发生。
- 所有迁移写 `order_status_log`，管理端时间轴直接读它。

### 5.5 取件批次与路线

**输入**：某网点某天某时段的待取件订单。
**步骤**：

1. 按楼栋分组，同楼栋内按房间号排序。
2. 以网点为起点，对楼栋做**最近邻**排序，得到初始路线。
3. 楼栋数 > 8 时做 **2-opt** 局部优化（消除交叉路径）。
4. 输出：批次 → 楼栋顺序 → 每栋的订单列表 → 预计耗时（步行距离 / 1.2 m/s + 每单 3 分钟）。

**为什么不直接上 VRP**：单批次通常 5–20 单、3–8 栋楼，贪心 + 2-opt 已经接近最优且实现只要几十行；点数上百再考虑 OR-Tools。

### 5.6 Outbox 与通知

```text
业务事务内 INSERT outbox_event
Worker 每 5 秒: SELECT ... WHERE status='PENDING' AND next_at<=now()
  FOR UPDATE SKIP LOCKED LIMIT 50
  → 投递（站内信 / 模拟短信）
  → 成功置 SENT；失败 retry+1，指数退避，超 5 次置 DEAD
```

好处：通知与业务解耦、可重试、可审计；不引入 MQ 也能保证最终一致。

### 5.7 实时状态

- MVP：前端 30 秒轮询订单详情，管理端 60 秒刷新看板。
- 二期：`SSE`（`/orders/{id}/stream`）推送状态变更，比 WebSocket 简单，单向足够。

## 6. API 设计

### 6.1 约定

- 前缀 `/api/v1`，RESTful，资源复数；动作类用子资源（`/orders/{id}/cancel`）。
- 统一响应：`{ "code": 0, "message": "ok", "data": {...}, "trace_id": "..." }`。
- 分页：`?cursor=&limit=`（游标分页，避免深翻页）。
- 鉴权：`Authorization: Bearer <access_token>`；access 30 分钟，refresh 7 天并轮换。
- 幂等：下单、支付回调必须带 `Idempotency-Key`。
- 限流：Redis 令牌桶，登录 10 次/分钟/IP，下单 5 次/分钟/用户。

### 6.2 接口清单（节选）

| 方法 | 路径 | 说明 | 角色 |
| --- | --- | --- | --- |
| POST | `/auth/login` | 登录（学生 / 员工 / 管理员） | 公开 |
| POST | `/auth/refresh` | 刷新 token | 公开 |
| GET | `/buildings` | 宿舍楼字典 | 学生 |
| GET | `/stores?building_id=` | 附近网点 | 学生 |
| GET | `/stores/{id}` | 网点详情 | 学生 |
| GET | `/stores/{id}/slots?date=&leg=` | 时段余量 | 学生 |
| GET | `/services?store_id=` | 服务与价格 | 学生 |
| POST | `/orders/quote` | 试算 + 报价 token | 学生 |
| POST | `/orders` | 下单（幂等） | 学生 |
| GET | `/orders` | 我的订单 | 学生 |
| GET | `/orders/{id}` | 订单详情 | 学生 / 员工 / 管理员 |
| POST | `/orders/{id}/cancel` | 取消 | 学生 |
| POST | `/payments/mock/pay` | Mock 支付 | 学生 |
| POST | `/payments/callback` | 支付回调（验签） | 网关 |
| POST | `/uploads/presign` | 照片预签名上传 | 学生 / 员工 |
| GET | `/notifications` | 站内信 | 全部 |
| GET | `/admin/orders` | 订单管理列表 | 员工 / 管理员 |
| POST | `/admin/orders/{id}/{action}` | accept/reject/pick/picked/ready/deliver/complete | 员工 / 管理员 |
| GET | `/admin/pickup-batches?date=&slot=` | 取件批次 | 员工 / 管理员 |
| POST | `/admin/stores` | 网点增删改 | 管理员 |
| POST | `/admin/services` | 服务项增删改 | 管理员 |
| PUT | `/admin/slots` | 时段容量配置 | 管理员 |
| GET | `/admin/stats/overview` | 看板数据 | 员工 / 管理员 |

### 6.3 错误码

| code | 含义 |
| --- | --- |
| 0 | 成功 |
| 40001 | 参数错误 |
| 40101 | 未登录 / token 过期 |
| 40301 | 无权限 |
| 40302 | 越权访问他人或他店数据 |
| 40901 | 时段已满 |
| 40902 | 状态冲突 / 重复操作 |
| 40903 | 报价已过期 |
| 42901 | 请求过于频繁 |
| 50001 | 服务内部错误 |

### 6.4 认证与数据权限

- 学生：学号 + 密码（Argon2id）或手机号 + 验证码；首次登录绑定楼栋与电话。
- 员工 / 管理员：账号 + 密码；后续加 TOTP。
- JWT payload：`sub`、`role`、`store_id`、`exp`。
- **数据权限在仓储层强制注入**：员工查询订单自动追加 `store_id = current_user.store_id`，学生自动追加 `user_id = current_user.id`，从根上防 IDOR，而不是靠每个接口自觉判断。

## 7. 前端架构

### 7.1 工程结构（pnpm monorepo）

```text
cloths-studio/
├─ apps/
│  ├─ student/              # 学生端 H5：Vue3 + Vant + Pinia
│  │  ├─ src/{pages,components,stores,api,router,styles}
│  │  └─ vite.config.ts
│  └─ admin/                # 管理后台：Vue3 + Element Plus + ECharts
│     └─ src/{pages,components,stores,api,router}
├─ packages/
│  ├─ api-client/           # openapi-typescript 生成，勿手改
│  └─ shared/               # 枚举、格式化、校验、设计 token
├─ services/api/            # FastAPI 后端
├─ deploy/                  # docker-compose、nginx、备份脚本
└─ docs/
```

### 7.2 学生端

- 路由：见 PRD 第 8 节；下单页用 4 步向导（服务 → 取送 → 时段 → 确认），每步可回退。
- 状态：Pinia 管 `user`、`cart(当前下单草稿)`、`orderStatus`；草稿存 `sessionStorage`，防刷新丢失。
- 移动适配：`viewport` + `rem/vw` 自适应，安全区适配 iPhone 刘海；按钮最小点击区 44px。
- 性能：路由懒加载、图片 WebP + 懒加载、首屏 < 2s（3G 快）。

### 7.3 管理端

- 表格 + 筛选 + 批量操作；订单详情右侧抽屉展示状态时间轴。
- 看板用 ECharts：今日单量、时段负载热力图、营收趋势。
- 权限：路由守卫 + 按钮级 `v-permission` 指令，但**真正的权限在后端**。

### 7.4 设计规范

- 一套 design token（色板、字号、圆角、间距）放 `packages/shared`，两端共用。
- 状态色固定：待支付橙、进行中蓝、完成绿、异常红，全站一致。

## 8. 安全设计

| 面 | 措施 |
| --- | --- |
| 传输 | 全站 HTTPS，HSTS |
| 认证 | JWT 短时效 + refresh 轮换；密码 Argon2id；登录失败锁定 |
| 授权 | RBAC + 仓储层数据范围注入；管理接口二次校验角色 |
| 注入 | ORM 参数化查询；上传文件类型 / 大小校验；富文本白名单 |
| 越权 | 所有资源查询强制带 owner / store 条件；订单号用不可枚举的 `order_no` |
| 刷单 / 重放 | 幂等键、验证码、单用户下单频率限制 |
| 支付 | 回调验签 + 金额比对 + 幂等；Mock 阶段也保留签名结构 |
| 隐私 | 手机号加密存储、列表脱敏（138****1234）；日志脱敏；导出需审批 |
| 审计 | 管理端关键操作写 `audit_log`（谁、何时、改了什么） |

## 9. 性能与容量

| 指标 | 估算 | 结论 |
| --- | --- | --- |
| 写 QPS | 500 单/日，峰值 20 单/分钟 ≈ 0.33 | 单库轻松 |
| 读 QPS | 约写请求 10 倍 ≈ 5 | 无需读写分离 |
| 单表量级 | 订单 500/日 → 18 万/年 | 无需分表，按年归档即可 |
| 热点 | 同一时段容量行 | 行锁冲突，事务要短（毫秒级），冲突时重试 1 次 |
| 图片 | 每单 2–4 张，500KB/张 | 对象存储，不进数据库 |

**压测目标**：k6 模拟 50 并发抢同一时段 30 个名额，断言成功 30、失败 20 且无超卖；下单 P95 < 300ms。

**缓存策略**：网点列表 60s、服务价格 300s、时段余量 5s；写操作删对应 key；缓存 miss 不穿透（空值缓存 30s）。

## 10. 部署与运维

**拓扑（单机 4C8G）**

```text
Nginx (443)
 ├─ /            → 学生端静态资源
 ├─ /admin/      → 管理端静态资源
 └─ /api/        → FastAPI (uvicorn, 2 workers)
Docker Compose:
  nginx / api / worker / postgres / redis / minio
```

- **环境**：dev（本地 compose）、staging、prod，配置走 `.env` + 密钥管理。
- **备份**：`pg_dump` 每日全量 + 保留 7 天；WAL 归档（P1）；每周演练恢复。
- **监控指标**：下单成功率、支付成功率、时段余量偏差（Redis vs DB）、Outbox 积压、任务执行时长、P95 延迟。
- **告警**：错误率 > 1%、Outbox 积压 > 100、磁盘 > 80%、证书 30 天到期。
- **发布**：镜像打 tag → 滚动重启 → 健康检查 `/healthz`；数据库迁移先跑 `alembic upgrade head`，并保证向后兼容（先加列后删列）。
- **回滚**：保留上一版镜像；迁移采用「扩展-收缩」模式，避免回滚时表结构不兼容。

## 11. 测试策略

| 层级 | 工具 | 覆盖 |
| --- | --- | --- |
| 单元 | pytest | 计价引擎、状态机迁移、容量扣减、路线排序 |
| 集成 | pytest + httpx + testcontainers | 下单事务、并发抢时段、支付回调幂等 |
| 契约 | schemathesis（可选） | OpenAPI 与实际实现一致 |
| E2E | Playwright | 学生下单 → 员工接单取件 → 完成 全链路 |
| 压测 | k6 | 并发抢容量、下单 P95 |

关键用例：**50 并发抢 30 个时段名额，必须恰好 30 成功**——这条测试通过，防超卖才算做完。

## 12. 工程目录（后端）

```text
services/api/
├─ app/
│  ├─ main.py
│  ├─ core/            # 配置、安全、日志、异常、依赖注入
│  ├─ api/v1/          # 路由：auth, stores, slots, orders, payments, admin, uploads
│  ├─ domain/          # 状态机、计价策略、容量规则、批次算法
│  ├─ services/        # 编排：OrderService, SlotService, DispatchService
│  ├─ repositories/    # SQLAlchemy 查询与数据权限
│  ├─ models/          # ORM
│  ├─ schemas/         # Pydantic
│  ├─ tasks/           # APScheduler 任务、Outbox Worker
│  └─ integrations/    # payment_mock, sms_mock, storage, llm
├─ alembic/
└─ tests/
```

## 13. 里程碑

| 周 | 交付 | 验收 |
| --- | --- | --- |
| W1 | 仓库骨架、Docker Compose、鉴权、RBAC、楼栋 / 网点基础表 | 三种角色能登录，接口鉴权生效 |
| W2 | 服务项、时段模板与容量、余量查询、管理端配置页 | 能配置网点 / 服务 / 时段 |
| W3 | 报价、下单、Mock 支付、状态机、超时关单 | 下单全链路通，并发不超卖 |
| W4 | 管理端订单列表 / 详情 / 状态操作、取件批次 | 员工能接单取件完成 |
| W5 | 学生端全部页面、订单跟踪、取消 / 改约 | 学生端可完整走通 |
| W6 | 通知、看板、日志审计、E2E 与压测 | 核心指标达标 |
| W7 | 联调、修复、上线演练、文档 | 可部署可回滚 |

## 14. AI 能力规划（你关心的部分）

**结论先说**：AI 不解决这个系统的核心问题——时段容量、状态一致性、调度才是。AI 是上线后的增值项。**MVP 不做，但先埋好数据地基**：订单事件、状态流水、照片、评价、时段负载，这些是 AI 的燃料。

### 14.1 分阶段落地

| 阶段 | 能力 | 技术方案 | 价值 |
| --- | --- | --- | --- |
| P1（上线后 1–2 月） | **智能客服**：查订单、改约、退款政策问答 | RAG（pgvector）+ 订单查询 tool calling + 人工兜底 | 客服量降 50%+ |
| P1 | **运营 Copilot**：自然语言查单量 / 营收 / 时段负载 | Text-to-SQL（只读、表白名单、结果人工确认） | 管理员不用等报表 |
| P2 | **评价情感分析 + 差评预警** | 小模型分类 / LLM few-shot | 负面口碑早发现 |
| P2 | **拍照估件**：上传照片识别件数与品类，辅助报价 | 视觉模型（VLM）或专用 CV | 减少人工登记 |
| P2 | **破损取证比对**：取件照 vs 送回照 | 图像相似度 + 结构化比对 | 降低纠纷 |
| P3 | **时段需求预测**：预测各时段单量，指导容量与排班 | Prophet / LightGBM，历史单量特征 | 减少爆单与闲置 |

### 14.2 技术选型建议

- **模型接入**：统一走 LLM 网关（OpenAI 兼容协议，LiteLLM 或自研薄封装），配置 `base_url / model / key`，便于在 DeepSeek、Qwen、本地 Ollama 之间切换，不被单一供应商锁死。
- **向量检索**：直接用 **pgvector**，不引入独立向量数据库——数据量小，少一个组件。
- **RAG 结构**：FAQ 文档切块入库；客服回答先检索、再带订单上下文生成；**所有涉及金额与退款的回答必须走确定性代码，不让模型自由发挥**。
- **护栏**：输出审计、敏感词过滤、PII 脱敏后再送模型、单次成本上限、超时降级到人工。
- **评测**：先建 50–100 条问答评测集，改动 prompt 必须回归。

### 14.3 不建议做的事

- 不要让 LLM 直接决定价格、容量、退款金额。
- 不要在 MVP 阶段接 AI：没有订单数据，RAG 和预测都没有素材。
- 不要一上来训练/微调模型，先用 API + RAG，效果不够再考虑。

## 15. 风险与技术债

| 风险 | 影响 | 应对 |
| --- | --- | --- |
| 同一时段高并发 | 超卖 / 锁冲突 | 短事务 + 原子 UPDATE + 重试 + 压测验收 |
| 支付资质未落地 | 无法收款 | Mock 支付 + 适配器，二期平滑替换 |
| 单机故障 | 全站不可用 | 每日备份 + 快照 + 15 分钟恢复预案；后续上托管数据库 |
| 照片存储增长 | 成本 | 生命周期策略、压缩、按订单归档 |
| AI 幻觉 / 成本 | 错误回答、账单失控 | 工具化查询、人工兜底、限额 |
| 需求蔓延 | 延期 | 一期锁定 PRD v0.2 范围，新需求进 backlog |

## 附录：关键决策（ADR）

| 编号 | 决策 | 理由 |
| --- | --- | --- |
| ADR-1 | 单体模块化，不拆微服务 | 规模小，拆分成本远大于收益 |
| ADR-2 | PostgreSQL 作为唯一真相源 | 行锁 + RETURNING 让容量扣减简单可靠 |
| ADR-3 | 容量扣减在 DB，Redis 只做展示缓存 | 避免缓存与库不一致的对账负担 |
| ADR-4 | 金额用整数分 | 杜绝浮点误差 |
| ADR-5 | Outbox 保证通知最终一致 | 不上 MQ 也不丢消息 |
| ADR-6 | OpenAPI 生成前端客户端 | 接口契约不漂移 |
| ADR-7 | 状态机表驱动 + 乐观锁 | 状态变更可审计、可测试、防并发错乱 |
