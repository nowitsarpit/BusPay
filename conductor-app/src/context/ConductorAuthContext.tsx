import React, { createContext, useContext, useState, useEffect } from "react";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { User, Trip, Bus } from "../types/api";
import { conductorApi } from "../api/conductor";
import { STORAGE_KEYS } from "../api/client";
import { conductorWs, ConnectionStatus } from "../services/websocket";

interface ConductorAuthContextType {
  user: User | null;
  accessToken: string | null;
  deviceIdentifier: string;
  activeTrip: Trip | null;
  assignedBus: Bus | null;
  isLoading: boolean;
  connectionStatus: ConnectionStatus;
  statusMessage: string | null;
  login: (email: string, password: string, deviceId: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshTripContext: () => Promise<void>;
  setDeviceIdentifierState: (id: string) => Promise<void>;
}

const ConductorAuthContext = createContext<ConductorAuthContextType | undefined>(undefined);

export const ConductorAuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [deviceIdentifier, setDeviceIdentifier] = useState<string>("DEV-SYNC-POS-01");
  const [activeTrip, setActiveTrip] = useState<Trip | null>(null);
  const [assignedBus, setAssignedBus] = useState<Bus | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>("DISCONNECTED");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  // Monitor WebSocket status
  useEffect(() => {
    const unsubscribe = conductorWs.onStatusChange((status, message) => {
      setConnectionStatus(status);
      if (message !== undefined) {
        setStatusMessage(message);
      }
    });
    return () => unsubscribe();
  }, []);

  // Restore session from AsyncStorage
  useEffect(() => {
    const initializeSession = async () => {
      try {
        const [storedToken, storedUser, storedDevice] = await Promise.all([
          AsyncStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN),
          AsyncStorage.getItem(STORAGE_KEYS.USER_DATA),
          AsyncStorage.getItem(STORAGE_KEYS.DEVICE_IDENTIFIER),
        ]);

        if (storedDevice) {
          setDeviceIdentifier(storedDevice);
        }

        if (storedToken && storedUser) {
          setAccessToken(storedToken);
          const parsedUser = JSON.parse(storedUser);
          setUser(parsedUser);

          // Verify user role
          if (parsedUser.role !== "CONDUCTOR" && parsedUser.role !== "ADMIN" && parsedUser.role !== "SUPER_ADMIN") {
            await logout();
            return;
          }

          // Fetch fresh operational trip context
          try {
            await resolveTripForDevice(storedDevice || "DEV-SYNC-POS-01", storedToken);
          } catch (e) {
            console.warn("Could not resolve initial trip context:", e);
          }
        }
      } catch (err) {
        console.warn("Error restoring conductor session:", err);
      } finally {
        setIsLoading(false);
      }
    };

    initializeSession();
  }, []);

  const resolveTripForDevice = async (devId: string, token: string) => {
    try {
      const activeTrips = await conductorApi.listActiveTrips();
      if (activeTrips.length > 0) {
        const currentTrip = activeTrips[0];
        setActiveTrip(currentTrip);
        if (currentTrip.bus) {
          setAssignedBus(currentTrip.bus);
        } else if (currentTrip.bus_id) {
          const bus = await conductorApi.getBusById(currentTrip.bus_id);
          setAssignedBus(bus);
        }
        await AsyncStorage.setItem(STORAGE_KEYS.ACTIVE_TRIP_ID, currentTrip.id);
        // Connect WebSocket
        conductorWs.connect(devId, token);
      } else {
        setActiveTrip(null);
        setAssignedBus(null);
      }
    } catch (err) {
      console.warn("Failed to resolve active trip:", err);
    }
  };

  const login = async (email: string, password: string, devId: string) => {
    setIsLoading(true);
    try {
      const response = await conductorApi.login(email, password);

      if (response.user.role !== "CONDUCTOR" && response.user.role !== "ADMIN" && response.user.role !== "SUPER_ADMIN") {
        throw new Error("Access denied: Account role is not CONDUCTOR or authorized transit staff.");
      }

      setAccessToken(response.access_token);
      setUser(response.user);
      setDeviceIdentifier(devId);

      await Promise.all([
        AsyncStorage.setItem(STORAGE_KEYS.ACCESS_TOKEN, response.access_token),
        AsyncStorage.setItem(STORAGE_KEYS.REFRESH_TOKEN, response.refresh_token),
        AsyncStorage.setItem(STORAGE_KEYS.USER_DATA, JSON.stringify(response.user)),
        AsyncStorage.setItem(STORAGE_KEYS.DEVICE_IDENTIFIER, devId),
      ]);

      await resolveTripForDevice(devId, response.access_token);
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    setIsLoading(true);
    try {
      conductorWs.disconnect();
      const refreshToken = await AsyncStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN);
      if (refreshToken) {
        try {
          await conductorApi.logout(refreshToken);
        } catch {
          // Ignore backend logout error
        }
      }
      await Promise.all([
        AsyncStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN),
        AsyncStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN),
        AsyncStorage.removeItem(STORAGE_KEYS.USER_DATA),
        AsyncStorage.removeItem(STORAGE_KEYS.ACTIVE_TRIP_ID),
      ]);
      setAccessToken(null);
      setUser(null);
      setActiveTrip(null);
      setAssignedBus(null);
      setConnectionStatus("DISCONNECTED");
      setStatusMessage(null);
    } finally {
      setIsLoading(false);
    }
  };

  const refreshTripContext = async () => {
    if (!accessToken) return;
    setIsLoading(true);
    try {
      await resolveTripForDevice(deviceIdentifier, accessToken);
    } finally {
      setIsLoading(false);
    }
  };

  const setDeviceIdentifierState = async (newId: string) => {
    setDeviceIdentifier(newId);
    await AsyncStorage.setItem(STORAGE_KEYS.DEVICE_IDENTIFIER, newId);
    if (accessToken) {
      conductorWs.disconnect();
      conductorWs.connect(newId, accessToken);
    }
  };

  return (
    <ConductorAuthContext.Provider
      value={{
        user,
        accessToken,
        deviceIdentifier,
        activeTrip,
        assignedBus,
        isLoading,
        connectionStatus,
        statusMessage,
        login,
        logout,
        refreshTripContext,
        setDeviceIdentifierState,
      }}
    >
      {children}
    </ConductorAuthContext.Provider>
  );
};

export const useConductorAuth = (): ConductorAuthContextType => {
  const context = useContext(ConductorAuthContext);
  if (!context) {
    throw new Error("useConductorAuth must be used within a ConductorAuthProvider");
  }
  return context;
};
