<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";

import { api } from "@/api/client";
import type { AdminStore } from "@/api/types";
import { yuan } from "@/lib/format";

const stores = ref<AdminStore[]>([]);
const loading = ref(false);
const dialogVisible = ref(false);
const editingId = ref<number | null>(null);

const form = reactive({
  name: "",
  address: "",
  pickup_fee: 0,
  return_fee: 0,
  status: "ACTIVE",
});

async function load(): Promise<void> {
  loading.value = true;
  try {
    stores.value = await api.adminStores();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

function openCreate(): void {
  editingId.value = null;
  Object.assign(form, {
    name: "",
    address: "",
    pickup_fee: 0,
    return_fee: 0,
    status: "ACTIVE",
  });
  dialogVisible.value = true;
}

function openEdit(row: AdminStore): void {
  editingId.value = row.id;
  Object.assign(form, {
    name: row.name,
    address: row.address,
    pickup_fee: row.pickup_fee_cents / 100,
    return_fee: row.return_fee_cents / 100,
    status: row.status,
  });
  dialogVisible.value = true;
}

async function save(): Promise<void> {
  if (!form.name.trim() || !form.address.trim()) {
    ElMessage.warning("请填写网点名称与地址");
    return;
  }
  const payload = {
    name: form.name.trim(),
    address: form.address.trim(),
    pickup_fee_cents: Math.round(form.pickup_fee * 100),
    return_fee_cents: Math.round(form.return_fee * 100),
    status: form.status,
  };
  try {
    if (editingId.value === null) {
      await api.adminCreateStore(payload);
      ElMessage.success("网点已创建");
    } else {
      await api.adminUpdateStore(editingId.value, payload);
      ElMessage.success("网点已更新");
    }
    dialogVisible.value = false;
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h2>网点配置</h2>
      <p>维护取送费用与营业状态，暂停营业后学生端不再展示。</p>
    </div>
    <el-button type="primary" @click="openCreate">新建网点</el-button>
  </div>

  <div class="panel">
    <el-table v-loading="loading" :data="stores" stripe>
      <el-table-column prop="id" label="ID" width="70" />
      <el-table-column prop="name" label="名称" min-width="150" />
      <el-table-column prop="address" label="地址" min-width="180" />
      <el-table-column label="取件费" width="110">
        <template #default="{ row }">{{ yuan(row.pickup_fee_cents) }}</template>
      </el-table-column>
      <el-table-column label="送回费" width="110">
        <template #default="{ row }">{{ yuan(row.return_fee_cents) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="row.status === 'ACTIVE' ? 'success' : 'info'">
            {{ row.status === "ACTIVE" ? "营业中" : "已暂停" }}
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
    :title="editingId === null ? '新建网点' : '编辑网点'"
    width="460px"
  >
    <el-form label-width="90px">
      <el-form-item label="名称">
        <el-input v-model="form.name" maxlength="64" />
      </el-form-item>
      <el-form-item label="地址">
        <el-input v-model="form.address" maxlength="255" />
      </el-form-item>
      <el-form-item label="取件费">
        <el-input-number v-model="form.pickup_fee" :min="0" :step="1" />
        <span class="hint">元</span>
      </el-form-item>
      <el-form-item label="送回费">
        <el-input-number v-model="form.return_fee" :min="0" :step="1" />
        <span class="hint">元</span>
      </el-form-item>
      <el-form-item label="状态">
        <el-select v-model="form.status" style="width: 160px">
          <el-option label="营业中" value="ACTIVE" />
          <el-option label="已暂停" value="PAUSED" />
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
.hint {
  margin-left: 8px;
  color: #6b7f7f;
  font-size: 13px;
}
</style>
