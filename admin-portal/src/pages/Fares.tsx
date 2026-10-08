import React, { useEffect, useState } from "react";
import { adminApi } from "../api/admin";
import { FareConfiguration, Route } from "../types/api";
import {
  DollarSign,
  Plus,
  CheckCircle2,
  RefreshCw,
  Route as RouteIcon,
  ShieldCheck,
  Zap,
} from "lucide-react";

export const Fares: React.FC = () => {
  const [fares, setFares] = useState<FareConfiguration[]>([]);
  const [routes, setRoutes] = useState<Route[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Create Modal
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [name, setName] = useState("");
  const [routeId, setRouteId] = useState("");
  const [baseFare, setBaseFare] = useState("10.00");
  const [baseDistanceKm, setBaseDistanceKm] = useState("2.00");
  const [perKmRate, setPerKmRate] = useState("2.50");
  const [minimumFare, setMinimumFare] = useState("10.00");
  const [maximumFare, setMaximumFare] = useState("");
  const [currency, setCurrency] = useState("INR");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  const fetchFares = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [faresData, routesData] = await Promise.all([
        adminApi.listFares(),
        adminApi.listRoutes(),
      ]);
      setFares(faresData);
      setRoutes(routesData);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to load fare policies");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchFares();
  }, []);

  const handleCreateFare = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setModalError(null);
    try {
      await adminApi.createFare({
        name: name.trim(),
        route_id: routeId || undefined,
        base_fare: baseFare,
        base_distance_km: baseDistanceKm,
        per_km_rate: perKmRate,
        minimum_fare: minimumFare,
        maximum_fare: maximumFare.trim() ? maximumFare : undefined,
        currency,
        is_active: false,
      });
      setShowCreateModal(false);
      setName("");
      setRouteId("");
      fetchFares();
    } catch (err: any) {
      setModalError(
        err?.response?.data?.detail || err?.message || "Failed to create fare rule"
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleActivateFare = async (fareId: string) => {
    try {
      await adminApi.activateFare(fareId);
      fetchFares();
    } catch (err: any) {
      alert(err?.response?.data?.detail || "Failed to activate fare policy");
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Fare Engine & Distance Tariffs
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Configure dynamic distance-based pricing policies and corridor fare matrix
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={fetchFares}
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
            New Fare Policy
          </button>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-rose-700 text-sm flex items-center justify-between">
          <span>{error}</span>
          <button onClick={fetchFares} className="font-semibold underline">
            Try again
          </button>
        </div>
      )}

      {/* Fares Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {isLoading ? (
          <div className="col-span-full p-12 text-center text-slate-400 flex flex-col items-center">
            <RefreshCw className="w-8 h-8 animate-spin text-blue-500 mb-3" />
            <p className="text-sm font-medium">Loading fare configurations...</p>
          </div>
        ) : fares.length === 0 ? (
          <div className="col-span-full p-12 text-center text-slate-500 flex flex-col items-center bg-white rounded-xl border border-slate-200">
            <DollarSign className="w-12 h-12 text-slate-300 mb-3" />
            <h3 className="text-base font-semibold text-slate-800">No Fare Rules Found</h3>
            <p className="text-sm text-slate-500 mt-1">
              Create a base fare policy to enable passenger ticket calculation.
            </p>
          </div>
        ) : (
          fares.map((fare) => {
            const assignedRoute = routes.find((r) => r.id === fare.route_id);
            return (
              <div
                key={fare.id}
                className={`bg-white rounded-xl border p-5 flex flex-col justify-between transition-all ${
                  fare.is_active
                    ? "border-emerald-300 shadow-sm shadow-emerald-500/5 ring-1 ring-emerald-400/20"
                    : "border-slate-200 shadow-sm"
                }`}
              >
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <span className="text-xs font-mono font-semibold px-2 py-0.5 bg-slate-100 text-slate-700 rounded">
                      {fare.currency}
                    </span>
                    {fare.is_active ? (
                      <span className="inline-flex items-center gap-1 text-xs font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                        <CheckCircle2 className="w-3 h-3" />
                        Active Policy
                      </span>
                    ) : (
                      <span className="text-xs text-slate-400 font-medium">
                        Inactive
                      </span>
                    )}
                  </div>

                  <h3 className="text-base font-bold text-slate-900 mb-1">
                    {fare.name}
                  </h3>

                  <div className="flex items-center gap-1.5 text-xs text-slate-500 mb-4">
                    <RouteIcon className="w-3.5 h-3.5 text-slate-400" />
                    <span>
                      {assignedRoute
                        ? `Route: ${assignedRoute.route_number} (${assignedRoute.name})`
                        : "Global Network Tariff"}
                    </span>
                  </div>

                  {/* Pricing Matrix Breakdown */}
                  <div className="bg-slate-50 p-3 rounded-lg border border-slate-100 space-y-1.5 text-xs font-mono">
                    <div className="flex justify-between">
                      <span className="text-slate-500">Base Fare:</span>
                      <span className="font-semibold text-slate-800">
                        {fare.currency} {fare.base_fare} ({fare.base_distance_km} km)
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Incremental Rate:</span>
                      <span className="font-semibold text-slate-800">
                        {fare.currency} {fare.per_km_rate} / km
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-500">Minimum Charge:</span>
                      <span className="font-semibold text-slate-800">
                        {fare.currency} {fare.minimum_fare}
                      </span>
                    </div>
                    {fare.maximum_fare && (
                      <div className="flex justify-between">
                        <span className="text-slate-500">Maximum Cap:</span>
                        <span className="font-semibold text-slate-800">
                          {fare.currency} {fare.maximum_fare}
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                <div className="pt-4 mt-4 border-t border-slate-100 flex items-center justify-between">
                  <span className="text-[10px] text-slate-400 font-mono">
                    ID: {fare.id.substring(0, 8)}...
                  </span>
                  {!fare.is_active && (
                    <button
                      onClick={() => handleActivateFare(fare.id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1 text-xs font-semibold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 rounded-lg transition-colors"
                    >
                      <Zap className="w-3 h-3" />
                      Set as Active
                    </button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Modal: Create Fare Rule */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-sm animate-fade-in">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-2xl border border-slate-100">
            <h2 className="text-xl font-bold text-slate-900 mb-1">
              Add Distance Tariff
            </h2>
            <p className="text-xs text-slate-500 mb-5">
              Define baseline rates and per-kilometer distance increments
            </p>

            {modalError && (
              <div className="p-3 mb-4 bg-rose-50 border border-rose-200 text-rose-700 rounded-lg text-xs">
                {modalError}
              </div>
            )}

            <form onSubmit={handleCreateFare} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                  Policy Name *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Standard City Transit 2026"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                  Corridor Route (Optional)
                </label>
                <select
                  value={routeId}
                  onChange={(e) => setRouteId(e.target.value)}
                  className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                >
                  <option value="">Global Network Default (All Routes)</option>
                  {routes.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.route_number} - {r.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                    Base Fare
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    required
                    value={baseFare}
                    onChange={(e) => setBaseFare(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                    Base Distance (km)
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    required
                    value={baseDistanceKm}
                    onChange={(e) => setBaseDistanceKm(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                    Per KM Rate
                  </label>
                  <input
                    type="number"
                    step="0.25"
                    required
                    value={perKmRate}
                    onChange={(e) => setPerKmRate(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
                    Min Fare
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    required
                    value={minimumFare}
                    onChange={(e) => setMinimumFare(e.target.value)}
                    className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 focus:outline-none"
                  />
                </div>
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
                  {isSubmitting ? "Saving..." : "Save Policy"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
