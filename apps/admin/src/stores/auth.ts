import { defineStore } from "pinia";

import { api, setTokens } from "@/api/client";
import type { Me } from "@/api/types";

interface AuthState {
  me: Me | null;
}

export const useAuthStore = defineStore("admin-auth", {
  state: (): AuthState => ({
    me: null,
  }),
  actions: {
    async login(account: string, password: string): Promise<void> {
      const tokens = await api.login(account, password);
      setTokens(tokens.access_token, tokens.refresh_token);
      const me = await api.me();
      if (me.role !== "STAFF" && me.role !== "ADMIN" && me.role !== "MERCHANT") {
        setTokens(null, null);
        throw new Error("该账号无权登录管理后台");
      }
      this.me = me;
    },
    async loadMe(): Promise<void> {
      this.me = await api.me();
    },
    logout(): void {
      setTokens(null, null);
      this.me = null;
    },
  },
});
