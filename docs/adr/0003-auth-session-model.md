# ADR-0003：认证与会话模型

- 状态：已采纳
- 日期：2026-12-07
- 决策者：架构组

## 背景

系统有学生、网点员工、平台管理员三类角色，需要：短期凭证、可撤销会话、按角色与门店隔离数据。
可选方案：传统 Session + Cookie、纯无状态 JWT、JWT + 服务端 refresh 白名单。

## 决策

采用 **短期 access token + 服务端 refresh token 白名单**：

1. access token：JWT（HS256 起步，生产可切 RS256），15 分钟，仅用于接口鉴权。
2. refresh token：JWT 携带 `jti`，7 天；`refresh_tokens` 表记录 `jti`、过期时间与撤销状态。
3. 刷新即轮换：旧 `jti` 立即置为已撤销并记录 `replaced_by_jti`。
4. 重用检测：已撤销的 refresh token 再次出现，视作凭证泄露，撤销该用户全部会话。
5. 每次请求回查用户状态，禁用账号立即失效。
6. 员工身份由 `staff_profiles` 解析出 `store_id`，写入 `Principal` 数据域。

## 理由

- 纯无状态 JWT 无法登出、无法应对泄露，对订单系统不可接受。
- 传统 Session 在前后端分离 + 移动端场景下需要额外处理 CSRF 与跨域，收益不高。
- 白名单只增加一张小表，就同时获得"可撤销"与"可检测重用"。

## 后果

- 正面：登录态可控、可审计；越权面收敛到 `Principal` 一处。
- 负面：每次请求多一次用户查询；高并发下需要缓存（v0.3.0 接入 Redis 后按 `public_id` 缓存 60 秒）。
- 约束：业务代码禁止自行解析 JWT，必须通过 `get_current_principal` 依赖。

## 验证

`tests/integration/test_auth_api.py` 覆盖登录、刷新轮换、重用检测、登出撤销、禁用账号与手机号掩码。
