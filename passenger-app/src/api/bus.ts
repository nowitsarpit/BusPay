import { apiClient } from "./client";
import { Bus, Route, Trip } from "../types/api";

export const busApi = {
  /**
   * Resolves physical bus from static vehicle QR code.
   * Enforces backend domain rule: QR identifies physical vehicle, not ticket or trip.
   */
  resolveBusFromQr: async (qrCode: string): Promise<Bus> => {
    const response = await apiClient.get<Bus>(`/buses/resolve-qr/${encodeURIComponent(qrCode)}`);
    return response.data;
  },

  /**
   * Resolves current operational trip running on a physical bus.
   * Path: QR -> Bus -> Active Trip.
   */
  getActiveTripByBus: async (busId: string): Promise<Trip> => {
    const response = await apiClient.get<Trip>(`/trips/active/by-bus/${busId}`);
    return response.data;
  },

  /**
   * Retrieves route details with all sequential stops and canonical distances.
   */
  getRouteById: async (routeId: string): Promise<Route> => {
    const response = await apiClient.get<Route>(`/routes/${routeId}`);
    return response.data;
  },
};
