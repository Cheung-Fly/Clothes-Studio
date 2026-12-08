<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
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
const uploading = ref(false);
const fileInput = ref<HTMLInputElement | null>(null);
const photoUrl = ref<string | null>(null);
const reviewOpen = ref(false);
const rating = ref(5);
const reviewContent = ref("");
const selectedTags = ref<string[]>([]);
const submittingReview = ref(false);

const TAG_OPTIONS = ["准时", "干净", "态度好", "包装完好"];

const canReview = computed(
  () => order.value !== null && order.value.status === "COMPLETED" && !order.value.reviewed,
);

const needsPickup = computed(
  () =>
    order.value !== null &&
    (order.value.delivery_mode === "DOOR_BOTH" ||
      order.value.delivery_mode === "DOOR_PICKUP"),
);

const canMarkDoor = computed(
  () =>
    needsPickup.value &&
    order.value !== null &&
    (order.value.status === "PAID" || order.value.status === "ACCEPTED") &&
    !order.value.door_photo,
);

async function load(): Promise<void> {
  try {
    order.value = await api.order(orderNo);
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

async function loadPhotoPreview(): Promise<void> {
  if (!order.value?.door_photo) {
    return;
  }
  try {
    photoUrl.value = URL.createObjectURL(await api.doorPhotoBlob(orderNo));
  } catch {
    /* 预览失败不阻塞页面 */
  }
}

onMounted(async () => {
  await load();
  await loadPhotoPreview();
});

function pickPhoto(): void {
  fileInput.value?.click();
}

async function onFileChange(event: Event): Promise<void> {
  const target = event.target as HTMLInputElement;
  const file = target.files?.[0];
  target.value = "";
  if (!file || !order.value) {
    return;
  }
  uploading.value = true;
  try {
    order.value = await api.uploadDoorPhoto(orderNo, file);
    await loadPhotoPreview();
    showSuccessToast("已标记放门口");
  } catch (error) {
    showToast(error instanceof Error ? error.message : "上传失败");
  } finally {
    uploading.value = false;
  }
}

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

function toggleTag(tag: string): void {
  if (selectedTags.value.includes(tag)) {
    selectedTags.value = selectedTags.value.filter((item) => item !== tag);
  } else {
    selectedTags.value = [...selectedTags.value, tag];
  }
}

async function submitReview(): Promise<void> {
  if (rating.value < 1) {
    showToast("请先选择评分");
    return;
  }
  submittingReview.value = true;
  try {
    await api.createReview(orderNo, {
      rating: rating.value,
      tags: selectedTags.value,
      content: reviewContent.value.trim() || null,
    });
    if (order.value) {
      order.value.reviewed = true;
    }
    reviewOpen.value = false;
    showSuccessToast("评价成功");
  } catch (error) {
    showToast(error instanceof Error ? error.message : "评价失败");
  } finally {
    submittingReview.value = false;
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

      <template v-if="needsPickup && (canMarkDoor || order.door_photo)">
        <div class="section-title">门口取件</div>
        <div class="card door">
          <template v-if="canMarkDoor">
            <p class="door__tip">
              把桶放到寝室门口后拍张照，取件员凭照片直接取走，不用敲门。
            </p>
            <input
              ref="fileInput"
              class="door__input"
              type="file"
              accept="image/*"
              capture="environment"
              @change="onFileChange"
            />
            <van-button block round type="primary" :loading="uploading" @click="pickPhoto">
              拍照标记放门口
            </van-button>
          </template>
          <template v-else>
            <div class="row">
              <strong>已标记放门口</strong>
              <van-tag type="success">已拍照</van-tag>
            </div>
            <p class="muted">
              {{ order.door_marked_at ? formatTime(order.door_marked_at) : "" }}
            </p>
            <img v-if="photoUrl" :src="photoUrl" class="door__img" alt="门口照片" />
          </template>
        </div>
      </template>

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
        <div v-if="order.discount_cents > 0" class="line">
          <span>优惠</span>
          <strong class="discount">-{{ yuan(order.discount_cents) }}</strong>
        </div>
        <div class="line line--total">
          <span>合计</span>
          <strong>{{ yuan(order.total_cents) }}</strong>
        </div>
      </div>

      <template v-if="canReview">
        <div class="section-title">评价</div>
        <div class="card review">
          <p class="review__tip">洗得怎么样？给网点一个评价吧。</p>
          <van-button block round type="primary" @click="reviewOpen = true">去评价</van-button>
        </div>
      </template>
      <p v-else-if="order.reviewed" class="reviewed-hint">已评价，感谢你的反馈</p>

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

    <van-popup v-model:show="reviewOpen" position="bottom" round>
      <div class="review-sheet">
        <h3>评价订单</h3>
        <van-rate v-model="rating" :size="30" />
        <div class="review-tags">
          <button
            v-for="tag in TAG_OPTIONS"
            :key="tag"
            type="button"
            class="review-tag"
            :class="{ 'review-tag--active': selectedTags.includes(tag) }"
            @click="toggleTag(tag)"
          >
            {{ tag }}
          </button>
        </div>
        <van-field
          v-model="reviewContent"
          type="textarea"
          rows="3"
          maxlength="500"
          placeholder="说说这次服务（选填）"
        />
        <van-button
          block
          round
          type="primary"
          :loading="submittingReview"
          class="review-submit"
          @click="submitReview"
        >
          提交评价
        </van-button>
      </div>
    </van-popup>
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

.discount {
  color: var(--van-danger-color);
}

.actions {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 24px;
}

.door__tip {
  margin: 0 0 14px;
  font-size: 13px;
  line-height: 1.6;
  color: var(--muted);
}

.door__input {
  display: none;
}

.door__img {
  width: 100%;
  max-height: 280px;
  object-fit: cover;
  border-radius: 12px;
  margin-top: 10px;
}

.review__tip {
  margin: 0 0 14px;
  font-size: 13px;
  color: var(--muted);
}

.reviewed-hint {
  margin: 20px 4px;
  font-size: 13px;
  color: var(--muted);
  text-align: center;
}

.review-sheet {
  padding: 24px 20px calc(24px + env(safe-area-inset-bottom));
}

.review-sheet h3 {
  margin: 0 0 16px;
  font-size: 18px;
}

.review-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 16px 0;
}

.review-tag {
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: #fff;
  font-size: 13px;
  color: var(--muted);
}

.review-tag--active {
  border-color: var(--brand);
  background: var(--brand-soft);
  color: var(--brand);
}

.review-submit {
  margin-top: 20px;
}
</style>
