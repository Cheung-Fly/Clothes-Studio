export interface AdminAction {
  key: string;
  label: string;
  type: "primary" | "success" | "warning" | "danger" | "info";
  needsReason?: boolean;
}

const ACCEPT: AdminAction = { key: "accept", label: "接单", type: "primary" };
const REJECT: AdminAction = { key: "reject", label: "拒单", type: "danger", needsReason: true };
const PICKUP: AdminAction = { key: "pickup", label: "出发取件", type: "primary" };
const PICKED: AdminAction = { key: "picked", label: "确认取件", type: "success" };
const RECEIVE: AdminAction = { key: "receive", label: "到店收衣", type: "primary" };
const READY: AdminAction = { key: "ready", label: "洗完", type: "success" };
const DELIVER: AdminAction = { key: "deliver", label: "出发送回", type: "primary" };
const COMPLETE: AdminAction = { key: "complete", label: "完成", type: "success" };
const COMPLETE_SELF: AdminAction = { key: "complete", label: "确认取走", type: "success" };
const EXCEPTION: AdminAction = {
  key: "exception",
  label: "异常",
  type: "warning",
  needsReason: true,
};

const PICKUP_MODES = new Set(["DOOR_BOTH", "DOOR_PICKUP"]);
const DELIVERY_MODES = new Set(["DOOR_BOTH", "DOOR_RETURN"]);

export function actionsFor(status: string, deliveryMode: string): AdminAction[] {
  const needsPickup = PICKUP_MODES.has(deliveryMode);
  const needsDelivery = DELIVERY_MODES.has(deliveryMode);

  switch (status) {
    case "PAID":
      return [ACCEPT, REJECT];
    case "ACCEPTED":
      return needsPickup ? [PICKUP] : [RECEIVE];
    case "PICKING":
      return [PICKED, EXCEPTION];
    case "PICKED":
      return [READY];
    case "READY":
      return needsDelivery ? [DELIVER] : [COMPLETE_SELF];
    case "DELIVERING":
      return [COMPLETE, EXCEPTION];
    default:
      return [];
  }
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

export const STATUS_TAG: Record<string, "primary" | "success" | "warning" | "danger" | "info"> = {
  CREATED: "warning",
  PAID: "primary",
  ACCEPTED: "primary",
  PICKING: "primary",
  PICKED: "primary",
  READY: "primary",
  DELIVERING: "primary",
  COMPLETED: "success",
  EXCEPTION: "danger",
  CANCELLED: "info",
  REFUNDING: "warning",
  REFUNDED: "info",
};

export const DELIVERY_LABEL: Record<string, string> = {
  DOOR_BOTH: "上门取 · 上门送",
  DOOR_PICKUP: "上门取 · 到店取",
  DOOR_RETURN: "自送 · 上门送",
  SELF: "自送自取",
};

export function yuan(cents: number): string {
  return `¥${(cents / 100).toFixed(2)}`;
}

export function formatTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  const pad = (value: number): string => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export function today(): string {
  const now = new Date();
  const pad = (value: number): string => String(value).padStart(2, "0");
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}
