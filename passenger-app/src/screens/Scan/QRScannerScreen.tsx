import React, { useState } from "react";
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  Alert,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
} from "react-native";
import { busApi } from "../../api/bus";

export const QRScannerScreen: React.FC<{ navigation: any }> = ({ navigation }) => {
  const [manualCode, setManualCode] = useState("");
  const [isResolving, setIsResolving] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleResolveQR = async (codeToTest: string) => {
    const trimmed = codeToTest.trim();
    if (!trimmed) {
      setErrorMessage("Please enter or scan a valid bus QR code.");
      return;
    }

    setErrorMessage(null);
    setIsResolving(true);
    try {
      // 1. Authoritative Backend Resolution: QR -> Bus
      const bus = await busApi.resolveBusFromQr(trimmed);

      // 2. Authoritative Active Trip Resolution: Bus -> Active Trip
      try {
        const activeTrip = await busApi.getActiveTripByBus(bus.id);
        // Navigate to Trip Context Screen with verified bus and trip
        navigation.navigate("TripContext", {
          bus,
          trip: activeTrip,
          qrCode: trimmed,
        });
      } catch (tripErr: any) {
        if (tripErr.response?.status === 404) {
          Alert.alert(
            "No Active Trip",
            `Bus ${bus.fleet_number} (${bus.registration_number}) is currently in depot or waiting. No operational route trip is active at this moment.`
          );
        } else {
          throw tripErr;
        }
      }
    } catch (err: any) {
      const msg =
        err.response?.data?.detail ||
        err.message ||
        "Could not resolve bus from this QR code. Please check that the QR code is active and undamaged.";
      setErrorMessage(msg);
    } finally {
      setIsResolving(false);
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <ScrollView contentContainerStyle={styles.scrollContent}>
        <View style={styles.header}>
          <Text style={styles.title}>Scan Bus QR Code</Text>
          <Text style={styles.subtitle}>
            Point your camera at the physical QR sticker mounted near the vehicle entrance
          </Text>
        </View>

        {/* Viewfinder Mock / Frame */}
        <View style={styles.viewfinderContainer}>
          <View style={styles.viewfinder}>
            <View style={[styles.corner, styles.cornerTL]} />
            <View style={[styles.corner, styles.cornerTR]} />
            <View style={[styles.corner, styles.cornerBL]} />
            <View style={[styles.corner, styles.cornerBR]} />
            <Text style={styles.viewfinderHelp}>Center QR code inside frame</Text>
          </View>
        </View>

        {errorMessage && (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>{errorMessage}</Text>
          </View>
        )}

        {/* Manual Code Input / Simulator Testing */}
        <View style={styles.manualCard}>
          <Text style={styles.manualTitle}>Manual QR Code Input</Text>
          <Text style={styles.manualDesc}>
            For simulators, device testing, or damaged physical stickers:
          </Text>

          <View style={styles.inputRow}>
            <TextInput
              style={styles.input}
              placeholder="e.g. BUS-QR-KA01LOC99"
              placeholderTextColor="#64748B"
              value={manualCode}
              onChangeText={setManualCode}
              autoCapitalize="characters"
            />
            <TouchableOpacity
              style={[styles.resolveButton, isResolving && styles.buttonDisabled]}
              onPress={() => handleResolveQR(manualCode)}
              disabled={isResolving}
            >
              {isResolving ? (
                <ActivityIndicator color="#FFFFFF" size="small" />
              ) : (
                <Text style={styles.resolveButtonText}>Identify</Text>
              )}
            </TouchableOpacity>
          </View>

          {/* Quick sample chips for testing */}
          <View style={styles.quickChipsRow}>
            <Text style={styles.quickChipsLabel}>Quick Test Fleet:</Text>
            <TouchableOpacity
              style={styles.chip}
              onPress={() => {
                setManualCode("BUS-QR-KA01LOC99");
                handleResolveQR("BUS-QR-KA01LOC99");
              }}
            >
              <Text style={styles.chipText}>KA-01-LOC-99</Text>
            </TouchableOpacity>
          </View>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#090D16",
  },
  scrollContent: {
    padding: 24,
    alignItems: "center",
  },
  header: {
    alignItems: "center",
    marginBottom: 24,
  },
  title: {
    fontSize: 24,
    fontWeight: "800",
    color: "#F8FAFC",
  },
  subtitle: {
    fontSize: 13,
    color: "#94A3B8",
    textAlign: "center",
    marginTop: 6,
    paddingHorizontal: 16,
  },
  viewfinderContainer: {
    width: "100%",
    alignItems: "center",
    marginBottom: 24,
  },
  viewfinder: {
    width: 260,
    height: 260,
    backgroundColor: "#131B2E",
    borderRadius: 24,
    borderWidth: 1,
    borderColor: "#1E293B",
    justifyContent: "center",
    alignItems: "center",
    position: "relative",
  },
  corner: {
    position: "absolute",
    width: 24,
    height: 24,
    borderColor: "#38BDF8",
  },
  cornerTL: {
    top: 16,
    left: 16,
    borderTopWidth: 4,
    borderLeftWidth: 4,
    borderTopLeftRadius: 8,
  },
  cornerTR: {
    top: 16,
    right: 16,
    borderTopWidth: 4,
    borderRightWidth: 4,
    borderTopRightRadius: 8,
  },
  cornerBL: {
    bottom: 16,
    left: 16,
    borderBottomWidth: 4,
    borderLeftWidth: 4,
    borderBottomLeftRadius: 8,
  },
  cornerBR: {
    bottom: 16,
    right: 16,
    borderBottomWidth: 4,
    borderRightWidth: 4,
    borderBottomRightRadius: 8,
  },
  viewfinderHelp: {
    color: "#64748B",
    fontSize: 12,
    fontWeight: "600",
  },
  errorBox: {
    width: "100%",
    backgroundColor: "#450A0A",
    borderWidth: 1,
    borderColor: "#DC2626",
    borderRadius: 14,
    padding: 12,
    marginBottom: 16,
  },
  errorText: {
    color: "#FCA5A5",
    fontSize: 13,
    fontWeight: "500",
    textAlign: "center",
  },
  manualCard: {
    width: "100%",
    backgroundColor: "#131B2E",
    borderRadius: 20,
    padding: 20,
    borderWidth: 1,
    borderColor: "#1E293B",
  },
  manualTitle: {
    color: "#F8FAFC",
    fontSize: 16,
    fontWeight: "700",
  },
  manualDesc: {
    color: "#94A3B8",
    fontSize: 12,
    marginTop: 4,
    marginBottom: 14,
  },
  inputRow: {
    flexDirection: "row",
    gap: 10,
  },
  input: {
    flex: 1,
    backgroundColor: "#0B1120",
    borderWidth: 1,
    borderColor: "#334155",
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 14,
    color: "#F8FAFC",
  },
  resolveButton: {
    backgroundColor: "#2563EB",
    borderRadius: 12,
    paddingHorizontal: 18,
    justifyContent: "center",
    alignItems: "center",
  },
  buttonDisabled: {
    opacity: 0.6,
  },
  resolveButtonText: {
    color: "#FFFFFF",
    fontSize: 14,
    fontWeight: "700",
  },
  quickChipsRow: {
    flexDirection: "row",
    alignItems: "center",
    marginTop: 16,
    flexWrap: "wrap",
    gap: 8,
  },
  quickChipsLabel: {
    color: "#64748B",
    fontSize: 12,
    fontWeight: "600",
  },
  chip: {
    backgroundColor: "#1E293B",
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: "#334155",
  },
  chipText: {
    color: "#38BDF8",
    fontSize: 12,
    fontWeight: "600",
  },
});
