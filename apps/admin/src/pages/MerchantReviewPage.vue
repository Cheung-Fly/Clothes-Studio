<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";

import { api } from "@/api/client";
import type { MerchantApplication } from "@/api/types";
import { formatTime, yuan } from "@/lib/format";

const merchants = ref<MerchantApplication[]>([]);
const loading = ref(false);
const statusFilter = ref("PENDING");
const licenseUrl = ref<string | null>(null);
const licenseVisible = ref(false);
const licenseLoading = ref(false);

async function load(): Promise<void> {
  loading.value = true;
  try {
    merchants.value = await api.adminMerchants(statusFilter.value || undefined);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

async function previewLicense(row: MerchantApplication): Promise<void> {
  licenseLoading.value = true;
  try {
    const blob = await api.adminMerchantLicense(row.id);
    if (licenseUrl.value) {
      URL.revokeObjectURL(licenseUrl.value);
    }
    licenseUrl.value = URL.createObjectURL(blob);
    licenseVisible.value = true;
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    licenseLoading.value = false;
  }
}

async function review(row: MerchantApplication, approve: boolean): Promise<void> {
  let note = "";
  if (!approve) {
    try {
      const result = await ElMessageBox.prompt("填写驳回原因，会展示给商家", "驳回申请", {
        inputValidator: (value) => (value?.trim() ? true : "请填写驳回原因"),
        confirmButtonText: "驳回",
        cancelButtonText: "取消",
      });
      note = result.value.trim();
    } catch {
      return;
    }
  }
  try {
    await api.adminReviewMerchant(row.id, approve, note || null);
    ElMessage.success(approve ? "已通过审核" : "已驳回");
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "操作失败");
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h2>商家审核</h2>
      <p>商家提交营业执照后，审核通过才会出现在学生端，并可以接内务单。</p>
    </div>
    <div class="toolbar">
      <el-select v-model="statusFilter" style="width: 150px" @change="load">
        <el-option label="待审核" value="PENDING" />
        <el-option label="已通过" value="APPROVED" />
        <el-option label="已驳回" value="REJECTED" />
        <el-option label="全部" value="" />
      </el-select>
      <el-button :loading="loading" @click="load">刷新</el-button>
    </div>
  </div>

  <div class="panel">
    <el-table v-loading="loading" :data="merchants" stripe>
      <el-table-column prop="business_name" label="商家" min-width="160" />
      <el-table-column prop="contact_name" label="联系人" width="110" />
      <el-table-column prop="contact_phone" label="电话" width="140" />
      <el-table-column prop="license_no" label="执照编号" min-width="160" />
      <el-table-column label="起步价" width="110">
        <template #default="{ row }">{{ yuan(row.base_price_cents) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag
            :type="row.status === 'APPROVED' ? 'success' : row.status === 'PENDING' ? 'warning' : 'danger'"
          >
            {{ row.status === "APPROVED" ? "已通过" : row.status === "PENDING" ? "待审核" : "已驳回" }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="提交时间" width="170">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="240" fixed="right">
        <template #default="{ row }">
          <el-button size="small" :loading="licenseLoading" @click="previewLicense(row)">
            查看资质
          </el-button>
          <template v-if="row.status === 'PENDING'">
            <el-button type="success" size="small" @click="review(row, true)">通过</el-button>
            <el-button type="danger" size="small" @click="review(row, false)">驳回</el-button>
          </template>
        </template>
      </el-table-column>
    </el-table>
    <el-empty v-if="!loading && merchants.length === 0" description="没有符合条件的申请" />
  </div>

  <el-dialog v-model="licenseVisible" title="营业执照 / 资质" width="560px">
    <img v-if="licenseUrl" :src="licenseUrl" alt="资质" class="license" />
  </el-dialog>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
}

.license {
  max-width: 100%;
  max-height: 70vh;
  display: block;
  margin: 0 auto;
}
</style>
