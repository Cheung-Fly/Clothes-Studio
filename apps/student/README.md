# @clothes/student — 学生端 H5

Vue 3 + TypeScript + Vite + Vant 4。

## 开发

```powershell
# 仓库根目录
npm install
npm run dev:student
```

Vite 将 `/api` 代理到 `http://127.0.0.1:8000`，先启动后端。

## 校验

```powershell
npm run typecheck:student
npm run build:student
```

## 结构

```text
src/
├─ api/          # 类型与请求封装（token、错误码、幂等键）
├─ pages/        # 登录 / 网点 / 网点详情 / 订单列表 / 订单详情
├─ stores/       # Pinia：登录态
├─ lib/          # 金额、状态、时间格式化
├─ router.ts     # 路由与鉴权守卫
└─ styles/       # 设计变量与通用布局
```
