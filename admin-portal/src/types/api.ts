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
  user: User;
}

export type BusStatus = "ACTIVE" | "IN_SERVICE" | "MAINTENANCE" | "OUT_OF_SERVICE";

export interface BusQRCode {
  id: string;
  bus_id: string;
  code: string;
  is_active: boolean;
  created_at: string;
}

export interface Bus {
  id: string;
  fleet_number: string;
  registration_number: string;
  capacity: number;
  model: string | null;
  status: BusStatus;
  qr_code?: BusQRCode | null;
  created_at: string;
  updated_at: string;
}

export type DeviceStatus = "ACTIVE" | "INACTIVE" | "REVOKED" | "MAINTENANCE";

export interface Device {
  id: string;
  device_identifier: string;
  name: string;
  status: DeviceStatus;
  assigned_bus_id: string | null;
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
  created_at: string;
  updated_at: string;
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
  description: string | null;
  status: string;
  route_stops?: RouteStop[];
  created_at: string;
  updated_at: string;
}

export type TripStatus = "SCHEDULED" | "ACTIVE" | "COMPLETED" | "CANCELLED";

export interface Trip {
  id: string;
  bus_id: string;
  route_id: string;
  conductor_id: string | null;
  device_id: string | null;
  status: TripStatus;
  scheduled_start_time: string | null;
  actual_start_time: string | null;
  actual_end_time: string | null;
  bus?: Bus;
  route?: Route;
  conductor?: User;
  device?: Device;
  created_at: string;
  updated_at: string;
}

export interface FareConfiguration {
  id: string;
  name: string;
  route_id: string | null;
  base_fare: string;
  base_distance_km: string;
  per_km_rate: string;
  minimum_fare: string;
  maximum_fare: string | null;
  currency: string;
  is_active: boolean;
  created_at: string;
}

export type TicketStatus =
  | "CREATED"
  | "PAYMENT_PENDING"
  | "ISSUED"
  | "BOARDED"
  | "COMPLETED"
  | "CANCELLED"
  | "EXPIRED"
  | "REFUNDED";

export interface Ticket {
  id: string;
  ticket_number: string;
  passenger_id: string;
  trip_id: string;
  route_id: string;
  passenger_count: number;
  route_number_snapshot: string;
  boarding_stop_name_snapshot: string;
  destination_stop_name_snapshot: string;
  distance_km_snapshot: string;
  unit_fare: string;
  total_fare: string;
  currency: string;
  status: TicketStatus;
  issued_at: string | null;
  created_at: string;
}

export type PaymentStatus = "PENDING" | "PROCESSING" | "VERIFIED" | "FAILED" | "REFUNDED";

export interface Payment {
  id: string;
  ticket_id: string;
  passenger_id: string;
  amount: string;
  currency: string;
  status: PaymentStatus;
  provider: string;
  provider_order_id: string;
  provider_payment_id: string | null;
  failure_reason: string | null;
  verified_at: string | null;
  created_at: string;
}

export interface SyncLatencyReport {
  event_id: string;
  published_at: string;
  acknowledged_at: string;
  latency_ms: number;
}

export interface VehiclePosition {
  trip_id: string;
  latitude: number;
  longitude: number;
  speed_kmh: number;
  nearest_stop_id: string;
  confidence: string;
  last_updated: string;
}
