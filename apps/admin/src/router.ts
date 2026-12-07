import { createRouter, createWebHistory } from "vue-router";

import { getAccessToken } from "@/api/client";
import { useAuthStore } from "@/stores/auth";

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: "/login",
      name: "login",
      component: () => import("@/pages/LoginPage.vue"),
      meta: { public: true },
    },
    {
      path: "/",
      component: () => import("@/layouts/AdminLayout.vue"),
      children: [
        {
          path: "",
          redirect: { name: "orders" },
        },
        {
          path: "orders",
          name: "orders",
          component: () => import("@/pages/OrdersPage.vue"),
          meta: { title: "订单管理" },
        },
        {
          path: "batches",
          name: "batches",
          component: () => import("@/pages/BatchesPage.vue"),
          meta: { title: "取件批次" },
        },
      ],
    },
    {
      path: "/:pathMatch(.*)*",
      redirect: { name: "orders" },
    },
  ],
});

router.beforeEach(async (to) => {
  if (to.meta.public) {
    return true;
  }
  if (!getAccessToken()) {
    return { name: "login", query: { redirect: to.fullPath } };
  }
  const auth = useAuthStore();
  if (!auth.me) {
    try {
      await auth.loadMe();
    } catch {
      auth.logout();
      return { name: "login" };
    }
  }
  return true;
});
