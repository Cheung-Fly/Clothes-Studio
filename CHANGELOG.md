## [Unreleased]

### Added

- 网点 / 服务 / 时段配置接口（v0.3.0）
- 报价与下单、防超卖落库（v0.3.0）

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
