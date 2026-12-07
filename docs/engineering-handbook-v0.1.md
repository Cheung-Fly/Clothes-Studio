# 校园洗衣服务系统 · 工程化手册 v0.1

> 配套文档：`architecture-v0.2.md`、`prd-campus-laundry-v0.2.md`（内容已升级至 v0.3）
> 目标：让「稳定性」变成流程里的硬约束，而不是上线前的口号。

---

## 1. 工程文化

1. **主干开发（Trunk-Based）**：`main` 永远可发布，分支存活 < 2 天。
2. **小步提交**：单个 PR < 400 行有效 diff，大改拆成可独立合并的步骤。
3. **代码即文档**：命名清晰 > 注释；注释只解释"为什么"，不解释"做了什么"。
4. **失败可回滚**：任何变更都必须能 5 分钟内回到上一个已知良好状态。
5. **复盘不追责**：事故复盘找系统缺陷，不找人。

## 2. 仓库结构

```text
cloths-studio/
├─ .github/
│  ├─ workflows/          # CI/CD
│  ├─ pull_request_template.md
│  └─ CODEOWNERS
├─ apps/
│  ├─ student/            # Vue3 + Vant
│  └─ admin/              # Vue3 + Element Plus
├─ packages/
│  ├─ api-client/         # OpenAPI 生成，禁止手改
│  └─ shared/             # 枚举、格式化、设计 token
├─ services/api/          # FastAPI
│  ├─ app/{api,core,domain,services,repositories,models,schemas,tasks,integrations}
│  ├─ alembic/
│  └─ tests/{unit,integration,e2e}
├─ deploy/
│  ├─ helm/               # K8s chart
│  ├─ compose/            # 本地开发
│  └─ terraform/          # 云资源
├─ docs/
│  ├─ adr/                # 架构决策记录
│  ├─ runbooks/           # 故障处置手册
│  └─ *.md
└─ Makefile               # 统一入口
```

## 3. 分支、提交与版本

| 项 | 规范 |
| --- | --- |
| 分支 | `feat/<issue>-<slug>`、`fix/<issue>-<slug>`、`chore/...`；禁止直推 `main` |
| 提交 | Conventional Commits：`feat(order): 支持按桶计价` |
| 合并 | Squash Merge，PR 标题即最终提交信息 |
| 版本 | 语义化版本 `vMAJOR.MINOR.PATCH`；API 版本与产品版本解耦 |
| 标签 | 每次生产发布打 tag，附 changelog |
| 保护 | `main` 需 1 人 approve + 全部 CI 通过 + 无冲突 |

## 4. 代码规范

| 语言 | 工具 | 规则 |
| --- | --- | --- |
| Python | Ruff（lint + format） | 行宽 100；禁止 `except Exception: pass`；禁止裸 `print` |
| Python 类型 | mypy `--strict` | 公共函数必须有类型；禁 `Any` 泛滥 |
| Python 架构 | import-linter | 模块依赖契约，违反即失败 |
| TypeScript | ESLint 9 + Prettier | 禁 `any`；`strict: true` |
| 提交前 | pre-commit | ruff / mypy / eslint / gitleaks / 尾随空格 |
| 命名 | 后端 snake_case，前端 camelCase，DB snake_case | 全库一致 |

**错误处理约定**

- 业务异常继承 `DomainError(code, message, http_status)`，由全局 handler 转 problem+json。
- 禁止把数据库异常直接透传给用户。
- 每个异常必须能映射到唯一 `code`，前端可据此做文案。

## 5. PR 规范

模板必填：

```markdown
## 变更内容
## 关联 Issue
## 影响面（接口/表/配置/权限）
## 测试证据（单测/E2E/手工步骤/截图）
## 发布与回滚方案
## 自检清单
- [ ] 单元测试覆盖核心逻辑
- [ ] 新增/变更接口已更新 OpenAPI
- [ ] 涉及 DB 变更已走 Expand-Contract
- [ ] 涉及权限已补越权用例
- [ ] 日志/指标已添加
- [ ] 无密钥、无 PII 硬编码
```

要求：1 名 reviewer（核心模块 2 名）；24 小时内响应；reviewer 关注正确性、边界、可观测性，不纠结格式（格式交给工具）。

## 6. 完成的定义（DoD）

一个需求只有同时满足以下条件才算完成：

1. 功能符合 PRD 验收标准。
2. 单元测试 + 集成测试通过，diff 覆盖率 ≥ 80%。
3. 接口文档（OpenAPI）已更新并生成客户端。
4. 关键路径有日志、指标、错误码。
5. 权限与越权用例已验证。
6. DB 变更可回滚，迁移脚本经 review。
7. 已在 staging 验证，附验证记录。
8. 有回滚方案；高风险变更带特性开关。
9. 监控与告警已配置（如涉及新链路）。
10. 文档更新（README / runbook / ADR）。

## 7. CI 流水线

| 阶段 | 内容 | 门禁 | 时长预算 |
| --- | --- | --- | --- |
| 1 静态检查 | ruff、mypy、eslint、prettier | 必须通过 | 2 min |
| 2 单元测试 | pytest + coverage | 覆盖率 ≥ 75%，核心域 ≥ 90% | 3 min |
| 3 架构检查 | import-linter | 必须通过 | 30s |
| 4 集成测试 | testcontainers（PG / Redis / RabbitMQ） | 必须通过 | 5 min |
| 5 契约测试 | schemathesis vs OpenAPI | 无破坏性变更 | 2 min |
| 6 构建 | 多阶段镜像、前端产物 | 成功 | 4 min |
| 7 安全扫描 | trivy、pip-audit、gitleaks、SBOM | 高危阻断 | 2 min |
| 8 产物 | 推送镜像、签名（cosign） | — | 1 min |
| 9 部署 staging | Helm upgrade | 健康检查通过 | 3 min |
| 10 E2E | Playwright 冒烟 | 必须通过 | 5 min |

PR 流水线目标 **< 12 分钟**；nightly 追加：全量 E2E、压测、依赖扫描、混沌演练。

## 8. 测试策略

```text
        E2E（Playwright）        ~10 条，覆盖关键链路
      契约测试（schemathesis）    接口一致性
    集成测试（testcontainers）    事务、并发、幂等
  单元测试（pytest + hypothesis）  计价、状态机、容量、路线
```

| 类型 | 覆盖目标 | 说明 |
| --- | --- | --- |
| 单元 | 核心域 ≥ 90% | 计价引擎、状态机、容量扣减、路线排序 |
| 属性测试 | 计价与容量 | hypothesis：任意件数/桶数组合金额不为负、不超卖 |
| 集成 | 关键事务 | 下单事务、并发抢时段、支付回调重放、退款补偿 |
| 契约 | 全部公开接口 | 响应结构、错误码、状态码 |
| E2E | 3 条主链路 | 学生下单→接单→完成；取消退款；自送自取 |
| 压测 | 5× 峰值 | k6，nightly + 发布前 |
| 混沌 | 每月 1 次 | 杀 Pod、切主库、断 Redis、支付超时 |

**必须存在的测试**（写死在 CI）：

1. 50 并发抢 30 名额 → 恰好 30 成功。
2. 同一 `Idempotency-Key` 重复下单 10 次 → 只生成 1 单。
3. 支付回调重复 5 次 → 只入账 1 次。
4. 学生 A 访问学生 B 订单 → 403。
5. 员工 A 访问 B 店订单 → 403。
6. 退款网关超时 → 补偿任务最终纠正状态。

## 9. 数据库变更流程

1. 开发提交迁移 + 回滚说明 + 影响评估（锁表时长、数据量）。
2. 在 staging 用生产量级数据 dry-run，记录执行时间。
3. 生产执行窗口：低峰期；大表变更前先备份。
4. 遵循 Expand-Contract（见架构 7.3），禁止同版本加列 + 删列。
5. 迁移脚本必须可重入；`alembic downgrade` 必须可用或明确标注不可回滚及原因。
6. 变更后 24 小时内监控慢查询与错误率。

## 10. 发布流程

| 环节 | 要求 |
| --- | --- |
| 发布窗口 | 工作日 10:00–17:00；周五与节前不发高风险变更 |
| 发布前 | CI 全绿、staging 验证、回滚方案就绪、值班人在线 |
| 发布中 | 蓝绿 / 金丝雀；观察 4 个黄金信号 10 分钟 |
| 发布后 | 冒烟脚本、看板确认、发布记录归档 |
| 回滚 | 触发条件写死：错误率 > 1%、P95 翻倍、核心功能不可用 → 立即回滚 |
| 数据库 | 应用回滚不依赖 DB 回滚；DB 变更必须向后兼容 |

## 11. 环境与配置

| 环境 | 用途 | 数据 |
| --- | --- | --- |
| local | 开发 | Docker Compose，种子数据 |
| staging | 预发 | 生产同构，数据脱敏 |
| prod | 生产 | — |

- 12-Factor：配置全走环境变量；密钥走 KMS/Vault；禁止 `.env` 入库。
- 每个环境独立数据库与存储桶；staging 禁止连生产库。
- 配置变更同样走 PR + 审批，不做"控制台手改"。

## 12. 事故管理

| 级别 | 定义 | 响应 | 通知 |
| --- | --- | --- | --- |
| P1 | 全站不可用 / 数据丢失 / 资金差错 | 15 分钟内响应 | 全员 + 负责人 |
| P2 | 核心功能受损（下单、支付） | 30 分钟 | 技术负责人 |
| P3 | 部分降级 / 单网点异常 | 4 小时 | 值班群 |
| P4 | 体验问题 | 下个迭代 | — |

流程：**发现 → 止血（回滚/降级）→ 沟通 → 定位 → 修复 → 复盘**。
原则：先止血后定位，禁止在故障中做"边查边改"的高风险操作。

复盘要求：48 小时内产出，包含时间线、影响面、根因、改进项（负责人 + 截止日期），改进项进 backlog 并跟踪关闭。

## 13. Runbook 模板与示例

```markdown
# Runbook: <告警名>
## 触发条件
## 影响
## 快速判断（3 条命令 / 3 个看板链接）
## 止血步骤
## 根因排查
## 恢复验证
## 升级路径（何时找谁）
```

**示例：时段容量与订单不一致**

1. 看板：`slot_capacity_mismatch_total > 0`。
2. 判断：取最近 1 小时下单日志，确认是否集中同一时段。
3. 止血：暂停该时段预约（后台置容量为 0），避免继续放大。
4. 排查：比对 `slot_capacity.used` 与有效订单数，检查是否有未释放的取消单。
5. 恢复：执行修正脚本（需双人确认），恢复容量。
6. 复盘：定位释放逻辑缺陷，补测试用例。

**示例：支付回调积压**

1. 看板：`payment_callback_lag_seconds > 60`。
2. 止血：确认 Worker 是否存活、MQ 队列是否堆积。
3. 扩容 Worker 副本；若是网关故障，启用对账补偿任务。
4. 恢复：核对当日支付单与订单状态，确保无"已付未开通"。

## 14. 工程度量（DORA）

| 指标 | 目标 | 采集 |
| --- | --- | --- |
| 部署频率 | ≥ 每周 2 次 | CI/CD 记录 |
| 变更前置时间 | < 2 天 | Issue → 上线 |
| 变更失败率 | < 5% | 回滚/热修占比 |
| 平均恢复时间 MTTR | < 30 分钟 | 事故记录 |
| 测试覆盖率 | 整体 ≥ 75% | coverage.py |
| 高危漏洞 | 0 | 扫描报告 |

## 15. 文档与 ADR

- 每个重要技术决策写 ADR（背景、选项、决策、后果），存 `docs/adr/NNNN-title.md`。
- API 文档由 OpenAPI 自动生成，业务语义手工补充。
- Runbook 与告警一一对应，新增告警必须同时提交 Runbook。
- 架构图用 Mermaid 入仓，随代码评审更新。
