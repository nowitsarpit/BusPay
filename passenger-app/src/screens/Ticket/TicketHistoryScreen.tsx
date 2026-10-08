import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  FlatList,
  RefreshControl,
} from "react-native";
import { Ticket } from "../../types/api";
import { ticketApi } from "../../api/ticket";

export const TicketHistoryScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);

  const fetchTickets = async () => {
    try {
      const data = await ticketApi.getMyTickets();
      setTickets(data);
    } catch (err) {
      console.error("Failed to fetch tickets:", err);
    } finally {
      setIsLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    fetchTickets();
  }, []);

  const onRefresh = () => {
    setRefreshing(true);
    fetchTickets();
  };

  const renderTicketCard = ({ item }: { item: Ticket }) => (
    <TouchableOpacity
      style={styles.card}
      onPress={() => navigation.navigate("TicketView", { ticketId: item.id })}
    >
      <View style={styles.cardTop}>
        <View>
          <Text style={styles.routeText}>Route {item.route_number_snapshot}</Text>
          <Text style={styles.refText}>{item.ticket_number}</Text>
        </View>
        <View
          style={[
            styles.statusBadge,
            item.status === "ISSUED" && styles.badgeIssued,
            item.status === "BOARDED" && styles.badgeBoarded,
            item.status === "COMPLETED" && styles.badgeCompleted,
          ]}
        >
          <Text style={styles.statusText}>{item.status}</Text>
        </View>
      </View>

      <View style={styles.journeyRow}>
        <Text style={styles.stopText} numberOfLines={1}>
          {item.boarding_stop_name_snapshot}
        </Text>
        <Text style={styles.arrowText}> ➔ </Text>
        <Text style={styles.stopText} numberOfLines={1}>
          {item.destination_stop_name_snapshot}
        </Text>
      </View>

      <View style={styles.cardBottom}>
        <Text style={styles.metaText}>
          {new Date(item.created_at).toLocaleDateString()} • {item.passenger_count} pass
        </Text>
        <Text style={styles.fareText}>
          ₹{Number(item.total_fare).toFixed(2)} {item.currency}
        </Text>
      </View>
    </TouchableOpacity>
  );

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.headerTitle}>My Travel Tickets</Text>
      </View>

      {isLoading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color="#2563EB" />
        </View>
      ) : tickets.length === 0 ? (
        <View style={styles.center}>
          <Text style={styles.emptyTitle}>No tickets found</Text>
          <Text style={styles.emptyDesc}>Scan a bus QR to book your first self-ticket!</Text>
        </View>
      ) : (
        <FlatList
          data={tickets}
          keyExtractor={(item) => item.id}
          renderItem={renderTicketCard}
          contentContainerStyle={styles.listContent}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#2563EB" />
          }
        />
      )}
    </View>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#090D16",
  },
  header: {
    paddingHorizontal: 20,
    paddingTop: 16,
    paddingBottom: 12,
  },
  headerTitle: {
    color: "#F8FAFC",
    fontSize: 22,
    fontWeight: "800",
  },
  center: {
    flex: 1,
    justifyContent: "center",
    alignItems: "center",
    padding: 24,
  },
  emptyTitle: {
    color: "#F8FAFC",
    fontSize: 18,
    fontWeight: "700",
  },
  emptyDesc: {
    color: "#64748B",
    fontSize: 13,
    marginTop: 6,
    textAlign: "center",
  },
  listContent: {
    padding: 16,
    gap: 12,
  },
  card: {
    backgroundColor: "#131B2E",
    borderRadius: 18,
    padding: 16,
    borderWidth: 1,
    borderColor: "#1E293B",
  },
  cardTop: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
  },
  routeText: {
    color: "#38BDF8",
    fontSize: 15,
    fontWeight: "800",
  },
  refText: {
    color: "#94A3B8",
    fontSize: 12,
    fontFamily: "monospace",
    marginTop: 2,
  },
  statusBadge: {
    backgroundColor: "#1E293B",
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
  },
  badgeIssued: {
    backgroundColor: "#064E3B",
  },
  badgeBoarded: {
    backgroundColor: "#1E3A8A",
  },
  badgeCompleted: {
    backgroundColor: "#334155",
  },
  statusText: {
    color: "#10B981",
    fontSize: 10,
    fontWeight: "800",
  },
  journeyRow: {
    flexDirection: "row",
    alignItems: "center",
    marginVertical: 12,
  },
  stopText: {
    color: "#F8FAFC",
    fontSize: 14,
    fontWeight: "600",
    flex: 1,
  },
  arrowText: {
    color: "#64748B",
    fontSize: 14,
    paddingHorizontal: 4,
  },
  cardBottom: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    borderTopWidth: 1,
    borderTopColor: "#1E293B",
    paddingTop: 10,
  },
  metaText: {
    color: "#64748B",
    fontSize: 12,
  },
  fareText: {
    color: "#10B981",
    fontSize: 15,
    fontWeight: "800",
  },
});
