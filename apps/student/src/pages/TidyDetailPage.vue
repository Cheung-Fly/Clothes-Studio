<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import { showConfirmDialog, showSuccessToast, showToast } from "vant";
import { useRoute, useRouter } from "vue-router";

import { api } from "@/api/client";
import type { TidyMessage, TidyTask } from "@/api/types";
import { formatTime, tidyStatusLabel, yuan } from "@/lib/format";

const route = useRoute();
const router = useRouter();
const taskNo = String(route.params.taskNo);

const task = ref<TidyTask | null>(null);
const messages = ref<TidyMessage[]>([]);
const draft = ref("");
const loading = ref(true);
const acting = ref(false);
let timer: number | undefined;

async function load(): Promise<void> {
  try {
    task.value = await api.tidyTask(taskNo);
    if (task.value.can_chat) {
      messages.value = await api.tidyMessages(taskNo);
    }
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

async function poll(): Promise<void> {
  if (!task.value?.can_chat) {
    return;
  }
  try {
    const last = messages.value.at(-1)?.id;
    const rows = await api.tidyMessages(taskNo, last);
    if (rows.length > 0) {
      messages.value = [...messages.value, ...rows];
    }
  } catch {
    /* 轮询失败忽略 */
  }
}

onMounted(async () => {
  await load();
  timer = window.setInterval(poll, 5000);
});

onUnmounted(() => {
  if (timer) {
    window.clearInterval(timer);
  }
});

const canStart = computed(() => task.value?.is_taker && task.value.status === "ACCEPTED");
const canSubmit = computed(() => task.value?.is_taker && task.value.status === "IN_PROGRESS");
const canConfirm = computed(() => task.value?.is_publisher && task.value.status === "SUBMITTED");
const canCancel = computed(
  () => task.value?.is_publisher && ["PUBLISHED", "ACCEPTED"].includes(task.value.status),
);

async function accept(): Promise<void> {
  acting.value = true;
  try {
    task.value = await api.acceptTidyTask(taskNo);
    showSuccessToast("接单成功");
    await load();
  } catch (error) {
    showToast(error instanceof Error ? error.message : "接单失败");
  } finally {
    acting.value = false;
  }
}

async function act(action: "start" | "submit" | "confirm" | "cancel", tip: string): Promise<void> {
  try {
    await showConfirmDialog({ title: "确认操作", message: tip });
  } catch {
    return;
  }
  acting.value = true;
  try {
    task.value = await api.tidyAction(taskNo, action);
    showSuccessToast("已更新");
    if (task.value.can_chat && messages.value.length === 0) {
      messages.value = await api.tidyMessages(taskNo);
    }
  } catch (error) {
    showToast(error instanceof Error ? error.message : "操作失败");
  } finally {
    acting.value = false;
  }
}

async function send(): Promise<void> {
  const content = draft.value.trim();
  if (!content) {
    return;
  }
  try {
    const message = await api.sendTidyMessage(taskNo, content);
    messages.value = [...messages.value, message];
    draft.value = "";
  } catch (error) {
    showToast(error instanceof Error ? error.message : "发送失败");
  }
}

function isOwn(message: TidyMessage): boolean {
  if (!task.value) {
    return false;
  }
  const myId = task.value.is_publisher ? task.value.publisher_id : task.value.taker_user_id;
  return message.sender_id === myId;
}
</script>

<template>
  <div class="page">
    <van-nav-bar title="内务详情" left-arrow @click-left="router.back()" />

    <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>

    <template v-else-if="task">
      <div class="card">
        <div class="row">
          <h2>{{ task.title }}</h2>
          <van-tag type="primary">{{ tidyStatusLabel(task.status) }}</van-tag>
        </div>
        <p class="muted">
          {{ task.building_name ?? "校区" }} {{ task.room ?? "" }} · {{ task.publisher_name }} 发布
        </p>
        <p class="desc">{{ task.description }}</p>
        <p v-if="task.requirements" class="muted">要求：{{ task.requirements }}</p>
        <div class="amount">{{ yuan(task.amount_cents) }}</div>
        <p class="muted">
          接单人：{{ task.taker_name ?? "待接单" }}
          <span v-if="task.source === 'DIRECT'"> · 商家直选</span>
        </p>
        <p class="muted">发布：{{ formatTime(task.created_at) }}</p>
      </div>

      <div class="actions">
        <van-button
          v-if="task.can_accept"
          block
          round
          type="primary"
          :loading="acting"
          @click="accept"
        >
          接单
        </van-button>
        <van-button
          v-if="canStart"
          block
          round
          type="primary"
          :loading="acting"
          @click="act('start', '开始整理这单吗？')"
        >
          开始整理
        </van-button>
        <van-button
          v-if="canSubmit"
          block
          round
          type="primary"
          :loading="acting"
          @click="act('submit', '确认已整理完成并提交？')"
        >
          提交完成
        </van-button>
        <van-button
          v-if="canConfirm"
          block
          round
          type="success"
          :loading="acting"
          @click="act('confirm', '确认验收并完成订单？')"
        >
          确认完成
        </van-button>
        <van-button
          v-if="canCancel"
          block
          round
          plain
          type="danger"
          :loading="acting"
          @click="act('cancel', '取消后不可恢复，确认取消？')"
        >
          取消需求
        </van-button>
      </div>

      <template v-if="task.can_chat">
        <div class="section-title">沟通</div>
        <div class="card chat">
          <div class="chat__list">
            <p v-if="messages.length === 0" class="muted">还没有消息，打个招呼吧。</p>
            <div
              v-for="message in messages"
              :key="message.id"
              class="bubble"
              :class="{ 'bubble--own': isOwn(message) }"
            >
              <span class="bubble__name">{{ message.sender_name }}</span>
              <span>{{ message.content }}</span>
            </div>
          </div>
          <div class="chat__input">
            <van-field v-model="draft" placeholder="输入消息…" @keyup.enter="send" />
            <van-button size="small" type="primary" @click="send">发送</van-button>
          </div>
        </div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.row {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: flex-start;
}

.row h2 {
  margin: 0;
  font-size: 18px;
}

.desc {
  margin: 10px 0;
  font-size: 14px;
}

.amount {
  margin: 10px 0;
  font-size: 24px;
  font-weight: 700;
  color: var(--brand);
}

.actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 16px 0;
}

.chat__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 300px;
  overflow-y: auto;
}

.bubble {
  align-self: flex-start;
  max-width: 80%;
  padding: 8px 12px;
  border-radius: 12px;
  background: #f2f6f6;
  font-size: 13px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.bubble--own {
  align-self: flex-end;
  background: var(--brand-soft);
}

.bubble__name {
  font-size: 11px;
  color: var(--muted);
}

.chat__input {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-top: 10px;
}

.chat__input :deep(.van-field) {
  flex: 1;
  padding: 8px 10px;
  border-radius: 10px;
  background: #f3f7f7;
}
</style>
