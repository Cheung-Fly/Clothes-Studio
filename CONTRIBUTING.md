# 贡献指南

## 分支模型

- `main` 永远可发布，受保护，禁止直接推送。
- 功能分支：`feat/<issue>-<slug>`，修复：`fix/<issue>-<slug>`，工程：`chore/<slug>`。
- 生命周期 < 2 天，合并前 rebase 到最新 `main`。

## 提交规范

采用 [Conventional Commits](https://www.conventionalcommits.org/zh-hans/)：

```text
<type>(<scope>): <subject>

[optional body]

[optional footer]
```

| type | 用途 |
| --- | --- |
| feat | 新功能 |
| fix | 缺陷修复 |
| refactor | 重构（不改行为） |
| perf | 性能优化 |
| test | 测试 |
| docs | 文档 |
| chore | 构建 / 依赖 / 工具 |
| ci | 流水线 |

示例：`feat(order): 支持按桶计价`

## Pull Request

1. 填写 PR 模板：变更内容、影响面、测试证据、回滚方案、自检清单。
2. 至少 1 名 reviewer（核心模块 2 名）。
3. CI 全绿 + 无冲突 + 已 rebase。
4. 使用 **Squash Merge**，PR 标题即最终提交信息。

## 完成的定义（DoD）

- [ ] 功能符合 PRD 验收标准
- [ ] 单元 / 集成测试通过，diff 覆盖率 ≥ 80%
- [ ] OpenAPI 已更新（涉及接口时）
- [ ] 关键路径有日志与指标
- [ ] 权限与越权用例已验证
- [ ] 数据库变更可回滚（Expand-Contract）
- [ ] staging 验证通过，附记录
- [ ] 回滚方案明确；高风险变更带特性开关

## 发布流程

发布由维护者执行，确保每一步可核对。

### 1. 准备

```powershell
git switch main
git pull --ff-only
```

确认 `main` 上 CI 全绿、staging 验证完成。

### 2. 更新版本号与变更日志

- `services/api/pyproject.toml` 的 `version`。
- `CHANGELOG.md`：把 `Unreleased` 内容移到新版本标题下，补日期与链接。
- 新增 `docs/releases/v<version>.md`（必需，流水线会校验）。

### 3. 提交

```powershell
git add .
git commit -m "chore(release): v0.1.0"
git push origin main
```

### 4. 打 annotated tag 并推送

```powershell
git tag -a v0.1.0 -m "release: v0.1.0"
git push origin v0.1.0
```

> 必须使用 **annotated tag**（`-a`），轻量 tag 无法携带发布者与时间信息。

### 5. 自动发布

推送 tag 后，`Release` 工作流会：

1. 校验 tag 与 `pyproject.toml` 版本一致，不一致直接失败。
2. 校验 `docs/releases/<tag>.md` 存在。
3. 以该文件为正文创建 GitHub Release（`-rc.N` 自动标记为预发布）。

### 6. 发布后

- 核对 Release 页面正文与附件。
- 在生产执行发布，观察 4 个黄金信号 10 分钟。
- 如异常：按回滚预案处理，并在 Release 中补充说明。

### 回滚

```powershell
# 应用回滚：重新部署上一个镜像 tag，禁止删除已发布的 tag
git tag -l "v*" --sort=-v:refname
```

数据库变更必须向后兼容，应用回滚不依赖数据库回滚。

## 代码规范

- Python：Ruff（行宽 100）+ mypy `--strict`。
- 提交前安装 pre-commit 钩子（v0.2.0 提供 `.pre-commit-config.yaml`）。
- 禁止提交密钥、`.env`、PII 样例数据。
