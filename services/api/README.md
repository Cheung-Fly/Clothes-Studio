# campus-laundry-api

校园洗衣服务后端（FastAPI + PostgreSQL）。

## 开发

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe scripts\seed_dev.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

演示账号：`20230001`（学生）/ `staff01`（员工）/ `admin`（管理员），密码 `Passw0rd!`。

## 质量门禁

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\mypy.exe app
.\.venv\Scripts\pytest.exe --cov=app
```

## 数据库迁移

```powershell
.\.venv\Scripts\alembic.exe upgrade head      # 升级
.\.venv\Scripts\alembic.exe downgrade -1      # 回退一步
.\.venv\Scripts\alembic.exe upgrade head --sql  # 离线查看 SQL
```

初始迁移由模型元数据生成：

```powershell
$env:PYTHONPATH = "."
.\.venv\Scripts\python.exe scripts\gen_initial_migration.py
```

变更模型后请新增迁移（`alembic revision --autogenerate -m "..."`），不要修改已发布的迁移。

## 鉴权接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/auth/login` | 学号 / 手机号 / 员工账号 + 密码 |
| POST | `/api/v1/auth/refresh` | 刷新并轮换 refresh token |
| POST | `/api/v1/auth/logout` | 撤销 refresh token |
| GET | `/api/v1/auth/me` | 当前身份与数据域 |

## 分层

```text
app/api        HTTP 边界（路由、鉴权、校验）
app/services   用例编排（事务边界）
app/domain     纯业务（状态机、计价、容量、身份），不依赖框架
app/repositories  数据访问与数据权限
app/models     SQLAlchemy ORM
alembic/       数据库迁移
```
