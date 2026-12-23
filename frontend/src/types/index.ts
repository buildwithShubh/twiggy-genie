export type Diet = 'veg' | 'nonveg' | 'jain'
export interface Profile {
  id: string; email: string; full_name: string; address: string; city: string
  lat: number | null; lng: number | null; diet: Diet; allergens: string[]; default_budget: number | null
}
export interface Dish {
  dish_id: string; restaurant_id: string; name: string; veg_type: 'veg' | 'egg' | 'nonveg'; jain_friendly: boolean
  spice_level: number; allergens: string[] | null; price: number; rating: number; is_available: boolean
  eta_minutes: number | null; safe_for_you: boolean; unsafe_reasons: string[]
}
export interface Restaurant {
  restaurant_id: string; name: string; city: string; cuisine: string; rating: number; price_band: number
  open_hours: string; is_open: boolean; description: string; min_eta_minutes: number | null
  matching_dish_count: number; top_dishes: Dish[]
}
export interface Line { dish_id: string; name: string; veg_type: string; unit_price: number; quantity: number; line_total: number }
export interface Cart {
  restaurant_id: string | null; restaurant_name: string | null; items: Line[]; subtotal: number; delivery_fee: number
  total: number; eta_minutes: number | null; budget_limit: number | null; over_budget: boolean; high_value: boolean; issues: string[]; warnings: string[]
}
export interface Preview extends Cart { confirmation_id: string; expires_at: string; delivery_address: string }
export interface Order {
  order_id: string; status: string; restaurant_name: string; items: Line[]; subtotal: number; delivery_fee: number
  total: number; delivery_address: string; eta_minutes: number | null; created_at: string; cancellable: boolean
}
export interface Option {
  dish_id: string; name: string; price: number; spice: number; eta: number | null; rating: number
  veg_type: string; restaurant_id: string; restaurant_name: string; allergens: string[] | null
}
export interface ToolStep { name: string; args: Record<string, unknown>; ok?: boolean; summary?: string; ms?: number }
export interface Message { role: 'user' | 'assistant'; content: string; trace?: ToolStep[]; options?: Option[]; quantity?: number }
export type ChatEvent =
  | { type: 'start'; conversation_id: string }
  | { type: 'token' | 'replace'; text: string }
  | ({ type: 'tool_call' } & ToolStep)
  | ({ type: 'tool_result' } & ToolStep)
  | { type: 'cart'; cart: Cart }
  | { type: 'preview'; preview: Preview }
  | { type: 'order'; order: Order }
  | { type: 'recommendations'; options: Option[]; quantity: number }
  | { type: 'error'; message: string }
  | { type: 'done'; planner: string; latency_ms: number; awaiting_confirmation: boolean }

export interface City { city: string; restaurants: number; open_restaurants: number }
export interface ShowcaseDish {
  dish_id: string; name: string; price: number; rating: number; veg_type: 'veg' | 'egg' | 'nonveg'; spice_level: number
  allergens: string[] | null; restaurant_id: string; restaurant_name: string; cuisine: string; city: string
}
export interface Showcase {
  city: string | null; stats: { restaurants: number; dishes: number; cuisines: number }
  categories: { name: string; restaurants: number; sample_dish: string | null }[]
  trending: ShowcaseDish[]; specials: ShowcaseDish[]
  top_restaurants: { restaurant_id: string; name: string; cuisine: string; city: string; rating: number; open_hours: string; sample_dish: string | null }[]
}
export interface McpTokenInfo {
  id: string; label: string; created_at: string; expires_at: string; last_used_at: string | null; status: 'active' | 'expired' | 'revoked'
}
export interface McpInfo { mcp_url: string; tools: string[]; default_days: number; max_days: number }
