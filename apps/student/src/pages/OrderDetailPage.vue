<script setup lang="ts">
import { onMounted, ref } from "vue";
import { showConfirmDialog, showSuccessToast, showToast } from "vant";
import { useRoute, useRouter } from "vue-router";

import { api } from "@/api/client";
import type { Order } from "@/api/types";
import {
  deliveryLabel,
  formatTime,
  statusLabel,
  STATUS_TONE,
  yuan,
} from "@/lib/format";

const route = useRoute();
const router = useRouter();
const orderNo = String(route.params.orderNo);

const order = ref<Order | null>(null);
const loading = ref(true);
const acting = ref(false);

async function load(): Promise<void> {
  try {
    order.value = await api.order(orderNo);
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

async function pay(): Promise<void> {
  acting.value = true;
  try {
    order.value = await api.pay(orderNo);
    showSuccessToast("支付成功");
  } catch (error) {
    showToast(error instanceof Error ? error.message : "支付失败");
  } finally {
    acting.value = false;
  }
}

async function cancel(): Promise<void> {
  try {
    await showConfirmDialog({ title: "取消订单", message: "确认取消这笔订单吗？" });
  } catch {
    return;
  }
  acting.value = true;
  try {
    order.value = await api.cancel(orderNo);
    showSuccessToast("已取消");
  } catch (error) {
    showToast(error instanceof Error ? error.message : "取消失败");
  } finally {
    acting.value = false;
  }
}
</script>

<template>
  <div class="page">
    <van-nav-bar title="订单详情" left-arrow @click-left="router.back()" />

    <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>

    <template v-else-if="order">
      <section class="hero" :class="`hero--${STATUS_TONE[order.status] ?? 'default'}`">
        <p class="hero__label">当前状态</p>
        <h1>{{ statusLabel(order.status) }}</h1>
        <p class="hero__no">{{ order.order_no }}</p>
      </section>

      <div class="section-title">订单信息</div>
      <div class="card stack">
        <div class="line">
          <span>取送方式</span>
          <strong>{{ deliveryLabel(order.delivery_mode) }}</strong>
        </div>
        <div class="line">
          <span>下单时间</span>
          <strong>{{ formatTime(order.created_at) }}</strong>
        </div>
        <div class="line">
          <span>支付状态</span>
          <strong>{{ order.pay_status === "PAID" ? "已支付" : "未支付" }}</strong>
        </div>
        <div v-if="order.remark" class="line">
          <span>备注</span>
          <strong>{{ order.remark }}</strong>
        </div>
      </div>

      <div class="section-title">金额</div>
      <div class="card stack">
        <div class="line">
          <span>服务小计</span>
          <strong>{{ yuan(order.subtotal_cents) }}</strong>
        </div>
        <div class="line">
          <span>配送费</span>
          <strong>{{ yuan(order.delivery_fee_cents) }}</strong>
        </div>
        <div class="line line--total">
          <span>合计</span>
          <strong>{{ yuan(order.total_cents) }}</strong>
        </div>
      </div>

      <div class="actions">
        <van-button
          v-if="order.status === 'CREATED'"
          block
          round
          type="primary"
          :loading="acting"
          @click="pay"
        >
          去支付
        </van-button>
        <van-button
          v-if="order.status === 'CREATED' || order.status === 'PAID'"
          block
          round
          plain
          :loading="acting"
          @click="cancel"
        >
          取消订单
        </van-button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.hero {
  margin: 20px 0 4px;
  padding: 24px;
  border-radius: 20px;
  color: #fff;
  background: linear-gradient(135deg, #0f766e, #0b5d57);
}

.hero--success {
  background: linear-gradient(135deg, #16a34a, #0f766e);
}

.hero--danger {
  background: linear-gradient(135deg, #dc2626, #b91c1c);
}

.hero--warning {
  background: linear-gradient(135deg, #f59e0b, #d97706);
}

.hero--default {
  background: linear-gradient(135deg, #64748b, #475569);
}

.hero__label {
  margin: 0 0 6px;
  font-size: 12px;
  opacity: 0.75;
  letter-spacing: 0.1em;
}

.hero h1 {
  margin: 0;
  font-size: 30px;
}

.hero__no {
  margin: 10px 0 0;
  font-size: 12px;
  opacity: 0.75;
  letter-spacing: 0.06em;
}

.line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  font-size: 13px;
  color: var(--muted);
}

.line strong {
  color: var(--ink);
  font-weight: 500;
  text-align: right;
}

.line--total {
  padding-top: 12px;
  border-top: 1px dashed var(--line);
  font-size: 15px;
}

.line--total strong {
  font-size: 22px;
  color: var(--brand);
}

.actions {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 24px;
}
</style>
