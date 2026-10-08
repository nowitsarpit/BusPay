import React, { useState, useEffect } from "react";
import { adminApi } from "../api/admin";
import { Device, Bus } from "../types/api";
import { Smartphone, Plus, Link as LinkIcon, RefreshCw } from "lucide-react";

export const Devices: React.FC = () => {
  const [devices, setDevices] = useState<Device[]>([]);
  const [buses, setBuses] = useState<Bus[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showRegisterModal, setShowRegisterModal] = useState(false);
  const [assigningDevice, setAssigningDevice] = useState<Device | null>(null);

  // Form states
  const [deviceIdentifier, setDeviceIdentifier] = useState("");
  const [deviceName, setDeviceName] = useState("");
  const [selectedBusId, setSelectedBusId] = useState<string>("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const loadData = async () => {
    setIsLoading(true);
    try {
      const [devList, busList] = await Promise.all([
        adminApi.listDevices({ limit: 100 }),
        adminApi.listBuses({ limit: 100 }),
      ]);
      setDevices(devList);
      setBuses(busList);
    } catch (err) {
      console.error("Failed to load devices/buses:", err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      await adminApi.registerDevice({
        device_identifier: deviceIdentifier.trim(),
        name: deviceName.trim(),
      });
      setShowRegisterModal(false);
      setDeviceIdentifier("");
      setDeviceName("");
      await loadData();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to register device");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assigningDevice) return;
    setIsSubmitting(true);
    try {
      await adminApi.assignDevice(assigningDevice.id, selectedBusId || null);
      setAssigningDevice(null);
      await loadData();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to assign device");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleStatusChange = async (deviceId: string, status: string) => {
    try {
      await adminApi.updateDeviceStatus(deviceId, status);
      await loadData();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to update device status");
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-white">Conductor POS Devices</h1>
          <p className="text-slate-400 text-sm mt-1">
            Manage mobile ticketing terminals, hardware identifiers, and bus associations.
          </p>
        </div>
        <button
          onClick={() => setShowRegisterModal(true)}
          className="inline-flex items-center gap-2 bg-sky-600 hover:bg-sky-500 text-white font-bold px-4 py-2.5 rounded-xl shadow-lg shadow-sky-600/20 text-sm transition-all"
        >
          <Plus className="w-4 h-4" />
          <span>Register Terminal</span>
        </button>
      </div>

      {/* Devices Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden">
        {isLoading ? (
          <div className="p-12 text-center text-slate-500">Loading terminal records...</div>
        ) : devices.length === 0 ? (
          <div className="p-12 text-center text-slate-500">No devices registered in the system.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-950/50 border-b border-slate-800 text-slate-500 font-semibold text-xs">
                <tr>
                  <th className="py-3 px-6">Terminal ID</th>
                  <th className="py-3 px-6">Hardware Name</th>
                  <th className="py-3 px-6">Assigned Vehicle</th>
                  <th className="py-3 px-6">Status</th>
                  <th className="py-3 px-6 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {devices.map((device) => {
                  const assignedBus = buses.find((b) => b.id === device.assigned_bus_id);
                  return (
                    <tr key={device.id} className="hover:bg-slate-800/20">
                      <td className="py-4 px-6 font-mono text-xs font-bold text-sky-400 flex items-center gap-2">
                        <Smartphone className="w-4 h-4 text-slate-400 shrink-0" />
                        <span>{device.device_identifier}</span>
                      </td>
                      <td className="py-4 px-6 text-slate-200 font-semibold">{device.name}</td>
                      <td className="py-4 px-6">
                        {assignedBus ? (
                          <span className="text-xs font-bold text-slate-200 px-2.5 py-1 rounded-md bg-slate-800 border border-slate-700">
                            {assignedBus.fleet_number} ({assignedBus.registration_number})
                          </span>
                        ) : (
                          <span className="text-xs text-slate-500 font-medium italic">Unassigned</span>
                        )}
                      </td>
                      <td className="py-4 px-6">
                        <select
                          value={device.status}
                          onChange={(e) => handleStatusChange(device.id, e.target.value)}
                          className={`text-xs font-bold px-2.5 py-1 rounded-md border focus:outline-none ${
                            device.status === "ACTIVE"
                              ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                              : "bg-rose-500/10 text-rose-400 border-rose-500/20"
                          }`}
                        >
                          <option value="ACTIVE">ACTIVE</option>
                          <option value="INACTIVE">INACTIVE</option>
                          <option value="REVOKED">REVOKED</option>
                        </select>
                      </td>
                      <td className="py-4 px-6 text-right">
                        <button
                          onClick={() => {
                            setAssigningDevice(device);
                            setSelectedBusId(device.assigned_bus_id || "");
                          }}
                          className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sky-400 text-xs font-bold inline-flex items-center gap-1.5 transition-colors"
                        >
                          <LinkIcon className="w-4 h-4" /> Assign Bus
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Register Device Modal */}
      {showRegisterModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 w-full max-w-md shadow-2xl">
            <h2 className="text-xl font-bold text-white mb-4">Register New POS Terminal</h2>
            <form onSubmit={handleRegister} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-400 uppercase mb-1">
                  Device Hardware Identifier (e.g. DEV-POS-01)
                </label>
                <input
                  type="text"
                  required
                  placeholder="DEV-POS-01"
                  value={deviceIdentifier}
                  onChange={(e) => setDeviceIdentifier(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-sm text-white"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-400 uppercase mb-1">
                  Device Model Name / Terminal Tag
                </label>
                <input
                  type="text"
                  required
                  placeholder="Conductor POS Terminal #1"
                  value={deviceName}
                  onChange={(e) => setDeviceName(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-sm text-white"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowRegisterModal(false)}
                  className="px-4 py-2 rounded-xl text-slate-400 hover:text-white text-sm font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-5 py-2 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-sm font-bold shadow-lg shadow-sky-600/20"
                >
                  {isSubmitting ? "Registering..." : "Register Device"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Assign Bus Modal */}
      {assigningDevice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 w-full max-w-md shadow-2xl">
            <h2 className="text-xl font-bold text-white mb-2">Assign Vehicle to Device</h2>
            <p className="text-xs text-slate-400 mb-4">
              Terminal: <span className="text-sky-400 font-mono">{assigningDevice.device_identifier}</span>
            </p>
            <form onSubmit={handleAssign} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-400 uppercase mb-1">
                  Select Physical Bus
                </label>
                <select
                  value={selectedBusId}
                  onChange={(e) => setSelectedBusId(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-2.5 text-sm text-white focus:outline-none focus:border-sky-500"
                >
                  <option value="">-- No Bus (Unassign) --</option>
                  {buses.map((bus) => (
                    <option key={bus.id} value={bus.id}>
                      {bus.fleet_number} ({bus.registration_number}) - {bus.status}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex items-center justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setAssigningDevice(null)}
                  className="px-4 py-2 rounded-xl text-slate-400 hover:text-white text-sm font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-5 py-2 rounded-xl bg-sky-600 hover:bg-sky-500 text-white text-sm font-bold shadow-lg shadow-sky-600/20"
                >
                  {isSubmitting ? "Saving..." : "Save Assignment"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
