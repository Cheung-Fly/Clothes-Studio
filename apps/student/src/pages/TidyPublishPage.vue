<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { showSuccessToast, showToast } from "vant";
import { useRoute, useRouter } from "vue-router";

import { api } from "@/api/client";
import type { Building } from "@/api/types";
import { useAuthStore } from "@/stores/auth";
import { yuan } from "@/lib/format";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const merchantUserId = route.query.merchant ? Number(route.query.merchant) : null;
const merchantName = (route.query.name as string) || "认证商家";
const serviceId = route.query.service ? Number(route.query.service) : null;
const serviceName = (route.query.serviceName as string) || null;
const servicePrice = route.query.servicePrice ? Number(route.query.servicePrice) : null;

const title = ref("");
const description = ref("");
const requirements = ref("");
const amount = ref(servicePrice ? String(servicePrice / 100) : "30");
const buildingId = ref<number | null>(null);
const room = ref("");
const buildings = ref<Building[]>([]);
const pickerOpen = ref(false);
const submitting = ref(false);

const buildingColumns = computed(() => buildings.value.map((item) => ({ text: item.name, value: item.id })));
const buildingLabel = computed(
  () => buildings.value.find((item) => item.id === buildingId.value)?.name ?? "选择宿舍楼",
);

onMounted(async () => {
  try {
    const campusId = auth.me?.campus_id;
    if (campusId) {
      buildings.value = await api.buildings(campusId);
    }
  } catch {
    /* 楼栋加载失败不阻塞发布 */
  }
});

function onPick({ selectedOptions }: { selectedOptions: { value: number }[] }): void {
  buildingId.value = selectedOptions[0]?.value ?? null;
  pickerOpen.value = false;
}

async function submit(): Promise<void> {
  const value = servicePrice ?? Math.round(Number(amount.value) * 100);
  if (!title.value.trim() || !description.value.trim()) {
    showToast("请填写标题和整理内容");
    return;
  }
  if (!Number.isFinite(value) || value <= 0) {
    showToast("请填写有效金额");
    return;
  }
  submitting.value = true;
  try {
    const task = await api.createTidyTask({
      title: title.value.trim(),
      description: description.value.trim(),
      requirements: requirements.value.trim() || null,
      amount_cents: value,
      building_id: buildingId.value,
      room: room.value.trim() || null,
      merchant_user_id: merchantUserId,
      merchant_service_id: serviceId,
    });
    showSuccessToast("需求已发布");
    await router.replace({ name: "tidy-detail", params: { taskNo: task.task_no } });
  } catch (error) {
    showToast(error instanceof Error ? error.message : "发布失败");
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="page page--with-bar">
    <van-nav-bar title="发布内务需求" left-arrow @click-left="router.back()" />

    <div v-if="merchantUserId" class="card merchant-tip">
      直选商家：<strong>{{ merchantName }}</strong>
      <p v-if="serviceName" class="muted">
        套餐：{{ serviceName }} · {{ yuan(servicePrice ?? 0) }}
      </p>
      <p class="muted">发布后将直接由该商家接单。</p>
    </div>

    <div class="card stack">
      <van-field v-model="title" label="标题" maxlength="64" placeholder="例如：周末宿舍大扫除" />
      <van-field
        v-model="description"
        label="整理内容"
        type="textarea"
        rows="3"
        maxlength="500"
        placeholder="扫地拖地、整理桌面、倒垃圾…"
      />
      <van-field
        v-model="requirements"
        label="要求"
        type="textarea"
        rows="2"
        maxlength="500"
        placeholder="例如：自带工具、不要动书桌左边抽屉"
      />
      <van-field v-if="!serviceId" v-model="amount" label="金额" type="number" placeholder="30">
        <template #extra>元</template>
      </van-field>
      <van-field v-else label="套餐金额" :model-value="yuan(servicePrice ?? 0)" readonly />
      <van-field
        :model-value="buildingLabel"
        label="宿舍楼"
        readonly
        is-link
        @click="pickerOpen = true"
      />
      <van-field v-model="room" label="房间号" maxlength="32" placeholder="例如：A301" />
    </div>

    <div class="bar">
      <div class="bar__price">
        <span class="muted">预算</span>
        <strong>{{ yuan(servicePrice ?? Math.round(Number(amount || 0) * 100)) }}</strong>
      </div>
      <van-button type="primary" round :loading="submitting" @click="submit">发布需求</van-button>
    </div>

    <van-popup v-model:show="pickerOpen" position="bottom" round>
      <van-picker
        :columns="buildingColumns"
        @confirm="onPick"
        @cancel="pickerOpen = false"
        title="选择宿舍楼"
      />
    </van-popup>
  </div>
</template>

<style scoped>
.merchant-tip {
  margin-top: 12px;
}

.merchant-tip p {
  margin: 6px 0 0;
  font-size: 12px;
}
</style>
