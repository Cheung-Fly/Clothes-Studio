<script setup lang="ts">
import { ref } from "vue";
import { ElMessage } from "element-plus";
import { useRoute, useRouter } from "vue-router";

import { useAuthStore } from "@/stores/auth";

const account = ref("staff01");
const password = ref("Passw0rd!");
const loading = ref(false);

const auth = useAuthStore();
const router = useRouter();
const route = useRoute();

async function submit(): Promise<void> {
  if (!account.value.trim() || !password.value) {
    ElMessage.warning("请输入账号和密码");
    return;
  }
  loading.value = true;
  try {
    await auth.login(account.value.trim(), password.value);
    const fallback = auth.me?.role === "ADMIN" ? "/config/stores" : "/orders";
    const redirect = typeof route.query.redirect === "string" ? route.query.redirect : fallback;
    await router.replace(redirect);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "登录失败");
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="login">
    <div class="login__card">
      <div class="login__brand">
        <span class="mark">洗</span>
        <div>
          <h1>校园洗衣</h1>
          <p>网点管理后台</p>
        </div>
      </div>

      <el-form label-position="top" @submit.prevent="submit">
        <el-form-item label="员工账号">
          <el-input v-model="account" size="large" placeholder="请输入员工账号" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input
            v-model="password"
            size="large"
            type="password"
            show-password
            placeholder="请输入密码"
            @keyup.enter="submit"
          />
        </el-form-item>
        <el-button type="primary" size="large" :loading="loading" class="login__btn" @click="submit">
          登录
        </el-button>
      </el-form>

      <p class="login__hint">员工 staff01 / 管理员 admin，密码 Passw0rd!</p>
    </div>
  </div>
</template>

<style scoped>
.login {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  background:
    radial-gradient(circle at 20% 20%, rgba(15, 118, 110, 0.18), transparent 45%),
    radial-gradient(circle at 80% 80%, rgba(245, 158, 11, 0.12), transparent 45%), #f4f7f7;
}

.login__card {
  width: 380px;
  padding: 36px 32px 28px;
  background: #fff;
  border-radius: 20px;
  box-shadow: 0 20px 50px rgba(15, 118, 110, 0.12);
}

.login__brand {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 26px;
}

.mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  border-radius: 14px;
  background: #0f766e;
  color: #fff;
  font-size: 20px;
  font-weight: 700;
}

.login__brand h1 {
  margin: 0;
  font-size: 20px;
}

.login__brand p {
  margin: 2px 0 0;
  font-size: 12px;
  color: #6b7f7f;
}

.login__btn {
  width: 100%;
  margin-top: 6px;
  height: 42px;
}

.login__hint {
  margin: 18px 0 0;
  text-align: center;
  font-size: 12px;
  color: #9aa9a9;
}
</style>
