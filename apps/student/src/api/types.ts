export interface Me {
  public_id: string;
  role: string;
  display_name: string;
  campus_id: number;
  campus_name: string | null;
  store_id: number | null;
  phone_masked: string | null;
  merchant_status: string | null;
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

export interface Campus {
  id: number;
  code: string;
  name: string;
}

export interface Building {
  id: number;
  name: string;
}

export interface TidyTask {
  task_no: string;
  title: string;
  description: string;
  requirements: string | null;
  amount_cents: number;
  status: string;
  source: string;
  building_id: number | null;
  building_name: string | null;
  room: string | null;
  scheduled_at: string | null;
  created_at: string;
  accepted_at: string | null;
  completed_at: string | null;
  publisher_id: number;
  publisher_name: string;
  taker_user_id: number | null;
  taker_name: string | null;
  is_publisher: boolean;
  is_taker: boolean;
  can_accept: boolean;
  can_chat: boolean;
  pay_status: string;
  paid_at: string | null;
  settled_at: string | null;
  service_name: string | null;
  reviewed: boolean;
  can_pay: boolean;
  can_review: boolean;
}

export interface TidyTaskList {
  published: TidyTask[];
  taken: TidyTask[];
}

export interface TidyMessage {
  id: number;
  sender_id: number;
  sender_name: string;
  content: string;
  created_at: string;
}

export interface TidyPayment {
  trade_no: string;
  channel: string;
  amount_cents: number;
  status: string;
  created_at: string;
}

export interface TidyReview {
  id: number;
  task_no: string;
  rating: number;
  tags: string[];
  content: string | null;
  created_at: string;
}

export interface MerchantService {
  id: number;
  name: string;
  description: string | null;
  price_cents: number;
  status: string;
}

export interface MerchantPublic {
  user_id: number;
  business_name: string;
  description: string | null;
  base_price_cents: number;
  contact_name: string;
  rating_avg: number | null;
  rating_count: number;
}

export interface MerchantApply {
  id: number;
  user_id: number;
  business_name: string;
  contact_name: string;
  contact_phone: string;
  license_no: string;
  description: string | null;
  base_price_cents: number;
  status: string;
  review_note: string | null;
  created_at: string;
}
