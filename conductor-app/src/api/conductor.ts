import { apiClient } from "./client";
import {
  TokenResponse,
  User,
  Trip,
  SyncTicketEvent,
  TicketValidationResponse,
  Route,
  Bus,
} from "../types/api";

export const conductorApi = {
  login: async (email: string, password: string): Promise<TokenResponse> => {
    const response = await apiClient.post<TokenResponse>("/auth/login", {
      email,
      password,
    });
    return response.data;
  },

  logout: async (refreshToken: string): Promise<void> => {
    await apiClient.post("/auth/logout", {
      refresh_token: refreshToken,
    });
  },

  getMe: async (): Promise<User> => {
    const response = await apiClient.get<User>("/auth/me");
    return response.data;
  },

  listActiveTrips: async (busId?: string): Promise<Trip[]> => {
    const params: Record<string, string> = { status: "ACTIVE" };
    if (busId) {
      params.bus_id = busId;
    }
    const response = await apiClient.get<Trip[]>("/trips", { params });
    return response.data;
  },

  getTripById: async (tripId: string): Promise<Trip> => {
    const response = await apiClient.get<Trip>(`/trips/${tripId}`);
    return response.data;
  },

  getActiveTripByBus: async (busId: string): Promise<Trip> => {
    const response = await apiClient.get<Trip>(`/trips/active/by-bus/${busId}`);
    return response.data;
  },

  /**
   * Reconnection & startup state recovery:
   * Retrieves all authoritative issued tickets on the specified trip directly from DB.
   */
  recoverTripTickets: async (tripId: string): Promise<SyncTicketEvent[]> => {
    const response = await apiClient.get<SyncTicketEvent[]>(`/sync/trips/${tripId}/tickets`);
    return response.data;
  },

  /**
   * Conductor authoritative ticket validation endpoint:
   * Validates if a ticket is issued, belongs to this operational trip/route,
   * not cancelled or expired, and returns full boarding criteria.
   */
  validateTicketForBoarding: async (ticketNumber: string): Promise<TicketValidationResponse> => {
    const response = await apiClient.get<TicketValidationResponse>(`/tickets/validate/${encodeURIComponent(ticketNumber)}`);
    return response.data;
  },

  getRouteById: async (routeId: string): Promise<Route> => {
    const response = await apiClient.get<Route>(`/routes/${routeId}`);
    return response.data;
  },

  getBusById: async (busId: string): Promise<Bus> => {
    const response = await apiClient.get<Bus>(`/buses/${busId}`);
    return response.data;
  },
};
