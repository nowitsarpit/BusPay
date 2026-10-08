import React, { useEffect, useState } from "react";
import { adminApi } from "../api/admin";
import { Trip, VehiclePosition, Stop } from "../types/api";
import {
  Navigation,
  RefreshCw,
  Bus as BusIcon,
  MapPin,
  Gauge,
  Compass,
  AlertCircle,
  Radio,
} from "lucide-react";

export const LiveTracking: React.FC = () => {
  const [activeTrips, setActiveTrips] = useState<Trip[]>([]);
  const [selectedTripId, setSelectedTripId] = useState<string>("");
  const [position, setPosition] = useState<VehiclePosition | null>(null);
  const [stops, setStops] = useState<Stop[]>([]);

  const [isLoadingTrips, setIsLoadingTrips] = useState(true);
  const [isLoadingPosition, setIsLoadingPosition] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);

  // Fetch all live trips
  const fetchActiveTrips = async () => {
    setIsLoadingTrips(true);
    try {
      const trips = await adminApi.listTrips({ status: "ACTIVE" });
      setActiveTrips(trips);
      if (trips.length > 0 && !selectedTripId) {
        setSelectedTripId(trips[0].id);
      }
    } catch (err: any) {
      console.error("Failed to load active trips", err);
    } finally {
      setIsLoadingTrips(false);
    }
  };

  const loadStops = async () => {
    try {
      const allStops = await adminApi.listStops();
      setStops(allStops);
    } catch (err) {
      console.error("Failed to load stops", err);
    }
  };

  // Fetch telemetry for selected trip
  const fetchPosition = async (tripId: string) => {
    if (!tripId) return;
    setIsLoadingPosition(true);
    setError(null);
    try {
      const pos = await adminApi.getTripPosition(tripId);
      setPosition(pos);
    } catch (err: any) {
      setError(
        err?.response?.data?.detail || "No active GPS coordinates reported yet"
      );
      setPosition(null);
    } finally {
      setIsLoadingPosition(false);
    }
  };

  useEffect(() => {
    fetchActiveTrips();
    loadStops();
  }, []);

  useEffect(() => {
    if (selectedTripId) {
      fetchPosition(selectedTripId);
    }
  }, [selectedTripId]);

  // Telemetry auto-polling
  useEffect(() => {
    if (!autoRefresh || !selectedTripId) return;
    const interval = setInterval(() => {
      fetchPosition(selectedTripId);
    }, 5000);
    return () => clearInterval(interval);
  }, [autoRefresh, selectedTripId]);

  const selectedTrip = activeTrips.find((t) => t.id === selectedTripId);
  const nearestStop = stops.find((s) => s.id === position?.nearest_stop_id);

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight">
            Live Fleet Tracking & Telemetry
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Real-time GPS coordinates, vehicle headway speeds, and stop proximity
          </p>
        </div>
        <div className="flex items-center gap-3">
          <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-600 bg-white px-3 py-2 border border-slate-200 rounded-lg cursor-pointer">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded text-blue-600 focus:ring-blue-500"
            />
            <Radio
              className={`w-3.5 h-3.5 ${
                autoRefresh ? "text-emerald-500 animate-pulse" : "text-slate-400"
              }`}
            />
            Live Polling (5s)
          </label>
          <button
            onClick={() => {
              fetchActiveTrips();
              if (selectedTripId) fetchPosition(selectedTripId);
            }}
            className="inline-flex items-center gap-2 px-3 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors shadow-sm"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
        </div>
      </div>

      {/* Select Active Trip Banner */}
      <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm flex flex-col md:flex-row gap-4 items-center justify-between">
        <div className="flex items-center gap-3 w-full md:w-auto">
          <BusIcon className="w-5 h-5 text-blue-600 shrink-0" />
          <div className="w-full">
            <label className="block text-xs font-semibold text-slate-500 uppercase">
              Select Active Service
            </label>
            <select
              value={selectedTripId}
              onChange={(e) => setSelectedTripId(e.target.value)}
              className="mt-1 text-sm bg-slate-50 border border-slate-200 rounded-lg px-3 py-1.5 font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 w-full md:w-80"
            >
              {activeTrips.length === 0 && (
                <option value="">No Active Trips Online</option>
              )}
              {activeTrips.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.route?.route_number || "Route"} - Bus {t.bus?.fleet_number || t.bus_id} ({t.id.substring(0, 8)})
                </option>
              ))}
            </select>
          </div>
        </div>

        {selectedTrip && (
          <div className="text-xs text-slate-600 flex items-center gap-4">
            <div>
              <span className="text-slate-400">Route:</span>{" "}
              <span className="font-semibold text-slate-800">{selectedTrip.route?.name}</span>
            </div>
            <div>
              <span className="text-slate-400">Conductor:</span>{" "}
              <span className="font-semibold text-slate-800">{selectedTrip.conductor?.name || "None"}</span>
            </div>
          </div>
        )}
      </div>

      {/* Telemetry Display */}
      {isLoadingPosition ? (
        <div className="bg-white rounded-xl border border-slate-200 p-12 text-center text-slate-400 flex flex-col items-center">
          <RefreshCw className="w-8 h-8 animate-spin text-blue-500 mb-3" />
          <p className="text-sm font-medium">Fetching GPS telemetry...</p>
        </div>
      ) : error ? (
        <div className="bg-white rounded-xl border border-slate-200 p-8 text-center text-slate-500 flex flex-col items-center">
          <AlertCircle className="w-10 h-10 text-amber-500 mb-2" />
          <h3 className="font-bold text-slate-800">No Location Stream</h3>
          <p className="text-xs text-slate-500 max-w-md mt-1">{error}</p>
        </div>
      ) : position ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Current Speed
              </p>
              <h3 className="text-2xl font-bold text-slate-900 mt-1">
                {position.speed_kmh.toFixed(1)} km/h
              </h3>
              <span className="text-xs text-emerald-600 font-medium inline-block mt-1">
                Speed telemetry active
              </span>
            </div>
            <div className="w-12 h-12 bg-blue-50 text-blue-600 rounded-xl flex items-center justify-center">
              <Gauge className="w-6 h-6" />
            </div>
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Nearest Stop
              </p>
              <h3 className="text-base font-bold text-slate-900 mt-1 truncate max-w-[160px]">
                {nearestStop ? nearestStop.name : position.nearest_stop_id}
              </h3>
              <span className="text-xs text-blue-600 font-mono mt-1 inline-block">
                Stop ID: {position.nearest_stop_id.substring(0, 8)}...
              </span>
            </div>
            <div className="w-12 h-12 bg-emerald-50 text-emerald-600 rounded-xl flex items-center justify-center">
              <MapPin className="w-6 h-6" />
            </div>
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Confidence Level
              </p>
              <h3 className="text-2xl font-bold text-slate-900 mt-1">
                {position.confidence}
              </h3>
              <span className="text-xs text-slate-500 font-mono mt-1 inline-block">
                Sub-meter accuracy
              </span>
            </div>
            <div className="w-12 h-12 bg-purple-50 text-purple-600 rounded-xl flex items-center justify-center">
              <Compass className="w-6 h-6" />
            </div>
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Last Telemetry Ping
              </p>
              <h3 className="text-base font-bold text-slate-900 mt-1 font-mono">
                {new Date(position.last_updated).toLocaleTimeString()}
              </h3>
              <span className="text-xs text-slate-400 font-mono mt-1 inline-block">
                Lat: {position.latitude.toFixed(4)}, Lng: {position.longitude.toFixed(4)}
              </span>
            </div>
            <div className="w-12 h-12 bg-amber-50 text-amber-600 rounded-xl flex items-center justify-center">
              <Navigation className="w-6 h-6" />
            </div>
          </div>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 p-12 text-center text-slate-500">
          <BusIcon className="w-12 h-12 text-slate-300 mx-auto mb-3" />
          <p className="text-sm font-semibold">Select an active trip to view live position</p>
        </div>
      )}
    </div>
  );
};
