<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";

import { api } from "@/api/client";
import type { Order } from "@/api/types";
import {
  actionsFor,
  DELIVERY_LABEL,
  formatTime,
  STATUS_LABEL,
  STATUS_TAG,
  yuan,
} from "@/lib/format";

const orders = ref<Order[]>([]);
const loading = ref(false);
const status = ref("");

async function load(): Promise<void> {
  loading.value = true;
  try {
    const result = await api.staffOrders({
      status: status.value || undefined,
      limit: 50,
    });
    orders.value = result.items;
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

async function runAction(
  order: Order,
  action: string,
  label: string,
  needsReason?: boolean,
): Promise<void> {
  let reason: string | undefined;
  if (needsReason) {
    try {
      const result = await ElMessageBox.prompt(`请输入${label}原因`, label, {
        inputPattern: /\S+/,
        inputErrorMessage: "原因不能为空",
      });
      reason = result.value;
    } catch {
      return;
    }
  }

  try {
    await api.staffAction(order.order_no, action, reason);
    ElMessage.success(`${label}成功`);
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "操作失败");
  }
}

async function viewPhoto(order: Order): Promise<void> {
  try {
    const blob = await api.doorPhotoBlob(order.order_no);
    const url = URL.createObjectURL(blob);
    window.open(url, "_blank", "noopener");
    window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "照片加载失败");
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h2>订单管理</h2>
      <p>仅显示本网点订单，操作会立即同步给用户。</p>
    </div>
  </div>

  <div class="panel">
    <div class="toolbar">
      <el-select
        v-model="status"
        clearable
        placeholder="全部状态"
        style="width: 160px"
        @change="load"
      >
        <el-option
          v-for="(label, key) in STATUS_LABEL"
          :key="key"
          :label="label"
          :value="key"
        />
      </el-select>
      <el-button :loading="loading" @click="load">刷新</el-button>
    </div>

    <el-table v-loading="loading" :data="orders" stripe style="width: 100%">
      <el-table-column prop="order_no" label="订单号" min-width="210" />
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag :type="STATUS_TAG[row.status] ?? 'info'" effect="light">
            {{ STATUS_LABEL[row.status] ?? row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="取送方式" width="160">
        <template #default="{ row }">
          {{ DELIVERY_LABEL[row.delivery_mode] ?? row.delivery_mode }}
        </template>
      </el-table-column>
      <el-table-column label="金额" width="110">
        <template #default="{ row }">{{ yuan(row.total_cents) }}</template>
      </el-table-column>
      <el-table-column label="下单时间" width="170">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="门口照" width="100">
        <template #default="{ row }">
          <el-button
            v-if="row.door_photo"
            link
            type="primary"
            size="small"
            @click="viewPhoto(row)"
          >
            查看
          </el-button>
          <span v-else class="muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="备注" min-width="140" show-overflow-tooltip>
        <template #default="{ row }">{{ row.remark || "—" }}</template>
      </el-table-column>
      <el-table-column label="操作" width="300" fixed="right">
        <template #default="{ row }">
          <el-button
            v-for="action in actionsFor(row.status, row.delivery_mode)"
            :key="action.key"
            size="small"
            :type="action.type"
            @click="runAction(row, action.key, action.label, action.needsReason)"
          >
            {{ action.label }}
          </el-button>
          <span v-if="actionsFor(row.status, row.delivery_mode).length === 0" class="muted">
            —
          </span>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
}

.muted {
  color: #9aa9a9;
}
</style>
