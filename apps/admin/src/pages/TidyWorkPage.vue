<script setup lang="ts">
import { onMounted, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";

import { api } from "@/api/client";
import type { MerchantService, TidyMessage, TidyTask } from "@/api/types";
import { formatTime, yuan } from "@/lib/format";

const TIDY_LABEL: Record<string, string> = {
  PUBLISHED: "待接单",
  ACCEPTED: "已接单",
  IN_PROGRESS: "整理中",
  SUBMITTED: "待确认",
  COMPLETED: "已完成",
  CANCELLED: "已取消",
};

const tab = ref("plaza");
const plaza = ref<TidyTask[]>([]);
const taken = ref<TidyTask[]>([]);
const loading = ref(false);
const chatVisible = ref(false);
const chatTask = ref<TidyTask | null>(null);
const messages = ref<TidyMessage[]>([]);
const draft = ref("");
const services = ref<MerchantService[]>([]);
const serviceDialog = ref(false);
const savingService = ref(false);
const serviceForm = ref({ name: "", description: "", price: 30 });

function label(status: string): string {
  return TIDY_LABEL[status] ?? status;
}

async function load(): Promise<void> {
  loading.value = true;
  try {
    const [plazaRows, mine] = await Promise.all([api.tidyPlaza(), api.tidyMine()]);
    plaza.value = plazaRows;
    taken.value = mine.taken;
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  } finally {
    loading.value = false;
  }
}

onMounted(load);

async function loadServices(): Promise<void> {
  try {
    services.value = await api.ownServices();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  }
}

function openServiceDialog(): void {
  serviceForm.value = { name: "", description: "", price: 30 };
  serviceDialog.value = true;
}

async function saveService(): Promise<void> {
  if (!serviceForm.value.name.trim()) {
    ElMessage.warning("请填写套餐名称");
    return;
  }
  savingService.value = true;
  try {
    await api.createService({
      name: serviceForm.value.name.trim(),
      description: serviceForm.value.description.trim() || null,
      price_cents: Math.round(serviceForm.value.price * 100),
    });
    ElMessage.success("套餐已上架");
    serviceDialog.value = false;
    await loadServices();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "保存失败");
  } finally {
    savingService.value = false;
  }
}

async function toggleService(service: MerchantService): Promise<void> {
  try {
    await api.updateService(service.id, {
      status: service.status === "ACTIVE" ? "INACTIVE" : "ACTIVE",
    });
    await loadServices();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "操作失败");
  }
}

async function accept(row: TidyTask): Promise<void> {
  try {
    await ElMessageBox.confirm(`接单「${row.title}」，金额 ${yuan(row.amount_cents)}？`, "确认接单", {
      confirmButtonText: "接单",
      cancelButtonText: "取消",
    });
  } catch {
    return;
  }
  try {
    await api.acceptTidyTask(row.task_no);
    ElMessage.success("接单成功");
    tab.value = "mine";
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "接单失败");
  }
}

async function act(row: TidyTask, action: "start" | "submit"): Promise<void> {
  try {
    await api.tidyAction(row.task_no, action);
    ElMessage.success("已更新");
    await load();
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "操作失败");
  }
}

async function openChat(row: TidyTask): Promise<void> {
  chatTask.value = row;
  chatVisible.value = true;
  try {
    messages.value = await api.tidyMessages(row.task_no);
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "加载失败");
  }
}

async function send(): Promise<void> {
  if (!chatTask.value || !draft.value.trim()) {
    return;
  }
  try {
    const message = await api.sendTidyMessage(chatTask.value.task_no, draft.value.trim());
    messages.value = [...messages.value, message];
    draft.value = "";
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : "发送失败");
  }
}
</script>

<template>
  <div class="page-head">
    <div>
      <h2>内务接单</h2>
      <p>在校园接单广场接学生发布的整理需求，或处理已接订单并与学生沟通。</p>
    </div>
    <el-button :loading="loading" @click="load">刷新</el-button>
  </div>

  <el-tabs v-model="tab" @tab-change="tab === 'services' ? loadServices() : undefined">
    <el-tab-pane label="接单广场" name="plaza">
      <div class="panel">
        <el-table v-loading="loading" :data="plaza" stripe>
          <el-table-column prop="title" label="标题" min-width="160" />
          <el-table-column label="金额" width="100">
            <template #default="{ row }">{{ yuan(row.amount_cents) }}</template>
          </el-table-column>
          <el-table-column label="宿舍" min-width="140">
            <template #default="{ row }">{{ row.building_name ?? "—" }} {{ row.room ?? "" }}</template>
          </el-table-column>
          <el-table-column prop="description" label="整理内容" min-width="220" show-overflow-tooltip />
          <el-table-column label="发布时间" width="170">
            <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="110" fixed="right">
            <template #default="{ row }">
              <el-button type="primary" size="small" @click="accept(row)">接单</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!loading && plaza.length === 0" description="暂时没有可接的需求" />
      </div>
    </el-tab-pane>

    <el-tab-pane label="我的接单" name="mine">
      <div class="panel">
        <el-table v-loading="loading" :data="taken" stripe>
          <el-table-column prop="title" label="标题" min-width="160" />
          <el-table-column label="金额" width="100">
            <template #default="{ row }">{{ yuan(row.amount_cents) }}</template>
          </el-table-column>
          <el-table-column prop="publisher_name" label="发布人" width="120" />
          <el-table-column label="托管" width="100">
            <template #default="{ row }">
              <el-tag :type="row.pay_status === 'PAID' ? 'success' : 'info'">
                {{ row.pay_status === "PAID" ? "已支付" : row.pay_status === "REFUNDED" ? "已退款" : "未支付" }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag>{{ label(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="260" fixed="right">
            <template #default="{ row }">
              <el-button v-if="row.status === 'ACCEPTED'" size="small" type="primary" @click="act(row, 'start')">
                开始整理
              </el-button>
              <el-button
                v-if="row.status === 'IN_PROGRESS'"
                size="small"
                type="success"
                @click="act(row, 'submit')"
              >
                提交完成
              </el-button>
              <el-button size="small" @click="openChat(row)">沟通</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!loading && taken.length === 0" description="还没有接过单" />
      </div>
    </el-tab-pane>

    <el-tab-pane label="服务套餐" name="services">
      <div class="panel">
        <div class="service-bar">
          <span class="muted">上架套餐后，学生可在商家详情页直接选择下单。</span>
          <el-button type="primary" @click="openServiceDialog">新建套餐</el-button>
        </div>
        <el-table :data="services" stripe>
          <el-table-column prop="name" label="套餐" min-width="160" />
          <el-table-column prop="description" label="说明" min-width="220" show-overflow-tooltip />
          <el-table-column label="价格" width="110">
            <template #default="{ row }">{{ yuan(row.price_cents) }}</template>
          </el-table-column>
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'ACTIVE' ? 'success' : 'info'">
                {{ row.status === "ACTIVE" ? "上架" : "下架" }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="120">
            <template #default="{ row }">
              <el-button size="small" @click="toggleService(row)">
                {{ row.status === "ACTIVE" ? "下架" : "上架" }}
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="services.length === 0" description="还没有套餐" />
      </div>
    </el-tab-pane>
  </el-tabs>

  <el-drawer v-model="chatVisible" :title="chatTask ? `与 ${chatTask.publisher_name} 沟通` : '沟通'" size="420px">
    <div class="chat">
      <div class="chat__list">
        <p v-if="messages.length === 0" class="muted">还没有消息</p>
        <div v-for="message in messages" :key="message.id" class="bubble">
          <span class="bubble__name">{{ message.sender_name }}</span>
          <span>{{ message.content }}</span>
        </div>
      </div>
      <div class="chat__input">
        <el-input v-model="draft" placeholder="输入消息…" @keyup.enter="send" />
        <el-button type="primary" @click="send">发送</el-button>
      </div>
    </div>
  </el-drawer>

  <el-dialog v-model="serviceDialog" title="新建服务套餐" width="420px">
    <el-form label-width="80px">
      <el-form-item label="名称">
        <el-input v-model="serviceForm.name" maxlength="64" placeholder="例如：深度整理" />
      </el-form-item>
      <el-form-item label="价格">
        <el-input-number v-model="serviceForm.price" :min="1" />
        <span class="muted" style="margin-left: 8px">元</span>
      </el-form-item>
      <el-form-item label="说明">
        <el-input v-model="serviceForm.description" type="textarea" :rows="2" maxlength="500" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="serviceDialog = false">取消</el-button>
      <el-button type="primary" :loading="savingService" @click="saveService">上架</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.chat {
  display: flex;
  flex-direction: column;
  height: 100%;
  gap: 12px;
}

.chat__list {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.bubble {
  align-self: flex-start;
  max-width: 90%;
  padding: 8px 12px;
  border-radius: 10px;
  background: #f2f6f6;
  font-size: 13px;
  display: flex;
  flex-direction: column;
}

.bubble__name {
  font-size: 11px;
  color: #8a9b9b;
}

.chat__input {
  display: flex;
  gap: 8px;
}

.muted {
  color: #8a9b9b;
}

.service-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
</style>
