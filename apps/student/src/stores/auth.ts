import { defineStore } from "pinia";

import { api, getToken, setTokens } from "@/api/client";
import type { Me } from "@/api/types";

interface AuthState {
  token: string | null;
  me: Me | null;
}

export const useAuthStore = defineStore("auth", {
  state: (): AuthState => ({
    token: getToken(),
    me: null,
  }),
  actions: {
    async login(account: string, password: string): Promise<void> {
      const tokens = await api.login(account, password);
      setTokens(tokens.access_token, tokens.refresh_token);
      this.token = tokens.access_token;
      this.me = await api.me();
    },
    async loadMe(): Promise<void> {
      this.me = await api.me();
    },
    logout(): void {
      setTokens(null, null);
      this.token = null;
      this.me = null;
    },
  },
});
