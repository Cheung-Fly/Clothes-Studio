import { createRouter, createWebHistory } from "vue-router";

import { useAuthStore } from "@/stores/auth";

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/login",
      name: "login",
      component: () => import("@/pages/LoginPage.vue"),
      meta: { public: true },
    },
    {
      path: "/",
      name: "stores",
      component: () => import("@/pages/StoresPage.vue"),
    },
    {
      path: "/stores/:id",
      name: "store-detail",
      component: () => import("@/pages/StoreDetailPage.vue"),
    },
    {
      path: "/orders",
      name: "orders",
      component: () => import("@/pages/OrdersPage.vue"),
    },
    {
      path: "/orders/:orderNo",
      name: "order-detail",
      component: () => import("@/pages/OrderDetailPage.vue"),
    },
    {
      path: "/messages",
      name: "messages",
      component: () => import("@/pages/MessagesPage.vue"),
    },
    {
      path: "/tidy",
      name: "tidy",
      component: () => import("@/pages/TidyPlazaPage.vue"),
    },
    {
      path: "/tidy/publish",
      name: "tidy-publish",
      component: () => import("@/pages/TidyPublishPage.vue"),
    },
    {
      path: "/tidy/tasks/:taskNo",
      name: "tidy-detail",
      component: () => import("@/pages/TidyDetailPage.vue"),
    },
    {
      path: "/tidy/merchant/apply",
      name: "merchant-apply",
      component: () => import("@/pages/MerchantApplyPage.vue"),
    },
    {
      path: "/tidy/merchants/:userId",
      name: "merchant-detail",
      component: () => import("@/pages/MerchantDetailPage.vue"),
    },
    {
      path: "/tidy/shop",
      name: "merchant-shop",
      component: () => import("@/pages/MerchantShopPage.vue"),
    },
    {
      path: "/campus",
      name: "campus",
      component: () => import("@/pages/CampusSearchPage.vue"),
    },
  ],
  scrollBehavior() {
    return { top: 0 };
  },
});

router.beforeEach(async (to) => {
  const auth = useAuthStore();
  if (to.meta.public) {
    return true;
  }
  if (!auth.token) {
    return { name: "login", query: { redirect: to.fullPath } };
  }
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
