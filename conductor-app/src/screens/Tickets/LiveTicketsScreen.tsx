import React, { useState, useEffect } from "react";
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  TextInput,
  TouchableOpacity,
  RefreshControl,
} from "react-native";
import { useConductorAuth } from "../../context/ConductorAuthContext";
import { conductorApi } from "../../api/conductor";
import { conductorWs } from "../../services/websocket";
import { SyncTicketEvent } from "../../types/api";

export const LiveTicketsScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const { activeTrip } = useConductorAuth();
  const [tickets, setTickets] = useState<SyncTicketEvent[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [isRefreshing, setIsRefreshing] = useState(false);

  const fetchTickets = async () => {
    if (!activeTrip) return;
    try {
      const recovered = await conductorApi.recoverTripTickets(activeTrip.id);
      setTickets(recovered);
    } catch (err) {
      console.warn("Failed to fetch trip tickets:", err);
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

  const filteredTickets = tickets.filter((t) => {
    const q = searchQuery.toLowerCase().trim();
    if (!q) return true;
    return (
      t.ticket_number.toLowerCase().includes(q) ||
      t.boarding_stop_name.toLowerCase().includes(q) ||
      t.destination_stop_name.toLowerCase().includes(q)
    );
  });

  const renderTicketCard = ({ item }: { item: SyncTicketEvent }) => {
    const timeFormatted = item.issued_at
      ? new Date(item.issued_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
      : "Just now";

    return (
      <View style={styles.ticketCard}>
        <View style={styles.cardHeader}>
          <View>
            <Text style={styles.ticketNumber}>{item.ticket_number}</Text>
            <Text style={styles.issuedTime}>Issued {timeFormatted}</Text>
          </View>
          <View style={styles.passengerBadge}>
            <Text style={styles.passengerText}>
              👥 {item.passenger_count} {item.passenger_count > 1 ? "Passengers" : "Passenger"}
            </Text>
          </View>
        </View>

        <View style={styles.routeCorridor}>
          <View style={styles.corridorStop}>
            <View style={[styles.stopDot, { backgroundColor: "#10b981" }]} />
            <Text style={styles.stopName} numberOfLines={1}>
              {item.boarding_stop_name}
            </Text>
          </View>
          <Text style={styles.arrowIcon}>→</Text>
          <View style={styles.corridorStop}>
            <View style={[styles.stopDot, { backgroundColor: "#ef4444" }]} />
            <Text style={styles.stopName} numberOfLines={1}>
              {item.destination_stop_name}
            </Text>
          </View>
        </View>

        <View style={styles.cardFooter}>
          <Text style={styles.fareAmount}>₹{parseFloat(item.total_fare || "0").toFixed(2)}</Text>
          <TouchableOpacity
            style={styles.verifyButton}
            onPress={() =>
              navigation.navigate("VerifyPass", {
                prefillTicketNumber: item.ticket_number,
              })
            }
          >
            <Text style={styles.verifyButtonText}>Verify Pass</Text>
          </TouchableOpacity>
        </View>
      </View>
    );
  };

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.headerTitle}>Live Trip Tickets</Text>
        <Text style={styles.headerSub}>
          {tickets.length} total tickets issued on active trip
        </Text>
      </View>

      <View style={styles.searchContainer}>
        <TextInput
          style={styles.searchInput}
          placeholder="Filter by ticket number or stop..."
          placeholderTextColor="#64748b"
          value={searchQuery}
          onChangeText={setSearchQuery}
        />
      </View>

      <FlatList
        data={filteredTickets}
        keyExtractor={(item) => item.ticket_id || item.ticket_number}
        renderItem={renderTicketCard}
        contentContainerStyle={styles.listContent}
        refreshControl={
          <RefreshControl refreshing={isRefreshing} onRefresh={onRefresh} tintColor="#38bdf8" />
        }
        ListEmptyComponent={
          <View style={styles.emptyContainer}>
            <Text style={styles.emptyTitle}>No tickets found</Text>
            <Text style={styles.emptySub}>
              {tickets.length === 0
                ? "Waiting for passenger self-ticketing events..."
                : "No tickets matching your filter query."}
            </Text>
          </View>
        }
      />
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#090d16",
  },
  header: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: "#1e293b",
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
  searchContainer: {
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  searchInput: {
    backgroundColor: "#111827",
    borderRadius: 10,
    padding: 12,
    color: "#f8fafc",
    fontSize: 14,
    borderWidth: 1,
    borderColor: "#1f2937",
  },
  listContent: {
    padding: 16,
    paddingTop: 4,
    gap: 12,
  },
  ticketCard: {
    backgroundColor: "#111827",
    borderRadius: 14,
    padding: 16,
    borderWidth: 1,
    borderColor: "#1f2937",
  },
  cardHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
    marginBottom: 12,
  },
  ticketNumber: {
    fontSize: 15,
    fontWeight: "800",
    color: "#f8fafc",
    letterSpacing: 0.5,
  },
  issuedTime: {
    fontSize: 11,
    color: "#64748b",
    marginTop: 2,
  },
  passengerBadge: {
    backgroundColor: "#1e293b",
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 8,
  },
  passengerText: {
    color: "#38bdf8",
    fontSize: 11,
    fontWeight: "700",
  },
  routeCorridor: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: "#0f172a",
    padding: 10,
    borderRadius: 8,
    marginBottom: 12,
  },
  corridorStop: {
    flex: 1,
    flexDirection: "row",
    alignItems: "center",
  },
  stopDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    marginRight: 6,
  },
  stopName: {
    color: "#cbd5e1",
    fontSize: 12,
    fontWeight: "600",
  },
  arrowIcon: {
    color: "#64748b",
    fontSize: 14,
    marginHorizontal: 8,
  },
  cardFooter: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  fareAmount: {
    fontSize: 16,
    fontWeight: "800",
    color: "#34d399",
  },
  verifyButton: {
    backgroundColor: "#0284c7",
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 8,
  },
  verifyButtonText: {
    color: "#ffffff",
    fontSize: 12,
    fontWeight: "700",
  },
  emptyContainer: {
    alignItems: "center",
    paddingVertical: 60,
  },
  emptyTitle: {
    fontSize: 16,
    fontWeight: "700",
    color: "#94a3b8",
  },
  emptySub: {
    fontSize: 12,
    color: "#64748b",
    marginTop: 6,
    textAlign: "center",
    maxWidth: 240,
  },
});
