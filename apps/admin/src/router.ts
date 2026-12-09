import { createRouter, createWebHistory } from "vue-router";

import { getAccessToken } from "@/api/client";
import { useAuthStore } from "@/stores/auth";

function defaultRoute(role?: string): { name: string } {
  if (role === "ADMIN") {
    return { name: "config-stores" };
  }
  if (role === "MERCHANT") {
    return { name: "tidy-work" };
  }
  return { name: "orders" };
}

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
          redirect: () => defaultRoute(useAuthStore().me?.role),
        },
        {
          path: "orders",
          name: "orders",
          component: () => import("@/pages/OrdersPage.vue"),
          meta: { title: "订单管理", roles: ["STAFF"] },
        },
        {
          path: "batches",
          name: "batches",
          component: () => import("@/pages/BatchesPage.vue"),
          meta: { title: "取件批次", roles: ["STAFF"] },
        },
        {
          path: "reviews",
          name: "reviews",
          component: () => import("@/pages/ReviewsPage.vue"),
          meta: { title: "评价管理", roles: ["STAFF"] },
        },
        {
          path: "coupons",
          name: "coupons",
          component: () => import("@/pages/CouponsPage.vue"),
          meta: { title: "优惠券", roles: ["ADMIN"] },
        },
        {
          path: "reports",
          name: "reports",
          component: () => import("@/pages/ReportsPage.vue"),
          meta: { title: "经营报表", roles: ["ADMIN"] },
        },
        {
          path: "refunds",
          name: "refunds",
          component: () => import("@/pages/RefundsPage.vue"),
          meta: { title: "退款管理", roles: ["ADMIN"] },
        },
        {
          path: "merchants",
          name: "merchants",
          component: () => import("@/pages/MerchantReviewPage.vue"),
          meta: { title: "商家审核", roles: ["ADMIN"] },
        },
        {
          path: "tidy",
          name: "tidy-work",
          component: () => import("@/pages/TidyWorkPage.vue"),
          meta: { title: "内务接单", roles: ["MERCHANT"] },
        },
        {
          path: "config/stores",
          name: "config-stores",
          component: () => import("@/pages/ConfigStoresPage.vue"),
          meta: { title: "网点配置", roles: ["ADMIN"] },
        },
        {
          path: "config/services",
          name: "config-services",
          component: () => import("@/pages/ConfigServicesPage.vue"),
          meta: { title: "服务配置", roles: ["ADMIN"] },
        },
        {
          path: "config/slots",
          name: "config-slots",
          component: () => import("@/pages/ConfigSlotsPage.vue"),
          meta: { title: "时段配置", roles: ["ADMIN"] },
        },
      ],
    },
    {
      path: "/:pathMatch(.*)*",
      redirect: () => defaultRoute(useAuthStore().me?.role),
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
  const roles = to.meta.roles as string[] | undefined;
  if (roles && auth.me && !roles.includes(auth.me.role)) {
    return defaultRoute(auth.me.role);
  }
  return true;
});
