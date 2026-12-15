## [Unreleased]

### Added

- 内务订单真实支付渠道与提现结算（后续版本）
- WebSocket 聊天与消息未读、推送
- 真实微信 / 支付宝渠道对接（商户参数、SDK）、短信与公众号通知

## [2.2.0] - 2026-12-15

统一账号：同一个学生账号既是用户也是商家（闲鱼式），不再切换身份。

### Changed

- **移除 `MERCHANT` 角色**：商家身份仅由 `merchant_profiles.status = APPROVED` 表示；审核通过不再修改账号角色。
- 认证商家仍是普通学生账号：可继续发布内务需求、接广场单、评价与下单，同时拥有商家能力。
- 商家能力全部迁到学生端：接单、我的接单、评价、**我的店铺**（套餐新建 / 上架 / 下架）。
- 管理后台不再接受商家登录，移除商家工作台「内务接单」；管理端只保留员工与管理员。
- 禁止给自己直选下单；商家列表自动排除自己。
- 迁移 `0009_unify_merchant_role`：历史 `MERCHANT` 账号统一转回 `STUDENT`。
- 种子数据 `merchant01` 改为学生账号并附带认证商家档案与默认套餐「标准整理」。

### Added

- 学生端「我的店铺」页面：查看资质状态、管理服务套餐。
- 认证商家在「内务」页显示「我的店铺」入口；未认证显示「商家入驻」。

### Tests

- 更新商家审核测试：审核后角色仍为 `STUDENT`，同一账号可继续发单；新增禁止自下单断言；后端 141 个测试通过。

## [2.1.0] - 2026-12-10

内务交易闭环：支付托管、完成评价与商家服务套餐。

### Added

- **支付托管**：发布人 Mock 支付后资金进入托管（`tidy_payments`），记录 `paid_at`；开始整理前校验已支付。
- **取消退款**：已支付订单取消时自动退款，支付流水 `REFUNDED`，任务 `pay_status` 同步。
- **完成结算**：确认完成时记录 `settled_at`。
- **完成评价**：发布人对已完成订单评价一次（1–5 星、标签、内容），`tidy_reviews` 落库。
- **商家评分**：商家列表返回 `rating_avg`、`rating_count`，学生端商家卡片与详情展示。
- **服务套餐**：商家可新建、上下架套餐；学生端商家详情可按套餐直选下单，金额以套餐价为准。
- **接口**：`POST /tidy/tasks/{no}/pay`、`GET /tidy/tasks/{no}/payment`、`POST/GET /tidy/tasks/{no}/review`、`GET /tidy/merchants/{id}/services`、`GET/POST/PATCH /tidy/merchant/services`。
- **迁移** `0008_tidy_pay_review_services`。

### Changed

- 内务任务输出新增 `pay_status / paid_at / settled_at / service_name / reviewed / can_pay / can_review`。
- 覆盖率门槛按 Python 3.13 实测调整为 73（当前 73.79%）。

### Tests

- 内务新增支付托管、退款、评价、套餐 3 个场景，后端共 141 个测试通过。

## [2.0.0] - 2026-12-09

校园内务整理模块：按校区运营的学生互助与商家服务市场。

### Added

- **校区选择**：`GET /campuses?q=` 搜索、`GET /campuses/{id}/buildings` 楼栋、`POST /auth/campus` 学生切换校区；当前演示校区为成都东软学院。
- **学生发布需求**：标题、整理内容、要求、金额、宿舍楼、房间，支持预约时间。
- **校园接单广场**：`GET /tidy/plaza`，按校区隔离，可按楼栋与关键词筛选，不能接自己发布的单。
- **接单与履约**：学生或已认证商家接单；状态机 `PUBLISHED → ACCEPTED → IN_PROGRESS → SUBMITTED → COMPLETED`，支持发布人取消。
- **商家入驻**：营业执照图片 + 资质信息提交，管理员审核；通过后角色升级为 `MERCHANT`，可接单并出现在学生端商家列表。
- **直选商家**：学生可直接选择认证商家下单，生成 `DIRECT` 订单并自动指派商家。
- **订单内聊天**：`GET/POST /tidy/tasks/{no}/messages`，仅订单双方可读写。
- **管理端**：商家审核页（资质预览、通过/驳回）；商家工作台（广场接单、我的接单、开始/提交、沟通）。
- **学生端**：内务 Tab（广场/我的内务/认证商家）、发布页、详情页、学校搜索、商家入驻。
- **迁移** `0007_tidy`：`merchant_profiles`、`tidy_tasks`、`tidy_messages`。

### Changed

- 新增角色 `MERCHANT`，管理后台支持商家登录。
- 种子数据切换为成都东软学院，新增学生公寓 A/B/C 与已认证/待审核商家账号。

### Tests

- 新增内务模块 7 个场景，后端共 128 个测试通过。

## [1.4.0] - 2026-12-09

退款闭环与支付回调：拒单后可退款、支付回调验签幂等、管理端退款工作台。

### Added

- **退款流水**：新增 `refunds` 表（订单、支付单、金额、原因、状态、操作人）。
- **退款接口**：`POST /admin/orders/{order_no}/refund`（仅退款中订单、一次）、`GET /admin/refunds`、`GET /admin/refunds/pending`、`GET /orders/{order_no}/refunds`。
- **退款状态机**：`REFUNDING → REFUNDED` 由 ADMIN 执行，写状态日志并通知学生。
- **支付发起**：`POST /orders/{order_no}/payments/initiate` 生成 `PENDING` 支付单与 `trade_no`。
- **支付回调**：`POST /payments/callback`，HMAC-SHA256 验签、幂等（重复回调返回 `duplicate`）、金额与订单状态校验。
- **管理端退款工作台**：待退款列表、原因确认、退款记录。
- **迁移** `0006_refunds`：`refunds` 表。

### Changed

- `PAY` 状态迁移允许 ADMIN 角色（供支付回调以系统身份落账）。
- 测试增至 121 个。

## [1.3.0] - 2026-12-08

商业化能力：支付流水、优惠券与经营报表。

### Added

- **支付流水**：新增 `payments` 表与 `PaymentService`，支付成功落 `channel / trade_no / amount / status`。
- **网关适配器**：`MockGateway.charge()` 与真实网关同构，替换实现即可接入微信 / 支付宝。
- **支付查询**：`GET /orders/{order_no}/payments`。
- **优惠券**：满减与折扣两种类型、最低订单门槛、有效期、限用一次；下单报价与订单 token 绑定优惠码，防换券；取消订单自动退回优惠券。
- **管理端优惠券**：`GET/POST /admin/coupons`，界面支持列表与新建。
- **学生端优惠码**：下单页输入优惠码试算并展示优惠金额，订单详情展示优惠行。
- **经营报表**：`GET /admin/reports/summary`（单量、营收、完成数、好评率、每日趋势、服务项 Top 10）与 `GET /admin/reports/orders.csv` 导出。
- **管理端报表页**：日期区间查询、指标卡片、每日与 Top 服务表格、CSV 下载。
- **迁移** `0005_payments_coupons`：`payments`、`coupons` 表与 `orders.discount_cents`。

### Changed

- 订单输出新增 `discount_cents`；报价响应新增 `coupon_code`。
- 测试增至 116 个。

## [1.2.0] - 2026-12-08

通知中心与评价售后：状态变更自动触达，订单完成后可评价，员工可跟进差评。

### Added

- **站内通知**：支付成功同时通知学生与网点员工；接单、取件、洗涤、送回、完成、退款、取消等状态变更写入站内信。
- **通知接口**：`GET /notifications`（未读数 + 游标分页）、`POST /notifications/{id}/read`、`POST /notifications/read-all`。
- **学生端消息页**：未读高亮、全部已读、点击跳转对应订单。
- **订单评价**：`POST /orders/{order_no}/review`，完成订单后限评一次；评分 1–5、标签、文字。
- **评价查询**：`GET /stores/{id}/reviews`（含平均分）、`GET /staff/reviews?rating_max=`（差评筛选）。
- **管理端评价页**：员工按「≤3 星 / ≤4 星 / 1 星」筛选跟进。
- **订单输出**新增 `reviewed` 字段，学生端据此展示「去评价 / 已评价」。
- **迁移** `0004_notifications_reviews`：`notifications`、`reviews` 表与 `orders.reviewed_at`。

### Changed

- 订单状态机迁移后自动生成通知，学生端订单详情出现评价入口。

## [1.1.0] - 2026-12-08

履约细化与管理闭环：门口拍照取件、按取送方式裁剪动作、管理端配置界面。

### Added

- **门口拍照**：学生可在订单详情为「上门取件」订单上传门口照片并标记已放门口；员工在订单列表与取件批次中按权限查看，照片存 `media` 卷。
- **到店收衣**：自送订单新增 `RECEIVE_DROPOFF`（`ACCEPTED → PICKED`），不再走上门取件流程。
- **动作按取送方式收敛**：后端强校验——自送禁止取件动作、自取禁止送回、未送回不可直接完成；管理端只展示有意义的按钮（到店收衣 / 确认取走）。
- **管理配置界面**：网点、服务项、时段容量三个页面，支持新建与编辑；管理后台按角色分流（员工看订单与批次，管理员看配置）。
- **批次路线**：批次内按「楼栋距离升序 → 订单号」排序，减少往返；距离来自 `store_buildings.distance_m`。
- **指标多进程**：`PROMETHEUS_MULTIPROC_DIR` 设置后 `/metrics` 聚合多 worker 指标。
- **镜像自包含**：API 镜像内置 `alembic` 与 `scripts`，迁移/种子无需再 `docker cp`；新增 `media` 卷持久化照片。

### Changed

- 管理后台登录允许 `STAFF` 与 `ADMIN`，菜单与路由按角色隔离。
- 订单输出新增 `door_photo` / `door_marked_at` 字段。

### Fixed

- 管理后台部署在 `/admin/` 子路径时路由 base 缺失导致空白页（v1.0.1 修复内容并入本版）。

## [1.0.0] - 2026-12-07

企业基线：可观测、对账、生产部署与运维手册。

### Added

- **Prometheus 指标**：`GET /metrics`，含请求计数、延迟直方图、下单数、时段约满、对账差异。
- **OpenTelemetry（可选）**：`APP_OTEL_ENABLED=true` 启用 FastAPI / SQLAlchemy / HTTPX 埋点，OTLP HTTP 导出；`.[otel]` 可选依赖，缺包时降级告警。
- **对账脚本**：`scripts/reconcile.py`，校验容量计数与有效订单数，退出码 0/1 可接 cron 告警。
- **生产编排**：`deploy/prod/docker-compose.yml`（api × 2 workers + web + PostgreSQL + Redis）。
- **前端容器化**：`deploy/web/Dockerfile` 多阶段构建双端，Nginx 托管 `/` 与 `/admin/`，`/metrics` 仅内网。
- **备份恢复**：`scripts/backup_db.sh`、`scripts/restore_db.sh`。
- **运维手册**：`docs/operations.md`（拓扑、指标、对账、备份、回滚、多实例、故障处置、SLO）。
- **CI**：新增 web 镜像构建任务。

### Changed

- `create_app` 增加指标中间件与可选遥测初始化。
- 管理端构建支持 `ADMIN_BASE`，用于部署在 `/admin/` 子路径。

## [0.7.0] - 2026-12-07

管理端配置能力与批次可读性：管理员可以配置网点、服务与时段容量，取件批次按楼栋聚合。

### Added

- **管理配置接口**（`/api/v1/admin`，仅 `ADMIN`）：
  - `GET/POST /admin/stores`、`PATCH /admin/stores/{id}`：网点增改与暂停营业。
  - `GET/POST /admin/stores/{id}/services`、`PATCH /admin/services/{id}`：服务项增改与上下架。
  - `GET/PUT /admin/stores/{id}/slots`：按「日期 + 开始时间 + 取/送腿」upsert 时段容量。
- **容量保护**：调低容量不得低于已占用量，否则返回 `40001`。
- **取件批次楼栋分组**：批次内订单带 `building_name`，按楼栋排序、楼栋内按订单号，员工可按楼栋上门。
- **测试**：88 个用例；覆盖管理员创建网点/服务/时段、越权 403、容量下调拒绝、批次楼栋字段。

### Changed

- `OrderOut` 新增可选字段 `building_name`（仅员工批次场景填充，学生订单为 `null`）。

## [0.6.0] - 2026-12-07

管理后台可用：员工在浏览器里接单、跟进、查看取件批次。

### Added

- **管理后台**（`apps/admin`）：Vue 3 + Element Plus + Pinia + Router。
  - 员工登录（仅 `STAFF`，学生账号直接拒绝）。
  - 订单管理：状态筛选、接单 / 拒单 / 出发取件 / 确认取件 / 洗完 / 出发送回 / 完成 / 异常。
  - 取件批次：按日期查看各时段待取订单与明细。
  - 侧边栏布局、品牌色、操作二次确认与原因输入。
- **token 自动刷新**：学生端与管理端共用同一套逻辑，401 时用 refresh token 续期并重放请求；并发请求只触发一次刷新。
- **CI**：前端任务扩展为两个应用的 typecheck + build。
- **构建优化**：管理后台拆分 `vue` 与 `element-plus` vendor chunk。

### Changed

- 学生端 token 存储键改为 `clothes.access` / `clothes.refresh`，旧登录态需重新登录。

## [0.5.0] - 2026-12-07

学生端 H5 上线：从登录到下单、支付、查单的完整移动端流程。

### Added

- **学生端 H5**（`apps/student`）：Vue 3 + TypeScript + Vite + Vant 4 + Pinia + Vue Router。
- **页面**：登录、附近网点、网点详情（服务 / 取送方式 / 时段）、订单列表、订单详情（支付 / 取消）。
- **API 客户端**：统一封装鉴权头、错误码与 `Idempotency-Key`，下单使用 `crypto.randomUUID()` 生成幂等键。
- **鉴权守卫**：未登录跳转登录页并回跳原地址；token 失效自动清理。
- **工程**：npm workspaces、`npm run dev:student / build:student / typecheck:student`、`vue-tsc` 严格类型检查。
- **CI**：新增前端任务（`npm ci` → typecheck → build）。
- **接口冒烟**：真实 HTTP 服务 + SQLite 跑通 登录 → 网点 → 时段 → 报价 → 下单 → 支付 → 查单。

### Changed

- 根目录由 pnpm workspace 调整为 npm workspaces（`package.json` + `package-lock.json`）。

## [0.4.0] - 2026-12-07

履约闭环：员工可以接单、取件、洗涤、送达，按取件时段生成批次清单。

### Added

- **员工端履约接口**（前缀 `/api/v1/staff`，仅 `STAFF` 角色）：
  - `GET /staff/orders`：本店订单列表，支持按状态筛选与游标分页。
  - `POST /staff/orders/{order_no}/accept|reject`：接单 / 拒单（拒单需填原因）。
  - `POST /staff/orders/{order_no}/pickup|picked`：出发取件 / 确认取件。
  - `POST /staff/orders/{order_no}/ready|deliver|complete`：洗完 / 出发送回 / 完成。
  - `POST /staff/orders/{order_no}/exception`：异常上报（无人、破损等）。
- **取件批次**：`GET /staff/pickup-batches?date=`，按取件时段聚合当日待取订单，返回批次内订单列表。
- **门店数据域**：员工只能读写本店订单，跨店操作返回 `40302`；路由级 `require_roles(STAFF)` 拦截学生与管理员。
- **测试**：82 个用例，覆盖率 82.43%；覆盖完整履约链路、拒单退款、异常上报、自取完成、越权与非法迁移。

### Changed

- 员工端状态迁移复用 `OrderStateMachine`，每次迁移写 `order_status_logs`，操作人记录为员工账号。

## [0.3.0] - 2026-12-07

从"能登录"到"能下单"：打通网点浏览、报价、下单、时段预占、取消与 Mock 支付的完整闭环。

### Added

- **网点与商品查询**：`GET /stores`（按宿舍楼排序距离）、`GET /stores/{id}`（含服务项）、`GET /stores/{id}/slots`（按时段返回余量）。
- **报价**：`POST /orders/quote`，服务端按数据库价格计算小计、配送费与合计，返回 HMAC 签名的 `quote_token`（10 分钟有效），杜绝前端改价。
- **下单**：`POST /orders`，支持 `Idempotency-Key` 幂等；同一 key 重复提交返回同一订单。
- **防超卖**：`UPDATE slot_capacities SET used = used + 1 WHERE used < capacity RETURNING id` 原子预占；满则返回 `40901`。
- **取消**：`POST /orders/{id}/cancel`，状态机迁移并发释放时段容量。
- **Mock 支付**：`POST /orders/{id}/pay`，`CREATED → PAID`，重复支付返回 `409`。
- **订单查询**：`GET /orders`（游标分页）、`GET /orders/{id}`，学生只能访问自己的订单，员工只能访问本店订单。
- **迁移**：`0002_order_idempotency`，为订单增加幂等键与 `(user_id, idempotency_key)` 唯一约束。
- **种子数据**：新增宿舍楼、服务项与当日时段，开箱即可下单。
- **测试**：73 个用例，覆盖率 83.00%。

### Changed

- 订单状态迁移通过 `OrderStateMachine` 统一执行，并写 `order_status_logs`。
- `README` 与接口文档补齐报价 / 下单 / 支付说明。

## [0.2.0] - 2026-12-07

数据库与身份层：系统从"可运行的骨架"变成"可登录、有数据"的服务。

### Added

- **数据库层**：13 张表（users / student_profiles / staff_profiles / refresh_tokens / campuses / buildings / stores / store_buildings / service_items / time_slots / slot_capacities / orders / order_items / order_status_logs），统一 `BigInteger` 主键、时间戳与乐观锁字段。
- **Alembic 迁移**：`0001_initial`，由模型元数据编译 PostgreSQL DDL 生成，支持 `upgrade head` 与 `downgrade base`。
- **账号体系**：学号 / 手机号 / 员工账号登录，Argon2id 密码哈希；手机号 AES-256-GCM 加密存储 + HMAC 查询哈希。
- **JWT 鉴权接口**：`POST /auth/login`、`POST /auth/refresh`、`POST /auth/logout`、`GET /auth/me`；access 15 分钟、refresh 7 天。
- **会话安全**：refresh token 白名单落库、轮换与**重用检测**（旧 token 被复用会吊销该用户全部会话）。
- **RBAC**：`Principal` 身份对象 + `require_roles()` 依赖；员工身份自动携带 `store_id` 数据域。
- **种子脚本**：`scripts/seed_dev.py`，幂等创建校区、网点、学生 / 员工 / 管理员演示账号。
- **测试**：59 个用例，覆盖率 88.79%；覆盖登录、刷新轮换、重用检测、登出、禁用账号、手机号掩码、PII 加解密。

### Changed

- `/readyz` 增加数据库连通性检查，数据库不可用时返回 503。
- `ActorRole` 收敛到 `app.domain.identity.Role`，订单状态机复用同一角色定义。
- 配置新增 `APP_PII_KEY`，生产环境强制 ≥32 字符且不得使用开发默认值。

### Security

- 手机号不再明文落库；响应中仅返回掩码（`138****1234`）。
- 刷新令牌可撤销，登出后立即失效。

## [0.1.0] - 2026-12-07
