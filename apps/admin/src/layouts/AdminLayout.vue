<script setup lang="ts">
import {
  Box,
  Brush,
  ChatDotRound,
  Clock,
  DataLine,
  Goods,
  List,
  Money,
  Shop,
  Stamp,
  Ticket,
} from "@element-plus/icons-vue";
import { ElMessage } from "element-plus";
import { useRoute, useRouter } from "vue-router";

import { useAuthStore } from "@/stores/auth";

const auth = useAuthStore();
const router = useRouter();
const route = useRoute();

const isStaff = auth.me?.role === "STAFF";
const isAdmin = auth.me?.role === "ADMIN";
const isMerchant = auth.me?.role === "MERCHANT";

function logout(): void {
  auth.logout();
  ElMessage.success("已退出");
  void router.replace({ name: "login" });
}
</script>

<template>
  <el-container class="shell">
    <el-aside width="220px" class="aside">
      <div class="brand">
        <span class="brand__mark">洗</span>
        <div>
          <strong>校园洗衣</strong>
          <small>{{ isMerchant ? "商家工作台" : "管理后台" }}</small>
        </div>
      </div>

      <el-menu :default-active="String(route.name ?? 'orders')" router class="menu">
        <template v-if="isMerchant">
          <el-menu-item index="tidy-work" :route="{ name: 'tidy-work' }">
            <el-icon><Brush /></el-icon>
            <span>内务接单</span>
          </el-menu-item>
        </template>
        <template v-if="isStaff">
          <el-menu-item index="orders" :route="{ name: 'orders' }">
            <el-icon><List /></el-icon>
            <span>订单管理</span>
          </el-menu-item>
          <el-menu-item index="batches" :route="{ name: 'batches' }">
            <el-icon><Box /></el-icon>
            <span>取件批次</span>
          </el-menu-item>
          <el-menu-item index="reviews" :route="{ name: 'reviews' }">
            <el-icon><ChatDotRound /></el-icon>
            <span>评价管理</span>
          </el-menu-item>
        </template>
        <template v-if="isAdmin">
          <el-menu-item index="config-stores" :route="{ name: 'config-stores' }">
            <el-icon><Shop /></el-icon>
            <span>网点配置</span>
          </el-menu-item>
          <el-menu-item index="config-services" :route="{ name: 'config-services' }">
            <el-icon><Goods /></el-icon>
            <span>服务配置</span>
          </el-menu-item>
          <el-menu-item index="config-slots" :route="{ name: 'config-slots' }">
            <el-icon><Clock /></el-icon>
            <span>时段配置</span>
          </el-menu-item>
          <el-menu-item index="coupons" :route="{ name: 'coupons' }">
            <el-icon><Ticket /></el-icon>
            <span>优惠券</span>
          </el-menu-item>
          <el-menu-item index="reports" :route="{ name: 'reports' }">
            <el-icon><DataLine /></el-icon>
            <span>经营报表</span>
          </el-menu-item>
          <el-menu-item index="refunds" :route="{ name: 'refunds' }">
            <el-icon><Money /></el-icon>
            <span>退款管理</span>
          </el-menu-item>
          <el-menu-item index="merchants" :route="{ name: 'merchants' }">
            <el-icon><Stamp /></el-icon>
            <span>商家审核</span>
          </el-menu-item>
        </template>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="header">
        <div class="header__title">{{ route.meta.title ?? "" }}</div>
        <div class="header__user">
          <span>{{ auth.me?.display_name }}</span>
          <el-button link type="primary" @click="logout">退出</el-button>
        </div>
      </el-header>
      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.shell {
  min-height: 100vh;
}

.aside {
  background: linear-gradient(180deg, #0f766e, #0b5d57);
  color: #fff;
  padding: 20px 12px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 8px 20px;
}

.brand__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.16);
  font-weight: 700;
}

.brand strong {
  display: block;
  font-size: 15px;
}

.brand small {
  font-size: 12px;
  opacity: 0.7;
}

.menu {
  border-right: none;
  background: transparent;
  --el-menu-text-color: rgba(255, 255, 255, 0.78);
  --el-menu-hover-bg-color: rgba(255, 255, 255, 0.12);
  --el-menu-active-color: #fff;
}

.menu :deep(.el-menu-item.is-active) {
  background: rgba(255, 255, 255, 0.16);
  border-radius: 10px;
}

.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: #fff;
  border-bottom: 1px solid #e6ecec;
}

.header__title {
  font-size: 16px;
  font-weight: 600;
}

.header__user {
  display: flex;
  align-items: center;
  gap: 12px;
  color: #6b7f7f;
  font-size: 13px;
}

.main {
  padding: 24px;
}
</style>
