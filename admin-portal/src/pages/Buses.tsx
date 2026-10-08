import React, { useState, useEffect } from "react";
import { adminApi } from "../api/admin";
import { Bus, BusQRCode } from "../types/api";
import { BusFront, Plus, QrCode, Filter, RefreshCw } from "lucide-react";

export const Buses: React.FC = () => {
  const [buses, setBuses] = useState<Bus[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [isLoading, setIsLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [selectedQr, setSelectedQr] = useState<BusQRCode | null>(null);

  // Form state
  const [fleetNumber, setFleetNumber] = useState("");
  const [registrationNumber, setRegistrationNumber] = useState("");
  const [capacity, setCapacity] = useState(45);
  const [model, setModel] = useState("Ashok Leyland Viking BS-VI");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const loadBuses = async () => {
    setIsLoading(true);
    try {
      const data = await adminApi.listBuses({
        status: statusFilter || undefined,
        limit: 100,
      });
      setBuses(data);
    } catch (err) {
      console.error("Failed to load buses:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadBuses();
  }, [statusFilter]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      await adminApi.createBus({
        fleet_number: fleetNumber.trim(),
        registration_number: registrationNumber.trim(),
        capacity: Number(capacity),
        model: model.trim(),
      });
      setShowCreateModal(false);
      setFleetNumber("");
      setRegistrationNumber("");
      await loadBuses();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to create bus");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleStatusChange = async (busId: string, newStatus: string) => {
    try {
      await adminApi.updateBusStatus(busId, newStatus);
      await loadBuses();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to update bus status");
    }
  };

  const handleViewQr = async (busId: string) => {
    try {
      const qr = await adminApi.getBusQr(busId);
      setSelectedQr(qr);
    } catch (err: any) {
      alert(err.response?.data?.detail || "Could not retrieve bus QR code.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-white">Fleet Buses Management</h1>
          <p className="text-slate-400 text-sm mt-1">
            Provision transit vehicles, assign static QR identifiers, and configure status.
          </p>
        </div>
        <button
          onClick={() => setShowCreateModal(true)}
          className="inline-flex items-center gap-2 bg-sky-600 hover:bg-sky-500 text-white font-bold px-4 py-2.5 rounded-xl shadow-lg shadow-sky-600/20 text-sm transition-all"
        >
          <Plus className="w-4 h-4" />
          <span>Provision New Bus</span>
        </button>
      </div>

      {/* Filter Bar */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Filter className="w-4 h-4 text-slate-500" />
          <span className="text-xs font-bold text-slate-400 uppercase">Operational Status:</span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-white focus:outline-none focus:border-sky-500"
          >
            <option value="">All Statuses</option>
            <option value="ACTIVE">ACTIVE</option>
            <option value="IN_SERVICE">IN_SERVICE</option>
            <option value="MAINTENANCE">MAINTENANCE</option>
            <option value="OUT_OF_SERVICE">OUT_OF_SERVICE</option>
          </select>
        </div>
        <button
          onClick={loadBuses}
          className="text-slate-400 hover:text-white text-xs flex items-center gap-1 font-semibold"
        >
          <RefreshCw className="w-3.5 h-3.5" /> Refresh List
        </button>
      </div>

      {/* Buses Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden">
        {isLoading ? (
          <div className="p-12 text-center text-slate-500">Loading fleet records...</div>
        ) : buses.length === 0 ? (
          <div className="p-12 text-center text-slate-500">No buses matching filter criteria.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-950/50 border-b border-slate-800 text-slate-500 font-semibold text-xs">
                <tr>
                  <th className="py-3 px-6">Fleet Number</th>
                  <th className="py-3 px-6">License Plate</th>
                  <th className="py-3 px-6">Capacity</th>
                  <th className="py-3 px-6">Vehicle Model</th>
                  <th className="py-3 px-6">Status</th>
                  <th className="py-3 px-6 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {buses.map((bus) => (
                  <tr key={bus.id} className="hover:bg-slate-800/20">
                    <td className="py-4 px-6 font-bold text-white flex items-center gap-2">
                      <BusFront className="w-4 h-4 text-sky-400 shrink-0" />
                      <span>{bus.fleet_number}</span>
                    </td>
                    <td className="py-4 px-6 font-mono text-xs text-slate-300">
                      {bus.registration_number}
                    </td>
                    <td className="py-4 px-6 text-slate-300">{bus.capacity} seats</td>
                    <td className="py-4 px-6 text-slate-400 text-xs">{bus.model || "Standard"}</td>
                    <td className="py-4 px-6">
                      <select
                        value={bus.status}
                        onChange={(e) => handleStatusChange(bus.id, e.target.value)}
                        className={`text-xs font-bold px-2.5 py-1 rounded-md border focus:outline-none ${
                          bus.status === "ACTIVE"
                            ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                            : bus.status === "IN_SERVICE"
                            ? "bg-sky-500/10 text-sky-400 border-sky-500/20"
                            : "bg-amber-500/10 text-amber-400 border-amber-500/20"
                        }`}
                      >
                        <option value="ACTIVE">ACTIVE</option>
                        <option value="IN_SERVICE">IN_SERVICE</option>
                        <option value="MAINTENANCE">MAINTENANCE</option>
                        <option value="OUT_OF_SERVICE">OUT_OF_SERVICE</option>
                      </select>
                    </td>
                    <td className="py-4 px-6 text-right">
                      <button
                        onClick={() => handleViewQr(bus.id)}
                        className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sky-400 text-xs font-bold inline-flex items-center gap-1.5 transition-colors"
                      >
                        <QrCode className="w-4 h-4" /> View QR
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create Bus Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 w-full max-w-md shadow-2xl">
            <h2 className="text-xl font-bold text-white mb-4">Provision New Bus</h2>
            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-400 uppercase mb-1">
                  Fleet Number (e.g. KA-01-F-101)
                </label>
                <input
                  type="text"
                  required
                  value={fleetNumber}
                  onChange={(e) => setFleetNumber(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-sm text-white"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-400 uppercase mb-1">
                  Registration License Plate
                </label>
                <input
                  type="text"
                  required
                  value={registrationNumber}
                  onChange={(e) => setRegistrationNumber(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-sm text-white"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-400 uppercase mb-1">
                  Passenger Capacity
                </label>
                <input
                  type="number"
                  min="1"
                  max="120"
                  required
                  value={capacity}
                  onChange={(e) => setCapacity(Number(e.target.value))}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-sm text-white"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-400 uppercase mb-1">
                  Vehicle Model
                </label>
                <input
                  type="text"
                  value={model}
                  onChange={(e) => setModel(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-sm text-white"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 rounded-xl text-slate-400 hover:text-white text-sm font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-5 py-2 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-sm font-bold shadow-lg shadow-sky-600/20"
                >
                  {isSubmitting ? "Creating..." : "Create Bus"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* QR Code Modal */}
      {selectedQr && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 w-full max-w-sm shadow-2xl text-center">
            <h2 className="text-lg font-bold text-white mb-2">Static Bus QR Code</h2>
            <p className="text-xs text-slate-400 mb-6">
              Assigned physical code physically mounted inside vehicle.
            </p>

            <div className="bg-white p-6 rounded-2xl inline-block mx-auto mb-4">
              <QrCode className="w-36 h-36 text-slate-950" />
            </div>

            <div className="bg-slate-950 p-3 rounded-xl border border-slate-800 font-mono text-xs text-sky-400 select-all mb-6">
              {selectedQr.code}
            </div>

            <button
              onClick={() => setSelectedQr(null)}
              className="w-full bg-slate-800 hover:bg-slate-700 text-white font-bold py-2.5 rounded-xl text-sm transition-colors"
            >
              Close
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
