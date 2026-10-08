import { SyncTicketEvent } from "../types/api";
import { getWsBaseUrl } from "../api/client";

export type ConnectionStatus = "DISCONNECTED" | "CONNECTING" | "CONNECTED" | "RECONNECTING";

type TicketListener = (event: SyncTicketEvent) => void;
type StatusListener = (status: ConnectionStatus, message?: string) => void;
type AckListener = (eventId: string, latencyMs: number) => void;

class ConductorWebSocketService {
  private ws: WebSocket | null = null;
  private deviceIdentifier: string | null = null;
  private token: string | null = null;
  private status: ConnectionStatus = "DISCONNECTED";
  private reconnectAttempts = 0;
  private maxReconnectDelay = 15000;
  private reconnectTimeoutId: any = null;
  private pingIntervalId: any = null;
  private isIntentionallyClosed = false;

  private ticketListeners: Set<TicketListener> = new Set();
  private statusListeners: Set<StatusListener> = new Set();
  private ackListeners: Set<AckListener> = new Set();

  public getStatus(): ConnectionStatus {
    return this.status;
  }

  public connect(deviceIdentifier: string, token: string): void {
    this.deviceIdentifier = deviceIdentifier;
    this.token = token;
    this.isIntentionallyClosed = false;
    this.reconnectAttempts = 0;
    this._initiateConnection();
  }

  public disconnect(): void {
    this.isIntentionallyClosed = true;
    this._cleanup();
    this._updateStatus("DISCONNECTED");
  }

  private _initiateConnection(): void {
    if (!this.deviceIdentifier || !this.token) {
      this._updateStatus("DISCONNECTED", "Missing credentials or device identifier.");
      return;
    }

    this._cleanup();
    this._updateStatus(this.reconnectAttempts > 0 ? "RECONNECTING" : "CONNECTING");

    try {
      const wsBase = getWsBaseUrl();
      const wsUrl = `${wsBase}/sync/ws/conductor/${encodeURIComponent(
        this.deviceIdentifier
      )}?token=${encodeURIComponent(this.token)}`;

      this.ws = new WebSocket(wsUrl);

      this.ws.onopen = () => {
        this.reconnectAttempts = 0;
        this._updateStatus("CONNECTED");
        this._startHeartbeat();
      };

      this.ws.onmessage = (event: WebSocketMessageEvent) => {
        try {
          const data = JSON.parse(event.data);
          this._handleIncomingMessage(data);
        } catch (err) {
          console.warn("[ConductorWS] Failed to parse message:", err);
        }
      };

      this.ws.onerror = (error) => {
        console.warn("[ConductorWS] Socket error:", error);
      };

      this.ws.onclose = (closeEvent) => {
        this._stopHeartbeat();
        if (this.isIntentionallyClosed) {
          this._updateStatus("DISCONNECTED");
        } else {
          this._handleUnexpectedClose(closeEvent.code, closeEvent.reason);
        }
      };
    } catch (err) {
      console.error("[ConductorWS] Connection initiation error:", err);
      this._scheduleReconnect();
    }
  }

  private _handleIncomingMessage(data: any): void {
    if (data.event_type === "CONNECTION_ESTABLISHED") {
      this._updateStatus("CONNECTED", data.message);
      return;
    }

    if (data.event_type === "TICKET_ISSUED") {
      const ticketEvent = data as SyncTicketEvent;
      // Send immediate latency acknowledgement
      this._sendAck(ticketEvent.event_id);
      // Notify active UI listeners
      this.ticketListeners.forEach((listener) => {
        try {
          listener(ticketEvent);
        } catch (e) {
          console.error("Error in ticket listener:", e);
        }
      });
      return;
    }

    if (data.status === "ack_recorded" && data.event_id) {
      this.ackListeners.forEach((listener) => {
        try {
          listener(data.event_id, data.latency_ms);
        } catch (e) {
          console.error("Error in ack listener:", e);
        }
      });
      return;
    }

    if (data.status === "pong") {
      // Heartbeat acknowledged
      return;
    }
  }

  private _sendAck(eventId: string): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      const ackPayload = {
        action: "ack",
        event_id: eventId,
        client_received_at: new Date().toISOString(),
      };
      this.ws.send(JSON.stringify(ackPayload));
    }
  }

  private _startHeartbeat(): void {
    this._stopHeartbeat();
    this.pingIntervalId = setInterval(() => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ action: "ping" }));
      }
    }, 25000);
  }

  private _stopHeartbeat(): void {
    if (this.pingIntervalId) {
      clearInterval(this.pingIntervalId);
      this.pingIntervalId = null;
    }
  }

  private _handleUnexpectedClose(code: number, reason: string): void {
    console.warn(`[ConductorWS] Disconnected (code: ${code}, reason: ${reason})`);
    if (code === 1008) {
      // Policy violation: Unauthorized role, inactive device or unassigned
      this._updateStatus("DISCONNECTED", `Authorization failed: ${reason || "Policy violation"}`);
      return;
    }
    this._scheduleReconnect();
  }

  private _scheduleReconnect(): void {
    if (this.isIntentionallyClosed) return;

    this.reconnectAttempts += 1;
    const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts - 1), this.maxReconnectDelay);
    this._updateStatus("RECONNECTING", `Reconnecting in ${(delay / 1000).toFixed(0)}s...`);

    if (this.reconnectTimeoutId) {
      clearTimeout(this.reconnectTimeoutId);
    }

    this.reconnectTimeoutId = setTimeout(() => {
      this._initiateConnection();
    }, delay);
  }

  private _updateStatus(newStatus: ConnectionStatus, message?: string): void {
    this.status = newStatus;
    this.statusListeners.forEach((listener) => {
      try {
        listener(newStatus, message);
      } catch (e) {
        console.error("Error in status listener:", e);
      }
    });
  }

  private _cleanup(): void {
    this._stopHeartbeat();
    if (this.reconnectTimeoutId) {
      clearTimeout(this.reconnectTimeoutId);
      this.reconnectTimeoutId = null;
    }
    if (this.ws) {
      this.ws.onopen = null;
      this.ws.onmessage = null;
      this.ws.onerror = null;
      this.ws.onclose = null;
      try {
        this.ws.close();
      } catch {
        // Ignore close error
      }
      this.ws = null;
    }
  }

  public onTicketIssued(listener: TicketListener): () => void {
    this.ticketListeners.add(listener);
    return () => this.ticketListeners.delete(listener);
  }

  public onStatusChange(listener: StatusListener): () => void {
    this.statusListeners.add(listener);
    listener(this.status);
    return () => this.statusListeners.delete(listener);
  }

  public onAckRecorded(listener: AckListener): () => void {
    this.ackListeners.add(listener);
    return () => this.ackListeners.delete(listener);
  }
}

export const conductorWs = new ConductorWebSocketService();
