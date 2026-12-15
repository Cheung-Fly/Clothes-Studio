<script setup lang="ts">
import { onMounted, ref } from "vue";
import { showConfirmDialog, showSuccessToast, showToast } from "vant";
import { useRouter } from "vue-router";

import { api } from "@/api/client";
import type { MerchantApply, MerchantService } from "@/api/types";
import { yuan } from "@/lib/format";

const router = useRouter();
const merchant = ref<MerchantApply | null>(null);
const services = ref<MerchantService[]>([]);
const loading = ref(true);
const name = ref("");
const price = ref("30");
const description = ref("");
const creating = ref(false);

async function load(): Promise<void> {
  loading.value = true;
  try {
    merchant.value = await api.myMerchant();
    services.value = merchant.value.status === "APPROVED" ? await api.ownServices() : [];
  } catch (error) {
    showToast(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

async function create(): Promise<void> {
  const value = Math.round(Number(price.value) * 100);
  if (!name.value.trim()) {
    showToast("请填写套餐名称");
    return;
  }
  if (!Number.isFinite(value) || value <= 0) {
    showToast("请填写有效价格");
    return;
  }
  creating.value = true;
  try {
    await api.createService({
      name: name.value.trim(),
      description: description.value.trim() || null,
      price_cents: value,
    });
    name.value = "";
    description.value = "";
    showSuccessToast("套餐已上架");
    services.value = await api.ownServices();
  } catch (error) {
    showToast(error instanceof Error ? error.message : "保存失败");
  } finally {
    creating.value = false;
  }
}

async function toggle(service: MerchantService): Promise<void> {
  const next = service.status === "ACTIVE" ? "INACTIVE" : "ACTIVE";
  try {
    await showConfirmDialog({
      title: next === "ACTIVE" ? "重新上架" : "下架套餐",
      message: next === "ACTIVE" ? "重新上架后学生可以选购。" : "下架后新订单不会再显示该套餐。",
    });
  } catch {
    return;
  }
  try {
    await api.updateService(service.id, { status: next });
    services.value = await api.ownServices();
  } catch (error) {
    showToast(error instanceof Error ? error.message : "操作失败");
  }
}

function apply(): void {
  void router.push({ name: "merchant-apply" });
}
</script>

<template>
  <div class="page page--with-bar">
    <van-nav-bar title="我的店铺" left-arrow @click-left="router.back()" />

    <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>

    <template v-else-if="merchant">
      <div class="card">
        <div class="row">
          <strong>{{ merchant.business_name }}</strong>
          <van-tag :type="merchant.status === 'APPROVED' ? 'success' : 'warning'">
            {{
              merchant.status === "APPROVED"
                ? "已认证"
                : merchant.status === "PENDING"
                  ? "审核中"
                  : "已驳回"
            }}
          </van-tag>
        </div>
        <p class="muted">{{ merchant.description ?? "提供宿舍内务整理服务" }}</p>
        <p v-if="merchant.review_note" class="muted">审核意见：{{ merchant.review_note }}</p>
        <p class="muted">同一个账号既是学生，也是商家；可随时发布需求或接单。</p>
      </div>

      <template v-if="merchant.status === 'APPROVED'">
        <div class="section-title">服务套餐</div>
        <van-empty v-if="services.length === 0" description="还没有套餐，创建一个吧" />
        <div v-else class="stack">
          <article v-for="service in services" :key="service.id" class="card service">
            <div class="row">
              <strong>{{ service.name }}</strong>
              <span class="price">{{ yuan(service.price_cents) }}</span>
            </div>
            <p v-if="service.description" class="muted">{{ service.description }}</p>
            <div class="row">
              <van-tag :type="service.status === 'ACTIVE' ? 'success' : 'default'">
                {{ service.status === "ACTIVE" ? "上架中" : "已下架" }}
              </van-tag>
              <van-button size="small" plain type="primary" @click="toggle(service)">
                {{ service.status === "ACTIVE" ? "下架" : "重新上架" }}
              </van-button>
            </div>
          </article>
        </div>

        <div class="section-title">新建套餐</div>
        <div class="card stack">
          <van-field v-model="name" label="名称" maxlength="64" placeholder="例如：深度整理" />
          <van-field v-model="price" label="价格" type="number">
            <template #extra>元</template>
          </van-field>
          <van-field
            v-model="description"
            label="说明"
            type="textarea"
            rows="2"
            maxlength="500"
          />
        </div>
        <van-button block round type="primary" :loading="creating" class="submit" @click="create">
          上架套餐
        </van-button>
      </template>

      <template v-else>
        <div class="section-title">商家资质</div>
        <div class="card">
          <p class="muted">审核通过后可以在这里管理套餐；期间你仍可正常发布需求与接单。</p>
          <van-button block round type="primary" @click="apply">查看 / 修改入驻资料</van-button>
        </div>
      </template>
    </template>

    <van-empty v-else description="还没有提交商家入驻申请">
      <van-button round type="primary" @click="apply">去申请成为商家</van-button>
    </van-empty>
  </div>
</template>

<style scoped>
.row {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  align-items: center;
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
  font-size: 12px;
}

.submit {
  margin-top: 16px;
}
</style>
