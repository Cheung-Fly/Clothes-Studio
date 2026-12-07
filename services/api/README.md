# campus-laundry-api

校园洗衣服务后端（FastAPI）。

## 开发

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

## 质量门禁

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\mypy.exe app
.\.venv\Scripts\pytest.exe --cov=app
```

## 分层

```text
app/api        HTTP 边界（路由、鉴权、校验）
app/services   用例编排（事务边界）
app/domain     纯业务（状态机、计价、容量），不依赖框架
app/repositories  数据访问与数据权限
app/models     SQLAlchemy ORM
```
