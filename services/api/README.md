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

## 业务接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/v1/stores?building_id=` | 附近网点（按距离排序） |
| GET | `/api/v1/stores/{id}` | 网点详情与服务项 |
| GET | `/api/v1/stores/{id}/slots?date=&leg=` | 时段余量 |
| POST | `/api/v1/orders/quote` | 报价并返回签名 token |
| POST | `/api/v1/orders` | 下单（`Idempotency-Key`） |
| GET | `/api/v1/orders` | 我的订单 |
| GET | `/api/v1/orders/{order_no}` | 订单详情 |
| POST | `/api/v1/orders/{order_no}/cancel` | 取消并释放容量 |
| POST | `/api/v1/orders/{order_no}/pay` | Mock 支付 |
| POST | `/api/v1/orders/{order_no}/door-photo` | 上传门口照片 |
| GET | `/api/v1/orders/{order_no}/door-photo` | 读取门口照片（鉴权） |
| POST | `/api/v1/orders/{order_no}/review` | 订单评价（完成且一次） |
| GET | `/api/v1/orders/{order_no}/payments` | 支付流水 |
| POST | `/api/v1/orders/{order_no}/payments/initiate` | 发起支付（PENDING） |
| GET | `/api/v1/orders/{order_no}/refunds` | 退款记录 |
| POST | `/api/v1/payments/callback` | 支付回调（验签、幂等） |
| GET | `/api/v1/notifications` | 站内信列表 + 未读数 |
| POST | `/api/v1/notifications/read-all` | 全部已读 |

## 员工端接口（仅 STAFF）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/v1/staff/orders` | 本店订单 |
| GET | `/api/v1/staff/pickup-batches?date=` | 取件批次 |
| GET | `/api/v1/staff/reviews?rating_max=` | 本店评价（差评筛选） |
| POST | `/api/v1/staff/orders/{order_no}/{action}` | accept / reject / pickup / picked / receive / ready / deliver / complete / exception |

## 管理端接口（仅 ADMIN）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET/POST | `/api/v1/admin/stores` | 网点列表 / 新建 |
| PATCH | `/api/v1/admin/stores/{id}` | 修改网点 |
| GET/POST | `/api/v1/admin/stores/{id}/services` | 服务项列表 / 新建 |
| PATCH | `/api/v1/admin/services/{id}` | 修改服务项 |
| GET/PUT | `/api/v1/admin/stores/{id}/slots` | 查看 / upsert 时段容量 |
| GET/POST | `/api/v1/admin/coupons` | 优惠券列表 / 新建 |
| GET | `/api/v1/admin/reports/summary` | 经营报表汇总 |
| GET | `/api/v1/admin/reports/orders.csv` | 订单明细 CSV |
| GET | `/api/v1/admin/refunds` | 退款记录 |
| GET | `/api/v1/admin/refunds/pending` | 待退款订单 |
| POST | `/api/v1/admin/orders/{order_no}/refund` | 确认退款 |

## 校区与内务整理

> v2.2.0 起统一账号：没有单独的 `MERCHANT` 角色，商家身份由 `merchant_profiles.status = APPROVED` 表示；学生端同时承载发单、接单、评价与「我的店铺」套餐管理，管理后台仅 `STAFF` / `ADMIN` 登录。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/v1/campuses?q=` | 学校搜索 |
| GET | `/api/v1/campuses/{id}/buildings` | 宿舍楼列表 |
| POST | `/api/v1/auth/campus` | 学生切换校区 |
| POST | `/api/v1/tidy/tasks` | 发布内务需求 |
| GET | `/api/v1/tidy/plaza` | 校园接单广场 |
| GET | `/api/v1/tidy/tasks/mine` | 我发布的 / 我接的 |
| POST | `/api/v1/tidy/tasks/{no}/accept` | 学生/商家接单 |
| POST | `/api/v1/tidy/tasks/{no}/pay` | 发布人支付托管 |
| GET | `/api/v1/tidy/tasks/{no}/payment` | 托管流水 |
| POST/GET | `/api/v1/tidy/tasks/{no}/review` | 完成评价 / 查看评价 |
| POST | `/api/v1/tidy/tasks/{no}/{start\|submit\|confirm\|cancel}` | 履约流转 |
| GET/POST | `/api/v1/tidy/tasks/{no}/messages` | 订单内聊天 |
| GET/POST/PATCH | `/api/v1/tidy/merchant/services` | 商家套餐管理 |
| GET | `/api/v1/tidy/merchants/{user_id}/services` | 学生查看套餐 |
| POST | `/api/v1/tidy/merchants/apply` | 商家资质提交 |
| GET | `/api/v1/tidy/merchants` | 认证商家 |
| GET | `/api/v1/admin/tidy/merchants` | 商家审核列表 |
| POST | `/api/v1/admin/tidy/merchants/{id}/review` | 审核通过/驳回 |

## 分层

```text
app/api        HTTP 边界（路由、鉴权、校验）
app/services   用例编排（事务边界）
app/domain     纯业务（状态机、计价、容量、身份），不依赖框架
app/repositories  数据访问与数据权限
app/models     SQLAlchemy ORM
alembic/       数据库迁移
```
