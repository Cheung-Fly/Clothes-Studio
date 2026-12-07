<script setup lang="ts">
import { onMounted, reactive, ref, watch } from "vue";
import { ElMessage } from "element-plus";

import { api } from "@/api/client";
import type { AdminSlot, AdminStore } from "@/api/types";
import { today } from "@/lib/format";

const stores = ref<AdminStore[]>([]);
const storeId = ref<number | null>(null);
const date = ref(today());
const slots = ref<AdminSlot[]>([]);
const loading = ref(false);
const dialogVisible = ref(false);

const form = reactive({
  start_time: "10:00",
  leg_type: "PICKUP",
  capacity: 5,
});

async function loadSlots(): Promise<void> {
  if (storeId.value === null) {
    slots.value = [];
    return;
  }
  loading.value = true;
  try {
    slots.value = await api.adminSlots(storeId.value, date.value);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(async () => {
  try {
    stores.value = await api.adminStores();
    if (stores.value.length > 0) {
      storeId.value = stores.value[0].id;
    }
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "网点加载失败");
  }
});

watch([storeId, date], loadSlots);

function openCreate(): void {
  Object.assign(form, { start_time: "10:00", leg_type: "PICKUP", capacity: 5 });
  dialogVisible.value = true;
}

function openEdit(row: AdminSlot): void {
  Object.assign(form, {
    start_time: row.start_time,
    leg_type: row.leg_type,
    capacity: row.capacity,
  });
  dialogVisible.value = true;
}

async function save(): Promise<void> {
  if (storeId.value === null) {
    ElMessage.warning("请先选择网点");
    return;
  }
  try {
    await api.adminUpsertSlot(storeId.value, {
      slot_date: date.value,
      start_time: form.start_time,
      leg_type: form.leg_type,
      capacity: form.capacity,
    });
    ElMessage.success("时段容量已保存");
    dialogVisible.value = false;
    await loadSlots();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h2>时段配置</h2>
      <p>按「日期 + 开始时间 + 取/送腿」维护容量，容量不能低于已占用量。</p>
    </div>
    <div class="toolbar">
      <el-select v-model="storeId" placeholder="选择网点" style="width: 180px">
        <el-option
          v-for="store in stores"
          :key="store.id"
          :label="store.name"
          :value="store.id"
        />
      </el-select>
      <el-date-picker
        v-model="date"
        type="date"
        value-format="YYYY-MM-DD"
        placeholder="选择日期"
        style="width: 160px"
      />
      <el-button type="primary" :disabled="storeId === null" @click="openCreate">
        新增 / 调整时段
      </el-button>
    </div>
  </div>

  <div class="panel">
    <el-table v-loading="loading" :data="slots" stripe>
      <el-table-column prop="start_time" label="开始时间" width="110" />
      <el-table-column label="类型" width="100">
        <template #default="{ row }">
          <el-tag :type="row.leg_type === 'PICKUP' ? 'primary' : 'success'">
            {{ row.leg_type === "PICKUP" ? "取件" : "送回" }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="capacity" label="容量" width="90" />
      <el-table-column prop="used" label="已占用" width="100" />
      <el-table-column label="剩余" width="90">
        <template #default="{ row }">{{ Math.max(row.capacity - row.used, 0) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="110">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">调整容量</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>

  <el-dialog v-model="dialogVisible" title="时段容量" width="420px">
    <el-form label-width="90px">
      <el-form-item label="日期">
        <el-input :model-value="date" disabled />
      </el-form-item>
      <el-form-item label="开始时间">
        <el-time-select
          v-model="form.start_time"
          start="08:00"
          step="00:30"
          end="22:00"
          style="width: 160px"
        />
      </el-form-item>
      <el-form-item label="类型">
        <el-select v-model="form.leg_type" style="width: 160px">
          <el-option label="取件" value="PICKUP" />
          <el-option label="送回" value="RETURN" />
        </el-select>
      </el-form-item>
      <el-form-item label="容量">
        <el-input-number v-model="form.capacity" :min="0" :max="1000" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" @click="save">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
}
</style>
