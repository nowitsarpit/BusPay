import React, { useEffect, useState } from "react";
import {
  View,
  Text,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  ScrollView,
} from "react-native";
import { Bus, Route, RoutePosition, Stop, Trip } from "../../types/api";
import { busApi } from "../../api/bus";
import { locationApi } from "../../api/location";

export const TripContextScreen: React.FC<{ route: any; navigation: any }> = ({
  route: routeProp,
  navigation,
}) => {
  const { bus, trip } = routeProp.params as { bus: Bus; trip: Trip; qrCode: string };

  const [routeData, setRouteData] = useState<Route | null>(null);
  const [gpsPosition, setGpsPosition] = useState<RoutePosition | null>(null);
  const [selectedBoardingStop, setSelectedBoardingStop] = useState<Stop | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [locationStatus, setLocationStatus] = useState<string>("Locating vehicle...");

  useEffect(() => {
    const fetchTripContext = async () => {
      setIsLoading(true);
      try {
        // 1. Fetch full route with ordered stops
        const fullRoute = await busApi.getRouteById(trip.route_id);
        setRouteData(fullRoute);

        // 2. Fetch authoritative GPS route position
        try {
          const pos = await locationApi.getTripPosition(trip.id);
          setGpsPosition(pos);
          setLocationStatus(
            pos.confidence === "HIGH"
              ? `At stop: ${pos.nearest_stop_name}`
              : `Near: ${pos.nearest_stop_name} (~${Math.round(pos.nearest_stop_distance_meters)}m)`
          );

          // Find the matching Stop object in the route
          const matchingStop = fullRoute.route_stops.find(
            (rs) => rs.stop_id === pos.nearest_stop_id
          )?.stop;
          if (matchingStop) {
            setSelectedBoardingStop(matchingStop);
          } else if (fullRoute.route_stops.length > 0) {
            setSelectedBoardingStop(fullRoute.route_stops[0].stop || null);
          }
        } catch (locErr: any) {
          // If no GPS telemetry yet, default to route origin stop
          setLocationStatus("Vehicle at origin station (scheduled)");
          if (fullRoute.route_stops.length > 0 && fullRoute.route_stops[0].stop) {
            setSelectedBoardingStop(fullRoute.route_stops[0].stop);
          }
        }
      } catch (err: any) {
        console.error("Failed to load trip context:", err);
      } finally {
        setIsLoading(false);
      }
    };

    fetchTripContext();
  }, [trip.id, trip.route_id]);

  const handleProceedToDestination = () => {
    if (!selectedBoardingStop || !routeData) {
      return;
    }

    navigation.navigate("Destination", {
      bus,
      trip,
      route: routeData,
      boardingStop: selectedBoardingStop,
      gpsPosition,
    });
  };

  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#2563EB" />
        <Text style={styles.loadingText}>Fetching authoritative transit context...</Text>
      </View>
    );
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.scrollContent}>
      {/* Bus Header */}
      <View style={styles.vehicleCard}>
        <View style={styles.badgeRow}>
          <View style={styles.liveBadge}>
            <View style={styles.liveDot} />
            <Text style={styles.liveText}>ACTIVE TRIP</Text>
          </View>
          <Text style={styles.fleetNumber}>{bus.fleet_number}</Text>
        </View>
        <Text style={styles.regNumber}>Reg: {bus.registration_number}</Text>

        <View style={styles.routeBanner}>
          <Text style={styles.routeNumber}>
            Route {routeData?.route_number || "Direct"}
          </Text>
          <Text style={styles.routeName}>{routeData?.name || "Transit Line"}</Text>
        </View>
      </View>

      {/* Real-time GPS Context */}
      <View style={styles.sectionCard}>
        <Text style={styles.sectionHeader}>Current Boarding Context</Text>

        <View style={styles.gpsBox}>
          <View style={styles.gpsIconCircle}>
            <Text style={styles.gpsIconText}>📍</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={styles.gpsStatusTitle}>{locationStatus}</Text>
            {gpsPosition && (
              <Text style={styles.gpsConfidence}>
                Corridor confidence: {gpsPosition.confidence}
                {gpsPosition.speed_kmh != null ? ` • Speed: ${Math.round(gpsPosition.speed_kmh)} km/h` : ""}
              </Text>
            )}
          </View>
        </View>

        <Text style={styles.instruction}>
          Confirm your boarding stop along this corridor:
        </Text>

        {/* Route Stops Selector */}
        <View style={styles.stopsList}>
          {routeData?.route_stops.map((rs) => {
            const isSelected = selectedBoardingStop?.id === rs.stop_id;
            const isNearestGps = gpsPosition?.nearest_stop_id === rs.stop_id;

            return (
              <TouchableOpacity
                key={rs.id}
                style={[
                  styles.stopItem,
                  isSelected && styles.stopItemSelected,
                ]}
                onPress={() => rs.stop && setSelectedBoardingStop(rs.stop)}
              >
                <View style={styles.stopSeqBadge}>
                  <Text style={styles.stopSeqText}>{rs.sequence}</Text>
                </View>

                <View style={{ flex: 1 }}>
                  <Text style={[styles.stopName, isSelected && styles.stopNameSelected]}>
                    {rs.stop?.name || "Transit Stop"}
                  </Text>
                  <Text style={styles.stopDistance}>
                    {rs.distance_from_origin_km.toFixed(1)} km from origin
                    {isNearestGps ? " • GPS Recommended" : ""}
                  </Text>
                </View>

                {isSelected && (
                  <View style={styles.checkCircle}>
                    <Text style={styles.checkMark}>✓</Text>
                  </View>
                )}
              </TouchableOpacity>
            );
          })}
        </View>
      </View>

      {/* Action Button */}
      <TouchableOpacity
        style={[styles.actionButton, !selectedBoardingStop && styles.actionButtonDisabled]}
        onPress={handleProceedToDestination}
        disabled={!selectedBoardingStop}
      >
        <Text style={styles.actionButtonText}>Select Destination →</Text>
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
  loadingContainer: {
    flex: 1,
    backgroundColor: "#090D16",
    justifyContent: "center",
    alignItems: "center",
    padding: 24,
  },
  loadingText: {
    color: "#94A3B8",
    fontSize: 14,
    marginTop: 12,
  },
  vehicleCard: {
    backgroundColor: "#131B2E",
    borderRadius: 20,
    padding: 20,
    borderWidth: 1,
    borderColor: "#1E293B",
    marginBottom: 16,
  },
  badgeRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  liveBadge: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: "#064E3B",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 12,
  },
  liveDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: "#10B981",
    marginRight: 6,
  },
  liveText: {
    color: "#10B981",
    fontSize: 10,
    fontWeight: "800",
    letterSpacing: 0.5,
  },
  fleetNumber: {
    color: "#F8FAFC",
    fontSize: 16,
    fontWeight: "700",
  },
  regNumber: {
    color: "#64748B",
    fontSize: 12,
    marginTop: 2,
  },
  routeBanner: {
    marginTop: 16,
    paddingTop: 16,
    borderTopWidth: 1,
    borderTopColor: "#1E293B",
  },
  routeNumber: {
    color: "#38BDF8",
    fontSize: 20,
    fontWeight: "900",
  },
  routeName: {
    color: "#94A3B8",
    fontSize: 14,
    marginTop: 2,
  },
  sectionCard: {
    backgroundColor: "#131B2E",
    borderRadius: 20,
    padding: 20,
    borderWidth: 1,
    borderColor: "#1E293B",
    marginBottom: 20,
  },
  sectionHeader: {
    color: "#F8FAFC",
    fontSize: 17,
    fontWeight: "700",
    marginBottom: 12,
  },
  gpsBox: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: "#0F172A",
    borderRadius: 14,
    padding: 12,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: "#1E293B",
  },
  gpsIconCircle: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: "#1E293B",
    justifyContent: "center",
    alignItems: "center",
    marginRight: 12,
  },
  gpsIconText: {
    fontSize: 18,
  },
  gpsStatusTitle: {
    color: "#F8FAFC",
    fontSize: 13,
    fontWeight: "600",
  },
  gpsConfidence: {
    color: "#38BDF8",
    fontSize: 11,
    marginTop: 2,
  },
  instruction: {
    color: "#94A3B8",
    fontSize: 12,
    marginBottom: 12,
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
  stopSeqBadge: {
    width: 28,
    height: 28,
    borderRadius: 8,
    backgroundColor: "#1E293B",
    justifyContent: "center",
    alignItems: "center",
    marginRight: 12,
  },
  stopSeqText: {
    color: "#94A3B8",
    fontSize: 12,
    fontWeight: "700",
  },
  stopName: {
    color: "#E2E8F0",
    fontSize: 14,
    fontWeight: "600",
  },
  stopNameSelected: {
    color: "#FFFFFF",
    fontWeight: "700",
  },
  stopDistance: {
    color: "#64748B",
    fontSize: 11,
    marginTop: 2,
  },
  checkCircle: {
    width: 22,
    height: 22,
    borderRadius: 11,
    backgroundColor: "#2563EB",
    justifyContent: "center",
    alignItems: "center",
  },
  checkMark: {
    color: "#FFFFFF",
    fontSize: 12,
    fontWeight: "900",
  },
  actionButton: {
    backgroundColor: "#2563EB",
    borderRadius: 16,
    paddingVertical: 16,
    alignItems: "center",
    shadowColor: "#2563EB",
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.3,
    shadowRadius: 10,
    elevation: 4,
  },
  actionButtonDisabled: {
    opacity: 0.5,
  },
  actionButtonText: {
    color: "#FFFFFF",
    fontSize: 16,
    fontWeight: "700",
  },
});
