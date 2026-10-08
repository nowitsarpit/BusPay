/**
 * BusPay Passenger Application - API Domain Types
 * Matches backend schemas from Sprints 1 to 10.
 */

export type UserRole = "PASSENGER" | "CONDUCTOR" | "ADMIN" | "SUPER_ADMIN";
export type UserStatus = "ACTIVE" | "SUSPENDED" | "DEACTIVATED" | "PENDING_VERIFICATION";

export interface User {
  id: string;
  name: string;
  email: string;
  phone: string;
  role: UserRole;
  status: UserStatus;
  is_verified: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  role?: UserRole;
  user: User;
}

export type BusStatus = "ACTIVE" | "IN_SERVICE" | "MAINTENANCE" | "OUT_OF_SERVICE";

export interface Bus {
  id: string;
  fleet_number: string;
  registration_number: string;
  capacity: number;
  status: BusStatus;
  created_at: string;
  updated_at: string;
}

export interface Stop {
  id: string;
  stop_code: string;
  name: string;
  latitude: number;
  longitude: number;
  status: string;
}

export interface RouteStop {
  id: string;
  route_id: string;
  stop_id: string;
  sequence: number;
  distance_from_origin_km: number;
  is_active: boolean;
  stop?: Stop;
}

export interface Route {
  id: string;
  route_number: string;
  name: string;
  description?: string | null;
  status: string;
  route_stops: RouteStop[];
}

export type TripStatus = "SCHEDULED" | "ACTIVE" | "COMPLETED" | "CANCELLED";

export interface Trip {
  id: string;
  bus_id: string;
  route_id: string;
  conductor_id?: string | null;
  device_id?: string | null;
  status: TripStatus;
  scheduled_start_time?: string | null;
  actual_start_time?: string | null;
  actual_end_time?: string | null;
  bus?: Bus;
  route?: Route;
}

export interface RoutePosition {
  bus_id: string;
  trip_id: string;
  route_id: string;
  latitude: number;
  longitude: number;
  speed_kmh?: number | null;
  heading_degrees?: number | null;
  nearest_stop_id: string;
  nearest_stop_name: string;
  nearest_stop_distance_meters: number;
  current_stop_sequence: number;
  next_stop_id?: string | null;
  next_stop_name?: string | null;
  confidence: "HIGH" | "MEDIUM" | "LOW" | "OFF_ROUTE";
  timestamp: string;
}

export interface FareCalculateRequest {
  route_id: string;
  boarding_stop_id: string;
  destination_stop_id: string;
  trip_id?: string;
}

export interface FareCalculateResponse {
  route_id: string;
  route_number: string;
  route_name: string;
  boarding_stop_id: string;
  boarding_stop_name: string;
  boarding_sequence: number;
  destination_stop_id: string;
  destination_stop_name: string;
  destination_sequence: number;
  distance_km: number;
  base_fare: number;
  calculated_fare: number;
  final_fare: number;
  currency: string;
  fare_config_id: string;
  fare_config_name: string;
}

export type TicketStatus =
  | "CREATED"
  | "PAYMENT_PENDING"
  | "PAYMENT_VERIFICATION"
  | "PAID"
  | "ISSUED"
  | "BOARDED"
  | "COMPLETED"
  | "CANCELLED"
  | "EXPIRED"
  | "REFUNDED"
  | "PAYMENT_FAILED";

export interface TicketPassenger {
  id: string;
  passenger_sequence: number;
  name?: string | null;
}

export interface Ticket {
  id: string;
  ticket_number: string;
  passenger_id: string;
  trip_id: string;
  route_id: string;
  boarding_stop_id: string;
  destination_stop_id: string;
  passenger_count: number;
  route_number_snapshot: string;
  boarding_stop_name_snapshot: string;
  destination_stop_name_snapshot: string;
  distance_km_snapshot: number;
  unit_fare: number;
  total_fare: number;
  currency: string;
  status: TicketStatus;
  expires_at: string;
  issued_at?: string | null;
  boarded_at?: string | null;
  completed_at?: string | null;
  cancelled_at?: string | null;
  created_at: string;
  passengers: TicketPassenger[];
}

export type PaymentStatus =
  | "CREATED"
  | "PENDING"
  | "VERIFIED"
  | "FAILED"
  | "EXPIRED"
  | "REFUNDED";

export interface PaymentOrderResponse {
  payment_id: string;
  ticket_id: string;
  amount: number;
  currency: string;
  status: PaymentStatus;
  provider: string;
  provider_order_id: string;
  checkout_params: {
    provider: string;
    order_id: string;
    amount: string;
    currency: string;
    receipt_id: string;
    upi_vpa?: string;
  };
  created_at: string;
}

export interface PaymentResponse {
  id: string;
  ticket_id: string;
  passenger_id: string;
  amount: number;
  currency: string;
  status: PaymentStatus;
  provider: string;
  provider_order_id: string;
  provider_payment_id?: string | null;
  failure_reason?: string | null;
  verified_at?: string | null;
  created_at: string;
}
