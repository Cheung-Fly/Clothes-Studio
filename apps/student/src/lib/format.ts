export function yuan(cents: number): string {
  return `¥${(cents / 100).toFixed(2)}`;
}

export const STATUS_LABEL: Record<string, string> = {
  CREATED: "待支付",
  PAID: "待接单",
  ACCEPTED: "已接单",
  PICKING: "取件中",
  PICKED: "洗涤中",
  READY: "待送回",
  DELIVERING: "送回中",
  COMPLETED: "已完成",
  EXCEPTION: "异常",
  CANCELLED: "已取消",
  REFUNDING: "退款中",
  REFUNDED: "已退款",
};

export const STATUS_TONE: Record<string, "primary" | "success" | "warning" | "danger" | "default"> =
  {
    CREATED: "warning",
    PAID: "primary",
    ACCEPTED: "primary",
    PICKING: "primary",
    PICKED: "primary",
    READY: "primary",
    DELIVERING: "primary",
    COMPLETED: "success",
    EXCEPTION: "danger",
    CANCELLED: "default",
    REFUNDING: "warning",
    REFUNDED: "default",
  };

export const DELIVERY_LABEL: Record<string, string> = {
  DOOR_BOTH: "上门取 · 上门送",
  DOOR_PICKUP: "上门取 · 到店取",
  DOOR_RETURN: "自送 · 上门送",
  SELF: "自送自取",
};

export function statusLabel(status: string): string {
  return STATUS_LABEL[status] ?? status;
}

export function deliveryLabel(mode: string): string {
  return DELIVERY_LABEL[mode] ?? mode;
}

export function formatTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  const pad = (value: number): string => String(value).padStart(2, "0");
  return `${date.getMonth() + 1}月${date.getDate()}日 ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export const TIDY_STATUS_LABEL: Record<string, string> = {
  PUBLISHED: "待接单",
  ACCEPTED: "已接单",
  IN_PROGRESS: "整理中",
  SUBMITTED: "待确认",
  COMPLETED: "已完成",
  CANCELLED: "已取消",
};

export const TIDY_STATUS_TONE: Record<
  string,
  "primary" | "success" | "warning" | "danger" | "default"
> = {
  PUBLISHED: "warning",
  ACCEPTED: "primary",
  IN_PROGRESS: "primary",
  SUBMITTED: "warning",
  COMPLETED: "success",
  CANCELLED: "default",
};

export function tidyStatusLabel(status: string): string {
  return TIDY_STATUS_LABEL[status] ?? status;
}
