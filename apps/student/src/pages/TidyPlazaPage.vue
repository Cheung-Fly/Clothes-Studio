<script setup lang="ts">
import { onMounted, ref, watch } from "vue";
import { showToast } from "vant";
import { useRouter } from "vue-router";

import { api } from "@/api/client";
import type { MerchantPublic, TidyTask, TidyTaskList } from "@/api/types";
import { useAuthStore } from "@/stores/auth";
import { formatTime, tidyStatusLabel, yuan } from "@/lib/format";

const auth = useAuthStore();
const router = useRouter();

const tab = ref("plaza");
const keyword = ref("");
const plaza = ref<TidyTask[]>([]);
const mine = ref<TidyTaskList>({ published: [], taken: [] });
const merchants = ref<MerchantPublic[]>([]);
const loading = ref(false);

async function loadPlaza(): Promise<void> {
  loading.value = true;
  try {
    plaza.value = await api.tidyPlaza({ q: keyword.value.trim() || undefined });
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

async function loadMine(): Promise<void> {
  try {
    mine.value = await api.tidyMine();
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  }
}

async function loadMerchants(): Promise<void> {
  try {
    merchants.value = await api.tidyMerchants();
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  }
}

function reload(): void {
  if (tab.value === "plaza") {
    void loadPlaza();
  } else if (tab.value === "mine") {
    void loadMine();
  } else {
    void loadMerchants();
  }
}

watch(tab, reload);
onMounted(reload);

function openTask(task: TidyTask): void {
  void router.push({ name: "tidy-detail", params: { taskNo: task.task_no } });
}

function publish(merchant?: MerchantPublic): void {
  void router.push({
    name: "tidy-publish",
    query: merchant
      ? { merchant: String(merchant.user_id), name: merchant.business_name }
      : {},
  });
}
</script>

<template>
  <div class="page page--tabbar">
    <header class="head">
      <div class="head__row">
        <div>
          <h1>校园内务</h1>
          <button class="campus" @click="router.push({ name: 'campus' })">
            {{ auth.me?.campus_name ?? "选择学校" }} ›
          </button>
        </div>
        <van-button
          v-if="auth.me?.merchant_status === 'APPROVED'"
          size="small"
          round
          plain
          type="primary"
          @click="router.push({ name: 'merchant-shop' })"
        >
          我的店铺
        </van-button>
        <van-button
          v-else
          size="small"
          round
          plain
          type="primary"
          @click="router.push({ name: 'merchant-apply' })"
        >
          商家入驻
        </van-button>
      </div>
    </header>

    <van-search v-if="tab === 'plaza'" v-model="keyword" placeholder="搜索整理需求" @search="loadPlaza" />

    <van-tabs v-model:active="tab" sticky>
      <van-tab title="接单广场" name="plaza">
        <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>
        <van-empty v-else-if="plaza.length === 0" description="暂时没有待接的需求" />
        <div v-else class="stack">
          <article v-for="task in plaza" :key="task.task_no" class="card task" @click="openTask(task)">
            <div class="task__row">
              <strong>{{ task.title }}</strong>
              <van-tag :type="'warning'">{{ tidyStatusLabel(task.status) }}</van-tag>
            </div>
            <p class="task__desc">{{ task.description }}</p>
            <p v-if="task.requirements" class="task__req">要求：{{ task.requirements }}</p>
            <div class="task__foot">
              <span class="amount">{{ yuan(task.amount_cents) }}</span>
              <span class="muted">
                {{ task.building_name ?? "校区" }} {{ task.room ?? "" }} · {{ task.publisher_name }}
              </span>
            </div>
          </article>
        </div>
      </van-tab>

      <van-tab title="我的内务" name="mine">
        <div class="section-title">我发布的</div>
        <van-empty v-if="mine.published.length === 0" description="还没有发布过需求" />
        <div v-else class="stack">
          <article v-for="task in mine.published" :key="task.task_no" class="card task" @click="openTask(task)">
            <div class="task__row">
              <strong>{{ task.title }}</strong>
              <van-tag>{{ tidyStatusLabel(task.status) }}</van-tag>
            </div>
            <div class="task__foot">
              <span class="amount">{{ yuan(task.amount_cents) }}</span>
              <span class="muted">{{ formatTime(task.created_at) }}</span>
            </div>
          </article>
        </div>

        <div class="section-title">我接的单</div>
        <van-empty v-if="mine.taken.length === 0" description="还没有接单" />
        <div v-else class="stack">
          <article v-for="task in mine.taken" :key="task.task_no" class="card task" @click="openTask(task)">
            <div class="task__row">
              <strong>{{ task.title }}</strong>
              <van-tag type="primary">{{ tidyStatusLabel(task.status) }}</van-tag>
            </div>
            <div class="task__foot">
              <span class="amount">{{ yuan(task.amount_cents) }}</span>
              <span class="muted">{{ formatTime(task.created_at) }}</span>
            </div>
          </article>
        </div>
      </van-tab>

      <van-tab title="认证商家" name="merchants">
        <van-empty v-if="merchants.length === 0" description="还没有认证商家" />
        <div v-else class="stack">
          <article v-for="merchant in merchants" :key="merchant.user_id" class="card merchant">
            <div class="task__row">
              <strong>{{ merchant.business_name }}</strong>
              <span class="amount">{{ yuan(merchant.base_price_cents) }} 起</span>
            </div>
            <p v-if="merchant.rating_avg" class="task__desc">
              评分 {{ merchant.rating_avg }} · {{ merchant.rating_count }} 单
            </p>
            <p class="task__desc">{{ merchant.description ?? "提供宿舍内务整理服务" }}</p>
            <div class="merchant__actions">
              <van-button size="small" plain type="primary" @click="router.push({ name: 'merchant-detail', params: { userId: merchant.user_id } })">
                看套餐
              </van-button>
              <van-button size="small" type="primary" @click="publish(merchant)">
                直接下单
              </van-button>
            </div>
          </article>
        </div>
      </van-tab>
    </van-tabs>

    <button class="fab" @click="publish()">＋</button>

    <van-tabbar route>
      <van-tabbar-item to="/" icon="shop-o">网点</van-tabbar-item>
      <van-tabbar-item to="/tidy" icon="brush-o">内务</van-tabbar-item>
      <van-tabbar-item to="/orders" icon="orders-o">订单</van-tabbar-item>
      <van-tabbar-item to="/messages" icon="chat-o">消息</van-tabbar-item>
    </van-tabbar>
  </div>
</template>

<style scoped>
.head__row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.campus {
  margin-top: 4px;
  border: none;
  background: none;
  padding: 0;
  color: var(--brand);
  font-size: 13px;
}

.task {
  cursor: pointer;
}

.task__row {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: baseline;
}

.task__desc {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--muted);
}

.task__req {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--muted);
}

.task__foot {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  margin-top: 12px;
  font-size: 12px;
}

.amount {
  color: var(--brand);
  font-weight: 700;
}

.merchant__actions {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}

.fab {
  position: fixed;
  right: 20px;
  bottom: 84px;
  width: 52px;
  height: 52px;
  border-radius: 50%;
  border: none;
  background: var(--brand);
  color: #fff;
  font-size: 26px;
  box-shadow: 0 10px 24px rgba(15, 118, 110, 0.3);
  z-index: 10;
}
</style>
