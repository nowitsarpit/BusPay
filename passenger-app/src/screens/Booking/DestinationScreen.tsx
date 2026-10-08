import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  ScrollView,
  Alert,
} from "react-native";
import { Bus, FareCalculateResponse, Route, Stop, Trip } from "../../types/api";
import { fareApi } from "../../api/fare";
import { ticketApi } from "../../api/ticket";

export const DestinationScreen: React.FC<{ route: any; navigation: any }> = ({
  route: routeProp,
  navigation,
}) => {
  const { bus, trip, route: routeData, boardingStop } = routeProp.params as {
    bus: Bus;
    trip: Trip;
    route: Route;
    boardingStop: Stop;
  };

  // Find sequence of boarding stop
  const boardingSeq =
    routeData.route_stops.find((rs) => rs.stop_id === boardingStop.id)?.sequence || 1;

  // Valid destinations must have sequence > boarding sequence
  const downstreamStops = routeData.route_stops.filter(
    (rs) => rs.sequence > boardingSeq && rs.stop
  );

  const [selectedDestination, setSelectedDestination] = useState<Stop | null>(
    downstreamStops.length > 0 && downstreamStops[0].stop ? downstreamStops[0].stop : null
  );
  const [passengerCount, setPassengerCount] = useState<number>(1);
  const [fareQuote, setFareQuote] = useState<FareCalculateResponse | null>(null);
  const [isCalculatingFare, setIsCalculatingFare] = useState<boolean>(false);
  const [fareError, setFareError] = useState<string | null>(null);
  const [isBooking, setIsBooking] = useState<boolean>(false);

  // Re-fetch authoritative fare when destination or passenger count changes
  useEffect(() => {
    if (!selectedDestination) {
      setFareQuote(null);
      return;
    }

    const fetchAuthoritativeFare = async () => {
      setIsCalculatingFare(true);
      setFareError(null);
      try {
        const quote = await fareApi.calculateFare({
          route_id: routeData.id,
          boarding_stop_id: boardingStop.id,
          destination_stop_id: selectedDestination.id,
          trip_id: trip.id,
        });
        setFareQuote(quote);
      } catch (err: any) {
        const msg =
          err.response?.data?.detail ||
          err.message ||
          "Fare tariff unavailable for this segment.";
        setFareError(msg);
        setFareQuote(null);
      } finally {
        setIsCalculatingFare(false);
      }
    };

    fetchAuthoritativeFare();
  }, [selectedDestination, boardingStop.id, routeData.id, trip.id]);

  const handleCreateTicketAndPay = async () => {
    if (!selectedDestination || !fareQuote) {
      Alert.alert("Incomplete Selection", "Please select a valid destination stop.");
      return;
    }

    setIsBooking(true);
    try {
      // 1. Authoritative Ticket Creation (status: PAYMENT_PENDING)
      const ticket = await ticketApi.createTicket({
        trip_id: trip.id,
        boarding_stop_id: boardingStop.id,
        destination_stop_id: selectedDestination.id,
        passenger_count: passengerCount,
      });

      // 2. Navigate to Payment Screen
      navigation.navigate("Payment", {
        ticket,
        bus,
        trip,
      });
    } catch (err: any) {
      const msg =
        err.response?.data?.detail ||
        err.message ||
        "Failed to create ticket booking.";
      Alert.alert("Booking Error", msg);
    } finally {
      setIsBooking(false);
    }
  };

  const totalPayable = fareQuote
    ? (Number(fareQuote.final_fare) * passengerCount).toFixed(2)
    : "--";

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.scrollContent}>
      {/* Route & Boarding Recap */}
      <View style={styles.summaryCard}>
        <Text style={styles.routeHeader}>
          Route {routeData.route_number} • {bus.fleet_number}
        </Text>
        <View style={styles.boardingRow}>
          <Text style={styles.fromLabel}>FROM:</Text>
          <Text style={styles.fromStopName}>{boardingStop.name}</Text>
        </View>
      </View>

      {/* Destination Stop Selector */}
      <View style={styles.sectionCard}>
        <Text style={styles.sectionHeader}>Select Destination Stop</Text>
        <Text style={styles.sectionDesc}>
          Only stops downstream along the active trip corridor are eligible:
        </Text>

        {downstreamStops.length === 0 ? (
          <View style={styles.noStopsBox}>
            <Text style={styles.noStopsText}>
              You are at the terminal stop of this route. No downstream stops available.
            </Text>
          </View>
        ) : (
          <View style={styles.stopsList}>
            {downstreamStops.map((rs) => {
              const isSelected = selectedDestination?.id === rs.stop_id;
              return (
                <TouchableOpacity
                  key={rs.id}
                  style={[styles.stopItem, isSelected && styles.stopItemSelected]}
                  onPress={() => rs.stop && setSelectedDestination(rs.stop)}
                >
                  <View style={styles.seqBadge}>
                    <Text style={styles.seqText}>{rs.sequence}</Text>
                  </View>
                  <View style={{ flex: 1 }}>
                    <Text style={[styles.stopName, isSelected && styles.stopNameSelected]}>
                      {rs.stop?.name}
                    </Text>
                    <Text style={styles.stopDist}>
                      {rs.distance_from_origin_km.toFixed(1)} km from origin
                    </Text>
                  </View>
                  {isSelected && (
                    <View style={styles.radioSelected}>
                      <View style={styles.radioInner} />
                    </View>
                  )}
                </TouchableOpacity>
              );
            })}
          </View>
        )}
      </View>

      {/* Passenger Count Stepper */}
      <View style={styles.sectionCard}>
        <Text style={styles.sectionHeader}>Passenger Count</Text>
        <View style={styles.stepperRow}>
          <Text style={styles.stepperLabel}>Number of Passengers:</Text>
          <View style={styles.stepperControls}>
            <TouchableOpacity
              style={[styles.stepBtn, passengerCount <= 1 && styles.stepBtnDisabled]}
              onPress={() => setPassengerCount(Math.max(1, passengerCount - 1))}
              disabled={passengerCount <= 1}
            >
              <Text style={styles.stepBtnText}>−</Text>
            </TouchableOpacity>

            <Text style={styles.passengerCountVal}>{passengerCount}</Text>

            <TouchableOpacity
              style={[styles.stepBtn, passengerCount >= 10 && styles.stepBtnDisabled]}
              onPress={() => setPassengerCount(Math.min(10, passengerCount + 1))}
              disabled={passengerCount >= 10}
            >
              <Text style={styles.stepBtnText}>+</Text>
            </TouchableOpacity>
          </View>
        </View>
      </View>

      {/* Authoritative Fare Quote Breakdown */}
      <View style={styles.fareCard}>
        <Text style={styles.fareTitle}>Authoritative Fare Breakdown</Text>

        {isCalculatingFare ? (
          <View style={styles.fareLoading}>
            <ActivityIndicator size="small" color="#38BDF8" />
            <Text style={styles.fareLoadingText}>Calculating server tariff...</Text>
          </View>
        ) : fareError ? (
          <View style={styles.fareErrorBox}>
            <Text style={styles.fareErrorText}>{fareError}</Text>
          </View>
        ) : fareQuote ? (
          <View style={styles.fareDetails}>
            <View style={styles.fareRow}>
              <Text style={styles.fareLabel}>Journey Distance:</Text>
              <Text style={styles.fareVal}>{Number(fareQuote.distance_km).toFixed(2)} km</Text>
            </View>
            <View style={styles.fareRow}>
              <Text style={styles.fareLabel}>Tariff Policy:</Text>
              <Text style={styles.fareVal}>{fareQuote.fare_config_name}</Text>
            </View>
            <View style={styles.fareRow}>
              <Text style={styles.fareLabel}>Per-Passenger Rate:</Text>
              <Text style={styles.fareVal}>
                ₹{Number(fareQuote.final_fare).toFixed(2)}
              </Text>
            </View>
            <View style={[styles.fareRow, styles.fareRowTotal]}>
              <Text style={styles.totalLabel}>Total Payable ({passengerCount} pass):</Text>
              <Text style={styles.totalVal}>₹{totalPayable}</Text>
            </View>
          </View>
        ) : null}
      </View>

      {/* Booking Action Button */}
      <TouchableOpacity
        style={[
          styles.actionButton,
          (!fareQuote || isBooking || downstreamStops.length === 0) && styles.buttonDisabled,
        ]}
        onPress={handleCreateTicketAndPay}
        disabled={!fareQuote || isBooking || downstreamStops.length === 0}
      >
        {isBooking ? (
          <ActivityIndicator color="#FFFFFF" />
        ) : (
          <Text style={styles.actionButtonText}>Proceed to Payment (₹{totalPayable}) →</Text>
        )}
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
  summaryCard: {
    backgroundColor: "#131B2E",
    borderRadius: 16,
    padding: 16,
    borderWidth: 1,
    borderColor: "#1E293B",
    marginBottom: 16,
  },
  routeHeader: {
    color: "#38BDF8",
    fontSize: 15,
    fontWeight: "700",
  },
  boardingRow: {
    flexDirection: "row",
    alignItems: "center",
    marginTop: 8,
  },
  fromLabel: {
    color: "#64748B",
    fontSize: 12,
    fontWeight: "700",
    marginRight: 6,
  },
  fromStopName: {
    color: "#F8FAFC",
    fontSize: 16,
    fontWeight: "700",
  },
  sectionCard: {
    backgroundColor: "#131B2E",
    borderRadius: 20,
    padding: 20,
    borderWidth: 1,
    borderColor: "#1E293B",
    marginBottom: 16,
  },
  sectionHeader: {
    color: "#F8FAFC",
    fontSize: 17,
    fontWeight: "700",
  },
  sectionDesc: {
    color: "#94A3B8",
    fontSize: 12,
    marginTop: 2,
    marginBottom: 14,
  },
  noStopsBox: {
    backgroundColor: "#1E293B",
    padding: 14,
    borderRadius: 12,
  },
  noStopsText: {
    color: "#FCA5A5",
    fontSize: 13,
    textAlign: "center",
  },
  stopsList: {
    gap: 8,
  },
  stopItem: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: "#0B1120",
    borderRadius: 12,
    padding: 12,
    borderWidth: 1,
    borderColor: "#1E293B",
  },
  stopItemSelected: {
    borderColor: "#2563EB",
    backgroundColor: "#1E293B",
  },
  seqBadge: {
    width: 26,
    height: 26,
    borderRadius: 8,
    backgroundColor: "#1E293B",
    justifyContent: "center",
    alignItems: "center",
    marginRight: 10,
  },
  seqText: {
    color: "#94A3B8",
    fontSize: 11,
    fontWeight: "700",
  },
  stopName: {
    color: "#CBD5E1",
    fontSize: 14,
    fontWeight: "600",
  },
  stopNameSelected: {
    color: "#FFFFFF",
    fontWeight: "700",
  },
  stopDist: {
    color: "#64748B",
    fontSize: 11,
    marginTop: 2,
  },
  radioSelected: {
    width: 20,
    height: 20,
    borderRadius: 10,
    borderWidth: 2,
    borderColor: "#38BDF8",
    justifyContent: "center",
    alignItems: "center",
  },
  radioInner: {
    width: 10,
    height: 10,
    borderRadius: 5,
    backgroundColor: "#38BDF8",
  },
  stepperRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginTop: 10,
  },
  stepperLabel: {
    color: "#CBD5E1",
    fontSize: 14,
  },
  stepperControls: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
  },
  stepBtn: {
    width: 38,
    height: 38,
    borderRadius: 12,
    backgroundColor: "#2563EB",
    justifyContent: "center",
    alignItems: "center",
  },
  stepBtnDisabled: {
    backgroundColor: "#1E293B",
    opacity: 0.5,
  },
  stepBtnText: {
    color: "#FFFFFF",
    fontSize: 20,
    fontWeight: "700",
  },
  passengerCountVal: {
    color: "#F8FAFC",
    fontSize: 18,
    fontWeight: "800",
    minWidth: 24,
    textAlign: "center",
  },
  fareCard: {
    backgroundColor: "#0F172A",
    borderRadius: 20,
    padding: 20,
    borderWidth: 1,
    borderColor: "#334155",
    marginBottom: 20,
  },
  fareTitle: {
    color: "#F8FAFC",
    fontSize: 16,
    fontWeight: "700",
    marginBottom: 12,
  },
  fareLoading: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingVertical: 10,
  },
  fareLoadingText: {
    color: "#94A3B8",
    fontSize: 13,
  },
  fareErrorBox: {
    backgroundColor: "#450A0A",
    padding: 10,
    borderRadius: 8,
  },
  fareErrorText: {
    color: "#FCA5A5",
    fontSize: 13,
  },
  fareDetails: {
    gap: 6,
  },
  fareRow: {
    flexDirection: "row",
    justifyContent: "space-between",
  },
  fareLabel: {
    color: "#94A3B8",
    fontSize: 13,
  },
  fareVal: {
    color: "#E2E8F0",
    fontSize: 13,
    fontWeight: "600",
  },
  fareRowTotal: {
    marginTop: 8,
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: "#1E293B",
  },
  totalLabel: {
    color: "#F8FAFC",
    fontSize: 15,
    fontWeight: "700",
  },
  totalVal: {
    color: "#38BDF8",
    fontSize: 18,
    fontWeight: "900",
  },
  actionButton: {
    backgroundColor: "#2563EB",
    borderRadius: 16,
    paddingVertical: 16,
    alignItems: "center",
  },
  buttonDisabled: {
    opacity: 0.5,
  },
  actionButtonText: {
    color: "#FFFFFF",
    fontSize: 16,
    fontWeight: "700",
  },
});
