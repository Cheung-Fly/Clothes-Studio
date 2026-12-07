<script setup lang="ts">
import { onMounted, reactive, ref, watch } from "vue";
import { ElMessage } from "element-plus";

import { api } from "@/api/client";
import type { AdminService, AdminStore } from "@/api/types";
import { yuan } from "@/lib/format";

const stores = ref<AdminStore[]>([]);
const storeId = ref<number | null>(null);
const services = ref<AdminService[]>([]);
const loading = ref(false);
const dialogVisible = ref(false);
const editingId = ref<number | null>(null);

const form = reactive({
  category: "WASH",
  name: "",
  unit_type: "PIECE",
  price: 0,
  status: "ACTIVE",
});

async function loadServices(): Promise<void> {
  if (storeId.value === null) {
    services.value = [];
    return;
  }
  loading.value = true;
  try {
    services.value = await api.adminServices(storeId.value);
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

watch(storeId, loadServices);

function openCreate(): void {
  editingId.value = null;
  Object.assign(form, {
    category: "WASH",
    name: "",
    unit_type: "PIECE",
    price: 0,
    status: "ACTIVE",
  });
  dialogVisible.value = true;
}

function openEdit(row: AdminService): void {
  editingId.value = row.id;
  Object.assign(form, {
    category: row.category,
    name: row.name,
    unit_type: row.unit_type,
    price: row.price_cents / 100,
    status: row.status,
  });
  dialogVisible.value = true;
}

async function save(): Promise<void> {
  if (storeId.value === null) {
    ElMessage.warning("请先选择网点");
    return;
  }
  if (!form.name.trim()) {
    ElMessage.warning("请填写服务名称");
    return;
  }
  try {
    if (editingId.value === null) {
      await api.adminCreateService(storeId.value, {
        category: form.category,
        name: form.name.trim(),
        unit_type: form.unit_type,
        price_cents: Math.round(form.price * 100),
      });
      ElMessage.success("服务项已创建");
    } else {
      await api.adminUpdateService(editingId.value, {
        name: form.name.trim(),
        price_cents: Math.round(form.price * 100),
        status: form.status,
      });
      ElMessage.success("服务项已更新");
    }
    dialogVisible.value = false;
    await loadServices();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h2>服务配置</h2>
      <p>按件 / 按桶 / 按袋定价，下架后学生端不再可选。</p>
    </div>
    <div class="toolbar">
      <el-select v-model="storeId" placeholder="选择网点" style="width: 200px">
        <el-option
          v-for="store in stores"
          :key="store.id"
          :label="store.name"
          :value="store.id"
        />
      </el-select>
      <el-button type="primary" :disabled="storeId === null" @click="openCreate">
        新建服务
      </el-button>
    </div>
  </div>

  <div class="panel">
    <el-table v-loading="loading" :data="services" stripe>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="category" label="分类" width="110" />
      <el-table-column prop="name" label="名称" min-width="160" />
      <el-table-column label="单位" width="90">
        <template #default="{ row }">
          {{ row.unit_type === "PIECE" ? "件" : row.unit_type === "BUCKET" ? "桶" : "袋" }}
        </template>
      </el-table-column>
      <el-table-column label="单价" width="110">
        <template #default="{ row }">{{ yuan(row.price_cents) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="row.status === 'ACTIVE' ? 'success' : 'info'">
            {{ row.status === "ACTIVE" ? "在售" : "已下架" }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="100">
        <template #default="{ row }">
          <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
        </template>
      </el-table-column>
    </el-table>
  </div>

  <el-dialog
    v-model="dialogVisible"
    :title="editingId === null ? '新建服务' : '编辑服务'"
    width="440px"
  >
    <el-form label-width="90px">
      <el-form-item label="分类">
        <el-input v-model="form.category" :disabled="editingId !== null" maxlength="32" />
      </el-form-item>
      <el-form-item label="名称">
        <el-input v-model="form.name" maxlength="64" />
      </el-form-item>
      <el-form-item label="计价单位">
        <el-select v-model="form.unit_type" :disabled="editingId !== null" style="width: 160px">
          <el-option label="按件" value="PIECE" />
          <el-option label="按桶" value="BUCKET" />
          <el-option label="按袋" value="BAG" />
        </el-select>
      </el-form-item>
      <el-form-item label="单价">
        <el-input-number v-model="form.price" :min="0" :step="1" />
        <span class="hint">元</span>
      </el-form-item>
      <el-form-item v-if="editingId !== null" label="状态">
        <el-select v-model="form.status" style="width: 160px">
          <el-option label="在售" value="ACTIVE" />
          <el-option label="下架" value="INACTIVE" />
        </el-select>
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

.hint {
  margin-left: 8px;
  color: #6b7f7f;
  font-size: 13px;
}
</style>
