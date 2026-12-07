<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { ElMessage } from "element-plus";

import { api } from "@/api/client";
import type { ReviewItem } from "@/api/types";
import { formatTime } from "@/lib/format";

const reviews = ref<ReviewItem[]>([]);
const loading = ref(false);
const ratingMax = ref(5);

async function load(): Promise<void> {
  loading.value = true;
  try {
    reviews.value = (await api.staffReviews(ratingMax.value)).items;
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);
watch(ratingMax, load);
</script>

<template>
  <div class="page-head">
    <div>
      <h2>评价管理</h2>
      <p>只看低分评价，便于及时回访；学生完成订单后可评价一次。</p>
    </div>
    <div class="toolbar">
      <el-select v-model="ratingMax" style="width: 160px">
        <el-option label="全部评价" :value="5" />
        <el-option label="≤ 4 星" :value="4" />
        <el-option label="≤ 3 星（差评）" :value="3" />
        <el-option label="1 星" :value="1" />
      </el-select>
      <el-button :loading="loading" @click="load">刷新</el-button>
    </div>
  </div>

  <div class="panel">
    <el-table v-loading="loading" :data="reviews" stripe>
      <el-table-column label="评分" width="160">
        <template #default="{ row }">
          <el-rate :model-value="row.rating" disabled />
        </template>
      </el-table-column>
      <el-table-column prop="order_no" label="订单号" min-width="200" />
      <el-table-column label="标签" min-width="150">
        <template #default="{ row }">
          <el-tag
            v-for="tag in row.tags"
            :key="tag"
            size="small"
            type="info"
            style="margin-right: 6px"
          >
            {{ tag }}
          </el-tag>
          <span v-if="row.tags.length === 0" class="muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="内容" min-width="220" show-overflow-tooltip>
        <template #default="{ row }">{{ row.content || "—" }}</template>
      </el-table-column>
      <el-table-column label="时间" width="170">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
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

.muted {
  color: #9aa9a9;
}
</style>
