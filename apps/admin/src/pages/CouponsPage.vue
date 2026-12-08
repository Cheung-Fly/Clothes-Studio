<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";

import { api } from "@/api/client";
import type { CouponItem } from "@/api/types";
import { formatTime, yuan } from "@/lib/format";

const coupons = ref<CouponItem[]>([]);
const loading = ref(false);
const dialogVisible = ref(false);
const saving = ref(false);

function toInput(date: Date): string {
  const pad = (value: number): string => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}:00`;
}

function defaultForm() {
  const now = new Date();
  const later = new Date(now.getTime() + 30 * 24 * 3600 * 1000);
  return {
    code: "",
    name: "",
    type: "FIXED",
    value: 5,
    min_order: 0,
    valid_from: toInput(now),
    valid_to: toInput(later),
  };
}

const form = reactive(defaultForm());

async function load(): Promise<void> {
  loading.value = true;
  try {
    coupons.value = await api.adminCoupons();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

function openCreate(): void {
  Object.assign(form, defaultForm());
  dialogVisible.value = true;
}

async function save(): Promise<void> {
  if (!form.code.trim() || !form.name.trim()) {
    ElMessage.warning("请填写优惠码与名称");
    return;
  }
  if (form.type === "PERCENT" && (form.value < 1 || form.value > 100)) {
    ElMessage.warning("折扣比例需在 1-100 之间");
    return;
  }
  saving.value = true;
  try {
    await api.adminCreateCoupon({
      code: form.code.trim().toUpperCase(),
      name: form.name.trim(),
      type: form.type,
      value: form.type === "FIXED" ? Math.round(form.value * 100) : form.value,
      min_order_cents: Math.round(form.min_order * 100),
      valid_from: form.valid_from,
      valid_to: form.valid_to,
    });
    ElMessage.success("优惠券已创建");
    dialogVisible.value = false;
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "创建失败");
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h2>优惠券</h2>
      <p>支持满减与折扣券，学生下单时输入优惠码即可使用，取消订单自动退回。</p>
    </div>
    <el-button type="primary" @click="openCreate">新建优惠券</el-button>
  </div>

  <div class="panel">
    <el-table v-loading="loading" :data="coupons" stripe>
      <el-table-column prop="code" label="优惠码" width="140" />
      <el-table-column prop="name" label="名称" min-width="150" />
      <el-table-column label="优惠" width="120">
        <template #default="{ row }">
          {{ row.type === "PERCENT" ? `${row.value}%` : yuan(row.value) }}
        </template>
      </el-table-column>
      <el-table-column label="门槛" width="110">
        <template #default="{ row }">
          {{ row.min_order_cents > 0 ? `满 ${yuan(row.min_order_cents)}` : "无" }}
        </template>
      </el-table-column>
      <el-table-column label="有效期" min-width="220">
        <template #default="{ row }">
          {{ formatTime(row.valid_from) }} ~ {{ formatTime(row.valid_to) }}
        </template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag v-if="row.used_at" type="info">已使用</el-tag>
          <el-tag v-else-if="row.status === 'ACTIVE'" type="success">可用</el-tag>
          <el-tag v-else type="warning">停用</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="使用时间" width="170">
        <template #default="{ row }">{{ row.used_at ? formatTime(row.used_at) : "—" }}</template>
      </el-table-column>
    </el-table>
  </div>

  <el-dialog v-model="dialogVisible" title="新建优惠券" width="480px">
    <el-form label-width="90px">
      <el-form-item label="优惠码">
        <el-input v-model="form.code" maxlength="32" placeholder="如 SAVE5，自动转大写" />
      </el-form-item>
      <el-form-item label="名称">
        <el-input v-model="form.name" maxlength="64" />
      </el-form-item>
      <el-form-item label="类型">
        <el-select v-model="form.type" style="width: 160px">
          <el-option label="满减（元）" value="FIXED" />
          <el-option label="折扣（%）" value="PERCENT" />
        </el-select>
      </el-form-item>
      <el-form-item label="优惠值">
        <el-input-number v-model="form.value" :min="1" :max="form.type === 'PERCENT' ? 100 : 9999" />
        <span class="hint">{{ form.type === "PERCENT" ? "%" : "元" }}</span>
      </el-form-item>
      <el-form-item label="最低订单">
        <el-input-number v-model="form.min_order" :min="0" />
        <span class="hint">元</span>
      </el-form-item>
      <el-form-item label="开始时间">
        <el-date-picker
          v-model="form.valid_from"
          type="datetime"
          value-format="YYYY-MM-DDTHH:mm:ss"
          style="width: 220px"
        />
      </el-form-item>
      <el-form-item label="结束时间">
        <el-date-picker
          v-model="form.valid_to"
          type="datetime"
          value-format="YYYY-MM-DDTHH:mm:ss"
          style="width: 220px"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialogVisible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="save">创建</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.hint {
  margin-left: 8px;
  color: #6b7f7f;
  font-size: 13px;
}
</style>
