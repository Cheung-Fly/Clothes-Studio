<script setup lang="ts">
import { onMounted, ref } from "vue";
import { showSuccessToast, showToast } from "vant";
import { useRouter } from "vue-router";

import { api } from "@/api/client";
import type { Campus } from "@/api/types";
import { useAuthStore } from "@/stores/auth";

const router = useRouter();
const auth = useAuthStore();
const keyword = ref("");
const campuses = ref<Campus[]>([]);
const loading = ref(false);

async function search(): Promise<void> {
  loading.value = true;
  try {
    campuses.value = await api.campuses(keyword.value.trim() || undefined);
  } catch (error) {
    showToast(error instanceof Error ? error.message : "搜索失败");
  } finally {
    loading.value = false;
  }
}

onMounted(search);

async function choose(campus: Campus): Promise<void> {
  if (campus.id === auth.me?.campus_id) {
    router.back();
    return;
  }
  try {
    await api.switchCampus(campus.id);
    await auth.loadMe();
    showSuccessToast(`已切换到 ${campus.name}`);
    router.back();
  } catch (error) {
    showToast(error instanceof Error ? error.message : "切换失败");
  }
}
</script>

<template>
  <div class="page">
    <van-nav-bar title="选择学校" left-arrow @click-left="router.back()" />

    <van-search
      v-model="keyword"
      placeholder="搜索学校名称"
      show-action
      @search="search"
    >
      <template #action>
        <span class="search" @click="search">搜索</span>
      </template>
    </van-search>

    <van-loading v-if="loading" class="empty-wrap" vertical>搜索中…</van-loading>
    <van-empty v-else-if="campuses.length === 0" description="没有找到学校" />

    <div v-else class="stack">
      <button
        v-for="campus in campuses"
        :key="campus.id"
        class="card campus"
        @click="choose(campus)"
      >
        <div>
          <strong>{{ campus.name }}</strong>
          <p class="muted">{{ campus.code }}</p>
        </div>
        <van-tag v-if="campus.id === auth.me?.campus_id" type="success">当前</van-tag>
      </button>
    </div>

    <p class="muted tip">当前仅开放成都东软学院，更多学校陆续接入。</p>
  </div>
</template>

<style scoped>
.search {
  color: var(--brand);
  font-size: 14px;
}

.campus {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border: none;
  text-align: left;
  width: 100%;
}

.campus p {
  margin: 4px 0 0;
  font-size: 12px;
}

.tip {
  margin: 20px 4px;
  font-size: 12px;
  text-align: center;
}
</style>
