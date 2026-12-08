<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage } from "element-plus";

import { api } from "@/api/client";
import type { ReportSummary } from "@/api/types";
import { yuan } from "@/lib/format";

function isoDaysAgo(days: number): string {
  const date = new Date();
  date.setDate(date.getDate() - days);
  const pad = (value: number): string => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

const range = ref<[string, string]>([isoDaysAgo(6), isoDaysAgo(0)]);
const summary = ref<ReportSummary | null>(null);
const loading = ref(false);
const exporting = ref(false);

async function load(): Promise<void> {
  if (!range.value || range.value.length !== 2) {
    return;
  }
  loading.value = true;
  try {
    summary.value = await api.adminReport(range.value[0], range.value[1]);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

async function exportCsv(): Promise<void> {
  if (!range.value) {
    return;
  }
  exporting.value = true;
  try {
    const blob = await api.adminReportCsv(range.value[0], range.value[1]);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `orders-${range.value[0]}-${range.value[1]}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "导出失败");
  } finally {
    exporting.value = false;
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h2>经营报表</h2>
      <p>按日期区间统计单量、营收、完成率与好评率，可导出订单明细。</p>
    </div>
    <div class="toolbar">
      <el-date-picker
        v-model="range"
        type="daterange"
        value-format="YYYY-MM-DD"
        start-placeholder="开始日期"
        end-placeholder="结束日期"
        style="width: 260px"
        @change="load"
      />
      <el-button :loading="loading" @click="load">查询</el-button>
      <el-button :loading="exporting" @click="exportCsv">导出 CSV</el-button>
    </div>
  </div>

  <div v-loading="loading" class="cards">
    <div class="stat">
      <span>订单总数</span>
      <strong>{{ summary?.orders_total ?? 0 }}</strong>
    </div>
    <div class="stat">
      <span>营收</span>
      <strong>{{ yuan(summary?.revenue_cents ?? 0) }}</strong>
    </div>
    <div class="stat">
      <span>已完成</span>
      <strong>{{ summary?.orders_completed ?? 0 }}</strong>
    </div>
    <div class="stat">
      <span>平均评分</span>
      <strong>{{ summary?.avg_rating ?? "—" }}</strong>
    </div>
  </div>

  <div class="panel">
    <h3>每日单量与营收</h3>
    <el-table :data="summary?.daily ?? []" stripe size="small">
      <el-table-column prop="date" label="日期" width="140" />
      <el-table-column prop="orders" label="订单数" width="120" />
      <el-table-column label="营收">
        <template #default="{ row }">{{ yuan(row.revenue_cents) }}</template>
      </el-table-column>
    </el-table>
  </div>

  <div class="panel">
    <h3>服务项销量 Top 10</h3>
    <el-table :data="summary?.top_services ?? []" stripe size="small">
      <el-table-column prop="name" label="服务项" min-width="180" />
      <el-table-column prop="quantity" label="数量" width="120" />
      <el-table-column label="金额">
        <template #default="{ row }">{{ yuan(row.amount_cents) }}</template>
      </el-table-column>
    </el-table>
  </div>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
}

.cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 16px;
}

.stat {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 20px;
  background: #fff;
  border-radius: 14px;
  box-shadow: 0 8px 24px rgba(15, 118, 110, 0.06);
}

.stat span {
  color: #6b7f7f;
  font-size: 13px;
}

.stat strong {
  font-size: 24px;
  color: #0f766e;
}

.panel {
  margin-bottom: 16px;
}

.panel h3 {
  margin: 0 0 12px;
  font-size: 15px;
}
</style>
