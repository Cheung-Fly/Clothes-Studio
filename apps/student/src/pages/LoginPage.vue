<script setup lang="ts">
import { ref } from "vue";
import { showToast } from "vant";
import { useRoute, useRouter } from "vue-router";

import { useAuthStore } from "@/stores/auth";

const account = ref("20230001");
const password = ref("Passw0rd!");
const loading = ref(false);

const auth = useAuthStore();
const router = useRouter();
const route = useRoute();

async function submit(): Promise<void> {
  if (!account.value.trim() || !password.value) {
    showToast("请输入账号和密码");
    return;
  }
  loading.value = true;
  try {
    await auth.login(account.value.trim(), password.value);
    const redirect = typeof route.query.redirect === "string" ? route.query.redirect : "/";
    await router.replace(redirect);
  } catch (error) {
    showToast(error instanceof Error ? error.message : "登录失败");
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="login">
    <div class="login__glow" />
    <header class="login__brand">
      <div class="mark">洗</div>
      <h1>校园洗衣</h1>
      <p>线上下单 · 定时段上门取送</p>
    </header>

    <section class="login__card card">
      <div class="field">
        <label>学号 / 手机号</label>
        <van-field v-model="account" placeholder="请输入学号或手机号" clearable />
      </div>
      <div class="field">
        <label>密码</label>
        <van-field v-model="password" type="password" placeholder="请输入密码" />
      </div>
      <van-button
        block
        round
        type="primary"
        :loading="loading"
        class="login__submit"
        @click="submit"
      >
        登录
      </van-button>
      <p class="login__hint">演示账号 20230001 / Passw0rd!</p>
    </section>
  </div>
</template>

<style scoped>
.login {
  position: relative;
  min-height: 100vh;
  padding: 56px 24px 32px;
  background: linear-gradient(180deg, #0f766e 0%, #0b5d57 38%, #f5f8f8 38.1%);
  overflow: hidden;
}

.login__glow {
  position: absolute;
  top: -120px;
  right: -80px;
  width: 260px;
  height: 260px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(245, 158, 11, 0.35), transparent 65%);
}

.login__brand {
  position: relative;
  color: #fff;
  text-align: center;
}

.login__brand h1 {
  margin: 16px 0 6px;
  font-size: 26px;
  letter-spacing: 0.08em;
}

.login__brand p {
  margin: 0;
  font-size: 13px;
  opacity: 0.75;
}

.mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.25);
  font-size: 26px;
  font-weight: 700;
}

.login__card {
  position: relative;
  margin-top: 44px;
  padding: 24px 20px 20px;
}

.field {
  margin-bottom: 18px;
}

.field label {
  display: block;
  margin-bottom: 8px;
  font-size: 13px;
  color: var(--muted);
}

.field :deep(.van-field) {
  padding: 12px 14px;
  border-radius: 12px;
  background: #f3f7f7;
}

.login__submit {
  margin-top: 8px;
  height: 46px;
  font-size: 16px;
  font-weight: 600;
}

.login__hint {
  margin: 14px 0 0;
  text-align: center;
  font-size: 12px;
  color: var(--muted);
}
</style>
