import { apiClient } from "./client";
import {
  TokenResponse,
  User,
  Bus,
  Device,
  Route,
  Stop,
  Trip,
  FareConfiguration,
  Ticket,
  Payment,
  SyncLatencyReport,
  VehiclePosition,
  BusQRCode,
} from "../types/api";

export const adminApi = {
  // 1. Auth
  login: async (email: string, password: string): Promise<TokenResponse> => {
    const res = await apiClient.post<TokenResponse>("/auth/login", { email, password });
    return res.data;
  },
  logout: async (refreshToken: string): Promise<void> => {
    await apiClient.post("/auth/logout", { refresh_token: refreshToken });
  },
  getMe: async (): Promise<User> => {
    const res = await apiClient.get<User>("/auth/me");
    return res.data;
  },

  // 2. Buses
  listBuses: async (params?: { status?: string; offset?: number; limit?: number }): Promise<Bus[]> => {
    const res = await apiClient.get<Bus[]>("/buses", { params });
    return res.data;
  },
  createBus: async (data: {
    fleet_number: string;
    registration_number: string;
    capacity: number;
    model?: string;
  }): Promise<Bus> => {
    const res = await apiClient.post<Bus>("/buses", data);
    return res.data;
  },
  updateBusStatus: async (busId: string, status: string): Promise<Bus> => {
    const res = await apiClient.patch<Bus>(`/buses/${busId}/status`, { status });
    return res.data;
  },
  getBusQr: async (busId: string): Promise<BusQRCode> => {
    const res = await apiClient.get<BusQRCode>(`/buses/${busId}/qr`);
    return res.data;
  },

  // 3. Devices
  listDevices: async (params?: { status?: string; offset?: number; limit?: number }): Promise<Device[]> => {
    const res = await apiClient.get<Device[]>("/devices", { params });
    return res.data;
  },
  registerDevice: async (data: { device_identifier: string; name: string }): Promise<Device> => {
    const res = await apiClient.post<Device>("/devices", data);
    return res.data;
  },
  assignDevice: async (deviceId: string, busId: string | null): Promise<Device> => {
    const res = await apiClient.post<Device>(`/devices/${deviceId}/assign`, { bus_id: busId });
    return res.data;
  },
  updateDeviceStatus: async (deviceId: string, status: string): Promise<Device> => {
    const res = await apiClient.patch<Device>(`/devices/${deviceId}/status`, { status });
    return res.data;
  },

  // 4. Routes
  listRoutes: async (params?: { status?: string; offset?: number; limit?: number }): Promise<Route[]> => {
    const res = await apiClient.get<Route[]>("/routes", { params });
    return res.data;
  },
  getRoute: async (routeId: string): Promise<Route> => {
    const res = await apiClient.get<Route>(`/routes/${routeId}`);
    return res.data;
  },
  createRoute: async (data: { route_number: string; name: string; description?: string }): Promise<Route> => {
    const res = await apiClient.post<Route>("/routes", data);
    return res.data;
  },
  addStopToRoute: async (
    routeId: string,
    data: { stop_id: string; sequence: number; distance_from_origin_km: number }
  ): Promise<any> => {
    const res = await apiClient.post(`/routes/${routeId}/stops`, data);
    return res.data;
  },
  removeStopFromRoute: async (routeId: string, stopId: string): Promise<any> => {
    const res = await apiClient.delete(`/routes/${routeId}/stops/${stopId}`);
    return res.data;
  },

  // 5. Stops
  listStops: async (params?: { status?: string; offset?: number; limit?: number }): Promise<Stop[]> => {
    const res = await apiClient.get<Stop[]>("/stops", { params });
    return res.data;
  },
  createStop: async (data: {
    stop_code: string;
    name: string;
    latitude: number;
    longitude: number;
  }): Promise<Stop> => {
    const res = await apiClient.post<Stop>("/stops", data);
    return res.data;
  },
  updateStopStatus: async (stopId: string, status: string): Promise<Stop> => {
    const res = await apiClient.patch<Stop>(`/stops/${stopId}/status`, { status });
    return res.data;
  },

  // 6. Trips
  listTrips: async (params?: {
    route_id?: string;
    bus_id?: string;
    status?: string;
    offset?: number;
    limit?: number;
  }): Promise<Trip[]> => {
    const res = await apiClient.get<Trip[]>("/trips", { params });
    return res.data;
  },
  createTrip: async (data: {
    bus_id: string;
    route_id: string;
    conductor_id?: string;
    device_id?: string;
    scheduled_start_time?: string;
  }): Promise<Trip> => {
    const res = await apiClient.post<Trip>("/trips", data);
    return res.data;
  },
  activateTrip: async (tripId: string): Promise<Trip> => {
    const res = await apiClient.post<Trip>(`/trips/${tripId}/activate`);
    return res.data;
  },
  completeTrip: async (tripId: string): Promise<Trip> => {
    const res = await apiClient.post<Trip>(`/trips/${tripId}/complete`);
    return res.data;
  },
  cancelTrip: async (tripId: string): Promise<Trip> => {
    const res = await apiClient.post<Trip>(`/trips/${tripId}/cancel`);
    return res.data;
  },

  // 7. Users / Staff
  listUsers: async (params?: { offset?: number; limit?: number }): Promise<User[]> => {
    const res = await apiClient.get<User[]>("/users", { params });
    return res.data;
  },
  createUser: async (data: {
    name: string;
    email: string;
    phone: string;
    password: string;
    role: string;
  }): Promise<User> => {
    const res = await apiClient.post<User>("/auth/register", data);
    return res.data;
  },
  updateUserStatus: async (userId: string, status: string): Promise<User> => {
    const res = await apiClient.patch<User>(`/users/${userId}/status`, { status });
    return res.data;
  },

  // 8. Fares
  listFares: async (params?: { route_id?: string; is_active?: boolean }): Promise<FareConfiguration[]> => {
    const res = await apiClient.get<FareConfiguration[]>("/fares/configurations", { params });
    return res.data;
  },
  createFare: async (data: {
    name: string;
    route_id?: string;
    base_fare: string;
    base_distance_km: string;
    per_km_rate: string;
    minimum_fare: string;
    maximum_fare?: string;
    currency?: string;
    is_active?: boolean;
  }): Promise<FareConfiguration> => {
    const res = await apiClient.post<FareConfiguration>("/fares/configurations", data);
    return res.data;
  },
  activateFare: async (fareId: string): Promise<FareConfiguration> => {
    const res = await apiClient.patch<FareConfiguration>(`/fares/configurations/${fareId}/activate`);
    return res.data;
  },

  // 9. Tickets
  listTickets: async (params?: {
    trip_id?: string;
    status?: string;
    offset?: number;
    limit?: number;
  }): Promise<Ticket[]> => {
    const res = await apiClient.get<Ticket[]>("/tickets", { params });
    return res.data;
  },
  getTicketById: async (ticketId: string): Promise<Ticket> => {
    const res = await apiClient.get<Ticket>(`/tickets/${ticketId}`);
    return res.data;
  },

  // 10. Payments
  listPayments: async (params?: { status?: string; offset?: number; limit?: number }): Promise<Payment[]> => {
    const res = await apiClient.get<Payment[]>("/payments", { params });
    return res.data;
  },
  getPaymentById: async (paymentId: string): Promise<Payment> => {
    const res = await apiClient.get<Payment>(`/payments/${paymentId}`);
    return res.data;
  },

  // 11. GPS / Live Positions
  getTripPosition: async (tripId: string): Promise<VehiclePosition> => {
    const res = await apiClient.get<VehiclePosition>(`/location/trip/${tripId}/position`);
    return res.data;
  },
  getBusLatestLocation: async (busId: string): Promise<any> => {
    const res = await apiClient.get(`/location/bus/${busId}/latest`);
    return res.data;
  },

  // 12. Reports & Metrics
  getLatencyMetrics: async (): Promise<SyncLatencyReport[]> => {
    const res = await apiClient.get<SyncLatencyReport[]>("/sync/metrics/latency");
    return res.data;
  },
};
