import React, { useState, useEffect } from "react";
import {
  View,
  Text,
  StyleSheet,
  TextInput,
  TouchableOpacity,
  ActivityIndicator,
  ScrollView,
  KeyboardAvoidingView,
  Platform,
} from "react-native";
import { conductorApi } from "../../api/conductor";
import { TicketValidationResponse } from "../../types/api";

export const TicketVerificationScreen: React.FC<{ route?: any }> = ({ route }) => {
  const [ticketInput, setTicketInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [validationResult, setValidationResult] = useState<TicketValidationResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Auto-verify if prefilled from Live Tickets list
  useEffect(() => {
    if (route?.params?.prefillTicketNumber) {
      setTicketInput(route.params.prefillTicketNumber);
      handleVerify(route.params.prefillTicketNumber);
    }
  }, [route?.params?.prefillTicketNumber]);

  const handleVerify = async (codeToVerify?: string) => {
    const code = (codeToVerify || ticketInput).trim();
    if (!code) {
      setErrorMessage("Please enter or scan a ticket reference number.");
      return;
    }

    setErrorMessage(null);
    setIsLoading(true);
    setValidationResult(null);

    try {
      const result = await conductorApi.validateTicketForBoarding(code);
      setValidationResult(result);
    } catch (err: any) {
      const msg =
        err.response?.data?.detail ||
        err.message ||
        "Ticket validation failed. Invalid reference.";
      setErrorMessage(msg);
    } finally {
      setIsLoading(false);
    }
  };

  const handleClear = () => {
    setTicketInput("");
    setValidationResult(null);
    setErrorMessage(null);
  };

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <ScrollView contentContainerStyle={styles.scrollContent}>
        <View style={styles.header}>
          <Text style={styles.title}>Ticket Verification</Text>
          <Text style={styles.subtitle}>
            Inspect passenger e-ticket validity against authoritative trip record
          </Text>
        </View>

        <View style={styles.inputCard}>
          <Text style={styles.label}>Ticket Reference Number</Text>
          <TextInput
            style={styles.input}
            placeholder="e.g. TKT-20261008-ABC123"
            placeholderTextColor="#64748b"
            autoCapitalize="characters"
            value={ticketInput}
            onChangeText={setTicketInput}
            editable={!isLoading}
          />

          <View style={styles.buttonRow}>
            <TouchableOpacity
              style={[styles.verifyButton, isLoading && styles.disabledButton]}
              onPress={() => handleVerify()}
              disabled={isLoading}
            >
              {isLoading ? (
                <ActivityIndicator color="#ffffff" />
              ) : (
                <Text style={styles.verifyButtonText}>Check Ticket</Text>
              )}
            </TouchableOpacity>

            {(validationResult || errorMessage) && (
              <TouchableOpacity style={styles.clearButton} onPress={handleClear}>
                <Text style={styles.clearButtonText}>Clear</Text>
              </TouchableOpacity>
            )}
          </View>
        </View>

        {/* Validation Result Box */}
        {errorMessage && (
          <View style={styles.invalidCard}>
            <View style={styles.resultHeader}>
              <Text style={styles.resultIcon}>❌</Text>
              <Text style={styles.invalidTitle}>INVALID / UNVERIFIED</Text>
            </View>
            <Text style={styles.invalidReason}>{errorMessage}</Text>
          </View>
        )}

        {validationResult && (
          <View
            style={[
              styles.resultCard,
              validationResult.is_valid ? styles.validCard : styles.invalidCard,
            ]}
          >
            <View style={styles.resultHeader}>
              <Text style={styles.resultIcon}>
                {validationResult.is_valid ? "✅" : "⚠️"}
              </Text>
              <Text
                style={[
                  styles.resultStatusText,
                  { color: validationResult.is_valid ? "#10b981" : "#f59e0b" },
                ]}
              >
                {validationResult.is_valid ? "VALID BOARDING PASS" : "BOARDING REJECTED"}
              </Text>
            </View>

            <Text style={styles.messageText}>
              {validationResult.message}
            </Text>

            <View style={styles.divider} />

            <View style={styles.metaGrid}>
              <View style={styles.metaRow}>
                <Text style={styles.metaLabel}>Ticket Reference</Text>
                <Text style={styles.metaValueHighlight}>
                  {validationResult.ticket_number}
                </Text>
              </View>

              <View style={styles.metaRow}>
                <Text style={styles.metaLabel}>Passengers Authorized</Text>
                <Text style={styles.metaValueHighlight}>
                  👥 {validationResult.passenger_count}
                </Text>
              </View>

              <View style={styles.metaRow}>
                <Text style={styles.metaLabel}>Route Line</Text>
                <Text style={styles.metaValue}>
                  {validationResult.route_number || "Active Corridor"}
                </Text>
              </View>

              <View style={styles.metaRow}>
                <Text style={styles.metaLabel}>Boarding Stop</Text>
                <Text style={styles.metaValue}>{validationResult.boarding_stop_name}</Text>
              </View>

              <View style={styles.metaRow}>
                <Text style={styles.metaLabel}>Destination Stop</Text>
                <Text style={styles.metaValue}>{validationResult.destination_stop_name}</Text>
              </View>

              <View style={styles.metaRow}>
                <Text style={styles.metaLabel}>Total Fare Paid</Text>
                <Text style={[styles.metaValue, { color: "#34d399", fontWeight: "800" }]}>
                  ₹{Number(validationResult.total_fare).toFixed(2)}
                </Text>
              </View>
            </View>

            <TouchableOpacity style={styles.nextButton} onPress={handleClear}>
              <Text style={styles.nextButtonText}>Verify Next Passenger →</Text>
            </TouchableOpacity>
          </View>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
};

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: "#090d16",
  },
  scrollContent: {
    padding: 16,
    paddingTop: 24,
  },
  header: {
    marginBottom: 20,
  },
  title: {
    fontSize: 24,
    fontWeight: "800",
    color: "#f8fafc",
  },
  subtitle: {
    fontSize: 13,
    color: "#94a3b8",
    marginTop: 4,
  },
  inputCard: {
    backgroundColor: "#111827",
    borderRadius: 16,
    padding: 18,
    borderWidth: 1,
    borderColor: "#1f2937",
    marginBottom: 20,
  },
  label: {
    color: "#cbd5e1",
    fontSize: 13,
    fontWeight: "600",
    marginBottom: 8,
  },
  input: {
    backgroundColor: "#1e293b",
    borderRadius: 10,
    padding: 14,
    color: "#f8fafc",
    fontSize: 16,
    fontWeight: "700",
    borderWidth: 1,
    borderColor: "#334155",
    letterSpacing: 1,
    marginBottom: 14,
  },
  buttonRow: {
    flexDirection: "row",
    gap: 10,
  },
  verifyButton: {
    flex: 1,
    backgroundColor: "#0284c7",
    padding: 14,
    borderRadius: 10,
    alignItems: "center",
  },
  disabledButton: {
    opacity: 0.6,
  },
  verifyButtonText: {
    color: "#ffffff",
    fontSize: 15,
    fontWeight: "700",
  },
  clearButton: {
    backgroundColor: "#1e293b",
    paddingHorizontal: 20,
    paddingVertical: 14,
    borderRadius: 10,
    alignItems: "center",
    borderWidth: 1,
    borderColor: "#334155",
  },
  clearButtonText: {
    color: "#94a3b8",
    fontSize: 14,
    fontWeight: "600",
  },
  resultCard: {
    borderRadius: 16,
    padding: 20,
    borderWidth: 1,
    marginBottom: 20,
  },
  validCard: {
    backgroundColor: "#064e3b",
    borderColor: "#10b981",
  },
  invalidCard: {
    backgroundColor: "#450a0a",
    borderColor: "#ef4444",
    padding: 16,
    borderRadius: 14,
    marginBottom: 16,
  },
  resultHeader: {
    flexDirection: "row",
    alignItems: "center",
    marginBottom: 8,
  },
  resultIcon: {
    fontSize: 24,
    marginRight: 10,
  },
  resultStatusText: {
    fontSize: 18,
    fontWeight: "800",
  },
  invalidTitle: {
    fontSize: 16,
    fontWeight: "800",
    color: "#ef4444",
  },
  invalidReason: {
    color: "#fca5a5",
    fontSize: 13,
    marginTop: 4,
    lineHeight: 18,
  },
  messageText: {
    color: "#e2e8f0",
    fontSize: 14,
    lineHeight: 20,
  },
  divider: {
    height: 1,
    backgroundColor: "rgba(255,255,255,0.15)",
    marginVertical: 16,
  },
  metaGrid: {
    gap: 10,
    marginBottom: 16,
  },
  metaRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
  },
  metaLabel: {
    color: "#cbd5e1",
    fontSize: 13,
  },
  metaValue: {
    color: "#f8fafc",
    fontSize: 13,
    fontWeight: "600",
  },
  metaValueHighlight: {
    color: "#ffffff",
    fontSize: 14,
    fontWeight: "800",
  },
  nextButton: {
    backgroundColor: "#ffffff",
    padding: 12,
    borderRadius: 8,
    alignItems: "center",
  },
  nextButtonText: {
    color: "#064e3b",
    fontSize: 14,
    fontWeight: "800",
  },
});
