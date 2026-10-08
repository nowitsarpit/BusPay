import React, { useState, useEffect } from "react";
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  RefreshControl,
  ActivityIndicator,
} from "react-native";
import { useConductorAuth } from "../../context/ConductorAuthContext";
import { conductorApi } from "../../api/conductor";
import { conductorWs } from "../../services/websocket";
import { SyncTicketEvent } from "../../types/api";

export const TripOverviewScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const {
    user,
    activeTrip,
    assignedBus,
    deviceIdentifier,
    connectionStatus,
    statusMessage,
    refreshTripContext,
  } = useConductorAuth();

  const [tickets, setTickets] = useState<SyncTicketEvent[]>([]);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);

  // Load authoritative trip tickets from database (State Recovery)
  const loadTripTickets = async () => {
    if (!activeTrip) return;
    try {
      const recoveredTickets = await conductorApi.recoverTripTickets(activeTrip.id);
      setTickets(recoveredTickets);
    } catch (err) {
      console.warn("Failed to recover trip tickets:", err);
    }
  };

  useEffect(() => {
    loadTripTickets();

    // Listen for new real-time tickets arriving over WebSocket
    const unsubTicket = conductorWs.onTicketIssued((newTicket) => {
      setTickets((prev) => {
        // Prevent duplicate events
        if (prev.some((t) => t.ticket_number === newTicket.ticket_number)) {
          return prev;
        }
        return [newTicket, ...prev];
      });
    });

    // Listen for latency benchmark acks
    const unsubAck = conductorWs.onAckRecorded((_id, latency) => {
      setLatencyMs(latency);
    });

    return () => {
      unsubTicket();
      unsubAck();
    };
  }, [activeTrip?.id]);

  const handleRefresh = async () => {
    setIsRefreshing(true);
    await Promise.all([refreshTripContext(), loadTripTickets()]);
    setIsRefreshing(false);
  };

  const totalPassengers = tickets.reduce((sum, t) => sum + (t.passenger_count || 1), 0);
  const totalRevenue = tickets.reduce((sum, t) => sum + parseFloat(t.total_fare || "0"), 0);

  const getStatusColor = () => {
    switch (connectionStatus) {
      case "CONNECTED":
        return "#10b981";
      case "RECONNECTING":
        return "#f59e0b";
      case "CONNECTING":
        return "#38bdf8";
      default:
        return "#ef4444";
    }
  };

  return (
    <ScrollView
      style={styles.container}
      refreshControl={
        <RefreshControl refreshing={isRefreshing} onRefresh={handleRefresh} tintColor="#38bdf8" />
      }
    >
      <View style={styles.topBar}>
        <View>
          <Text style={styles.conductorName}>{user?.name || "Transit Conductor"}</Text>
          <Text style={styles.deviceLabel}>Device: {deviceIdentifier}</Text>
        </View>
        <View style={[styles.statusBadge, { borderColor: getStatusColor() }]}>
          <View style={[styles.statusDot, { backgroundColor: getStatusColor() }]} />
          <Text style={[styles.statusText, { color: getStatusColor() }]}>
            {connectionStatus}
          </Text>
        </View>
      </View>

      {statusMessage && connectionStatus !== "CONNECTED" && (
        <View style={styles.noticeBox}>
          <Text style={styles.noticeText}>{statusMessage}</Text>
        </View>
      )}

      {/* Latency benchmark card */}
      {latencyMs !== null && connectionStatus === "CONNECTED" && (
        <View style={styles.latencyBanner}>
          <Text style={styles.latencyText}>
            ⚡ Sync Latency: <Text style={styles.latencyHighlight}>{latencyMs.toFixed(1)} ms</Text> (KSCST benchmark recorded)
          </Text>
        </View>
      )}

      {/* Vehicle & Trip Assignment */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>ASSIGNED VEHICLE & CORRIDOR</Text>
        {activeTrip ? (
          <View style={styles.tripDetails}>
            <View style={styles.row}>
              <Text style={styles.label}>Fleet Number</Text>
              <Text style={styles.valueHighlight}>{assignedBus?.fleet_number || "KA-01-SYNC-88"}</Text>
            </View>
            <View style={styles.row}>
              <Text style={styles.label}>License Plate</Text>
              <Text style={styles.value}>{assignedBus?.registration_number || "KA01SYNC88"}</Text>
            </View>
            <View style={styles.row}>
              <Text style={styles.label}>Route</Text>
              <Text style={styles.valueHighlight}>
                {activeTrip.route?.route_number ? `Line ${activeTrip.route.route_number}` : "Main Line Corridor"}
              </Text>
            </View>
            <View style={styles.row}>
              <Text style={styles.label}>Trip Operational Status</Text>
              <View style={styles.activeTag}>
                <Text style={styles.activeTagText}>{activeTrip.status}</Text>
              </View>
            </View>
          </View>
        ) : (
          <View style={styles.emptyState}>
            <Text style={styles.emptyText}>No active trip currently assigned to this bus.</Text>
            <TouchableOpacity style={styles.retryButton} onPress={handleRefresh}>
              <Text style={styles.retryButtonText}>Refresh Trip Assignment</Text>
            </TouchableOpacity>
          </View>
        )}
      </View>

      {/* Live Operational Metrics */}
      <View style={styles.metricsGrid}>
        <View style={styles.metricCard}>
          <Text style={styles.metricNumber}>{totalPassengers}</Text>
          <Text style={styles.metricLabel}>Onboard Passengers</Text>
        </View>
        <View style={styles.metricCard}>
          <Text style={styles.metricNumber}>{tickets.length}</Text>
          <Text style={styles.metricLabel}>Tickets Issued</Text>
        </View>
        <View style={styles.metricCard}>
          <Text style={styles.metricNumber}>₹{totalRevenue.toFixed(0)}</Text>
          <Text style={styles.metricLabel}>Trip Revenue</Text>
        </View>
      </View>

      {/* Quick Action Navigation */}
      <View style={styles.actionsSection}>
        <TouchableOpacity
          style={styles.primaryActionButton}
          onPress={() => navigation.navigate("VerifyPass")}
        >
          <Text style={styles.primaryActionText}>🔍 Verify Passenger Pass</Text>
          <Text style={styles.primaryActionSub}>Scan QR or input ticket reference</Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={styles.secondaryActionButton}
          onPress={() => navigation.navigate("LiveTickets")}
        >
          <Text style={styles.secondaryActionText}>📋 View Real-Time Ticket Feed ({tickets.length})</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#090d16",
    padding: 16,
  },
  topBar: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingVertical: 16,
    borderBottomWidth: 1,
    borderBottomColor: "#1e293b",
    marginBottom: 16,
  },
  conductorName: {
    fontSize: 20,
    fontWeight: "800",
    color: "#f8fafc",
  },
  deviceLabel: {
    fontSize: 12,
    color: "#64748b",
    marginTop: 2,
  },
  statusBadge: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 20,
    borderWidth: 1,
    backgroundColor: "#0f172a",
  },
  statusDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: 6,
  },
  statusText: {
    fontSize: 11,
    fontWeight: "700",
  },
  noticeBox: {
    backgroundColor: "#1e293b",
    padding: 10,
    borderRadius: 8,
    marginBottom: 12,
  },
  noticeText: {
    color: "#94a3b8",
    fontSize: 12,
    textAlign: "center",
  },
  latencyBanner: {
    backgroundColor: "#064e3b",
    borderColor: "#10b981",
    borderWidth: 1,
    borderRadius: 8,
    padding: 10,
    marginBottom: 16,
  },
  latencyText: {
    color: "#a7f3d0",
    fontSize: 12,
    textAlign: "center",
    fontWeight: "600",
  },
  latencyHighlight: {
    color: "#ffffff",
    fontWeight: "800",
  },
  card: {
    backgroundColor: "#111827",
    borderRadius: 16,
    padding: 18,
    borderWidth: 1,
    borderColor: "#1f2937",
    marginBottom: 16,
  },
  cardTitle: {
    color: "#64748b",
    fontSize: 11,
    fontWeight: "700",
    letterSpacing: 1,
    marginBottom: 12,
  },
  tripDetails: {
    gap: 10,
  },
  row: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  label: {
    color: "#94a3b8",
    fontSize: 13,
  },
  value: {
    color: "#f8fafc",
    fontSize: 14,
    fontWeight: "600",
  },
  valueHighlight: {
    color: "#38bdf8",
    fontSize: 15,
    fontWeight: "700",
  },
  activeTag: {
    backgroundColor: "#064e3b",
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
  },
  activeTagText: {
    color: "#34d399",
    fontSize: 11,
    fontWeight: "700",
  },
  emptyState: {
    alignItems: "center",
    paddingVertical: 16,
  },
  emptyText: {
    color: "#64748b",
    fontSize: 13,
    marginBottom: 12,
  },
  retryButton: {
    backgroundColor: "#0284c7",
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 8,
  },
  retryButtonText: {
    color: "#ffffff",
    fontSize: 13,
    fontWeight: "600",
  },
  metricsGrid: {
    flexDirection: "row",
    gap: 10,
    marginBottom: 16,
  },
  metricCard: {
    flex: 1,
    backgroundColor: "#111827",
    borderRadius: 12,
    padding: 14,
    alignItems: "center",
    borderWidth: 1,
    borderColor: "#1f2937",
  },
  metricNumber: {
    fontSize: 22,
    fontWeight: "800",
    color: "#f8fafc",
    marginBottom: 4,
  },
  metricLabel: {
    fontSize: 11,
    color: "#64748b",
    fontWeight: "600",
    textAlign: "center",
  },
  actionsSection: {
    gap: 12,
    marginBottom: 32,
  },
  primaryActionButton: {
    backgroundColor: "#0284c7",
    borderRadius: 12,
    padding: 16,
    alignItems: "center",
  },
  primaryActionText: {
    color: "#ffffff",
    fontSize: 16,
    fontWeight: "700",
  },
  primaryActionSub: {
    color: "#bae6fd",
    fontSize: 11,
    marginTop: 2,
  },
  secondaryActionButton: {
    backgroundColor: "#1e293b",
    borderRadius: 12,
    padding: 16,
    alignItems: "center",
    borderWidth: 1,
    borderColor: "#334155",
  },
  secondaryActionText: {
    color: "#f8fafc",
    fontSize: 14,
    fontWeight: "600",
  },
});
