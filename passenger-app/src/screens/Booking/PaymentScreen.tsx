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
import { Bus, PaymentOrderResponse, Ticket, Trip } from "../../types/api";
import { paymentApi } from "../../api/payment";
import { ticketApi } from "../../api/ticket";

export const PaymentScreen: React.FC<{ route: any; navigation: any }> = ({
  route: routeProp,
  navigation,
}) => {
  const { ticket: initialTicket, bus, trip } = routeProp.params as {
    ticket: Ticket;
    bus: Bus;
    trip: Trip;
  };

  const [ticket, setTicket] = useState<Ticket>(initialTicket);
  const [paymentOrder, setPaymentOrder] = useState<PaymentOrderResponse | null>(null);
  const [paymentStep, setPaymentStep] = useState<
    "INITIATING" | "PENDING" | "PROCESSING" | "VERIFIED" | "FAILED" | "EXPIRED"
  >("INITIATING");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isConfirming, setIsConfirming] = useState<boolean>(false);

  // 1. Initiate Payment Order with Backend
  useEffect(() => {
    const initOrder = async () => {
      try {
        const order = await paymentApi.createPaymentOrder(ticket.id);
        setPaymentOrder(order);
        setPaymentStep("PENDING");
      } catch (err: any) {
        const msg =
          err.response?.data?.detail ||
          err.message ||
          "Failed to initiate payment order.";
        setErrorMessage(msg);
        setPaymentStep("FAILED");
      }
    };

    initOrder();
  }, [ticket.id]);

  // 2. Poll for Authoritative Backend Ticket Status
  const pollTicketStatus = async (ticketId: string, maxAttempts = 10): Promise<boolean> => {
    for (let i = 0; i < maxAttempts; i++) {
      await new Promise((resolve) => setTimeout(resolve, 1500));
      try {
        const latestTicket = await ticketApi.getTicketById(ticketId);
        setTicket(latestTicket);

        if (latestTicket.status === "ISSUED" || latestTicket.status === "PAID") {
          setPaymentStep("VERIFIED");
          return true;
        }
        if (latestTicket.status === "PAYMENT_FAILED") {
          setPaymentStep("FAILED");
          return false;
        }
        if (latestTicket.status === "EXPIRED") {
          setPaymentStep("EXPIRED");
          return false;
        }
      } catch (e) {
        // Continue polling
      }
    }
    return false;
  };

  // 3. User simulates or confirms UPI payment
  const handleAuthorizePayment = async () => {
    if (!paymentOrder) return;

    setIsConfirming(true);
    setPaymentStep("PROCESSING");

    try {
      // In sandbox mode: simulate gateway webhook callback to backend
      await paymentApi.simulateSandboxPaymentConfirmation(
        paymentOrder.provider_order_id,
        paymentOrder.amount,
        "success"
      );

      // Backend verifies HMAC-SHA256 and marks ticket ISSUED. Poll until verified:
      const issued = await pollTicketStatus(ticket.id);
      if (issued) {
        // Navigate to E-Ticket screen
        navigation.replace("TicketView", {
          ticketId: ticket.id,
          bus,
          trip,
        });
      } else {
        setErrorMessage("Payment pending authoritative gateway confirmation. Please refresh.");
      }
    } catch (err: any) {
      const msg =
        err.response?.data?.detail ||
        err.message ||
        "Payment verification failed at gateway.";
      setErrorMessage(msg);
      setPaymentStep("FAILED");
    } finally {
      setIsConfirming(false);
    }
  };

  // Cancel flow
  const handleCancel = async () => {
    try {
      await ticketApi.cancelTicket(ticket.id);
      Alert.alert("Booking Cancelled", "Your pending ticket has been cancelled.");
      navigation.navigate("ScanQR");
    } catch (err: any) {
      navigation.navigate("ScanQR");
    }
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.scrollContent}>
      {/* Header Badge */}
      <View style={styles.header}>
        <Text style={styles.title}>Secure Transit Checkout</Text>
        <Text style={styles.ticketRef}>Booking Ref: {ticket.ticket_number}</Text>
      </View>

      {/* Ticket Summary Card */}
      <View style={styles.card}>
        <View style={styles.summaryRow}>
          <Text style={styles.summaryLabel}>Route & Vehicle</Text>
          <Text style={styles.summaryVal}>
            Route {ticket.route_number_snapshot} • {bus.fleet_number}
          </Text>
        </View>

        <View style={styles.journeySegment}>
          <View style={styles.stopCircle} />
          <View style={styles.stopLine} />
          <View style={[styles.stopCircle, styles.stopCircleDest]} />

          <View style={styles.stopTexts}>
            <Text style={styles.stopTextName}>{ticket.boarding_stop_name_snapshot}</Text>
            <Text style={[styles.stopTextName, { marginTop: 18 }]}>
              {ticket.destination_stop_name_snapshot}
            </Text>
          </View>
        </View>

        <View style={styles.divider} />

        <View style={styles.summaryRow}>
          <Text style={styles.summaryLabel}>Passengers</Text>
          <Text style={styles.summaryVal}>{ticket.passenger_count} Passenger(s)</Text>
        </View>

        <View style={styles.summaryRow}>
          <Text style={styles.summaryLabel}>Total Fare</Text>
          <Text style={styles.totalFareText}>
            ₹{Number(ticket.total_fare).toFixed(2)} {ticket.currency}
          </Text>
        </View>
      </View>

      {/* Payment Status State Card */}
      <View style={styles.statusCard}>
        <Text style={styles.statusTitle}>Payment Gateway Status</Text>

        <View style={styles.statusIndicatorRow}>
          <View
            style={[
              styles.statusDot,
              paymentStep === "PENDING" && styles.dotPending,
              paymentStep === "PROCESSING" && styles.dotProcessing,
              paymentStep === "VERIFIED" && styles.dotVerified,
              paymentStep === "FAILED" && styles.dotFailed,
            ]}
          />
          <Text style={styles.statusStepText}>
            {paymentStep === "INITIATING" && "PAYMENT INITIATED..."}
            {paymentStep === "PENDING" && "PAYMENT PENDING (Awaiting User Authorize)"}
            {paymentStep === "PROCESSING" && "PAYMENT VERIFICATION IN PROGRESS..."}
            {paymentStep === "VERIFIED" && "PAYMENT VERIFIED • TICKET ISSUED"}
            {paymentStep === "FAILED" && "PAYMENT FAILED"}
            {paymentStep === "EXPIRED" && "TICKET EXPIRED"}
          </Text>
        </View>

        {errorMessage && (
          <View style={styles.errorBox}>
            <Text style={styles.errorText}>{errorMessage}</Text>
          </View>
        )}

        {paymentOrder && (
          <View style={styles.gatewayDetails}>
            <Text style={styles.gatewayDetailText}>
              Gateway Provider: {paymentOrder.provider.toUpperCase()}
            </Text>
            <Text style={styles.gatewayDetailText}>
              Order ID: {paymentOrder.provider_order_id}
            </Text>
            {paymentOrder.checkout_params.upi_vpa && (
              <Text style={styles.gatewayDetailText}>
                VPA: {paymentOrder.checkout_params.upi_vpa}
              </Text>
            )}
          </View>
        )}
      </View>

      {/* Action Buttons */}
      {paymentStep === "PENDING" || paymentStep === "PROCESSING" ? (
        <View style={styles.actionBlock}>
          <TouchableOpacity
            style={[styles.payButton, isConfirming && styles.buttonDisabled]}
            onPress={handleAuthorizePayment}
            disabled={isConfirming}
          >
            {isConfirming ? (
              <ActivityIndicator color="#FFFFFF" />
            ) : (
              <Text style={styles.payButtonText}>
                Pay ₹{Number(ticket.total_fare).toFixed(2)} via UPI / Sandbox
              </Text>
            )}
          </TouchableOpacity>

          <TouchableOpacity
            style={styles.cancelButton}
            onPress={handleCancel}
            disabled={isConfirming}
          >
            <Text style={styles.cancelButtonText}>Cancel Transaction</Text>
          </TouchableOpacity>
        </View>
      ) : paymentStep === "VERIFIED" ? (
        <TouchableOpacity
          style={styles.payButton}
          onPress={() =>
            navigation.replace("TicketView", {
              ticketId: ticket.id,
              bus,
              trip,
            })
          }
        >
          <Text style={styles.payButtonText}>View E-Ticket →</Text>
        </TouchableOpacity>
      ) : (
        <TouchableOpacity style={styles.payButton} onPress={() => navigation.navigate("ScanQR")}>
          <Text style={styles.payButtonText}>Return to Scanner</Text>
        </TouchableOpacity>
      )}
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
    marginBottom: 20,
  },
  title: {
    color: "#F8FAFC",
    fontSize: 22,
    fontWeight: "800",
  },
  ticketRef: {
    color: "#38BDF8",
    fontSize: 13,
    fontWeight: "700",
    marginTop: 4,
  },
  card: {
    backgroundColor: "#131B2E",
    borderRadius: 20,
    padding: 20,
    borderWidth: 1,
    borderColor: "#1E293B",
    marginBottom: 16,
  },
  summaryRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginBottom: 8,
  },
  summaryLabel: {
    color: "#94A3B8",
    fontSize: 13,
  },
  summaryVal: {
    color: "#E2E8F0",
    fontSize: 13,
    fontWeight: "600",
  },
  journeySegment: {
    flexDirection: "row",
    alignItems: "flex-start",
    marginVertical: 14,
    paddingLeft: 4,
  },
  stopCircle: {
    width: 12,
    height: 12,
    borderRadius: 6,
    backgroundColor: "#38BDF8",
    marginTop: 2,
  },
  stopCircleDest: {
    backgroundColor: "#10B981",
    marginTop: 24,
    position: "absolute",
    left: 4,
  },
  stopLine: {
    width: 2,
    height: 24,
    backgroundColor: "#334155",
    position: "absolute",
    left: 9,
    top: 14,
  },
  stopTexts: {
    marginLeft: 14,
  },
  stopTextName: {
    color: "#F8FAFC",
    fontSize: 15,
    fontWeight: "700",
  },
  divider: {
    height: 1,
    backgroundColor: "#1E293B",
    marginVertical: 12,
  },
  totalFareText: {
    color: "#10B981",
    fontSize: 20,
    fontWeight: "900",
  },
  statusCard: {
    backgroundColor: "#0F172A",
    borderRadius: 20,
    padding: 20,
    borderWidth: 1,
    borderColor: "#334155",
    marginBottom: 20,
  },
  statusTitle: {
    color: "#F8FAFC",
    fontSize: 15,
    fontWeight: "700",
    marginBottom: 12,
  },
  statusIndicatorRow: {
    flexDirection: "row",
    alignItems: "center",
    marginBottom: 10,
  },
  statusDot: {
    width: 10,
    height: 10,
    borderRadius: 5,
    backgroundColor: "#64748B",
    marginRight: 8,
  },
  dotPending: {
    backgroundColor: "#F59E0B",
  },
  dotProcessing: {
    backgroundColor: "#38BDF8",
  },
  dotVerified: {
    backgroundColor: "#10B981",
  },
  dotFailed: {
    backgroundColor: "#EF4444",
  },
  statusStepText: {
    color: "#E2E8F0",
    fontSize: 13,
    fontWeight: "700",
  },
  errorBox: {
    backgroundColor: "#450A0A",
    padding: 10,
    borderRadius: 8,
    marginTop: 8,
  },
  errorText: {
    color: "#FCA5A5",
    fontSize: 12,
  },
  gatewayDetails: {
    backgroundColor: "#1E293B",
    padding: 12,
    borderRadius: 10,
    marginTop: 10,
    gap: 4,
  },
  gatewayDetailText: {
    color: "#94A3B8",
    fontSize: 11,
    fontFamily: "monospace",
  },
  actionBlock: {
    gap: 12,
  },
  payButton: {
    backgroundColor: "#10B981",
    borderRadius: 16,
    paddingVertical: 16,
    alignItems: "center",
    shadowColor: "#10B981",
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.3,
    shadowRadius: 10,
    elevation: 4,
  },
  buttonDisabled: {
    opacity: 0.6,
  },
  payButtonText: {
    color: "#FFFFFF",
    fontSize: 16,
    fontWeight: "800",
  },
  cancelButton: {
    backgroundColor: "#1E293B",
    borderRadius: 16,
    paddingVertical: 14,
    alignItems: "center",
  },
  cancelButtonText: {
    color: "#94A3B8",
    fontSize: 14,
    fontWeight: "600",
  },
});
