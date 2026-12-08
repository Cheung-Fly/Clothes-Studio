<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { showToast } from "vant";
import { useRoute, useRouter } from "vue-router";

import { api } from "@/api/client";
import type { DeliveryMode, Quote, Slot, StoreDetail } from "@/api/types";
import { yuan } from "@/lib/format";

const route = useRoute();
const router = useRouter();
const storeId = Number(route.params.id);

const store = ref<StoreDetail | null>(null);
const slots = ref<Slot[]>([]);
const quantities = ref<Record<number, number>>({});
const mode = ref<DeliveryMode>("DOOR_BOTH");
const selectedSlot = ref<number | null>(null);
const remark = ref("");
const loading = ref(true);
const submitting = ref(false);
const couponCode = ref("");
const couponPreview = ref<Quote | null>(null);
const applying = ref(false);

function today(): string {
  const now = new Date();
  const pad = (value: number): string => String(value).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

onMounted(async () => {
  try {
    store.value = await api.store(storeId);
    const map: Record<number, number> = {};
    for (const service of store.value.services) {
      map[service.id] = 0;
    }
    quantities.value = map;
    slots.value = await api.slots(storeId, today(), "PICKUP");
    const first = slots.value.find((slot) => slot.remaining > 0);
    selectedSlot.value = first ? first.id : null;
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
});

const needsPickup = computed(
  () => mode.value === "DOOR_BOTH" || mode.value === "DOOR_PICKUP",
);

const items = computed(() =>
  (store.value?.services ?? [])
    .map((service) => ({ service_id: service.id, quantity: quantities.value[service.id] ?? 0 }))
    .filter((item) => item.quantity > 0),
);

const subtotal = computed(() =>
  (store.value?.services ?? []).reduce(
    (sum, service) => sum + service.price_cents * (quantities.value[service.id] ?? 0),
    0,
  ),
);

const deliveryFee = computed(() => {
  if (!store.value) {
    return 0;
  }
  switch (mode.value) {
    case "DOOR_BOTH":
      return store.value.pickup_fee_cents + store.value.return_fee_cents;
    case "DOOR_PICKUP":
      return store.value.pickup_fee_cents;
    case "DOOR_RETURN":
      return store.value.return_fee_cents;
    default:
      return 0;
  }
});

const total = computed(() =>
  couponPreview.value ? couponPreview.value.total_cents : subtotal.value + deliveryFee.value,
);

watch([mode, subtotal], () => {
  couponPreview.value = null;
});

async function applyCoupon(): Promise<void> {
  const code = couponCode.value.trim();
  if (!code) {
    showToast("请输入优惠码");
    return;
  }
  if (items.value.length === 0) {
    showToast("请先选择服务");
    return;
  }
  applying.value = true;
  try {
    const quote = await api.quote({
      store_id: storeId,
      delivery_mode: mode.value,
      items: items.value,
      coupon_code: code,
    });
    couponPreview.value = quote;
    couponCode.value = quote.coupon_code ?? code;
    showToast(`已优惠 ${yuan(quote.discount_cents)}`);
  } catch (error) {
    couponPreview.value = null;
    showToast(error instanceof Error ? error.message : "优惠券不可用");
  } finally {
    applying.value = false;
  }
}

const modeOptions = computed(() => {
  const pickup = store.value?.pickup_fee_cents ?? 0;
  const dropoff = store.value?.return_fee_cents ?? 0;
  return [
    { value: "DOOR_BOTH" as DeliveryMode, label: "上门取 · 上门送", fee: pickup + dropoff },
    { value: "DOOR_PICKUP" as DeliveryMode, label: "上门取 · 到店取", fee: pickup },
    { value: "DOOR_RETURN" as DeliveryMode, label: "自送 · 上门送", fee: dropoff },
    { value: "SELF" as DeliveryMode, label: "自送自取", fee: 0 },
  ];
});

async function submit(): Promise<void> {
  if (!store.value) {
    return;
  }
  if (items.value.length === 0) {
    showToast("请至少选择一项服务");
    return;
  }
  if (needsPickup.value && selectedSlot.value === null) {
    showToast("请选择取衣时段");
    return;
  }

  submitting.value = true;
  try {
    const quote = await api.quote({
      store_id: store.value.id,
      delivery_mode: mode.value,
      items: items.value,
      coupon_code: couponPreview.value?.coupon_code ?? null,
    });
    const order = await api.createOrder(
      {
        store_id: store.value.id,
        delivery_mode: mode.value,
        items: items.value,
        pickup_slot_id: needsPickup.value ? selectedSlot.value : null,
        return_slot_id: null,
        remark: remark.value.trim() || null,
        quote_token: quote.quote_token,
        coupon_code: quote.coupon_code,
      },
      crypto.randomUUID(),
    );
    await router.replace({ name: "order-detail", params: { orderNo: order.order_no } });
  } catch (error) {
    showToast(error instanceof Error ? error.message : "下单失败");
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="page page--with-bar">
    <van-nav-bar title="选择服务" left-arrow @click-left="router.back()" />

    <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>

    <template v-else-if="store">
      <header class="shop">
        <h1>{{ store.name }}</h1>
        <p class="muted">{{ store.address }}</p>
      </header>

      <div class="section-title">洗衣服务</div>
      <div class="card stack">
        <div v-for="service in store.services" :key="service.id" class="service">
          <div class="service__info">
            <strong>{{ service.name }}</strong>
            <span class="muted">
              {{ yuan(service.price_cents) }} /
              {{ service.unit_type === "PIECE" ? "件" : service.unit_type === "BUCKET" ? "桶" : "袋" }}
            </span>
          </div>
          <van-stepper v-model="quantities[service.id]" :min="0" :max="20" integer />
        </div>
      </div>

      <div class="section-title">取送方式</div>
      <div class="card modes">
        <button
          v-for="option in modeOptions"
          :key="option.value"
          type="button"
          class="mode"
          :class="{ 'mode--active': mode === option.value }"
          @click="mode = option.value"
        >
          <span>{{ option.label }}</span>
          <em>{{ option.fee === 0 ? "免配送费" : `+${yuan(option.fee)}` }}</em>
        </button>
      </div>

      <template v-if="needsPickup">
        <div class="section-title">取衣时段</div>
        <div class="slots">
          <button
            v-for="slot in slots"
            :key="slot.id"
            type="button"
            class="slot"
            :class="{
              'slot--active': selectedSlot === slot.id,
              'slot--disabled': slot.remaining === 0,
            }"
            :disabled="slot.remaining === 0"
            @click="selectedSlot = slot.id"
          >
            <strong>{{ slot.start_time }}</strong>
            <span>{{ slot.remaining > 0 ? `余 ${slot.remaining}` : "已满" }}</span>
          </button>
          <p v-if="slots.length === 0" class="muted">今天暂无可约时段</p>
        </div>
      </template>

      <div class="section-title">备注</div>
      <div class="card">
        <van-field
          v-model="remark"
          type="textarea"
          rows="2"
          maxlength="200"
          placeholder="例如：有污渍需预处理 / 无电梯"
        />
      </div>

      <div class="section-title">优惠券</div>
      <div class="card coupon">
        <div class="coupon__row">
          <van-field v-model="couponCode" placeholder="输入优惠码" />
          <van-button size="small" type="primary" plain :loading="applying" @click="applyCoupon">
            使用
          </van-button>
        </div>
        <p v-if="couponPreview" class="coupon__ok">
          已优惠 {{ yuan(couponPreview.discount_cents) }}
        </p>
      </div>
    </template>

    <div class="bottom-bar">
      <div class="bottom-bar__total">
        合计
        <strong>{{ yuan(total) }}</strong>
      </div>
      <van-button round type="primary" :loading="submitting" @click="submit">
        提交订单
      </van-button>
    </div>
  </div>
</template>

<style scoped>
.shop {
  padding: 20px 4px 4px;
}

.shop h1 {
  margin: 0 0 6px;
  font-size: 22px;
}

.service {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.service + .service {
  padding-top: 14px;
  border-top: 1px dashed var(--line);
}

.service__info {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.modes {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}

.mode {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 12px;
  border-radius: 12px;
  border: 1px solid var(--line);
  background: #fbfdfd;
  color: var(--ink);
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

.mode em {
  font-style: normal;
  font-size: 12px;
  color: var(--muted);
}

.mode--active {
  border-color: var(--brand);
  background: var(--brand-soft);
}

.mode--active em {
  color: var(--brand);
}

.slots {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
}

.coupon__row {
  display: flex;
  gap: 10px;
  align-items: center;
}

.coupon__row :deep(.van-field) {
  flex: 1;
  padding: 10px 12px;
  border-radius: 10px;
  background: #f3f7f7;
}

.coupon__ok {
  margin: 10px 0 0;
  font-size: 13px;
  color: var(--brand);
}

.slot {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 6px;
  border-radius: 12px;
  border: 1px solid var(--line);
  background: #fff;
  color: var(--ink);
  cursor: pointer;
}

.slot strong {
  font-size: 14px;
}

.slot span {
  font-size: 11px;
  color: var(--muted);
}

.slot--active {
  border-color: var(--brand);
  background: var(--brand-soft);
}

.slot--active span {
  color: var(--brand);
}

.slot--disabled {
  opacity: 0.45;
  cursor: not-allowed;
}
</style>
