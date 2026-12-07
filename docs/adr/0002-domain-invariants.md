# ADR-0002：金额、状态机与容量的建模约束

- 状态：已采纳
- 日期：2026-12-07
- 决策者：架构组

## 背景

洗衣业务有三类"错了就赔钱"的逻辑：订单金额、订单状态流转、时段容量。它们必须在任何入口下保持一致，不能依赖前端或调用方自觉。

## 决策

### 1. 金额一律用整数分

`Money(cents: int)`，禁止 float / Decimal 参与计算；对外展示时再转元。

理由：浮点误差在金额上不可接受；整数比较与相等判断可靠。

### 2. 订单状态机表驱动

所有迁移集中在 `TRANSITIONS` 表，`OrderStateMachine.transition()` 是唯一入口：

- 非法迁移 → `STATE_CONFLICT (40902)`
- 角色无权 → `FORBIDDEN (40301)`
- 迁移必须写 `order_status_log`

理由：状态散落在各 service 里是订单系统最常见的腐化方式；表驱动可穷举测试、可生成前端可用动作。

### 3. 容量以"预占"建模

`SlotCapacity(capacity, used)` 保证 `0 <= used <= capacity`，`reserve()` 满则抛 `SLOT_FULL (40901)`，`release()` 不允许释放超过占用量。

理由：容量是共享资源，必须由领域对象守住不变量；数据库层再用原子 `UPDATE ... WHERE used < capacity` 兜底。

## 后果

- 正面：三类核心逻辑可单测、可穷举、可审计；错误码稳定，前端可据此做文案。
- 负面：状态机需要随业务持续维护；新增状态必须同时补迁移与测试。
- 约束：业务代码不得绕过状态机直接改 `order.status`。

## 验证

`tests/unit/test_state_machine.py` 覆盖全部状态的可达性；`tests/unit/test_pricing.py` 覆盖多计价单位与配送费组合；`tests/unit/test_capacity.py` 覆盖边界与超卖。
