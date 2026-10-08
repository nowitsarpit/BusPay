import { apiClient } from "./client";
import { TokenResponse, User } from "../types/api";

export const authApi = {
  login: async (email: string, password: string): Promise<TokenResponse> => {
    const response = await apiClient.post<TokenResponse>("/auth/login", {
      email,
      password,
    });
    return response.data;
  },

  register: async (
    name: string,
    email: string,
    phone: string,
    password: string
  ): Promise<User> => {
    const response = await apiClient.post<User>("/auth/register", {
      name,
      email,
      phone,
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
};
