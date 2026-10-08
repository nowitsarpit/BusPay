import React, { useEffect, useState } from "react";
import { adminApi } from "../api/admin";
import { Route, Stop } from "../types/api";
import {
  Route as RouteIcon,
  Plus,
  Search,
  Filter,
  CheckCircle2,
  RefreshCw,
  Layers,
  Trash2,
  ArrowRight,
  MapPin,
  X,
} from "lucide-react";

export const Routes: React.FC = () => {
  const [routes, setRoutes] = useState<Route[]>([]);
  const [stops, setStops] = useState<Stop[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");

  // Create Route Modal
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [routeNumber, setRouteNumber] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  // Manage Stops Modal / Drawer
  const [selectedRoute, setSelectedRoute] = useState<Route | null>(null);
  const [selectedStopId, setSelectedStopId] = useState("");
  const [sequence, setSequence] = useState(1);
  const [distanceKm, setDistanceKm] = useState("0.0");
  const [isAddingStop, setIsAddingStop] = useState(false);
  const [stopModalError, setStopModalError] = useState<string | null>(null);

  const fetchRoutes = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [routesData, stopsData] = await Promise.all([
        adminApi.listRoutes(),
        adminApi.listStops({ status: "ACTIVE" }),
      ]);
      setRoutes(routesData);
      setStops(stopsData);

      if (selectedRoute) {
        const refreshed = await adminApi.getRoute(selectedRoute.id);
        setSelectedRoute(refreshed);
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to load routes");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchRoutes();
  }, []);

  const handleCreateRoute = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setModalError(null);
    try {
      await adminApi.createRoute({
        route_number: routeNumber.trim().toUpperCase(),
        name: name.trim(),
        description: description.trim() || undefined,
      });
      setShowCreateModal(false);
      setRouteNumber("");
      setName("");
      setDescription("");
      fetchRoutes();
    } catch (err: any) {
      setModalError(
        err?.response?.data?.detail || err?.message || "Failed to create route"
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleOpenStops = async (route: Route) => {
    try {
      const fullRoute = await adminApi.getRoute(route.id);
      setSelectedRoute(fullRoute);
      const nextSeq = (fullRoute.route_stops?.length || 0) + 1;
      setSequence(nextSeq);
      setStopModalError(null);
    } catch (err: any) {
      alert("Failed to load route stops");
    }
  };

  const handleAddStopToRoute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedRoute || !selectedStopId) return;
    setIsAddingStop(true);
    setStopModalError(null);
    try {
      const dist = parseFloat(distanceKm);
      if (isNaN(dist) || dist < 0) {
        throw new Error("Distance must be a positive number");
      }
      await adminApi.addStopToRoute(selectedRoute.id, {
        stop_id: selectedStopId,
        sequence: Number(sequence),
        distance_from_origin_km: dist,
      });
      const updated = await adminApi.getRoute(selectedRoute.id);
      setSelectedRoute(updated);
      setSelectedStopId("");
      setSequence((updated.route_stops?.length || 0) + 1);
      fetchRoutes();
    } catch (err: any) {
      setStopModalError(
        err?.response?.data?.detail || err?.message || "Failed to add stop to route"
      );
    } finally {
      setIsAddingStop(false);
    }
  };

  const handleRemoveStop = async (stopId: string) => {
    if (!selectedRoute) return;
    try {
      await adminApi.removeStopFromRoute(selectedRoute.id, stopId);
      const updated = await adminApi.getRoute(selectedRoute.id);
      setSelectedRoute(updated);
      fetchRoutes();
    } catch (err: any) {
      alert(err?.response?.data?.detail || "Failed to remove stop");
    }
  };

  const filteredRoutes = routes.filter(
    (r) =>
      r.route_number.toLowerCase().includes(searchTerm.toLowerCase()) ||
      r.name.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Corridors & Route Networks
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Manage transit route sequences, ordered stops, and incremental distances
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={fetchRoutes}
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
            New Route
          </button>
        </div>
      </div>

      {/* Filter / Search Card */}
      <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm flex flex-col md:flex-row gap-4 justify-between items-center">
        <div className="relative w-full md:w-96">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by route number or name..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-4 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all"
          />
        </div>
        <div className="text-xs text-slate-500">
          Showing <span className="font-semibold text-slate-800">{filteredRoutes.length}</span> routes
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-rose-700 text-sm flex items-center justify-between">
          <span>{error}</span>
          <button onClick={fetchRoutes} className="font-semibold underline">
            Try again
          </button>
        </div>
      )}

      {/* Routes Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {isLoading ? (
          <div className="col-span-full p-12 text-center text-slate-400 flex flex-col items-center">
            <RefreshCw className="w-8 h-8 animate-spin text-blue-500 mb-3" />
            <p className="text-sm font-medium">Loading transit routes...</p>
          </div>
        ) : filteredRoutes.length === 0 ? (
          <div className="col-span-full p-12 text-center text-slate-500 flex flex-col items-center bg-white rounded-xl border border-slate-200">
            <RouteIcon className="w-12 h-12 text-slate-300 mb-3" />
            <h3 className="text-base font-semibold text-slate-800">No Routes Found</h3>
            <p className="text-sm text-slate-500 mt-1">
              Create a route and sequence its stops for ticket calculations.
            </p>
          </div>
        ) : (
          filteredRoutes.map((route) => {
            const stopCount = route.route_stops?.length || 0;
            return (
              <div
                key={route.id}
                className="bg-white rounded-xl border border-slate-200/80 shadow-sm hover:shadow-md transition-shadow p-5 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <span className="px-3 py-1 bg-blue-50 text-blue-700 font-bold font-mono text-sm rounded-lg border border-blue-200/60">
                      {route.route_number}
                    </span>
                    <span className="inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200/50">
                      <CheckCircle2 className="w-3 h-3" />
                      Active
                    </span>
                  </div>
                  <h3 className="text-base font-bold text-slate-900 mb-1">
                    {route.name}
                  </h3>
                  <p className="text-xs text-slate-500 line-clamp-2 mb-4">
                    {route.description || "No specific corridor description provided."}
                  </p>
                </div>

                <div className="pt-4 border-t border-slate-100 flex items-center justify-between">
                  <div className="text-xs text-slate-600 flex items-center gap-1.5 font-medium">
                    <Layers className="w-4 h-4 text-slate-400" />
                    <span>{stopCount} Waypoints Configured</span>
                  </div>
                  <button
                    onClick={() => handleOpenStops(route)}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700 hover:underline"
                  >
                    Manage Stops
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Modal: Create Route */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm animate-fade-in">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-100">
            <h2 className="text-xl font-bold text-slate-900 mb-1">
              Create Transit Route
            </h2>
            <p className="text-xs text-slate-500 mb-5">
              Define a new public transport corridor
            </p>

            {modalError && (
              <div className="p-3 mb-4 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-xs">
                {modalError}
              </div>
            )}

            <form onSubmit={handleCreateRoute} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                  Route Number
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. 335E, 500D, V-356"
                  value={routeNumber}
                  onChange={(e) => setRouteNumber(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                  Route Name / Label
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Majestic to ITPL Express"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                  Description
                </label>
                <textarea
                  rows={2}
                  placeholder="Via Domlur, HAL, Marathahalli..."
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                />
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
                  {isSubmitting ? "Creating..." : "Save Route"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal / Drawer: Manage Route Stops */}
      {selectedRoute && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm animate-fade-in">
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 shadow-2xl border border-slate-100 max-h-[90vh] flex flex-col">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div>
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 bg-blue-100 text-blue-700 font-bold font-mono text-xs rounded">
                    {selectedRoute.route_number}
                  </span>
                  <h2 className="text-lg font-bold text-slate-900">
                    {selectedRoute.name}
                  </h2>
                </div>
                <p className="text-xs text-slate-500 mt-0.5">
                  Ordered transit stops and cumulative distance markers
                </p>
              </div>
              <button
                onClick={() => setSelectedRoute(null)}
                className="p-1.5 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Stops Sequence Table */}
            <div className="flex-1 overflow-y-auto py-4 space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Current Stops In Sequence ({selectedRoute.route_stops?.length || 0})
              </h3>

              {!selectedRoute.route_stops || selectedRoute.route_stops.length === 0 ? (
                <div className="p-8 text-center bg-slate-50 rounded-xl border border-dashed border-slate-200 text-slate-500 text-xs">
                  No stops configured yet. Add your first stop below.
                </div>
              ) : (
                <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden">
                  {selectedRoute.route_stops
                    .slice()
                    .sort((a, b) => a.sequence - b.sequence)
                    .map((rs) => (
                      <div
                        key={rs.id}
                        className="p-3 bg-white flex items-center justify-between hover:bg-slate-50/50"
                      >
                        <div className="flex items-center gap-3">
                          <span className="w-6 h-6 rounded-full bg-slate-100 text-slate-700 font-mono text-xs font-bold flex items-center justify-center">
                            {rs.sequence}
                          </span>
                          <div>
                            <div className="text-sm font-semibold text-slate-900 flex items-center gap-2">
                              <span>{rs.stop?.name || "Stop ID: " + rs.stop_id}</span>
                              <span className="text-xs font-mono text-slate-400">
                                ({rs.stop?.stop_code})
                              </span>
                            </div>
                            <div className="text-xs text-slate-500">
                              {rs.distance_from_origin_km} km from start
                            </div>
                          </div>
                        </div>
                        <button
                          onClick={() => handleRemoveStop(rs.stop_id)}
                          className="p-1.5 text-rose-500 hover:bg-rose-50 rounded-lg transition-colors"
                          title="Remove Stop"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    ))}
                </div>
              )}

              {/* Form to append a stop */}
              <div className="mt-6 p-4 bg-slate-50 rounded-xl border border-slate-200">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 mb-3">
                  Append Waypoint Stop
                </h4>

                {stopModalError && (
                  <div className="p-2 mb-3 bg-rose-50 border border-rose-200 text-rose-700 rounded text-xs">
                    {stopModalError}
                  </div>
                )}

                <form onSubmit={handleAddStopToRoute} className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-slate-600 mb-1">
                      Select Stop
                    </label>
                    <select
                      required
                      value={selectedStopId}
                      onChange={(e) => setSelectedStopId(e.target.value)}
                      className="w-full text-xs bg-white border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                    >
                      <option value="">-- Choose Stop --</option>
                      {stops.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.stop_code} - {s.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">
                      Distance (km)
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      required
                      value={distanceKm}
                      onChange={(e) => setDistanceKm(e.target.value)}
                      className="w-full text-xs bg-white border border-slate-200 rounded-lg p-2 focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
                    />
                  </div>

                  <div>
                    <button
                      type="submit"
                      disabled={isAddingStop || !selectedStopId}
                      className="w-full py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors shadow-sm disabled:opacity-50"
                    >
                      {isAddingStop ? "Adding..." : "Add Stop"}
                    </button>
                  </div>
                </form>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 flex justify-end">
              <button
                onClick={() => setSelectedRoute(null)}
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
