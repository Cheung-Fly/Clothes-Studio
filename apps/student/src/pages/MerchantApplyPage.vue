<script setup lang="ts">
import { onMounted, ref } from "vue";
import { showSuccessToast, showToast } from "vant";
import { useRouter } from "vue-router";

import { api, ApiError } from "@/api/client";
import type { MerchantApply } from "@/api/types";

const router = useRouter();
const merchant = ref<MerchantApply | null>(null);
const businessName = ref("");
const contactName = ref("");
const contactPhone = ref("");
const licenseNo = ref("");
const basePrice = ref("30");
const description = ref("");
const files = ref<{ file?: File }[]>([]);
const submitting = ref(false);
const loading = ref(true);

onMounted(async () => {
  try {
    merchant.value = await api.myMerchant();
    businessName.value = merchant.value.business_name;
    contactName.value = merchant.value.contact_name;
    contactPhone.value = merchant.value.contact_phone;
    licenseNo.value = merchant.value.license_no;
    basePrice.value = String(merchant.value.base_price_cents / 100);
    description.value = merchant.value.description ?? "";
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 404)) {
      showToast(error instanceof Error ? error.message : "加载失败");
    }
  } finally {
    loading.value = false;
  }
});

async function submit(): Promise<void> {
  if (!businessName.value.trim() || !contactName.value.trim() || !licenseNo.value.trim()) {
    showToast("请填写完整资质信息");
    return;
  }
  const file = files.value[0]?.file;
  if (!merchant.value && !file) {
    showToast("请上传营业执照或资质图片");
    return;
  }
  const form = new FormData();
  form.append("business_name", businessName.value.trim());
  form.append("contact_name", contactName.value.trim());
  form.append("contact_phone", contactPhone.value.trim());
  form.append("license_no", licenseNo.value.trim());
  form.append("base_price_cents", String(Math.round(Number(basePrice.value || 0) * 100)));
  if (description.value.trim()) {
    form.append("description", description.value.trim());
  }
  if (file) {
    form.append("license", file);
  }

  submitting.value = true;
  try {
    merchant.value = await api.applyMerchant(form);
    showSuccessToast("已提交，等待管理员审核");
  } catch (error) {
    showToast(error instanceof Error ? error.message : "提交失败");
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <div class="page">
    <van-nav-bar title="商家入驻" left-arrow @click-left="router.back()" />

    <van-loading v-if="loading" class="empty-wrap" vertical>加载中…</van-loading>

    <template v-else>
      <div v-if="merchant" class="card">
        <div class="row">
          <strong>{{ merchant.business_name }}</strong>
          <van-tag :type="merchant.status === 'APPROVED' ? 'success' : merchant.status === 'PENDING' ? 'warning' : 'danger'">
            {{ merchant.status === "APPROVED" ? "已认证" : merchant.status === "PENDING" ? "审核中" : "已驳回" }}
          </van-tag>
        </div>
        <p v-if="merchant.review_note" class="muted">审核意见：{{ merchant.review_note }}</p>
        <p v-if="merchant.status === 'APPROVED'" class="muted">
          已通过审核，可接单、被直接选择并管理套餐；同一个账号仍然可以正常发布需求。
        </p>
        <p v-else-if="merchant.status === 'PENDING'" class="muted">资质审核中，请耐心等待；期间仍可正常发布需求与接单。</p>
        <div v-if="merchant.status === 'APPROVED'" class="card-actions">
          <van-button block round type="primary" @click="router.push({ name: 'merchant-shop' })">
            管理我的服务套餐
          </van-button>
        </div>
      </div>

      <template v-if="!merchant || merchant.status === 'REJECTED'">
        <div class="section-title">资质信息</div>
        <div class="card stack">
          <van-field v-model="businessName" label="商家名称" maxlength="64" placeholder="例如：洁净家政" />
          <van-field v-model="contactName" label="联系人" maxlength="32" />
          <van-field v-model="contactPhone" label="联系电话" maxlength="32" />
          <van-field v-model="licenseNo" label="执照编号" maxlength="64" />
          <van-field v-model="basePrice" label="起步价" type="number">
            <template #extra>元</template>
          </van-field>
          <van-field
            v-model="description"
            label="服务介绍"
            type="textarea"
            rows="2"
            maxlength="500"
            placeholder="整理范围、工具、服务时段…"
          />
        </div>

        <div class="section-title">资质照片</div>
        <div class="card">
          <van-uploader v-model="files" :max-count="1" accept="image/*" />
          <p class="muted hint">支持 JPG / PNG / WebP，不超过 5MB；审核通过后才会展示给其他学生。</p>
        </div>

        <van-button block round type="primary" :loading="submitting" class="submit" @click="submit">
          {{ merchant ? "重新提交审核" : "提交入驻申请" }}
        </van-button>
      </template>
    </template>
  </div>
</template>

<style scoped>
.row {
  display: flex;
  justify-content: space-between;
  gap: 10px;
}

.hint {
  margin: 10px 0 0;
  font-size: 12px;
}

.submit {
  margin-top: 20px;
}

.card-actions {
  margin-top: 14px;
}
</style>
