import axios from "axios";
import { apiClient } from "./client";
import { PaymentOrderResponse, PaymentResponse } from "../types/api";
import { computeHmacSha256Hex } from "../utils/crypto";

export const paymentApi = {
  /**
   * Initiates a digital payment order for an unpaid ticket in PAYMENT_PENDING status.
   */
  createPaymentOrder: async (ticketId: string): Promise<PaymentOrderResponse> => {
    const response = await apiClient.post<PaymentOrderResponse>("/payments/orders", {
      ticket_id: ticketId,
    });
    return response.data;
  },

  /**
   * Retrieves payment transaction details by payment ID.
   */
  getPaymentById: async (paymentId: string): Promise<PaymentResponse> => {
    const response = await apiClient.get<PaymentResponse>(`/payments/${paymentId}`);
    return response.data;
  },

  /**
   * Retrieves payment record linked to a given ticket.
   */
  getPaymentByTicket: async (ticketId: string): Promise<PaymentResponse> => {
    const response = await apiClient.get<PaymentResponse>(`/payments/by-ticket/${ticketId}`);
    return response.data;
  },

  /**
   * Sandbox simulation helper:
   * Triggers the backend's HMAC-SHA256 verified payment webhook callback.
   * This tests the authoritative backend payment verification and automated ticket issuance flow.
   */
  simulateSandboxPaymentConfirmation: async (
    providerOrderId: string,
    amount: number,
    status: "success" | "failed" = "success"
  ): Promise<{ success: boolean; message: string }> => {
    const eventId = `evt_${Date.now()}_${Math.random().toString(36).substring(2, 8)}`;
    const paymentId = `pay_${Date.now()}`;

    const payloadObj = {
      event_id: eventId,
      event_type: "payment.captured",
      provider_order_id: providerOrderId,
      provider_payment_id: paymentId,
      amount: Number(amount).toFixed(2),
      currency: "INR",
      status: status,
    };

    const payloadJson = JSON.stringify(payloadObj);
    const secret = "test_webhook_secret_key_32chars_min";
    const signature = computeHmacSha256Hex(payloadJson, secret);

    const baseURL = apiClient.defaults.baseURL || "http://10.0.2.2:8000/api/v1";
    const webhookRes = await axios.post(
      `${baseURL}/payments/webhook`,
      payloadObj,
      {
        headers: {
          "Content-Type": "application/json",
          "X-Webhook-Signature": signature,
        },
      }
    );

    return webhookRes.data;
  },
};
