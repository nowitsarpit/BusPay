import { apiClient } from "./client";
import { FareCalculateRequest, FareCalculateResponse } from "../types/api";

export const fareApi = {
  /**
   * Authoritative backend fare calculation.
   * Client provides route, boarding stop, destination stop.
   * Server determines distance and active tariff policy.
   */
  calculateFare: async (params: FareCalculateRequest): Promise<FareCalculateResponse> => {
    const response = await apiClient.post<FareCalculateResponse>("/fares/calculate", params);
    return response.data;
  },
};
