# @clothes/admin — 管理后台

Vue 3 + TypeScript + Vite + Element Plus。

## 开发

```powershell
# 仓库根目录，先启动后端
npm install
npm run dev:admin
```

访问 http://localhost:5174，使用员工账号 `staff01 / Passw0rd!` 登录。学生账号会被拒绝。

## 校验

```powershell
npm run typecheck:admin
npm run build:admin
```

## 功能

- 员工登录（仅 `STAFF` 角色），token 过期自动刷新。
- 订单管理：按状态筛选，执行接单 / 拒单 / 取件 / 洗完 / 送回 / 完成 / 异常。
- 取件批次：按日期查看各时段待取订单。

## 结构

```text
src/
├─ api/          # 请求封装（自动刷新 token、错误码）
├─ layouts/      # 侧边栏 + 顶栏布局
├─ pages/        # 登录 / 订单管理 / 取件批次
├─ stores/       # Pinia：员工登录态
├─ lib/          # 状态映射、可执行动作、金额与时间格式化
├─ router.ts
└─ styles/
```
