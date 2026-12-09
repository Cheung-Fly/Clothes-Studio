<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { api } from "@/api/client";
import type { Store } from "@/api/types";
import { yuan } from "@/lib/format";
import { useAuthStore } from "@/stores/auth";

const router = useRouter();
const auth = useAuthStore();
const stores = ref<Store[]>([]);
const loading = ref(true);

onMounted(async () => {
  try {
    stores.value = await api.stores();
  } finally {
    loading.value = false;
  }
});

function openStore(id: number): void {
  void router.push({ name: "store-detail", params: { id } });
}
</script>

<template>
  <div class="page">
    <header class="hero">
      <p class="hero__hello">你好，{{ auth.me?.display_name ?? "同学" }}</p>
      <h1>今天想洗点什么？</h1>
      <p class="hero__sub">选个网点，约个时间，剩下交给我们。</p>
    </header>

    <div class="section-title">附近网点</div>

    <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>

    <van-empty v-else-if="stores.length === 0" description="暂无营业中的网点" />

    <div v-else class="stack">
      <article
        v-for="store in stores"
        :key="store.id"
        class="store card"
        @click="openStore(store.id)"
      >
        <div class="row">
          <div>
            <h2>{{ store.name }}</h2>
            <p class="muted">{{ store.address }}</p>
          </div>
          <van-tag v-if="store.distance_m !== null" plain type="primary">
            {{ store.distance_m }}m
          </van-tag>
        </div>
        <div class="store__fees">
          <span>取件 {{ yuan(store.pickup_fee_cents) }}</span>
          <span>送回 {{ yuan(store.return_fee_cents) }}</span>
        </div>
      </article>
    </div>

    <van-tabbar route>
      <van-tabbar-item to="/" icon="shop-o">网点</van-tabbar-item>
      <van-tabbar-item to="/tidy" icon="brush-o">内务</van-tabbar-item>
      <van-tabbar-item to="/orders" icon="orders-o">订单</van-tabbar-item>
      <van-tabbar-item to="/messages" icon="chat-o">消息</van-tabbar-item>
    </van-tabbar>
  </div>
</template>

<style scoped>
.hero {
  padding: 28px 4px 8px;
}

.hero__hello {
  margin: 0 0 6px;
  font-size: 13px;
  color: var(--muted);
}

.hero h1 {
  margin: 0;
  font-size: 26px;
  letter-spacing: 0.02em;
}

.hero__sub {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--muted);
}

.store {
  cursor: pointer;
  transition: transform 0.15s ease;
}

.store:active {
  transform: scale(0.985);
}

.store h2 {
  margin: 0 0 4px;
  font-size: 17px;
}

.store p {
  margin: 0;
}

.store__fees {
  display: flex;
  gap: 16px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--line);
  font-size: 13px;
  color: var(--muted);
}
</style>
