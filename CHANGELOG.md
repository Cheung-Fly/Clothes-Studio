# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与
[语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### Added

- 数据库模型与 Alembic 迁移（v0.2.0）
- 账号体系、JWT 鉴权、RBAC（v0.2.0）

## [0.1.0] - 2026-12-07

首个可运行版本：工程骨架 + 领域核心。不含数据库与业务接口。

### Added

- **工程骨架**：monorepo 目录、`.gitignore`、`.editorconfig`、Makefile、`pyproject.toml`（hatchling）。
- **FastAPI 应用**：应用工厂、请求上下文中间件（`X-Request-ID` 贯穿日志与响应）、CORS、生命周期日志。
- **配置**：`pydantic-settings` 十二要素配置，生产环境强校验（debug 关闭、JWT 密钥强度）。
- **结构化日志**：structlog，本地彩色文本 / 生产 JSON，支持 `trace_id` 上下文。
- **统一错误模型**：`ErrorCode` 数字码 + RFC 7807 风格响应体，含 `trace_id`。
- **安全原语**：Argon2id 密码哈希、JWT 签发与校验（access / refresh 区分）。
- **领域核心**：
  - 订单状态机（12 状态、14 条迁移、角色权限、可达性测试）。
  - 计价引擎（按件 / 按桶 / 按袋、4 种取送方式、配送费、满额免配送、优惠校验）。
  - 时段容量模型（预占 / 释放 / 不变量校验、防超卖）。
- **测试**：24 个单元与集成用例，覆盖状态机全路径、计价组合、容量边界。
- **CI**：Ruff + mypy strict + pytest + 覆盖率门禁 + 镜像构建。
- **发布**：`v*` tag 自动校验版本号并创建 GitHub Release。

### Documentation

- ADR-0001 模块化单体、ADR-0002 领域核心设计。
- 发布说明模板与 v0.1.0 说明。

### Known Limitations

- 无数据库、无鉴权接口、无前端：`/readyz` 尚未检查依赖。
- `repositories/`、`models/`、`services/` 为空目录，v0.2.0 填充。

[Unreleased]: https://github.com/Cheung-Fly/Clothes-Studio/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Cheung-Fly/Clothes-Studio/releases/tag/v0.1.0
