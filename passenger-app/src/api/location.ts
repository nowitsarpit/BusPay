import { apiClient } from "./client";
import { RoutePosition } from "../types/api";

export const locationApi = {
  /**
   * Retrieves geodesic route corridor positioning, nearest stop, and next stop.
   * Provides authoritative boarding context for the passenger.
   */
  getTripPosition: async (tripId: string): Promise<RoutePosition> => {
    const response = await apiClient.get<RoutePosition>(`/location/trip/${tripId}/position`);
    return response.data;
  },
};
