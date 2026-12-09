<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";

import { api } from "@/api/client";
import type { RefundItem, RefundableOrder } from "@/api/types";
import { formatTime, yuan } from "@/lib/format";

const pending = ref<RefundableOrder[]>([]);
const history = ref<RefundItem[]>([]);
const loading = ref(false);
const refunding = ref<string | null>(null);

async function load(): Promise<void> {
  loading.value = true;
  try {
    const [pendingRows, historyRows] = await Promise.all([
      api.adminPendingRefunds(),
      api.adminRefunds(),
    ]);
    pending.value = pendingRows;
    history.value = historyRows;
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

async function refund(order: RefundableOrder): Promise<void> {
  let reason = "";
  try {
    const result = await ElMessageBox.prompt(
      `确认退款 ${yuan(order.total_cents)} 给该订单？`,
      "退款确认",
      {
        inputPlaceholder: "退款原因（会通知学生）",
        inputValidator: (value) => (value?.trim() ? true : "请填写退款原因"),
        confirmButtonText: "确认退款",
        cancelButtonText: "取消",
      },
    );
    reason = result.value.trim();
  } catch {
    return;
  }
  refunding.value = order.order_no;
  try {
    await api.adminRefund(order.order_no, reason);
    ElMessage.success("退款已完成");
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "退款失败");
  } finally {
    refunding.value = null;
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h2>退款管理</h2>
      <p>网点拒单或订单进入退款中后，由管理员确认退款；退款后自动通知学生。</p>
    </div>
    <el-button :loading="loading" @click="load">刷新</el-button>
  </div>

  <div class="panel">
    <h3>待退款（{{ pending.length }}）</h3>
    <el-table v-loading="loading" :data="pending" stripe>
      <el-table-column prop="order_no" label="订单号" min-width="220" />
      <el-table-column label="金额" width="120">
        <template #default="{ row }">{{ yuan(row.total_cents) }}</template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="120" />
      <el-table-column label="下单时间" width="180">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="120" fixed="right">
        <template #default="{ row }">
          <el-button
            type="danger"
            size="small"
            :loading="refunding === row.order_no"
            @click="refund(row)"
          >
            退款
          </el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-empty v-if="!loading && pending.length === 0" description="没有待退款订单" />
  </div>

  <div class="panel">
    <h3>退款记录</h3>
    <el-table v-loading="loading" :data="history" stripe>
      <el-table-column prop="order_no" label="订单号" min-width="220" />
      <el-table-column label="金额" width="120">
        <template #default="{ row }">{{ yuan(row.amount_cents) }}</template>
      </el-table-column>
      <el-table-column prop="reason" label="原因" min-width="200" show-overflow-tooltip />
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag :type="row.status === 'SUCCEEDED' ? 'success' : 'warning'">
            {{ row.status === "SUCCEEDED" ? "已退款" : row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="时间" width="180">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
    </el-table>
    <el-empty v-if="!loading && history.length === 0" description="还没有退款记录" />
  </div>
</template>
