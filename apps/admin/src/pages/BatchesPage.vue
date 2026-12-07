<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage } from "element-plus";

import { api } from "@/api/client";
import type { Order, PickupBatch } from "@/api/types";
import { DELIVERY_LABEL, formatTime, STATUS_LABEL, today, yuan } from "@/lib/format";

const date = ref(today());
const batches = ref<PickupBatch[]>([]);
const loading = ref(false);

async function load(): Promise<void> {
  loading.value = true;
  try {
    batches.value = (await api.batches(date.value)).batches;
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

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
      <h2>取件批次</h2>
      <p>按取衣时段聚合待取订单，按顺序上门即可。</p>
    </div>
    <div class="toolbar">
      <el-date-picker
        v-model="date"
        type="date"
        value-format="YYYY-MM-DD"
        placeholder="选择日期"
        @change="load"
      />
      <el-button :loading="loading" @click="load">刷新</el-button>
    </div>
  </div>

  <el-empty v-if="!loading && batches.length === 0" description="当天没有待取订单" />

  <div v-loading="loading" class="batches">
    <section v-for="batch in batches" :key="batch.slot_id" class="panel batch">
      <header class="batch__head">
        <div>
          <strong>{{ batch.start_time }}</strong>
          <span class="muted">共 {{ batch.order_count }} 单</span>
        </div>
        <el-tag type="primary" effect="light">时段 #{{ batch.slot_id }}</el-tag>
      </header>

      <el-table :data="batch.orders" size="small">
        <el-table-column prop="order_no" label="订单号" min-width="200" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">{{ STATUS_LABEL[row.status] ?? row.status }}</template>
        </el-table-column>
        <el-table-column label="取送方式" width="160">
          <template #default="{ row }">
            {{ DELIVERY_LABEL[row.delivery_mode] ?? row.delivery_mode }}
          </template>
        </el-table-column>
        <el-table-column label="金额" width="100">
          <template #default="{ row }">{{ yuan(row.total_cents) }}</template>
        </el-table-column>
        <el-table-column label="门口照" width="110">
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
        <el-table-column label="下单时间" width="170">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
      </el-table>
    </section>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
}

.batches {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.batch__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.batch__head strong {
  font-size: 20px;
  margin-right: 10px;
}

.muted {
  color: #6b7f7f;
  font-size: 13px;
}
</style>
