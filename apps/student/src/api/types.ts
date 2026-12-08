export interface Me {
  public_id: string;
  role: string;
  display_name: string;
  campus_id: number;
  store_id: number | null;
  phone_masked: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface Store {
  id: number;
  name: string;
  address: string;
  distance_m: number | null;
  pickup_fee_cents: number;
  return_fee_cents: number;
}

export interface ServiceItem {
  id: number;
  category: string;
  name: string;
  unit_type: string;
  price_cents: number;
}

export interface StoreDetail extends Store {
  services: ServiceItem[];
}

export interface Slot {
  id: number;
  slot_date: string;
  start_time: string;
  leg_type: string;
  capacity: number;
  used: number;
  remaining: number;
}

export type DeliveryMode = "DOOR_BOTH" | "DOOR_PICKUP" | "DOOR_RETURN" | "SELF";

export interface QuoteLine {
  service_id: number;
  name: string;
  unit_type: string;
  unit_price_cents: number;
  quantity: number;
  amount_cents: number;
}

export interface Quote {
  lines: QuoteLine[];
  subtotal_cents: number;
  delivery_fee_cents: number;
  express_fee_cents: number;
  floor_fee_cents: number;
  discount_cents: number;
  total_cents: number;
  quote_token: string;
  expires_in: number;
  coupon_code: string | null;
}

export interface OrderItemInput {
  service_id: number;
  quantity: number;
}

export interface OrderPayload {
  store_id: number;
  delivery_mode: DeliveryMode;
  items: OrderItemInput[];
  pickup_slot_id: number | null;
  return_slot_id: number | null;
  remark: string | null;
  quote_token: string;
  coupon_code: string | null;
}

export interface Order {
  order_no: string;
  status: string;
  delivery_mode: string;
  store_id: number;
  subtotal_cents: number;
  delivery_fee_cents: number;
  discount_cents: number;
  total_cents: number;
  pay_status: string;
  pickup_slot_id: number | null;
  return_slot_id: number | null;
  remark: string | null;
  created_at: string;
  door_photo: boolean;
  door_marked_at: string | null;
  reviewed: boolean;
}

export interface OrderList {
  items: Order[];
  next_cursor: number | null;
}

export interface NotificationItem {
  id: number;
  type: string;
  title: string;
  body: string;
  order_no: string | null;
  read: boolean;
  created_at: string;
}

export interface NotificationList {
  items: NotificationItem[];
  unread_count: number;
  next_cursor: number | null;
}

export interface ReviewPayload {
  rating: number;
  tags: string[];
  content: string | null;
}
