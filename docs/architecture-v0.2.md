# 校园洗衣服务系统 · 技术架构设计 v0.2（企业级）

| 项目 | 内容 |
| --- | --- |
| 版本 | v0.2（企业级基线，替代 v0.1） |
| 日期 | 2026-12-07 |
| 适用 | 生产环境，多校区可扩展 |
| 关联 | PRD v0.3、工程化手册 v0.1 |
| 核心变化 | 99.9% SLO、多实例高可用、可靠性模式、可观测性、供应链安全、发布工程 |

---

## 0. 本版相对 v0.1 的差异

| 维度 | v0.1 | v0.2 |
| --- | --- | --- |
| 可用性 | 99.5%，单机 | 99.9%，多实例 + 托管高可用组件 |
| 部署 | Docker Compose 单机 | 托管 K8s（或双机蓝绿），滚动/金丝雀发布 |
| 消息 | APScheduler + Outbox | RabbitMQ + Celery（quorum queue + DLQ） |
| 可观测 | structlog + Sentry | OpenTelemetry + Prometheus + Grafana + Loki + Tempo |
| 安全 | JWT + RBAC | + 密钥管理、供应链扫描、镜像签名、字段级加密 |
| 数据 | 单库 + 每日备份 | 主备 + PITR + 季度演练 + 每日对账 |
| 工程 | 无 | 分支模型、CI 门禁、DoD、事故响应、Runbook |
| 多租户 | 未考虑 | `campus_id` 从第一天落地 |

**明确不做**：微服务、自建 K8s 控制面、分库分表、Kafka、CQRS 事件溯源。理由见 14 节。

## 1. 企业级定义（可验收）

> 企业级 = **六可**：可用、可测、可观测、可回滚、可恢复、可审计。

| 维度 | 目标 | 度量方式 |
| --- | --- | --- |
| 可用性 | 月度 99.9%（停机 ≤ 43 分钟） | SLI 统计，Grafana 大盘 |
| 下单成功率 | ≥ 99.5% | 成功创建 / 总请求 |
| 延迟 | 下单 P95 < 300ms、P99 < 800ms；查询 P95 < 500ms | Prometheus 直方图 |
| 数据正确性 | 时段**零超卖**；支付与订单金额零差异 | 每日对账任务 + 告警 |
| 数据恢复 | RPO ≤ 5 分钟，RTO ≤ 30 分钟 | 季度容灾演练 |
| 变更安全 | 回滚 ≤ 5 分钟；发布失败率 < 5% | 发布记录 |
| 故障定位 | MTTR ≤ 30 分钟 | 事故复盘 |
| 安全 | OWASP ASVS L2；高危漏洞 0；越权用例 100% 拦截 | 扫描报告 + 安全测试 |
| 审计 | 关键操作 100% 留痕，不可篡改 | 审计抽查 |

## 2. 架构原则

1. **模块化单体**：一个可部署单元，内部按领域强隔离，用工具强制边界，而非靠自觉。
2. **应用无状态**：状态只存在数据库、Redis、消息队列、对象存储；任意实例可被随时替换。
3. **一切跨进程交互幂等**：网络重试、重复回调、消息重投都不能改变最终结果。
4. **失败是常态**：每个外部依赖都必须有超时、重试、熔断、降级四件套。
5. **可观测是一等公民**：日志、指标、链路在写第一行业务代码时就接入。
6. **变更小步快跑**：特性开关 + 灰度 + 自动回滚，把发布当成常规操作。
7. **数据可恢复**：备份不是目的，能恢复才是；演练常态化。
8. **规模不足不拆分**：拆分会增加网络故障、分布式事务、运维成本，稳定性反而下降。

## 3. 总体架构

```mermaid
flowchart TB
  U[学生 H5] --> CDN[CDN + WAF]
  A[管理后台] --> CDN
  CDN --> SLB[负载均衡 SLB / Ingress]

  SLB --> API1[API Pod 1]
  SLB --> API2[API Pod 2]
  SLB --> API3[API Pod 3]

  API1 --> PG[(PostgreSQL 主库)]
  API2 --> PG
  API3 --> PG
  PG --> PGS[(同步备库)]
  PG --> PGB[PgBouncer]

  API1 --> RD[(Redis 主从)]
  API2 --> RD
  API3 --> RD

  API1 --> MQ[(RabbitMQ 3 节点)]
  MQ --> W1[Worker Pod]
  MQ --> W2[Worker Pod]
  W1 --> PG
  W2 --> PG

  SCH[Scheduler 单活<br/>PG 咨询锁] --> PG
  SCH --> MQ

  API1 --> OSS[(对象存储 OSS)]

  API1 -.-> OTEL[OTel Collector]
  W1 -.-> OTEL
  OTEL --> PROM[Prometheus]
  OTEL --> TEMPO[Tempo]
  PROM --> GRAF[Grafana]
  LOKI[Loki] --> GRAF
```

**分层与依赖方向**

```text
api/          HTTP 边界：路由、鉴权、校验、限流、序列化
  ↓
services/     用例编排：事务边界、跨模块协调
  ↓
domain/       纯业务：状态机、计价、容量规则、批次算法（无框架依赖）
  ↓
repositories/ SQL 与数据权限
  ↓
models/       ORM
```

约束：`domain` 不 import FastAPI / SQLAlchemy；`repositories` 不抛业务异常；模块之间只通过接口或领域事件通信。

## 4. 部署拓扑与高可用

### 4.1 推荐拓扑（云托管 K8s）

| 组件 | 规格 | 副本 | 高可用手段 |
| --- | --- | --- | --- |
| CDN + WAF | 云服务 | — | 边缘缓存、DDoS、Bot 防护 |
| SLB / Ingress | 云负载均衡 | 多可用区 | 健康检查、连接耗尽 |
| API | 2C4G | 3（HPA 3–10） | 无状态、readiness 探针、PDB |
| Worker | 2C4G | 2 | 队列竞争消费，单条消息不重复处理 |
| Scheduler | 0.5C1G | 1 | PG 咨询锁抢主，主挂自动接管 |
| PostgreSQL | 4C16G | 主 + 同步备 | 自动故障切换、PITR 7 天 |
| Redis | 2C4G | 主从 + Sentinel | 托管版或哨兵自动切换 |
| RabbitMQ | 2C4G | 3 节点 | Quorum Queue、镜像、DLQ |
| 对象存储 | 按量 | — | 版本化、跨区复制、生命周期 |

### 4.2 预算受限的最小企业方案

2 台 4C8G ECS + 云 SLB + RDS 高可用版 + Redis 标准版 + 单节点 RabbitMQ + 蓝绿部署。可以接受，但需要额外接受：RabbitMQ 单点（消息丢失需靠 Outbox 重放补偿）、无 HPA（手工扩容）。

### 4.3 发布策略

| 策略 | 场景 | 机制 |
| --- | --- | --- |
| 蓝绿 | 默认 | 新版本起全量实例 → 健康检查通过 → SLB 切流 → 观察 10 分钟 → 下线旧版 |
| 金丝雀 | 高风险变更（计价、状态机） | 5% → 25% → 100%，每档观察错误率与 P95 |
| 特性开关 | 功能级灰度 | 代码合并即上线，按用户/网点/校区开关 |
| 回滚 | 任一指标劣化 | 切回旧镜像，< 5 分钟；数据库迁移必须向后兼容 |

### 4.4 容灾

- 同城双可用区部署，PG 同步复制，RPO ≈ 0（异步跨区副本兜底，RPO ≤ 5 分钟）。
- RTO 30 分钟：故障切换 + 流量恢复 + 数据校验。
- **季度演练**：真实切换一次备库，记录耗时，写入复盘。
- 备份：每日全量 + WAL 归档 7 天 + 跨区副本；备份加密；每季度做一次恢复演练（恢复到独立实例并校验行数）。

## 5. 技术选型（企业级）

| 层 | 选型 | 版本 | 企业级理由 |
| --- | --- | --- | --- |
| 学生端 | Vue 3 + TS + Vite + Vant 4 | — | 移动端组件成熟，构建产物可 CDN |
| 管理端 | Vue 3 + Element Plus + ECharts | — | 后台表格/图表生态完整 |
| 后端 | FastAPI + Pydantic v2 | 0.115+ | 类型安全、OpenAPI 契约、异步 |
| ORM | SQLAlchemy 2.0 async + asyncpg | 2.0 | 事务控制精细，生态成熟 |
| 数据库 | PostgreSQL 16（托管） | 16 | 主备、PITR、`RETURNING`、部分索引 |
| 连接池 | PgBouncer（transaction 模式） | 1.22+ | 控制连接数，防雪崩；asyncpg 需 `statement_cache_size=0` |
| 缓存 | Redis 7（托管/哨兵） | 7 | 缓存、限流、锁；**不与消息队列混用** |
| 消息队列 | RabbitMQ 3.13 + Celery 5.4 | — | Quorum Queue 持久化、DLQ、可视化管理 |
| 定时任务 | Celery Beat + PG 咨询锁 | — | 单活调度，避免重复执行 |
| 追踪 | OpenTelemetry SDK + Collector | — | 厂商中立，W3C traceparent |
| 指标 | Prometheus + Grafana + Alertmanager | — | 事实标准，告警路由成熟 |
| 日志 | structlog → Loki（或 ELK） | — | JSON 结构化，按 trace_id 关联 |
| 异常 | Sentry | — | 堆栈聚合、版本回归定位 |
| 密钥 | 云 KMS / Vault | — | 轮换、审计、最小权限 |
| IaC | Terraform + Helm | — | 环境可复现，变更可评审 |
| 镜像 | 多阶段构建，非 root，distroless | — | 攻击面最小 |
| 供应链 | Trivy + pip-audit + gitleaks + syft + cosign | — | 漏洞/密钥/依赖/SBOM/签名 |

**为什么 Redis 与 RabbitMQ 分开**：Redis 作为缓存会因内存压力淘汰 key，一旦同时承担消息队列，淘汰即丢消息。职责分离是稳定性底线。

**为什么保留 FastAPI 单体**：可部署单元少 = 故障面小。企业级靠"模块边界 + 部署高可用 + 工程化"实现，而不是靠拆服务。

## 6. 模块划分与边界

| 模块 | 职责 | 对外接口 | 依赖 |
| --- | --- | --- | --- |
| `identity` | 登录、Token、RBAC、账号 | `AuthService`、`Principal` | org |
| `org` | 校区、网点、员工、宿舍楼 | `StoreService`、`BuildingService` | — |
| `catalog` | 服务项、价格规则 | `CatalogService` | org |
| `scheduling` | 时段模板、容量、预约 | `SlotService` | org、catalog |
| `ordering` | 订单、状态机、取消/改约 | `OrderService` | scheduling、catalog、pricing |
| `pricing` | 报价、配送费、优惠 | `PricingService`（纯函数） | catalog |
| `fulfillment` | 接单、取件批次、送达 | `FulfillmentService` | ordering、org |
| `payment` | 支付、退款、对账 | `PaymentService` | ordering |
| `notification` | 模板、站内信、短信 | `NotificationService` | identity |
| `reporting` | 看板、报表、导出 | `ReportingService`（只读） | 全部（只读） |
| `platform` | 配置、特性开关、文件、审计 | `PlatformService` | — |

**边界纪律（用工具强制）**

1. 模块间只允许调用对方 `api.py` 暴露的接口，禁止 import 对方 `models` / `repositories`。
2. 禁止跨模块 JOIN；需要组合数据时走服务调用或读模型。
3. 跨模块副作用走领域事件（`OrderCompleted`、`RefundSucceeded`），由 Outbox 投递。
4. 用 `import-linter` 定义契约并在 CI 中执行，违反即构建失败。
5. 共享内核只放 `Money`、`Id`、`Clock`、`Result` 等原语。

**未来拆分路径**：若某模块（如 `notification`、`reporting`）成为瓶颈，按模块整体拆出独立服务，接口不变。拆分前必须先有：独立数据表、独立部署、独立 SLO。

## 7. 数据架构

### 7.1 表规范（所有业务表强制）

```text
id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY
public_id     UUID（UUIDv7，对外暴露，不可枚举）
campus_id     BIGINT NOT NULL（多校区隔离，第一天就有）
created_at    timestamptz NOT NULL DEFAULT now()
updated_at    timestamptz NOT NULL DEFAULT now()
created_by    BIGINT
updated_by    BIGINT
deleted_at    timestamptz NULL（软删除）
version       INTEGER NOT NULL DEFAULT 0（乐观锁）
```

- 金额：`BIGINT` 存「分」，字段名带 `_cents` 后缀。
- 枚举：字符串 + `CHECK` 约束。
- 时间：`timestamptz` 存 UTC，API 层转 `Asia/Shanghai`。
- 订单项保存价格与名称快照，历史订单不受改价影响。

### 7.2 多校区

`campus_id` 从第一天写入所有表，并在仓储层默认注入过滤条件。单校区试点也保留该字段——事后加这一列的代价是改表 + 改所有查询 + 数据回填，现在加几乎零成本。

### 7.3 数据库变更（Expand-Contract）

| 步骤 | 动作 | 要求 |
| --- | --- | --- |
| 1 Expand | 加新列（可空）/ 新表 | 向后兼容，旧代码可运行 |
| 2 Migrate | 双写或后台回填 | 分批，每批 ≤ 5000 行，可暂停 |
| 3 Contract | 切读新列 → 删旧列 | 至少跨一个发布周期 |

硬性规则：

- 生产**禁止**在同一发布中既加列又删列。
- 大表加索引用 `CREATE INDEX CONCURRENTLY`。
- 加 `NOT NULL` 前必须先回填 + 加默认值。
- 迁移脚本必须可重入（`IF NOT EXISTS`），并附回滚说明。
- 每次迁移先在 staging 用生产数据量级 dry-run，记录锁等待时间。

### 7.4 备份、恢复与保留

| 项 | 策略 |
| --- | --- |
| 全量备份 | 每日 02:00，保留 7 天 |
| 增量 | WAL 归档，PITR 7 天 |
| 异地 | 跨可用区副本；每周冷备到 OSS |
| 恢复演练 | 每季度一次，恢复到独立实例并跑一致性校验脚本 |
| 保留 | 订单 3 年、支付 5 年、审计 3 年、日志 180 天、照片 1 年、站内信 1 年 |

### 7.5 每日对账（防"账实不符"）

| 对账项 | 逻辑 | 不一致处理 |
| --- | --- | --- |
| 时段容量 | `slot_capacity.used` vs 有效订单数 | 告警 + 自动修正脚本（需人工确认） |
| 支付 | 支付单金额 vs 订单应付 | 告警 + 人工核查 |
| 退款 | 退款单 vs 支付渠道流水 | 告警 + 补偿任务 |
| 库存式项目 | 无 | — |

对账任务独立于业务代码，结果写入 `reconciliation_report` 表并在看板展示。

## 8. 可靠性设计

### 8.1 SLO 与错误预算

| SLI | SLO | 窗口 | 预算 |
| --- | --- | --- | --- |
| API 可用性 | 99.9% | 30 天 | 43.2 分钟 |
| 下单成功率 | 99.5% | 30 天 | — |
| 下单 P95 | < 300ms | 7 天 | — |
| 通知 5 分钟内送达 | 99% | 30 天 | — |

**错误预算策略**：30 天预算消耗 > 50% 时冻结非紧急功能发布，优先修稳定性；消耗 100% 时只允许修复类变更。

### 8.2 超时预算（自上而下）

| 层 | 超时 | 说明 |
| --- | --- | --- |
| 边缘 / 客户端 | 10s | 前端请求上限 |
| API 请求 | 5s | 中间件统一设置 |
| DB `statement_timeout` | 3s | 会话级 |
| 外部 HTTP（支付/短信/LLM） | 2s | 连接 1s + 读 2s |
| Worker 单任务 | 60s | 超时进 DLQ |

任何没有超时的外部调用都视为缺陷。

### 8.3 重试

- 只重试**幂等**操作；非幂等写操作必须带 `Idempotency-Key` 才允许重试。
- 最多 3 次，指数退避 + 抖动（0.5s / 1s / 2s ± 20%）。
- 重试预算：重试请求 ≤ 总请求 10%，超出即熔断降级，防止重试风暴。
- 禁止在事务内重试外部调用。

### 8.4 熔断与隔离

| 依赖 | 熔断策略 | 降级 |
| --- | --- | --- |
| 支付网关 | 连续 10 次失败或 50% 错误率 | 保留待支付订单，提示稍后 |
| 短信 | 同上 | 仅站内信 |
| LLM（二期） | 超时率 > 30% | 转人工 |
| 报表查询 | 慢查询 > 2s 熔断 | 返回缓存快照 |

舱壁隔离：API 与 Worker 使用**独立连接池**；单端点并发上限；报表类查询走只读副本，禁止打主库。

### 8.5 幂等

- 持久化幂等表：`idempotency(key, scope, request_hash, response_code, response_body, expires_at)`，唯一键 `(scope, key)`。
- 相同 key + 相同 body → 返回首次结果；相同 key + 不同 body → 409。
- Redis 只做加速，**真相在数据库**，避免 Redis 淘汰导致重复下单。

### 8.6 Outbox 与死信

```text
业务事务 → INSERT outbox_event(PENDING)
Dispatcher（Celery）轮询 → 投递 MQ → SENT
失败 → retry+1，指数退避 → 超 5 次 → DEAD
DEAD → 告警 + 重放工具（人工确认后重新投递）
```

监控：`outbox_lag_seconds`、`dead_letter_total`，积压 > 100 条告警。

### 8.7 退款 Saga

```text
申请退款 → 本地事务写 refund(PENDING) + order(REFUNDING)
  → 调用支付网关（幂等键 = refund_id）
  → 成功回调 → refund(SUCCEEDED) + order(REFUNDED)
  → 失败/超时 → 补偿任务查询网关状态（对账兜底）
  → 最终一致：每日退款对账
```

退款金额 > 500 元需**双人复核**（提交人 ≠ 审批人），审批记录入审计日志。

### 8.8 优雅停机

1. 收到 SIGTERM → readiness 置 false（摘流量）。
2. 等待 10s 让 SLB 停止转发。
3. 处理完在途请求（上限 30s）。
4. 关闭连接池、提交/回滚事务。
5. 进程退出。

### 8.9 降级矩阵

| 故障 | 影响 | 降级动作 |
| --- | --- | --- |
| Redis 不可用 | 缓存/限流失效 | 直接查库 + 本地限流；关闭非必要缓存 |
| RabbitMQ 不可用 | 异步任务停摆 | 业务写入不受影响；Outbox 积压告警；恢复后重放 |
| 支付网关不可用 | 无法支付 | 订单保留待支付，提示稍后；可下线支付入口 |
| PG 主库故障 | 全站只读 | 自动切备库（30s–2min）；期间写请求返回 503 + 重试提示 |
| 对象存储故障 | 照片上传失败 | 取件流程允许"先标记，后补传"，记录待补传队列 |
| 短信故障 | 验证码发不出 | 备用通道 / 人工兜底 |

### 8.10 防超卖强化（企业级）

三层防线：

1. **数据库原子扣减**：`UPDATE ... WHERE used < capacity RETURNING`，唯一真相源。
2. **唯一约束兜底**：订单与容量占用建立唯一关系，重复提交无法二次占用。
3. **每日对账**：容量计数与订单数比对，偏差立即告警。

压测门禁：50 并发抢 30 名额必须恰好 30 成功；1 万次并发下无负库存、无超卖。

## 9. 可观测性

### 9.1 三支柱

| 支柱 | 技术 | 采样/保留 |
| --- | --- | --- |
| 指标 | Prometheus + Grafana | 15s 采集，保留 90 天 |
| 日志 | structlog JSON → Loki | 错误全量，成功 10% 采样，保留 30–180 天 |
| 链路 | OpenTelemetry → Tempo | 错误全量，成功 5%，保留 14 天 |

### 9.2 关键指标

**RED（每个接口）**：Rate、Errors、Duration（P50/P95/P99）。

**USE（资源）**：CPU、内存、连接池使用率、队列深度、磁盘。

**业务指标**：

```text
orders_created_total{status}
order_create_failed_total{reason}
slot_full_total{store}
slot_capacity_mismatch_total
payment_success_ratio
payment_callback_lag_seconds
outbox_lag_seconds
dlq_total
notification_delivery_seconds
```

### 9.3 日志规范

- JSON 单行；字段固定：`ts, level, service, env, trace_id, span_id, request_id, user_id_hash, route, status, latency_ms, error_code, msg`。
- **PII 脱敏**：手机号 `138****1234`，宿舍号只留楼栋，姓名只留姓氏。
- 禁止打印 Token、密码、完整身份证、支付报文原文。
- 每条错误日志必须带可定位的上下文（order_no / store_id）与 trace_id。

### 9.4 告警（基于症状，不基于原因）

| 告警 | 条件 | 级别 | Runbook |
| --- | --- | --- | --- |
| API 5xx 比例高 | 5 分钟 > 1% | P1 | `runbook-api-5xx` |
| 下单延迟劣化 | P95 > 1s 持续 5 分钟 | P2 | `runbook-latency` |
| 超卖/容量偏差 | `mismatch_total > 0` | P1 | `runbook-slot-mismatch` |
| 支付回调积压 | lag > 60s | P2 | `runbook-payment-lag` |
| Outbox 积压 | lag > 300s 或 DLQ > 0 | P2 | `runbook-outbox` |
| DB 复制延迟 | > 10s | P2 | `runbook-replication` |
| 磁盘/连接池 | > 80% | P3 | `runbook-capacity` |

每条告警必须带 Runbook 链接；没有 Runbook 的告警不允许上线。

### 9.5 看板

1. **业务大盘**：今日订单、GMV、时段负载、支付成功率、准时率。
2. **服务大盘**：QPS、错误率、P95、实例数、依赖健康。
3. **依赖大盘**：PG（连接、慢查询、复制延迟）、Redis（命中率、内存）、MQ（队列深度、消费者数）。

## 10. 安全与合规

### 10.1 威胁模型（STRIDE 摘要）

| 资产 | 威胁 | 对策 |
| --- | --- | --- |
| 学生账号 | 撞库、验证码轰炸 | 失败锁定、图形验证、设备指纹、限流 |
| 订单 | 越权查看他人订单（IDOR） | 仓储层强制 owner 过滤、public_id 不可枚举 |
| 管理后台 | 越权操作他人网点 | RBAC + 数据域 + 双人复核 |
| 支付回调 | 伪造回调、重放 | 验签、金额比对、幂等、时间窗 |
| 上传 | 恶意文件、SSRF | 类型/大小校验、预签名直传、病毒扫描（可选） |
| 数据导出 | 批量拖库 | 审批、行数限制、水印、审计 |

### 10.2 认证

- JWT **RS256**，公钥经 JWKS 暴露并支持轮换。
- access 15 分钟；refresh 7 天，**轮换 + 重用检测**（旧 refresh 被再次使用即吊销全家族）。
- 管理端强制 **TOTP MFA**（企业级必备）。
- 密码 Argon2id；登录失败 5 次锁定 15 分钟；异地登录提醒。

### 10.3 授权

- RBAC（student / staff / admin）+ 数据域（campus / store / self）。
- 策略集中在 `security/policy.py`，每个接口声明所需权限，**从路由表生成权限矩阵**，防止漏配。
- 越权用例进 CI：学生访问他人订单、员工访问他店订单、管理员跨校区，必须 403。

### 10.4 密钥与供应链

| 项 | 要求 |
| --- | --- |
| 密钥存储 | KMS / Vault，禁止硬编码、禁止提交 `.env` |
| 轮换 | DB 密码 90 天、JWT 密钥 180 天、第三方 Key 按厂商建议 |
| 依赖 | lock 文件锁定版本；`pip-audit` + Dependabot 每周扫描 |
| 镜像 | Trivy 扫描（高危阻断）、SBOM 生成、cosign 签名、非 root、只读根文件系统 |
| 密钥扫描 | gitleaks 在 pre-commit 与 CI 双卡点 |

### 10.5 数据安全

- 传输 TLS 1.2+，HSTS，禁弱套件。
- 静态加密：数据库透明加密 + 对象存储 SSE。
- 手机号**字段级加密**（AES-GCM，密钥在 KMS），查询用哈希索引（HMAC）。
- 日志与导出脱敏；导出需审批 + 留痕 + 行数上限。
- 个人信息保留期限与删除机制（PIPL 最小必要原则）。

### 10.6 审计

- `audit_log` 追加写，禁止 UPDATE/DELETE（数据库权限层面限制）。
- 记录：操作人、角色、IP、UA、动作、对象、变更前后摘要、trace_id。
- 关键动作：登录、改价、退款、强制取消、权限变更、数据导出。
- 审计日志每日归档到 OSS（WORM 模式）。

## 11. API 与契约治理

| 项 | 规范 |
| --- | --- |
| 版本 | `/api/v1`；不兼容变更升 v2，旧版保留 ≥ 6 个月并返回 `Deprecation` / `Sunset` 头 |
| 错误 | RFC 7807 `application/problem+json`：`type, title, status, detail, code, trace_id` |
| 幂等 | 写接口支持 `Idempotency-Key`（24h） |
| 并发 | 管理端更新用 `If-Match` + ETag（基于 `version`） |
| 分页 | 游标分页 `cursor` + `limit`（≤100） |
| 契约 | OpenAPI 入 CI；`oasdiff` 检测破坏性变更；前端客户端由 OpenAPI 生成 |
| 契约测试 | 后端实现 vs OpenAPI 用 schemathesis 校验 |
| 文档 | 自动生成 + 手工补充业务语义；每个错误码有说明与处理建议 |

## 12. 性能与容量

| 指标 | 设计值 | 备注 |
| --- | --- | --- |
| 日订单 | 500（试点）→ 5000（多校区） | 表结构与索引按 5000 设计 |
| 峰值写 | 20 单/分钟 | 0.33 QPS，余量充足 |
| 峰值读 | ~50 QPS | 缓存 + 只读副本 |
| 单表 | 订单 18 万/年 | 3 年内无需分区 |
| 连接数 | API 3 实例 × 20 + Worker × 10 | PgBouncer 收敛到 ≤ 100 |

**压测门禁**（每次发布前，nightly 也跑）：

- 5× 峰值流量：错误率 < 0.1%，P95 达标。
- 并发抢时段：零超卖。
- 长稳：2 小时 2× 负载，内存无泄漏、连接数稳定。

**扩展路径**：加副本 → 读写分离（报表走只读）→ 加缓存 → 订单表按月分区 → 最后才考虑拆库。

## 13. 演进路线

| 阶段 | 时间 | 内容 | 企业级达标项 |
| --- | --- | --- | --- |
| P0 功能 MVP | W1–W7 | 下单全链路、管理后台、状态机 | 单机 + 基础监控 |
| P1 企业基线 | W8–W10 | 多实例、RabbitMQ、OTel、CI 门禁、备份恢复、对账 | 99.9% SLO、RPO/RTO、回滚 |
| P2 规模化 | 上线后 1–3 月 | 只读副本、金丝雀、特性开关、容量规划 | 灰度发布、成本优化 |
| P3 增强 | 3–6 月 | 评价、退款自动化、报表、AI 客服 | 数据驱动运营 |

**建议**：功能 MVP 与企业基线可以并行，但企业基线项（尤其是备份恢复、对账、告警）不能晚于真实用户上线——没有这些，一次数据错误就足以毁掉项目。

## 14. 为什么不拆微服务 / 不上更重的组件

| 方案 | 为什么不做 |
| --- | --- |
| 微服务 | 4 人团队维护 6+ 服务，网络故障、分布式事务、链路排障成本远超收益；当前 QPS 用单库绰绰有余 |
| 自建 K8s | 控制面运维是专业工作；用托管版即可 |
| Kafka | 日 500 单用不上；RabbitMQ 的 quorum queue 足够可靠 |
| 分库分表 | 18 万行/年，PostgreSQL 单表千万级无压力 |
| CQRS / 事件溯源 | 增加复杂度，团队学习成本高，收益不匹配 |
| 多活 | 单校区业务，同城双 AZ + 备份足够；多活是成本黑洞 |

**代价**：单体在极端流量下扩展性有限。缓解方式是水平扩 API 副本 + 只读副本 + 缓存，这个系统的量级永远到不了单体的天花板。

## 15. 风险与应对

| 风险 | 影响 | 应对 |
| --- | --- | --- |
| 企业级要求与 6 周排期冲突 | 交付延期或质量打折 | 功能 MVP 先行，企业基线并行 2–3 周；明确"不可妥协项"：备份恢复、对账、告警、越权防护 |
| 团队缺乏 K8s/可观测经验 | 上线后运维吃力 | 用托管服务；先做双机蓝绿，再迁 K8s |
| 支付资质 | 无法真实收款 | Mock + 适配器，接口不变 |
| 单点 RabbitMQ（预算方案） | 消息延迟 | Outbox 重放兜底，接受分钟级延迟 |
| 数据量增长 | 查询变慢 | 分区 + 只读副本，提前规划 |
| 安全漏洞 | 数据泄露 | ASVS L2 自查 + 渗透测试 + 依赖扫描 |

## 附录：关键决策（ADR）

| 编号 | 决策 | 理由 |
| --- | --- | --- |
| ADR-1 | 模块化单体，不拆微服务 | 团队规模与流量不匹配，故障面最小 |
| ADR-2 | 容量扣减以数据库为真相源 | 避免缓存不一致；行锁在量级内完全够用 |
| ADR-3 | Redis 与 RabbitMQ 分离 | 缓存淘汰不能影响消息可靠性 |
| ADR-4 | 幂等落库，Redis 仅加速 | Redis 不可靠，重复下单是资损 |
| ADR-5 | Outbox + DLQ | 保证通知/事件不丢且可重放 |
| ADR-6 | 金额整数分 + 价格快照 | 杜绝浮点误差与历史订单被改价影响 |
| ADR-7 | 多校区字段前置 | 事后加列成本高，前置几乎零成本 |
| ADR-8 | 迁移 Expand-Contract | 保证发布可回滚 |
| ADR-9 | 告警必须带 Runbook | 没有处置方案的告警等于噪音 |
