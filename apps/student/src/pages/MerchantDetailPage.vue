<script setup lang="ts">
import { onMounted, ref } from "vue";
import { showToast } from "vant";
import { useRoute, useRouter } from "vue-router";

import { api } from "@/api/client";
import type { MerchantPublic, MerchantService } from "@/api/types";
import { yuan } from "@/lib/format";

const route = useRoute();
const router = useRouter();
const userId = Number(route.params.userId);

const merchant = ref<MerchantPublic | null>(null);
const services = ref<MerchantService[]>([]);
const loading = ref(true);

onMounted(async () => {
  try {
    const merchants = await api.tidyMerchants();
    merchant.value = merchants.find((item) => item.user_id === userId) ?? null;
    services.value = await api.merchantServices(userId);
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
});

function order(service?: MerchantService): void {
  if (!merchant.value) {
    return;
  }
  void router.push({
    name: "tidy-publish",
    query: {
      merchant: String(merchant.value.user_id),
      name: merchant.value.business_name,
      ...(service
        ? {
            service: String(service.id),
            serviceName: service.name,
            servicePrice: String(service.price_cents),
          }
        : {}),
    },
  });
}
</script>

<template>
  <div class="page">
    <van-nav-bar title="商家详情" left-arrow @click-left="router.back()" />

    <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>

    <template v-else-if="merchant">
      <div class="card">
        <div class="row">
          <h1>{{ merchant.business_name }}</h1>
          <van-tag v-if="merchant.rating_avg" type="success">
            {{ merchant.rating_avg }} 分 · {{ merchant.rating_count }} 单
          </van-tag>
        </div>
        <p class="muted">{{ merchant.description ?? "提供宿舍内务整理服务" }}</p>
        <p class="muted">联系人：{{ merchant.contact_name }}</p>
        <van-button block round type="primary" @click="order()">
          直接下单（{{ yuan(merchant.base_price_cents) }} 起）
        </van-button>
      </div>

      <div class="section-title">服务套餐</div>
      <van-empty v-if="services.length === 0" description="商家还没有上架套餐" />
      <div v-else class="stack">
        <article v-for="service in services" :key="service.id" class="card service">
          <div class="row">
            <strong>{{ service.name }}</strong>
            <span class="price">{{ yuan(service.price_cents) }}</span>
          </div>
          <p v-if="service.description" class="muted">{{ service.description }}</p>
          <van-button block round size="small" type="primary" plain @click="order(service)">
            选这个套餐
          </van-button>
        </article>
      </div>
    </template>

    <van-empty v-else description="商家不存在或未通过审核" />
  </div>
</template>

<style scoped>
.row {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: flex-start;
}

.row h1 {
  margin: 0;
  font-size: 20px;
}

.price {
  color: var(--brand);
  font-weight: 700;
}

.service {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.service p {
  margin: 0;
  font-size: 13px;
}
</style>
