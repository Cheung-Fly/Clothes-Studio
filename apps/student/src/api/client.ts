import type {
  Me,
  Order,
  OrderList,
  OrderPayload,
  Quote,
  Slot,
  Store,
  StoreDetail,
  TokenResponse,
} from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "/api/v1";
const TOKEN_KEY = "clothes.token";

export class ApiError extends Error {
  constructor(
    readonly code: number,
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

let accessToken: string | null = localStorage.getItem(TOKEN_KEY);

export function getToken(): string | null {
  return accessToken;
}

export function setToken(token: string | null): void {
  accessToken = token;
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetch(`${BASE}${path}`, { ...init, headers });
  if (response.status === 204) {
    return undefined as T;
  }

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      body?.code ?? -1,
      body?.detail ?? "请求失败，请稍后重试",
      response.status,
    );
  }
  return body as T;
}

export const api = {
  login(account: string, password: string): Promise<TokenResponse> {
    return request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ account, password }),
    });
  },
  me(): Promise<Me> {
    return request("/auth/me");
  },
  stores(): Promise<Store[]> {
    return request("/stores");
  },
  store(id: number): Promise<StoreDetail> {
    return request(`/stores/${id}`);
  },
  slots(id: number, date: string, leg: "PICKUP" | "RETURN"): Promise<Slot[]> {
    return request(`/stores/${id}/slots?date=${date}&leg=${leg}`);
  },
  quote(payload: {
    store_id: number;
    delivery_mode: string;
    items: { service_id: number; quantity: number }[];
  }): Promise<Quote> {
    return request("/orders/quote", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  createOrder(payload: OrderPayload, idempotencyKey: string): Promise<Order> {
    return request("/orders", {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    });
  },
  orders(): Promise<OrderList> {
    return request("/orders");
  },
  order(orderNo: string): Promise<Order> {
    return request(`/orders/${orderNo}`);
  },
  cancel(orderNo: string): Promise<Order> {
    return request(`/orders/${orderNo}/cancel`, { method: "POST" });
  },
  pay(orderNo: string): Promise<Order> {
    return request(`/orders/${orderNo}/pay`, { method: "POST" });
  },
};
