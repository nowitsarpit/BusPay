import React, { useEffect, useState } from "react";
import { adminApi } from "../api/admin";
import { Ticket, TicketStatus } from "../types/api";
import {
  Ticket as TicketIcon,
  Search,
  Filter,
  CheckCircle2,
  Clock,
  RefreshCw,
  Eye,
  X,
  AlertCircle,
  Users,
  MapPin,
  ArrowRight,
} from "lucide-react";

export const Tickets: React.FC = () => {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [searchTerm, setSearchTerm] = useState("");

  // Inspect Ticket Modal
  const [selectedTicket, setSelectedTicket] = useState<Ticket | null>(null);

  const fetchTickets = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await adminApi.listTickets(
        statusFilter ? { status: statusFilter } : undefined
      );
      setTickets(data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to load tickets");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchTickets();
  }, [statusFilter]);

  const filteredTickets = tickets.filter(
    (t) =>
      t.ticket_number.toLowerCase().includes(searchTerm.toLowerCase()) ||
      t.boarding_stop_name_snapshot.toLowerCase().includes(searchTerm.toLowerCase()) ||
      t.destination_stop_name_snapshot.toLowerCase().includes(searchTerm.toLowerCase()) ||
      t.route_number_snapshot.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const getStatusBadge = (status: TicketStatus) => {
    switch (status) {
      case "ISSUED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="w-3 h-3" />
            Issued
          </span>
        );
      case "BOARDED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
            <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse" />
            Boarded
          </span>
        );
      case "COMPLETED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200">
            Completed
          </span>
        );
      case "PAYMENT_PENDING":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
            <Clock className="w-3 h-3" />
            Pending Pay
          </span>
        );
      case "CANCELLED":
      case "EXPIRED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
            {status}
          </span>
        );
      default:
        return <span className="text-xs">{status}</span>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Digital Tickets & Transit Passes
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Real-time inspection of commuter tickets, boarding logs, and fare snapshots
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={fetchTickets}
            className="inline-flex items-center gap-2 px-3 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors shadow-sm"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
        </div>
      </div>

      {/* Filter / Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm flex flex-col md:flex-row gap-4 justify-between items-center">
        <div className="relative w-full md:w-96">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search ticket #, route, or stop..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-4 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all"
          />
        </div>

        <div className="flex items-center gap-3 w-full md:w-auto">
          <div className="flex items-center gap-2">
            <Filter className="w-4 h-4 text-slate-400" />
            <span className="text-xs font-semibold text-slate-600 uppercase tracking-wider">
              Status:
            </span>
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="text-sm bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
          >
            <option value="">All Statuses</option>
            <option value="ISSUED">Issued</option>
            <option value="BOARDED">Boarded</option>
            <option value="COMPLETED">Completed</option>
            <option value="PAYMENT_PENDING">Payment Pending</option>
            <option value="CANCELLED">Cancelled</option>
          </select>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-rose-700 text-sm flex items-center justify-between">
          <span>{error}</span>
          <button onClick={fetchTickets} className="font-semibold underline">
            Try again
          </button>
        </div>
      )}

      {/* Tickets Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
        {isLoading ? (
          <div className="p-12 text-center text-slate-400 flex flex-col items-center">
            <RefreshCw className="w-8 h-8 animate-spin text-blue-500 mb-3" />
            <p className="text-sm font-medium">Loading ticket ledger...</p>
          </div>
        ) : filteredTickets.length === 0 ? (
          <div className="p-12 text-center text-slate-500 flex flex-col items-center">
            <TicketIcon className="w-12 h-12 text-slate-300 mb-3" />
            <h3 className="text-base font-semibold text-slate-800">No Tickets Found</h3>
            <p className="text-sm text-slate-500 mt-1">
              Tickets booked by passengers on active trips will appear here in real time.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50/80 text-xs uppercase font-semibold text-slate-500 tracking-wider border-b border-slate-200">
                <tr>
                  <th className="py-3.5 px-4">Ticket Number</th>
                  <th className="py-3.5 px-4">Route & Corridor</th>
                  <th className="py-3.5 px-4">Journey Origin → Destination</th>
                  <th className="py-3.5 px-4">Fare Total</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-4">Time Issued</th>
                  <th className="py-3.5 px-4 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredTickets.map((ticket) => (
                  <tr key={ticket.id} className="hover:bg-slate-50/50 transition-colors">
                    <td className="py-3.5 px-4">
                      <div className="font-mono font-bold text-slate-900 text-xs">
                        {ticket.ticket_number}
                      </div>
                      <div className="flex items-center gap-1 text-[11px] text-slate-400 mt-0.5">
                        <Users className="w-3 h-3" />
                        <span>{ticket.passenger_count} Passenger(s)</span>
                      </div>
                    </td>
                    <td className="py-3.5 px-4">
                      <span className="px-2 py-0.5 bg-blue-50 text-blue-700 font-bold font-mono text-xs rounded border border-blue-200/50">
                        {ticket.route_number_snapshot}
                      </span>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-1.5 text-xs text-slate-800 font-medium">
                        <span className="truncate max-w-[120px]">
                          {ticket.boarding_stop_name_snapshot}
                        </span>
                        <ArrowRight className="w-3 h-3 text-slate-400 shrink-0" />
                        <span className="truncate max-w-[120px]">
                          {ticket.destination_stop_name_snapshot}
                        </span>
                      </div>
                      <div className="text-[10px] text-slate-400 font-mono mt-0.5">
                        {ticket.distance_km_snapshot} km
                      </div>
                    </td>
                    <td className="py-3.5 px-4 font-mono font-semibold text-slate-900">
                      {ticket.currency} {ticket.total_fare}
                    </td>
                    <td className="py-3.5 px-4">{getStatusBadge(ticket.status)}</td>
                    <td className="py-3.5 px-4 text-xs font-mono text-slate-500">
                      {ticket.issued_at
                        ? new Date(ticket.issued_at).toLocaleTimeString()
                        : new Date(ticket.created_at).toLocaleTimeString()}
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <button
                        onClick={() => setSelectedTicket(ticket)}
                        className="p-1.5 text-slate-500 hover:text-blue-600 hover:bg-slate-100 rounded-lg transition-colors"
                        title="View Full Ticket Details"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modal: View Ticket Details */}
      {selectedTicket && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm animate-fade-in">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl border border-slate-100">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <TicketIcon className="w-5 h-5 text-blue-600" />
                <h2 className="text-lg font-bold text-slate-900">
                  Ticket #{selectedTicket.ticket_number}
                </h2>
              </div>
              <button
                onClick={() => setSelectedTicket(null)}
                className="p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="py-4 space-y-4">
              <div className="flex items-center justify-between p-3 bg-slate-50 rounded-xl border border-slate-200">
                <span className="text-xs text-slate-500 uppercase font-semibold">
                  Status
                </span>
                <div>{getStatusBadge(selectedTicket.status)}</div>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="p-3 bg-slate-50 rounded-lg border border-slate-100">
                  <div className="text-slate-400 mb-1">Route Corridor</div>
                  <div className="font-bold text-slate-900 text-sm">
                    {selectedTicket.route_number_snapshot}
                  </div>
                </div>
                <div className="p-3 bg-slate-50 rounded-lg border border-slate-100">
                  <div className="text-slate-400 mb-1">Passenger Count</div>
                  <div className="font-bold text-slate-900 text-sm">
                    {selectedTicket.passenger_count} Person(s)
                  </div>
                </div>
              </div>

              <div className="p-3 bg-slate-50 rounded-lg border border-slate-100 text-xs space-y-2">
                <div className="text-slate-400">Transit Path</div>
                <div className="flex items-center gap-2 font-medium text-slate-800">
                  <MapPin className="w-4 h-4 text-emerald-500 shrink-0" />
                  <span>{selectedTicket.boarding_stop_name_snapshot}</span>
                </div>
                <div className="flex items-center gap-2 font-medium text-slate-800">
                  <MapPin className="w-4 h-4 text-rose-500 shrink-0" />
                  <span>{selectedTicket.destination_stop_name_snapshot}</span>
                </div>
                <div className="text-slate-500 font-mono pt-1 border-t border-slate-200">
                  Distance: {selectedTicket.distance_km_snapshot} km
                </div>
              </div>

              <div className="p-3 bg-blue-50/50 rounded-lg border border-blue-100 text-xs font-mono space-y-1.5">
                <div className="flex justify-between text-slate-600">
                  <span>Unit Rate:</span>
                  <span>{selectedTicket.currency} {selectedTicket.unit_fare}</span>
                </div>
                <div className="flex justify-between font-bold text-slate-900 text-sm border-t border-blue-100 pt-1">
                  <span>Total Amount Paid:</span>
                  <span>{selectedTicket.currency} {selectedTicket.total_fare}</span>
                </div>
              </div>

              <div className="text-[11px] font-mono text-slate-400 space-y-1">
                <div>Ticket ID: {selectedTicket.id}</div>
                <div>Passenger ID: {selectedTicket.passenger_id}</div>
                <div>Trip ID: {selectedTicket.trip_id}</div>
                <div>
                  Created: {new Date(selectedTicket.created_at).toLocaleString()}
                </div>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 flex justify-end">
              <button
                onClick={() => setSelectedTicket(null)}
                className="px-4 py-2 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
