<script setup lang="ts">
import { onMounted, ref } from "vue";
import { showSuccessToast, showToast } from "vant";
import { useRouter } from "vue-router";

import { api } from "@/api/client";
import type { NotificationItem } from "@/api/types";
import { formatTime } from "@/lib/format";

const router = useRouter();
const items = ref<NotificationItem[]>([]);
const unread = ref(0);
const loading = ref(true);

async function load(): Promise<void> {
  loading.value = true;
  try {
    const result = await api.notifications();
    items.value = result.items;
    unread.value = result.unread_count;
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

async function openItem(item: NotificationItem): Promise<void> {
  if (!item.read) {
    try {
      await api.markNotificationRead(item.id);
      item.read = true;
      unread.value = Math.max(unread.value - 1, 0);
    } catch {
      /* 标记失败不阻塞跳转 */
    }
  }
  if (item.order_no) {
    await router.push({ name: "order-detail", params: { orderNo: item.order_no } });
  }
}

async function readAll(): Promise<void> {
  try {
    await api.markAllNotificationsRead();
    items.value = items.value.map((item) => ({ ...item, read: true }));
    unread.value = 0;
    showSuccessToast("已全部标记为已读");
  } catch (error) {
    showToast(error instanceof Error ? error.message : "操作失败");
  }
}
</script>

<template>
  <div class="page">
    <header class="head">
      <div class="row">
        <h1>消息</h1>
        <van-button v-if="unread > 0" size="small" plain round @click="readAll">
          全部已读
        </van-button>
      </div>
      <p class="muted">{{ unread > 0 ? `${unread} 条未读` : "暂无未读消息" }}</p>
    </header>

    <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>

    <van-empty v-else-if="items.length === 0" description="还没有消息" />

    <div v-else class="stack">
      <article
        v-for="item in items"
        :key="item.id"
        class="notice card"
        :class="{ 'notice--unread': !item.read }"
        @click="openItem(item)"
      >
        <div class="row">
          <strong>{{ item.title }}</strong>
          <span class="muted">{{ formatTime(item.created_at) }}</span>
        </div>
        <p class="notice__body">{{ item.body }}</p>
        <span v-if="!item.read" class="dot" />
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
  margin: 0;
  font-size: 26px;
}

.notice {
  position: relative;
  cursor: pointer;
}

.notice--unread {
  border-left: 3px solid var(--brand);
}

.notice__body {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--muted);
}

.dot {
  position: absolute;
  top: 14px;
  right: 14px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--accent);
}
</style>
