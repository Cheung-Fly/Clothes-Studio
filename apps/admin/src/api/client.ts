import type {
  AdminService,
  AdminSlot,
  AdminStore,
  CouponItem,
  Me,
  MerchantApplication,
  MerchantService,
  Order,
  OrderList,
  PickupBatchResponse,
  RefundItem,
  RefundableOrder,
  ReportSummary,
  ReviewList,
  TidyMessage,
  TidyTask,
  TidyTaskList,
  TokenResponse,
} from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "/api/v1";
const ACCESS_KEY = "clothes.admin.access";
const REFRESH_KEY = "clothes.admin.refresh";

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

export function getAccessToken(): string | null {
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

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      search.set(key, String(value));
    }
  }
  const serialized = search.toString();
  return serialized ? `?${serialized}` : "";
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
  staffOrders(params: { status?: string; cursor?: number; limit?: number } = {}): Promise<OrderList> {
    return request(`/staff/orders${query(params)}`);
  },
  staffAction(orderNo: string, action: string, reason?: string): Promise<Order> {
    return request(`/staff/orders/${orderNo}/${action}`, {
      method: "POST",
      body: reason ? JSON.stringify({ reason }) : undefined,
    });
  },
  batches(date: string): Promise<PickupBatchResponse> {
    return request(`/staff/pickup-batches${query({ date })}`);
  },
  async doorPhotoBlob(orderNo: string): Promise<Blob> {
    const headers = new Headers();
    if (accessToken) {
      headers.set("Authorization", `Bearer ${accessToken}`);
    }
    let response = await fetch(`${BASE}/orders/${orderNo}/door-photo`, { headers });
    if (response.status === 401 && (await refreshOnce())) {
      headers.set("Authorization", `Bearer ${accessToken}`);
      response = await fetch(`${BASE}/orders/${orderNo}/door-photo`, { headers });
    }
    if (!response.ok) {
      throw new ApiError(response.status, "照片加载失败", response.status);
    }
    return response.blob();
  },
  adminStores(): Promise<AdminStore[]> {
    return request("/admin/stores");
  },
  adminCreateStore(payload: {
    name: string;
    address: string;
    pickup_fee_cents: number;
    return_fee_cents: number;
  }): Promise<AdminStore> {
    return request("/admin/stores", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  adminUpdateStore(
    storeId: number,
    payload: {
      name?: string;
      address?: string;
      pickup_fee_cents?: number;
      return_fee_cents?: number;
      status?: string;
    },
  ): Promise<AdminStore> {
    return request(`/admin/stores/${storeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  adminServices(storeId: number): Promise<AdminService[]> {
    return request(`/admin/stores/${storeId}/services`);
  },
  adminCreateService(
    storeId: number,
    payload: { category: string; name: string; unit_type: string; price_cents: number },
  ): Promise<AdminService> {
    return request(`/admin/stores/${storeId}/services`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  adminUpdateService(
    serviceId: number,
    payload: { name?: string; price_cents?: number; status?: string },
  ): Promise<AdminService> {
    return request(`/admin/services/${serviceId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  adminSlots(storeId: number, date: string): Promise<AdminSlot[]> {
    return request(`/admin/stores/${storeId}/slots${query({ date })}`);
  },
  adminUpsertSlot(
    storeId: number,
    payload: {
      slot_date: string;
      start_time: string;
      leg_type: string;
      capacity: number;
    },
  ): Promise<AdminSlot> {
    return request(`/admin/stores/${storeId}/slots`, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },
  staffReviews(ratingMax = 5): Promise<ReviewList> {
    return request(`/staff/reviews${query({ rating_max: ratingMax })}`);
  },
  adminCoupons(): Promise<CouponItem[]> {
    return request("/admin/coupons");
  },
  adminCreateCoupon(payload: {
    code: string;
    name: string;
    type: string;
    value: number;
    min_order_cents: number;
    valid_from: string;
    valid_to: string;
  }): Promise<CouponItem> {
    return request("/admin/coupons", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  adminReport(from: string, to: string): Promise<ReportSummary> {
    return request(`/admin/reports/summary${query({ from, to })}`);
  },
  adminPendingRefunds(): Promise<RefundableOrder[]> {
    return request("/admin/refunds/pending");
  },
  adminRefunds(): Promise<RefundItem[]> {
    return request("/admin/refunds");
  },
  adminRefund(orderNo: string, reason: string): Promise<RefundItem> {
    return request(`/admin/orders/${orderNo}/refund`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    });
  },
  adminMerchants(status?: string): Promise<MerchantApplication[]> {
    return request(`/admin/tidy/merchants${query({ status })}`);
  },
  adminReviewMerchant(
    id: number,
    approve: boolean,
    note: string | null,
  ): Promise<MerchantApplication> {
    return request(`/admin/tidy/merchants/${id}/review`, {
      method: "POST",
      body: JSON.stringify({ approve, note }),
    });
  },
  async adminMerchantLicense(id: number): Promise<Blob> {
    const headers = new Headers();
    if (accessToken) {
      headers.set("Authorization", `Bearer ${accessToken}`);
    }
    const path = `/admin/tidy/merchants/${id}/license`;
    let response = await fetch(`${BASE}${path}`, { headers });
    if (response.status === 401 && (await refreshOnce())) {
      headers.set("Authorization", `Bearer ${accessToken}`);
      response = await fetch(`${BASE}${path}`, { headers });
    }
    if (!response.ok) {
      throw new ApiError(response.status, "资质图片加载失败", response.status);
    }
    return response.blob();
  },
  tidyPlaza(): Promise<TidyTask[]> {
    return request("/tidy/plaza");
  },
  tidyMine(): Promise<TidyTaskList> {
    return request("/tidy/tasks/mine");
  },
  acceptTidyTask(taskNo: string): Promise<TidyTask> {
    return request(`/tidy/tasks/${taskNo}/accept`, { method: "POST" });
  },
  tidyAction(taskNo: string, action: "start" | "submit"): Promise<TidyTask> {
    return request(`/tidy/tasks/${taskNo}/${action}`, { method: "POST" });
  },
  tidyMessages(taskNo: string): Promise<TidyMessage[]> {
    return request(`/tidy/tasks/${taskNo}/messages`);
  },
  sendTidyMessage(taskNo: string, content: string): Promise<TidyMessage> {
    return request(`/tidy/tasks/${taskNo}/messages`, {
      method: "POST",
      body: JSON.stringify({ content }),
    });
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
    payload: { price_cents?: number; status?: string },
  ): Promise<MerchantService> {
    return request(`/tidy/merchant/services/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  async adminReportCsv(from: string, to: string): Promise<Blob> {
    const headers = new Headers();
    if (accessToken) {
      headers.set("Authorization", `Bearer ${accessToken}`);
    }
    const path = `/admin/reports/orders.csv${query({ from, to })}`;
    let response = await fetch(`${BASE}${path}`, { headers });
    if (response.status === 401 && (await refreshOnce())) {
      headers.set("Authorization", `Bearer ${accessToken}`);
      response = await fetch(`${BASE}${path}`, { headers });
    }
    if (!response.ok) {
      throw new ApiError(response.status, "导出失败", response.status);
    }
    return response.blob();
  },
};
