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

export interface Order {
  order_no: string;
  status: string;
  delivery_mode: string;
  store_id: number;
  subtotal_cents: number;
  delivery_fee_cents: number;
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

export interface PickupBatch {
  slot_id: number;
  start_time: string;
  order_count: number;
  orders: Order[];
}

export interface PickupBatchResponse {
  date: string;
  batches: PickupBatch[];
}

export interface AdminStore {
  id: number;
  name: string;
  address: string;
  pickup_fee_cents: number;
  return_fee_cents: number;
  status: string;
}

export interface AdminService {
  id: number;
  category: string;
  name: string;
  unit_type: string;
  price_cents: number;
  status: string;
}

export interface AdminSlot {
  id: number;
  slot_date: string;
  start_time: string;
  leg_type: string;
  capacity: number;
  used: number;
}

export interface ReviewItem {
  id: number;
  order_no: string;
  rating: number;
  tags: string[];
  content: string | null;
  created_at: string;
}

export interface ReviewList {
  items: ReviewItem[];
  average_rating: number | null;
}

export interface CouponItem {
  id: number;
  code: string;
  name: string;
  type: string;
  value: number;
  min_order_cents: number;
  valid_from: string;
  valid_to: string;
  status: string;
  used_at: string | null;
}

export interface ReportDaily {
  date: string;
  orders: number;
  revenue_cents: number;
}

export interface ReportServiceStat {
  name: string;
  quantity: number;
  amount_cents: number;
}

export interface ReportSummary {
  from_date: string;
  to_date: string;
  orders_total: number;
  orders_completed: number;
  orders_cancelled: number;
  revenue_cents: number;
  avg_rating: number | null;
  daily: ReportDaily[];
  top_services: ReportServiceStat[];
}

export interface RefundableOrder {
  order_no: string;
  total_cents: number;
  status: string;
  created_at: string;
}

export interface RefundItem {
  id: number;
  order_no: string;
  amount_cents: number;
  reason: string;
  status: string;
  created_at: string;
}

export interface MerchantApplication {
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

export interface MerchantService {
  id: number;
  name: string;
  description: string | null;
  price_cents: number;
  status: string;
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
