import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  ScrollView,
} from "react-native";
import { Bus, Ticket, Trip } from "../../types/api";
import { ticketApi } from "../../api/ticket";

export const TicketScreen: React.FC<{ route: any; navigation: any }> = ({
  route: routeProp,
  navigation,
}) => {
  const { ticketId, bus } = routeProp.params as {
    ticketId: string;
    bus?: Bus;
    trip?: Trip;
  };

  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  useEffect(() => {
    const fetchTicket = async () => {
      try {
        const data = await ticketApi.getTicketById(ticketId);
        setTicket(data);
      } catch (err) {
        console.error("Failed to fetch ticket:", err);
      } finally {
        setIsLoading(false);
      }
    };

    fetchTicket();
  }, [ticketId]);

  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#2563EB" />
        <Text style={styles.loadingText}>Loading electronic boarding pass...</Text>
      </View>
    );
  }

  if (!ticket) {
    return (
      <View style={styles.loadingContainer}>
        <Text style={styles.errorText}>Ticket details could not be retrieved.</Text>
        <TouchableOpacity style={styles.homeBtn} onPress={() => navigation.navigate("ScanQR")}>
          <Text style={styles.homeBtnText}>Return Home</Text>
        </TouchableOpacity>
      </View>
    );
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.scrollContent}>
      {/* Electronic Boarding Pass Ticket Card */}
      <View style={styles.ticketCard}>
        {/* Ticket Top Ribbon */}
        <View style={styles.ticketHeader}>
          <View>
            <Text style={styles.brandBadge}>BUSPAY TRANSIT E-TICKET</Text>
            <Text style={styles.ticketRef}>{ticket.ticket_number}</Text>
          </View>
          <View style={[styles.statusBadge, ticket.status === "ISSUED" && styles.badgeIssued]}>
            <Text style={styles.statusBadgeText}>{ticket.status}</Text>
          </View>
        </View>

        {/* Route Bar */}
        <View style={styles.routeBar}>
          <Text style={styles.routeNum}>Route {ticket.route_number_snapshot}</Text>
          {bus && <Text style={styles.vehicleNum}>{bus.fleet_number}</Text>}
        </View>

        {/* Origin / Destination Path */}
        <View style={styles.pathSection}>
          <View style={styles.stopPoint}>
            <View style={styles.dotOrigin} />
            <View>
              <Text style={styles.stopLabel}>BOARDING</Text>
              <Text style={styles.stopName}>{ticket.boarding_stop_name_snapshot}</Text>
            </View>
          </View>

          <View style={styles.dottedDivider} />

          <View style={styles.stopPoint}>
            <View style={styles.dotDest} />
            <View>
              <Text style={styles.stopLabel}>DESTINATION</Text>
              <Text style={styles.stopName}>{ticket.destination_stop_name_snapshot}</Text>
            </View>
          </View>
        </View>

        {/* Perforated Divider */}
        <View style={styles.perforatedLine}>
          <View style={styles.notchLeft} />
          <View style={styles.dashLine} />
          <View style={styles.notchRight} />
        </View>

        {/* Passenger & Fare Metrics */}
        <View style={styles.metricsGrid}>
          <View style={styles.metricItem}>
            <Text style={styles.metricLabel}>PASSENGERS</Text>
            <Text style={styles.metricValue}>{ticket.passenger_count} Person(s)</Text>
          </View>
          <View style={styles.metricItem}>
            <Text style={styles.metricLabel}>DISTANCE</Text>
            <Text style={styles.metricValue}>
              {Number(ticket.distance_km_snapshot).toFixed(1)} km
            </Text>
          </View>
          <View style={styles.metricItem}>
            <Text style={styles.metricLabel}>ISSUED AT</Text>
            <Text style={styles.metricValue}>
              {ticket.issued_at
                ? new Date(ticket.issued_at).toLocaleTimeString([], {
                    hour: "2-digit",
                    minute: "2-digit",
                  })
                : "Confirmed"}
            </Text>
          </View>
          <View style={styles.metricItem}>
            <Text style={styles.metricLabel}>TOTAL FARE</Text>
            <Text style={styles.metricFare}>
              ₹{Number(ticket.total_fare).toFixed(2)}
            </Text>
          </View>
        </View>

        {/* Conductor Verification Graphic */}
        <View style={styles.verificationBox}>
          <Text style={styles.verificationTitle}>CONDUCTOR VERIFICATION QR</Text>
          <View style={styles.qrPlaceholder}>
            <Text style={styles.qrCodeText}>[ {ticket.ticket_number} ]</Text>
            <Text style={styles.qrSub}>Show this screen to bus conductor or inspector</Text>
          </View>
        </View>
      </View>

      {/* Done Button */}
      <TouchableOpacity
        style={styles.doneButton}
        onPress={() => navigation.navigate("MainTabs", { screen: "MyTickets" })}
      >
        <Text style={styles.doneButtonText}>Done / Save to Tickets</Text>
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
    alignItems: "center",
  },
  loadingContainer: {
    flex: 1,
    backgroundColor: "#090D16",
    justifyContent: "center",
    alignItems: "center",
  },
  loadingText: {
    color: "#94A3B8",
    fontSize: 14,
    marginTop: 12,
  },
  errorText: {
    color: "#FCA5A5",
    fontSize: 14,
    marginBottom: 16,
  },
  homeBtn: {
    backgroundColor: "#2563EB",
    paddingHorizontal: 20,
    paddingVertical: 10,
    borderRadius: 10,
  },
  homeBtnText: {
    color: "#FFFFFF",
    fontWeight: "700",
  },
  ticketCard: {
    width: "100%",
    backgroundColor: "#131B2E",
    borderRadius: 24,
    borderWidth: 1,
    borderColor: "#1E293B",
    overflow: "hidden",
    shadowColor: "#000",
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.4,
    shadowRadius: 20,
    elevation: 8,
  },
  ticketHeader: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "flex-start",
    padding: 20,
    backgroundColor: "#1E293B",
  },
  brandBadge: {
    color: "#38BDF8",
    fontSize: 10,
    fontWeight: "900",
    letterSpacing: 1,
  },
  ticketRef: {
    color: "#F8FAFC",
    fontSize: 18,
    fontWeight: "900",
    marginTop: 2,
    letterSpacing: 0.5,
  },
  statusBadge: {
    backgroundColor: "#334155",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 8,
  },
  badgeIssued: {
    backgroundColor: "#064E3B",
  },
  statusBadgeText: {
    color: "#10B981",
    fontSize: 11,
    fontWeight: "800",
  },
  routeBar: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 20,
    paddingVertical: 12,
    backgroundColor: "#0F172A",
    borderBottomWidth: 1,
    borderBottomColor: "#1E293B",
  },
  routeNum: {
    color: "#F8FAFC",
    fontSize: 16,
    fontWeight: "800",
  },
  vehicleNum: {
    color: "#94A3B8",
    fontSize: 13,
    fontWeight: "600",
  },
  pathSection: {
    padding: 20,
    gap: 16,
  },
  stopPoint: {
    flexDirection: "row",
    alignItems: "center",
  },
  dotOrigin: {
    width: 14,
    height: 14,
    borderRadius: 7,
    backgroundColor: "#38BDF8",
    marginRight: 14,
  },
  dotDest: {
    width: 14,
    height: 14,
    borderRadius: 7,
    backgroundColor: "#10B981",
    marginRight: 14,
  },
  stopLabel: {
    color: "#64748B",
    fontSize: 10,
    fontWeight: "800",
    letterSpacing: 0.5,
  },
  stopName: {
    color: "#F8FAFC",
    fontSize: 16,
    fontWeight: "700",
    marginTop: 2,
  },
  dottedDivider: {
    height: 16,
    borderLeftWidth: 2,
    borderLeftColor: "#334155",
    marginLeft: 6,
  },
  perforatedLine: {
    flexDirection: "row",
    alignItems: "center",
    marginVertical: 4,
    position: "relative",
  },
  notchLeft: {
    width: 20,
    height: 20,
    borderRadius: 10,
    backgroundColor: "#090D16",
    marginLeft: -10,
  },
  dashLine: {
    flex: 1,
    height: 1,
    borderStyle: "dashed",
    borderWidth: 1,
    borderColor: "#334155",
  },
  notchRight: {
    width: 20,
    height: 20,
    borderRadius: 10,
    backgroundColor: "#090D16",
    marginRight: -10,
  },
  metricsGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    padding: 20,
    gap: 16,
  },
  metricItem: {
    width: "45%",
  },
  metricLabel: {
    color: "#64748B",
    fontSize: 10,
    fontWeight: "700",
    letterSpacing: 0.5,
  },
  metricValue: {
    color: "#E2E8F0",
    fontSize: 14,
    fontWeight: "600",
    marginTop: 2,
  },
  metricFare: {
    color: "#10B981",
    fontSize: 18,
    fontWeight: "900",
    marginTop: 2,
  },
  verificationBox: {
    backgroundColor: "#0F172A",
    padding: 20,
    alignItems: "center",
    borderTopWidth: 1,
    borderTopColor: "#1E293B",
  },
  verificationTitle: {
    color: "#94A3B8",
    fontSize: 10,
    fontWeight: "800",
    letterSpacing: 1,
    marginBottom: 12,
  },
  qrPlaceholder: {
    width: "100%",
    backgroundColor: "#0B1120",
    padding: 20,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: "#1E293B",
    alignItems: "center",
  },
  qrCodeText: {
    color: "#38BDF8",
    fontSize: 18,
    fontFamily: "monospace",
    fontWeight: "800",
    letterSpacing: 2,
  },
  qrSub: {
    color: "#64748B",
    fontSize: 11,
    marginTop: 6,
    textAlign: "center",
  },
  doneButton: {
    width: "100%",
    backgroundColor: "#2563EB",
    borderRadius: 16,
    paddingVertical: 16,
    alignItems: "center",
    marginTop: 20,
  },
  doneButtonText: {
    color: "#FFFFFF",
    fontSize: 16,
    fontWeight: "700",
  },
});
