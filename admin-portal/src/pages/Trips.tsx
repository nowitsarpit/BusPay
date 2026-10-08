import React, { useEffect, useState } from "react";
import { adminApi } from "../api/admin";
import { Trip, Bus, Route, User, Device, TripStatus } from "../types/api";
import {
  CalendarClock,
  Plus,
  Play,
  CheckCircle,
  XCircle,
  Filter,
  RefreshCw,
  Bus as BusIcon,
  Route as RouteIcon,
  UserCheck,
  Smartphone,
  Clock,
} from "lucide-react";

export const Trips: React.FC = () => {
  const [trips, setTrips] = useState<Trip[]>([]);
  const [buses, setBuses] = useState<Bus[]>([]);
  const [routes, setRoutes] = useState<Route[]>([]);
  const [conductors, setConductors] = useState<User[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);

  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");

  // Create Trip Modal
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [selectedBusId, setSelectedBusId] = useState("");
  const [selectedRouteId, setSelectedRouteId] = useState("");
  const [selectedConductorId, setSelectedConductorId] = useState("");
  const [selectedDeviceId, setSelectedDeviceId] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  const fetchTrips = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await adminApi.listTrips(
        statusFilter ? { status: statusFilter } : undefined
      );
      setTrips(data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to load trips");
    } finally {
      setIsLoading(false);
    }
  };

  const loadDependencies = async () => {
    try {
      const [busList, routeList, userList, deviceList] = await Promise.all([
        adminApi.listBuses(),
        adminApi.listRoutes(),
        adminApi.listUsers(),
        adminApi.listDevices(),
      ]);
      setBuses(busList.filter((b) => b.status === "ACTIVE" || b.status === "IN_SERVICE"));
      setRoutes(routeList);
      setConductors(userList.filter((u) => u.role === "CONDUCTOR"));
      setDevices(deviceList.filter((d) => d.status === "ACTIVE"));
    } catch (err) {
      console.error("Failed to load trip dependencies", err);
    }
  };

  useEffect(() => {
    fetchTrips();
    loadDependencies();
  }, [statusFilter]);

  const handleCreateTrip = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setModalError(null);
    try {
      await adminApi.createTrip({
        bus_id: selectedBusId,
        route_id: selectedRouteId,
        conductor_id: selectedConductorId || undefined,
        device_id: selectedDeviceId || undefined,
      });
      setShowCreateModal(false);
      setSelectedBusId("");
      setSelectedRouteId("");
      setSelectedConductorId("");
      setSelectedDeviceId("");
      fetchTrips();
    } catch (err: any) {
      setModalError(
        err?.response?.data?.detail || err?.message || "Failed to schedule trip"
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleActivateTrip = async (tripId: string) => {
    try {
      await adminApi.activateTrip(tripId);
      fetchTrips();
    } catch (err: any) {
      alert(err?.response?.data?.detail || "Failed to activate trip");
    }
  };

  const handleCompleteTrip = async (tripId: string) => {
    try {
      await adminApi.completeTrip(tripId);
      fetchTrips();
    } catch (err: any) {
      alert(err?.response?.data?.detail || "Failed to complete trip");
    }
  };

  const handleCancelTrip = async (tripId: string) => {
    if (!window.confirm("Are you sure you want to cancel this trip?")) return;
    try {
      await adminApi.cancelTrip(tripId);
      fetchTrips();
    } catch (err: any) {
      alert(err?.response?.data?.detail || "Failed to cancel trip");
    }
  };

  const getStatusBadge = (status: TripStatus) => {
    switch (status) {
      case "ACTIVE":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            Live / Active
          </span>
        );
      case "SCHEDULED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
            <Clock className="w-3 h-3" />
            Scheduled
          </span>
        );
      case "COMPLETED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200">
            <CheckCircle className="w-3 h-3" />
            Completed
          </span>
        );
      case "CANCELLED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
            <XCircle className="w-3 h-3" />
            Cancelled
          </span>
        );
      default:
        return <span>{status}</span>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Trips & Shift Operations
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Dispatch, monitor, activate, and manage live transit services
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={fetchTrips}
            className="inline-flex items-center gap-2 px-3 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors shadow-sm"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
          <button
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-semibold text-white bg-blue-600 rounded-lg hover:bg-blue-700 transition-colors shadow-sm shadow-blue-500/20"
          >
            <Plus className="w-4 h-4" />
            Schedule Trip
          </button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm flex flex-col sm:flex-row gap-4 justify-between items-center">
        <div className="flex items-center gap-2">
          <Filter className="w-4 h-4 text-slate-400" />
          <span className="text-xs font-semibold text-slate-600 uppercase tracking-wider">
            Filter Status:
          </span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="text-sm bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
          >
            <option value="">All Statuses</option>
            <option value="ACTIVE">Live / Active</option>
            <option value="SCHEDULED">Scheduled</option>
            <option value="COMPLETED">Completed</option>
            <option value="CANCELLED">Cancelled</option>
          </select>
        </div>
        <div className="text-xs text-slate-500">
          Total Trips: <span className="font-semibold text-slate-800">{trips.length}</span>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-rose-700 text-sm flex items-center justify-between">
          <span>{error}</span>
          <button onClick={fetchTrips} className="font-semibold underline">
            Try again
          </button>
        </div>
      )}

      {/* Trips Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
        {isLoading ? (
          <div className="p-12 text-center text-slate-400 flex flex-col items-center">
            <RefreshCw className="w-8 h-8 animate-spin text-blue-500 mb-3" />
            <p className="text-sm font-medium">Loading operational trips...</p>
          </div>
        ) : trips.length === 0 ? (
          <div className="p-12 text-center text-slate-500 flex flex-col items-center">
            <CalendarClock className="w-12 h-12 text-slate-300 mb-3" />
            <h3 className="text-base font-semibold text-slate-800">No Trips Scheduled</h3>
            <p className="text-sm text-slate-500 mt-1">
              Create a trip assigning a bus, route, and optional conductor device.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50/80 text-xs uppercase font-semibold text-slate-500 tracking-wider border-b border-slate-200">
                <tr>
                  <th className="py-3.5 px-4">Trip ID / Route</th>
                  <th className="py-3.5 px-4">Assigned Bus</th>
                  <th className="py-3.5 px-4">Conductor & Device</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-4">Start / End Time</th>
                  <th className="py-3.5 px-4 text-right">Operational Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {trips.map((trip) => (
                  <tr key={trip.id} className="hover:bg-slate-50/50 transition-colors">
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-2">
                        <RouteIcon className="w-4 h-4 text-blue-500" />
                        <div>
                          <div className="font-bold text-slate-900">
                            {trip.route ? trip.route.route_number : "Route"}
                          </div>
                          <div className="text-xs text-slate-500 truncate max-w-[180px]">
                            {trip.route?.name}
                          </div>
                          <div className="font-mono text-[10px] text-slate-400">
                            ID: {trip.id.substring(0, 8)}...
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-1.5 font-medium text-slate-800">
                        <BusIcon className="w-4 h-4 text-slate-400" />
                        <span>{trip.bus?.fleet_number || trip.bus_id}</span>
                      </div>
                      <div className="text-xs text-slate-400 font-mono">
                        {trip.bus?.registration_number}
                      </div>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex items-center gap-1.5 text-xs text-slate-700">
                        <UserCheck className="w-3.5 h-3.5 text-slate-400" />
                        <span>{trip.conductor?.name || "Unassigned"}</span>
                      </div>
                      {trip.device && (
                        <div className="flex items-center gap-1 text-[11px] text-slate-400 font-mono mt-0.5">
                          <Smartphone className="w-3 h-3" />
                          <span>{trip.device.name}</span>
                        </div>
                      )}
                    </td>
                    <td className="py-3.5 px-4">{getStatusBadge(trip.status)}</td>
                    <td className="py-3.5 px-4 text-xs text-slate-500 font-mono">
                      {trip.actual_start_time ? (
                        <div>Started: {new Date(trip.actual_start_time).toLocaleTimeString()}</div>
                      ) : (
                        <div>Created: {new Date(trip.created_at).toLocaleTimeString()}</div>
                      )}
                      {trip.actual_end_time && (
                        <div className="text-slate-400">
                          Ended: {new Date(trip.actual_end_time).toLocaleTimeString()}
                        </div>
                      )}
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        {trip.status === "SCHEDULED" && (
                          <button
                            onClick={() => handleActivateTrip(trip.id)}
                            className="inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white rounded transition-colors"
                          >
                            <Play className="w-3 h-3" />
                            Activate
                          </button>
                        )}
                        {trip.status === "ACTIVE" && (
                          <button
                            onClick={() => handleCompleteTrip(trip.id)}
                            className="inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-1 bg-blue-600 hover:bg-blue-700 text-white rounded transition-colors"
                          >
                            <CheckCircle className="w-3 h-3" />
                            Complete
                          </button>
                        )}
                        {(trip.status === "SCHEDULED" || trip.status === "ACTIVE") && (
                          <button
                            onClick={() => handleCancelTrip(trip.id)}
                            className="text-xs font-semibold px-2 py-1 text-rose-600 hover:bg-rose-50 border border-rose-200 rounded transition-colors"
                          >
                            Cancel
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modal: Schedule Trip */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm animate-fade-in">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-100">
            <h2 className="text-xl font-bold text-slate-900 mb-1">
              Dispatch New Trip
            </h2>
            <p className="text-xs text-slate-500 mb-5">
              Bind bus, route, and onboard staff for transit service
            </p>

            {modalError && (
              <div className="p-3 mb-4 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-xs">
                {modalError}
              </div>
            )}

            <form onSubmit={handleCreateTrip} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                  Bus Fleet Unit *
                </label>
                <select
                  required
                  value={selectedBusId}
                  onChange={(e) => setSelectedBusId(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                >
                  <option value="">-- Select Active Bus --</option>
                  {buses.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.fleet_number} ({b.registration_number}) - Cap: {b.capacity}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                  Route Corridor *
                </label>
                <select
                  required
                  value={selectedRouteId}
                  onChange={(e) => setSelectedRouteId(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                >
                  <option value="">-- Select Route --</option>
                  {routes.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.route_number} - {r.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                  Conductor (Optional)
                </label>
                <select
                  value={selectedConductorId}
                  onChange={(e) => setSelectedConductorId(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                >
                  <option value="">-- No Assigned Conductor --</option>
                  {conductors.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.email})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                  Assigned POS/Device (Optional)
                </label>
                <select
                  value={selectedDeviceId}
                  onChange={(e) => setSelectedDeviceId(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                >
                  <option value="">-- No Assigned Device --</option>
                  {devices.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name} ({d.device_identifier})
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-4 py-2 text-sm font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors shadow-sm disabled:opacity-50"
                >
                  {isSubmitting ? "Dispatching..." : "Schedule Trip"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
