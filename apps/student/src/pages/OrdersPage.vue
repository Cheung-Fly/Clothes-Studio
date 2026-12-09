<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { api } from "@/api/client";
import type { Order } from "@/api/types";
import { formatTime, statusLabel, STATUS_TONE, yuan } from "@/lib/format";

const router = useRouter();
const orders = ref<Order[]>([]);
const loading = ref(true);

onMounted(async () => {
  try {
    orders.value = (await api.orders()).items;
  } finally {
    loading.value = false;
  }
});

function openOrder(orderNo: string): void {
  void router.push({ name: "order-detail", params: { orderNo } });
}
</script>

<template>
  <div class="page">
    <header class="head">
      <h1>我的订单</h1>
      <p class="muted">按时段上门取送，可随时取消未取件订单。</p>
    </header>

    <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>

    <van-empty v-else-if="orders.length === 0" description="还没有订单，去下单吧" />

    <div v-else class="stack">
      <article
        v-for="order in orders"
        :key="order.order_no"
        class="order card"
        @click="openOrder(order.order_no)"
      >
        <div class="row">
          <span class="order__no">{{ order.order_no }}</span>
          <van-tag :type="STATUS_TONE[order.status] ?? 'default'">
            {{ statusLabel(order.status) }}
          </van-tag>
        </div>
        <div class="row order__meta">
          <span class="muted">{{ formatTime(order.created_at) }}</span>
          <strong>{{ yuan(order.total_cents) }}</strong>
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
.head {
  padding: 28px 4px 8px;
}

.head h1 {
  margin: 0 0 6px;
  font-size: 26px;
}

.order {
  cursor: pointer;
}

.order__no {
  font-size: 13px;
  color: var(--muted);
  letter-spacing: 0.04em;
}

.order__meta {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px dashed var(--line);
}

.order__meta strong {
  font-size: 18px;
}
</style>
