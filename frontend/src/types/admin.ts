export interface AdminUser { id: string; email: string; full_name: string }
export type OrderStatus = 'PLACED' | 'ACCEPTED' | 'PREPARING' | 'OUT_FOR_DELIVERY' | 'DELIVERED' | 'CANCELLED'
export interface AdminOrderRow {
  order_id: string; status: OrderStatus; total: number; created_at: string; restaurant_id: string; restaurant_name: string | null
  customer_id: string; customer_name: string | null; customer_email: string | null; item_count: number; manual_status: boolean
}
export interface AdminOrderDetail extends AdminOrderRow {
  items: { dish_id: string; name: string; veg_type: string; unit_price: number; quantity: number; line_total: number }[]
  subtotal: number; delivery_fee: number; delivery_address: string; eta_minutes: number | null
  next_status: OrderStatus | null; cancellable: boolean; allowed_statuses: OrderStatus[]
}
export interface Page<T> { total: number; items: T[] }
export interface Overview {
  total_orders: number; revenue: number; customers: number; restaurants: number; dishes: number
  pending_orders: number; completed_orders: number; cancelled_orders: number
  orders_by_status: Record<OrderStatus, number>; average_order_value: number; recent_orders: AdminOrderRow[]
}
export interface Analytics {
  period: string; labels: string[]; revenue: number[]; orders: number[]; new_customers: number[]; customer_growth: number[]
  popular_items: { dish_id: string | null; name: string | null; quantity: number }[]
  top_restaurants: { restaurant_id: string; name: string; orders: number; revenue: number }[]
}
export interface CustomerRow { id: string; full_name: string; email: string; city: string; is_active: boolean; created_at: string; order_count: number; total_spent: number }
export interface CustomerDetail extends CustomerRow { address: string; diet: string; allergens: string[]; default_budget: number | null; orders: AdminOrderRow[] }
export interface AdminRestaurant {
  id: string; name: string; city: string; cuisine: string; description: string; lat: number; lng: number
  rating: number; open_hours: string; is_open: boolean; price_band: number; dish_count: number
}
export interface AdminDish {
  id: string; restaurant_id: string; restaurant_name: string | null; category: string | null; name: string; veg_type: 'veg' | 'egg' | 'nonveg'
  jain_friendly: boolean; spice_level: number; allergens: string[] | null; price: number; prep_minutes: number
  rating: number; is_available: boolean; image_url: string | null
}
export interface McpToken {
  id: string; label: string; user_id: string; account_email: string | null; account_name: string | null
  status: 'active' | 'expired' | 'revoked'; created_at: string; expires_at: string; revoked_at: string | null
  last_used_at: string | null; use_count: number
}
export interface McpOverview {
  address: string; transport: string; address_is_configured: boolean; tools: string[]; default_days: number; max_days: number
  tokens_total: number; tokens_active: number; tokens_revoked: number; tokens_expired: number; total_calls: number; tokens: McpToken[]
}
export interface SystemInfo {
  environment: string; planner: string; llm_model: string | null; timezone: string; order_step_seconds: number
  delivery_fee: number; high_value_threshold: number; admin_session_minutes: number; customers: number; admins: number; version: string
}
