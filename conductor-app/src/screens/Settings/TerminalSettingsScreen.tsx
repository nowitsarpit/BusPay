import React, { useState } from "react";
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  TextInput,
  Alert,
  ScrollView,
} from "react-native";
import { useConductorAuth } from "../../context/ConductorAuthContext";
import { apiClient, setApiBaseUrl, getWsBaseUrl } from "../../api/client";
import { conductorWs } from "../../services/websocket";

export const TerminalSettingsScreen: React.FC = () => {
  const {
    user,
    deviceIdentifier,
    connectionStatus,
    accessToken,
    logout,
    setDeviceIdentifierState,
    refreshTripContext,
  } = useConductorAuth();

  const [devIdInput, setDevIdInput] = useState(deviceIdentifier);
  const [apiUrl, setApiUrl] = useState(apiClient.defaults.baseURL || "");

  const handleUpdateDevice = async () => {
    if (!devIdInput.trim()) {
      Alert.alert("Error", "Device identifier cannot be empty.");
      return;
    }
    await setDeviceIdentifierState(devIdInput.trim());
    Alert.alert("Success", `Device updated to: ${devIdInput.trim()}`);
  };

  const handleUpdateApiUrl = async () => {
    try {
      await setApiBaseUrl(apiUrl.trim());
      Alert.alert("Success", `API endpoint set to: ${apiUrl.trim()}`);
    } catch {
      Alert.alert("Error", "Failed to update API URL.");
    }
  };

  const handleReconnectWs = () => {
    if (accessToken) {
      conductorWs.disconnect();
      conductorWs.connect(deviceIdentifier, accessToken);
      Alert.alert("Reconnecting", "Triggered manual WebSocket reconnection.");
    }
  };

  const handleLogout = () => {
    Alert.alert("Conductor Sign Out", "Are you sure you want to disconnect this terminal session?", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Sign Out",
        style: "destructive",
        onPress: () => logout(),
      },
    ]);
  };

  return (
    <ScrollView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Terminal Settings</Text>
        <Text style={styles.subtitle}>Conductor profile & hardware terminal configuration</Text>
      </View>

      {/* Conductor User Card */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>AUTHENTICATED STAFF</Text>
        <Text style={styles.userName}>{user?.name || "Transit Conductor"}</Text>
        <Text style={styles.userEmail}>{user?.email}</Text>
        <View style={styles.roleBadge}>
          <Text style={styles.roleText}>{user?.role || "CONDUCTOR"}</Text>
        </View>
      </View>

      {/* Device Identifier Configuration */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>POS HARDWARE IDENTIFIER</Text>
        <Text style={styles.cardDescription}>
          The unique serial/identifier of the physical terminal mapped to the bus in the database.
        </Text>
        <TextInput
          style={styles.input}
          value={devIdInput}
          onChangeText={setDevIdInput}
          autoCapitalize="characters"
        />
        <TouchableOpacity style={styles.actionButton} onPress={handleUpdateDevice}>
          <Text style={styles.actionButtonText}>Update Device ID</Text>
        </TouchableOpacity>
      </View>

      {/* WebSocket Diagnostics */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>REAL-TIME SYNC DIAGNOSTICS</Text>
        <View style={styles.diagRow}>
          <Text style={styles.diagLabel}>Socket Status:</Text>
          <Text
            style={[
              styles.diagValue,
              { color: connectionStatus === "CONNECTED" ? "#10b981" : "#ef4444" },
            ]}
          >
            {connectionStatus}
          </Text>
        </View>
        <View style={styles.diagRow}>
          <Text style={styles.diagLabel}>WS Gateway:</Text>
          <Text style={styles.diagValue} numberOfLines={1}>
            {getWsBaseUrl()}
          </Text>
        </View>
        <View style={styles.buttonRow}>
          <TouchableOpacity style={styles.secondaryButton} onPress={handleReconnectWs}>
            <Text style={styles.secondaryButtonText}>🔄 Reconnect Socket</Text>
          </TouchableOpacity>
          <TouchableOpacity style={styles.secondaryButton} onPress={refreshTripContext}>
            <Text style={styles.secondaryButtonText}>🚌 Resync Trip</Text>
          </TouchableOpacity>
        </View>
      </View>

      {/* API Endpoint Configuration */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>BACKEND API ENDPOINT</Text>
        <TextInput
          style={styles.input}
          value={apiUrl}
          onChangeText={setApiUrl}
          autoCapitalize="none"
          autoCorrect={false}
        />
        <TouchableOpacity style={styles.actionButton} onPress={handleUpdateApiUrl}>
          <Text style={styles.actionButtonText}>Save API URL</Text>
        </TouchableOpacity>
      </View>

      {/* Sign Out Button */}
      <TouchableOpacity style={styles.logoutButton} onPress={handleLogout}>
        <Text style={styles.logoutButtonText}>Disconnect & Sign Out</Text>
      </TouchableOpacity>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#090d16",
    padding: 16,
  },
  header: {
    paddingVertical: 12,
    marginBottom: 12,
  },
  title: {
    fontSize: 24,
    fontWeight: "800",
    color: "#f8fafc",
  },
  subtitle: {
    fontSize: 13,
    color: "#94a3b8",
    marginTop: 2,
  },
  card: {
    backgroundColor: "#111827",
    borderRadius: 14,
    padding: 16,
    borderWidth: 1,
    borderColor: "#1f2937",
    marginBottom: 16,
  },
  cardTitle: {
    color: "#64748b",
    fontSize: 11,
    fontWeight: "700",
    letterSpacing: 1,
    marginBottom: 8,
  },
  cardDescription: {
    color: "#94a3b8",
    fontSize: 12,
    marginBottom: 12,
    lineHeight: 16,
  },
  userName: {
    fontSize: 18,
    fontWeight: "800",
    color: "#f8fafc",
  },
  userEmail: {
    fontSize: 13,
    color: "#94a3b8",
    marginTop: 2,
    marginBottom: 10,
  },
  roleBadge: {
    backgroundColor: "#0284c7",
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
    alignSelf: "flex-start",
  },
  roleText: {
    color: "#ffffff",
    fontSize: 11,
    fontWeight: "800",
  },
  input: {
    backgroundColor: "#1e293b",
    borderRadius: 8,
    padding: 12,
    color: "#f8fafc",
    fontSize: 14,
    borderWidth: 1,
    borderColor: "#334155",
    marginBottom: 10,
  },
  actionButton: {
    backgroundColor: "#0284c7",
    padding: 12,
    borderRadius: 8,
    alignItems: "center",
  },
  actionButtonText: {
    color: "#ffffff",
    fontSize: 13,
    fontWeight: "700",
  },
  diagRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    paddingVertical: 6,
    borderBottomWidth: 1,
    borderBottomColor: "#1e293b",
  },
  diagLabel: {
    color: "#94a3b8",
    fontSize: 12,
  },
  diagValue: {
    fontSize: 12,
    fontWeight: "700",
    color: "#f8fafc",
  },
  buttonRow: {
    flexDirection: "row",
    gap: 10,
    marginTop: 12,
  },
  secondaryButton: {
    flex: 1,
    backgroundColor: "#1e293b",
    padding: 10,
    borderRadius: 8,
    alignItems: "center",
    borderWidth: 1,
    borderColor: "#334155",
  },
  secondaryButtonText: {
    color: "#f8fafc",
    fontSize: 12,
    fontWeight: "600",
  },
  logoutButton: {
    backgroundColor: "#450a0a",
    borderColor: "#ef4444",
    borderWidth: 1,
    borderRadius: 12,
    padding: 16,
    alignItems: "center",
    marginBottom: 40,
    marginTop: 8,
  },
  logoutButtonText: {
    color: "#fca5a5",
    fontSize: 15,
    fontWeight: "700",
  },
});
