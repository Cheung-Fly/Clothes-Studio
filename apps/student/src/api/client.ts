import type {
  Building,
  Campus,
  Me,
  MerchantApply,
  MerchantPublic,
  MerchantService,
  NotificationItem,
  NotificationList,
  Order,
  OrderList,
  OrderPayload,
  Quote,
  ReviewPayload,
  Slot,
  Store,
  StoreDetail,
  TidyMessage,
  TidyPayment,
  TidyReview,
  TidyTask,
  TidyTaskList,
  TokenResponse,
} from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "/api/v1";
const ACCESS_KEY = "clothes.access";
const REFRESH_KEY = "clothes.refresh";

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

let accessToken: string | null = localStorage.getItem(ACCESS_KEY);
let refreshToken: string | null = localStorage.getItem(REFRESH_KEY);

export function getToken(): string | null {
  return accessToken;
}

export function setTokens(access: string | null, refresh: string | null): void {
  accessToken = access;
  refreshToken = refresh;
  if (access) {
    localStorage.setItem(ACCESS_KEY, access);
  } else {
    localStorage.removeItem(ACCESS_KEY);
  }
  if (refresh) {
    localStorage.setItem(REFRESH_KEY, refresh);
  } else {
    localStorage.removeItem(REFRESH_KEY);
  }
}

let refreshPromise: Promise<boolean> | null = null;

async function doRefresh(): Promise<boolean> {
  if (!refreshToken) {
    return false;
  }
  try {
    const response = await fetch(`${BASE}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!response.ok) {
      return false;
    }
    const data = (await response.json()) as TokenResponse;
    setTokens(data.access_token, data.refresh_token);
    return true;
  } catch {
    return false;
  }
}

function refreshOnce(): Promise<boolean> {
  refreshPromise ??= doRefresh().finally(() => {
    refreshPromise = null;
  });
  return refreshPromise;
}

async function authorizedFetch(
  path: string,
  init: RequestInit = {},
  retry = true,
): Promise<Response> {
  const headers = new Headers(init.headers);
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }
  const response = await fetch(`${BASE}${path}`, { ...init, headers });
  if (response.status === 401 && retry && (await refreshOnce())) {
    return authorizedFetch(path, init, false);
  }
  return response;
}

async function parseResponse<T>(response: Response, fallback: string): Promise<T> {
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      body?.code ?? -1,
      body?.detail ?? fallback,
      response.status,
    );
  }
  return body as T;
}

async function request<T>(path: string, init: RequestInit = {}, retry = true): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetch(`${BASE}${path}`, { ...init, headers });

  if (response.status === 401 && retry && (await refreshOnce())) {
    return request<T>(path, init, false);
  }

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
    coupon_code?: string | null;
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
  async uploadDoorPhoto(orderNo: string, file: File): Promise<Order> {
    const form = new FormData();
    form.append("file", file);
    const response = await authorizedFetch(`/orders/${orderNo}/door-photo`, {
      method: "POST",
      body: form,
    });
    return parseResponse<Order>(response, "上传失败");
  },
  async doorPhotoBlob(orderNo: string): Promise<Blob> {
    const response = await authorizedFetch(`/orders/${orderNo}/door-photo`);
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new ApiError(
        body?.code ?? -1,
        body?.detail ?? "照片加载失败",
        response.status,
      );
    }
    return response.blob();
  },
  notifications(cursor?: number): Promise<NotificationList> {
    return request(`/notifications${cursor ? `?cursor=${cursor}` : ""}`);
  },
  markNotificationRead(id: number): Promise<NotificationItem> {
    return request(`/notifications/${id}/read`, { method: "POST" });
  },
  markAllNotificationsRead(): Promise<void> {
    return request("/notifications/read-all", { method: "POST" });
  },
  createReview(orderNo: string, payload: ReviewPayload): Promise<void> {
    return request(`/orders/${orderNo}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  campuses(q?: string): Promise<Campus[]> {
    return request(`/campuses${q ? `?q=${encodeURIComponent(q)}` : ""}`);
  },
  buildings(campusId: number): Promise<Building[]> {
    return request(`/campuses/${campusId}/buildings`);
  },
  switchCampus(campusId: number): Promise<Campus> {
    return request("/auth/campus", {
      method: "POST",
      body: JSON.stringify({ campus_id: campusId }),
    });
  },
  tidyPlaza(params: { building_id?: number; q?: string } = {}): Promise<TidyTask[]> {
    const search = new URLSearchParams();
    if (params.building_id) {
      search.set("building_id", String(params.building_id));
    }
    if (params.q) {
      search.set("q", params.q);
    }
    const query = search.toString();
    return request(`/tidy/plaza${query ? `?${query}` : ""}`);
  },
  tidyMine(): Promise<TidyTaskList> {
    return request("/tidy/tasks/mine");
  },
  tidyTask(taskNo: string): Promise<TidyTask> {
    return request(`/tidy/tasks/${taskNo}`);
  },
  createTidyTask(payload: {
    title: string;
    description: string;
    requirements: string | null;
    amount_cents: number;
    building_id: number | null;
    room: string | null;
    merchant_user_id?: number | null;
    merchant_service_id?: number | null;
  }): Promise<TidyTask> {
    return request("/tidy/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  acceptTidyTask(taskNo: string): Promise<TidyTask> {
    return request(`/tidy/tasks/${taskNo}/accept`, { method: "POST" });
  },
  tidyAction(
    taskNo: string,
    action: "start" | "submit" | "confirm" | "cancel",
  ): Promise<TidyTask> {
    return request(`/tidy/tasks/${taskNo}/${action}`, { method: "POST" });
  },
  tidyMessages(taskNo: string, afterId?: number): Promise<TidyMessage[]> {
    return request(`/tidy/tasks/${taskNo}/messages${afterId ? `?after_id=${afterId}` : ""}`);
  },
  sendTidyMessage(taskNo: string, content: string): Promise<TidyMessage> {
    return request(`/tidy/tasks/${taskNo}/messages`, {
      method: "POST",
      body: JSON.stringify({ content }),
    });
  },
  tidyMerchants(): Promise<MerchantPublic[]> {
    return request("/tidy/merchants");
  },
  myMerchant(): Promise<MerchantApply> {
    return request("/tidy/merchants/me");
  },
  async applyMerchant(form: FormData): Promise<MerchantApply> {
    const response = await authorizedFetch("/tidy/merchants/apply", {
      method: "POST",
      body: form,
    });
    return parseResponse<MerchantApply>(response, "提交失败");
  },
  payTidyTask(taskNo: string): Promise<TidyPayment> {
    return request(`/tidy/tasks/${taskNo}/pay`, { method: "POST" });
  },
  tidyPayment(taskNo: string): Promise<TidyPayment | null> {
    return request(`/tidy/tasks/${taskNo}/payment`);
  },
  createTidyReview(
    taskNo: string,
    payload: { rating: number; tags: string[]; content: string | null },
  ): Promise<TidyReview> {
    return request(`/tidy/tasks/${taskNo}/review`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  tidyReview(taskNo: string): Promise<TidyReview | null> {
    return request(`/tidy/tasks/${taskNo}/review`);
  },
  merchantServices(userId: number): Promise<MerchantService[]> {
    return request(`/tidy/merchants/${userId}/services`);
  },
  ownServices(): Promise<MerchantService[]> {
    return request("/tidy/merchant/services");
  },
  createService(payload: {
    name: string;
    description: string | null;
    price_cents: number;
  }): Promise<MerchantService> {
    return request("/tidy/merchant/services", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateService(
    id: number,
    payload: { name?: string; description?: string; price_cents?: number; status?: string },
  ): Promise<MerchantService> {
    return request(`/tidy/merchant/services/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
};
