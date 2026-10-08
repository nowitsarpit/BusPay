import React from "react";
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  ScrollView,
  Alert,
} from "react-native";
import { useAuth } from "../../context/AuthContext";
import { apiClient } from "../../api/client";

export const ProfileScreen: React.FC = () => {
  const { user, logout } = useAuth();

  const handleLogout = () => {
    Alert.alert("Confirm Logout", "Are you sure you want to log out of BusPay?", [
      { text: "Cancel", style: "cancel" },
      { text: "Log Out", style: "destructive", onPress: logout },
    ]);
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.scrollContent}>
      {/* Header */}
      <View style={styles.header}>
        <View style={styles.avatar}>
          <Text style={styles.avatarText}>
            {user?.name ? user.name.charAt(0).toUpperCase() : "P"}
          </Text>
        </View>
        <Text style={styles.userName}>{user?.name || "Passenger"}</Text>
        <View style={styles.roleBadge}>
          <Text style={styles.roleText}>{user?.role || "PASSENGER"}</Text>
        </View>
      </View>

      {/* Account Info Card */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>Account Details</Text>

        <View style={styles.infoRow}>
          <Text style={styles.label}>Email Address</Text>
          <Text style={styles.val}>{user?.email || "--"}</Text>
        </View>

        <View style={styles.infoRow}>
          <Text style={styles.label}>Phone Number</Text>
          <Text style={styles.val}>{user?.phone || "--"}</Text>
        </View>

        <View style={styles.infoRow}>
          <Text style={styles.label}>Account Status</Text>
          <Text style={[styles.val, { color: "#10B981" }]}>{user?.status || "ACTIVE"}</Text>
        </View>

        <View style={styles.infoRow}>
          <Text style={styles.label}>Member Since</Text>
          <Text style={styles.val}>
            {user?.created_at ? new Date(user.created_at).toLocaleDateString() : "--"}
          </Text>
        </View>
      </View>

      {/* Connection Endpoint */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>Transit Gateway Endpoint</Text>
        <Text style={styles.endpointVal}>{apiClient.defaults.baseURL}</Text>
      </View>

      {/* Logout Action */}
      <TouchableOpacity style={styles.logoutBtn} onPress={handleLogout}>
        <Text style={styles.logoutBtnText}>Log Out of BusPay</Text>
      </TouchableOpacity>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#090D16",
  },
  scrollContent: {
    padding: 20,
    paddingBottom: 40,
  },
  header: {
    alignItems: "center",
    marginBottom: 24,
  },
  avatar: {
    width: 72,
    height: 72,
    borderRadius: 36,
    backgroundColor: "#2563EB",
    justifyContent: "center",
    alignItems: "center",
    marginBottom: 12,
  },
  avatarText: {
    color: "#FFFFFF",
    fontSize: 32,
    fontWeight: "900",
  },
  userName: {
    color: "#F8FAFC",
    fontSize: 22,
    fontWeight: "800",
  },
  roleBadge: {
    backgroundColor: "#1E293B",
    paddingHorizontal: 12,
    paddingVertical: 4,
    borderRadius: 12,
    marginTop: 6,
  },
  roleText: {
    color: "#38BDF8",
    fontSize: 11,
    fontWeight: "800",
    letterSpacing: 0.5,
  },
  card: {
    backgroundColor: "#131B2E",
    borderRadius: 20,
    padding: 20,
    borderWidth: 1,
    borderColor: "#1E293B",
    marginBottom: 16,
    gap: 12,
  },
  cardTitle: {
    color: "#F8FAFC",
    fontSize: 16,
    fontWeight: "700",
    marginBottom: 4,
  },
  infoRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  label: {
    color: "#94A3B8",
    fontSize: 13,
  },
  val: {
    color: "#E2E8F0",
    fontSize: 13,
    fontWeight: "600",
  },
  endpointVal: {
    color: "#64748B",
    fontSize: 12,
    fontFamily: "monospace",
  },
  logoutBtn: {
    backgroundColor: "#450A0A",
    borderWidth: 1,
    borderColor: "#DC2626",
    borderRadius: 16,
    paddingVertical: 16,
    alignItems: "center",
    marginTop: 8,
  },
  logoutBtnText: {
    color: "#FCA5A5",
    fontSize: 15,
    fontWeight: "700",
  },
});
