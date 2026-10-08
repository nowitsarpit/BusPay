/**
 * BusPay Conductor Application - API Domain Types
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

export type BusStatus = "ACTIVE" | "IN_SERVICE" | "MAINTENANCE" | "OUT_OF_SERVICE";

export interface Bus {
  id: string;
  fleet_number: string;
  registration_number: string;
  capacity: number;
  model: string | null;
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

export interface Route {
  id: string;
  route_number: string;
  name: string;
  status: string;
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
  created_at: string;
  updated_at: string;
  bus?: Bus;
  route?: Route;
  conductor?: User;
  device?: Device;
}

export interface SyncTicketEvent {
  event_type: "TICKET_ISSUED" | "TICKET_CANCELLED" | "TICKET_VALIDATED";
  ticket_id: string;
  ticket_number: string;
  trip_id: string;
  passenger_count: number;
  total_fare: string;
  currency: string;
  boarding_stop_name: string;
  destination_stop_name: string;
  issued_at: string;
  event_id: string;
  timestamp: string;
}

export interface TicketValidationResponse {
  is_valid: boolean;
  ticket_number: string;
  status: string;
  passenger_count: number;
  route_number: string;
  boarding_stop_name: string;
  destination_stop_name: string;
  total_fare: number;
  message: string;
}

export interface SyncAckMessage {
  action: "ack";
  event_id: string;
  client_received_at: string;
}
