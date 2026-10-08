import { apiClient } from "./client";
import { Ticket } from "../types/api";

export interface TicketCreatePayload {
  trip_id: string;
  boarding_stop_id: string;
  destination_stop_id: string;
  passenger_count: number;
  passenger_names?: string[];
}

export const ticketApi = {
  /**
   * Self-ticketing: creates travel ticket with authoritative fare in PAYMENT_PENDING status.
   */
  createTicket: async (payload: TicketCreatePayload): Promise<Ticket> => {
    const response = await apiClient.post<Ticket>("/tickets", payload);
    return response.data;
  },

  /**
   * Retrieves ticket details (IDOR/BOLA guarded).
   */
  getTicketById: async (ticketId: string): Promise<Ticket> => {
    const response = await apiClient.get<Ticket>(`/tickets/${ticketId}`);
    return response.data;
  },

  /**
   * Retrieves authenticated passenger's personal ticket history.
   */
  getMyTickets: async (offset = 0, limit = 50): Promise<Ticket[]> => {
    const response = await apiClient.get<Ticket[]>("/tickets/my", {
      params: { offset, limit },
    });
    return response.data;
  },

  /**
   * Cancels unpaid or pre-boarding ticket.
   */
  cancelTicket: async (ticketId: string): Promise<Ticket> => {
    const response = await apiClient.post<Ticket>(`/tickets/${ticketId}/cancel`);
    return response.data;
  },
};
