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
