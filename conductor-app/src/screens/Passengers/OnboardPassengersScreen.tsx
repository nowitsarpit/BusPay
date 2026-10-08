import React, { useState, useEffect } from "react";
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  RefreshControl,
} from "react-native";
import { useConductorAuth } from "../../context/ConductorAuthContext";
import { conductorApi } from "../../api/conductor";
import { conductorWs } from "../../services/websocket";
import { SyncTicketEvent } from "../../types/api";

export const OnboardPassengersScreen: React.FC = () => {
  const { activeTrip, assignedBus } = useConductorAuth();
  const [tickets, setTickets] = useState<SyncTicketEvent[]>([]);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const fetchTickets = async () => {
    if (!activeTrip) return;
    try {
      const recovered = await conductorApi.recoverTripTickets(activeTrip.id);
      setTickets(recovered);
    } catch (err) {
      console.warn("Failed to fetch tickets for onboard list:", err);
    }
  };

  useEffect(() => {
    fetchTickets();
    const unsubscribe = conductorWs.onTicketIssued((newEvent) => {
      setTickets((prev) => {
        if (prev.some((t) => t.ticket_number === newEvent.ticket_number)) {
          return prev;
        }
        return [newEvent, ...prev];
      });
    });
    return () => unsubscribe();
  }, [activeTrip?.id]);

  const onRefresh = async () => {
    setIsRefreshing(true);
    await fetchTickets();
    setIsRefreshing(false);
  };

  // Group tickets and count passengers by destination stop
  const destinationBreakdown = tickets.reduce(
    (acc: Record<string, { count: number; tickets: number }>, item) => {
      const dest = item.destination_stop_name || "Unknown Stop";
      if (!acc[dest]) {
        acc[dest] = { count: 0, tickets: 0 };
      }
      acc[dest].count += item.passenger_count || 1;
      acc[dest].tickets += 1;
      return acc;
    },
    {}
  );

  const totalPassengers = tickets.reduce((sum, t) => sum + (t.passenger_count || 1), 0);
  const busCapacity = assignedBus?.capacity || 50;
  const occupancyPercentage = Math.min(100, Math.round((totalPassengers / busCapacity) * 100));

  return (
    <ScrollView
      style={styles.container}
      refreshControl={
        <RefreshControl refreshing={isRefreshing} onRefresh={onRefresh} tintColor="#38bdf8" />
      }
    >
      <View style={styles.header}>
        <Text style={styles.headerTitle}>Onboard Passengers</Text>
        <Text style={styles.headerSub}>
          Live passenger load and upcoming stop alighting breakdown
        </Text>
      </View>

      {/* Bus Capacity Occupancy Card */}
      <View style={styles.occupancyCard}>
        <View style={styles.occupancyHeader}>
          <Text style={styles.occupancyLabel}>CURRENT BUS OCCUPANCY</Text>
          <Text style={styles.occupancyValue}>
            {totalPassengers} / {busCapacity} ({occupancyPercentage}%)
          </Text>
        </View>
        <View style={styles.progressBarTrack}>
          <View
            style={[
              styles.progressBarFill,
              {
                width: `${occupancyPercentage}%`,
                backgroundColor: occupancyPercentage > 90 ? "#ef4444" : "#10b981",
              },
            ]}
          />
        </View>
      </View>

      {/* Alighting Breakdown by Destination Stop */}
      <View style={styles.sectionCard}>
        <Text style={styles.sectionTitle}>UPCOMING ALIGHTING BREAKDOWN</Text>
        {Object.keys(destinationBreakdown).length > 0 ? (
          Object.entries(destinationBreakdown).map(([stopName, data], index) => (
            <View key={index} style={styles.stopRow}>
              <View style={styles.stopInfo}>
                <View style={styles.stopMarker} />
                <Text style={styles.stopName}>{stopName}</Text>
              </View>
              <View style={styles.passengerCountBadge}>
                <Text style={styles.passengerCountText}>
                  👥 {data.count} {data.count > 1 ? "passengers" : "passenger"}
                </Text>
                <Text style={styles.ticketCountText}>({data.tickets} tickets)</Text>
              </View>
            </View>
          ))
        ) : (
          <View style={styles.emptyState}>
            <Text style={styles.emptyText}>No confirmed passengers currently onboard.</Text>
          </View>
        )}
      </View>

      {/* Privacy Notice */}
      <View style={styles.noticeBox}>
        <Text style={styles.noticeText}>
          🔒 Passenger names and private payment tokens are omitted to prevent unnecessary onboard personal data exposure.
        </Text>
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
  header: {
    paddingVertical: 12,
    marginBottom: 8,
  },
  headerTitle: {
    fontSize: 22,
    fontWeight: "800",
    color: "#f8fafc",
  },
  headerSub: {
    fontSize: 12,
    color: "#94a3b8",
    marginTop: 2,
  },
  occupancyCard: {
    backgroundColor: "#111827",
    borderRadius: 14,
    padding: 16,
    borderWidth: 1,
    borderColor: "#1f2937",
    marginBottom: 16,
  },
  occupancyHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 10,
  },
  occupancyLabel: {
    color: "#64748b",
    fontSize: 11,
    fontWeight: "700",
    letterSpacing: 1,
  },
  occupancyValue: {
    color: "#f8fafc",
    fontSize: 13,
    fontWeight: "800",
  },
  progressBarTrack: {
    height: 10,
    backgroundColor: "#1e293b",
    borderRadius: 5,
    overflow: "hidden",
  },
  progressBarFill: {
    height: "100%",
    borderRadius: 5,
  },
  sectionCard: {
    backgroundColor: "#111827",
    borderRadius: 14,
    padding: 16,
    borderWidth: 1,
    borderColor: "#1f2937",
    marginBottom: 16,
  },
  sectionTitle: {
    color: "#64748b",
    fontSize: 11,
    fontWeight: "700",
    letterSpacing: 1,
    marginBottom: 14,
  },
  stopRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingVertical: 10,
    borderBottomWidth: 1,
    borderBottomColor: "#1e293b",
  },
  stopInfo: {
    flexDirection: "row",
    alignItems: "center",
    flex: 1,
  },
  stopMarker: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: "#0284c7",
    marginRight: 10,
  },
  stopName: {
    color: "#f8fafc",
    fontSize: 14,
    fontWeight: "600",
    flex: 1,
  },
  passengerCountBadge: {
    alignItems: "flex-end",
  },
  passengerCountText: {
    color: "#38bdf8",
    fontSize: 13,
    fontWeight: "700",
  },
  ticketCountText: {
    color: "#64748b",
    fontSize: 10,
    marginTop: 2,
  },
  emptyState: {
    alignItems: "center",
    paddingVertical: 24,
  },
  emptyText: {
    color: "#64748b",
    fontSize: 13,
  },
  noticeBox: {
    backgroundColor: "#0f172a",
    padding: 12,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: "#1e293b",
    marginBottom: 32,
  },
  noticeText: {
    color: "#94a3b8",
    fontSize: 11,
    lineHeight: 16,
    textAlign: "center",
  },
});
