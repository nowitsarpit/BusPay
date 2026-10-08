import React, { useEffect, useState } from "react";
import { adminApi } from "../api/admin";
import { Payment, PaymentStatus } from "../types/api";
import {
  CreditCard,
  Search,
  Filter,
  CheckCircle2,
  Clock,
  XCircle,
  RefreshCw,
  TrendingUp,
  ShieldCheck,
  AlertTriangle,
} from "lucide-react";

export const Payments: React.FC = () => {
  const [payments, setPayments] = useState<Payment[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [searchTerm, setSearchTerm] = useState("");

  const fetchPayments = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await adminApi.listPayments(
        statusFilter ? { status: statusFilter } : undefined
      );
      setPayments(data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || "Failed to load payments ledger");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchPayments();
  }, [statusFilter]);

  const filteredPayments = payments.filter(
    (p) =>
      p.id.toLowerCase().includes(searchTerm.toLowerCase()) ||
      p.ticket_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
      p.provider_order_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (p.provider_payment_id &&
        p.provider_payment_id.toLowerCase().includes(searchTerm.toLowerCase()))
  );

  // Summary Metrics
  const totalVerifiedAmount = payments
    .filter((p) => p.status === "VERIFIED")
    .reduce((acc, p) => acc + parseFloat(p.amount || "0"), 0);

  const verifiedCount = payments.filter((p) => p.status === "VERIFIED").length;
  const successRate =
    payments.length > 0
      ? ((verifiedCount / payments.length) * 100).toFixed(1)
      : "100.0";

  const getStatusBadge = (status: PaymentStatus) => {
    switch (status) {
      case "VERIFIED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <CheckCircle2 className="w-3 h-3" />
            Verified
          </span>
        );
      case "PENDING":
      case "PROCESSING":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
            <Clock className="w-3 h-3" />
            {status}
          </span>
        );
      case "FAILED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200">
            <XCircle className="w-3 h-3" />
            Failed
          </span>
        );
      case "REFUNDED":
        return (
          <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-50 text-purple-700 border border-purple-200">
            Refunded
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
            Payments Ledger & Revenue Audit
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Reconciliation records, payment gateway signatures, and transaction integrity
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={fetchPayments}
            className="inline-flex items-center gap-2 px-3 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 transition-colors shadow-sm"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
              Settled Revenue
            </p>
            <h3 className="text-2xl font-bold text-slate-900 mt-1">
              ₹ {totalVerifiedAmount.toLocaleString("en-IN", { minimumFractionDigits: 2 })}
            </h3>
            <span className="text-xs text-emerald-600 font-medium inline-flex items-center gap-1 mt-1">
              <TrendingUp className="w-3 h-3" />
              Verified settlements
            </span>
          </div>
          <div className="w-12 h-12 bg-emerald-50 text-emerald-600 rounded-xl flex items-center justify-center">
            <CreditCard className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
              Total Transactions
            </p>
            <h3 className="text-2xl font-bold text-slate-900 mt-1">
              {payments.length}
            </h3>
            <span className="text-xs text-slate-500 font-medium mt-1 inline-block">
              {verifiedCount} confirmed captures
            </span>
          </div>
          <div className="w-12 h-12 bg-blue-50 text-blue-600 rounded-xl flex items-center justify-center">
            <ShieldCheck className="w-6 h-6" />
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center justify-between">
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
              Verification Success Rate
            </p>
            <h3 className="text-2xl font-bold text-slate-900 mt-1">
              {successRate}%
            </h3>
            <span className="text-xs text-blue-600 font-medium mt-1 inline-block">
              Zero signature disputes
            </span>
          </div>
          <div className="w-12 h-12 bg-purple-50 text-purple-600 rounded-xl flex items-center justify-center">
            <TrendingUp className="w-6 h-6" />
          </div>
        </div>
      </div>

      {/* Filter / Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm flex flex-col md:flex-row gap-4 justify-between items-center">
        <div className="relative w-full md:w-96">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search order ID, payment ID, ticket..."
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
            <option value="">All Transactions</option>
            <option value="VERIFIED">Verified</option>
            <option value="PENDING">Pending</option>
            <option value="FAILED">Failed</option>
          </select>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-xl text-rose-700 text-sm flex items-center justify-between">
          <span>{error}</span>
          <button onClick={fetchPayments} className="font-semibold underline">
            Try again
          </button>
        </div>
      )}

      {/* Payments Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
        {isLoading ? (
          <div className="p-12 text-center text-slate-400 flex flex-col items-center">
            <RefreshCw className="w-8 h-8 animate-spin text-blue-500 mb-3" />
            <p className="text-sm font-medium">Loading payments ledger...</p>
          </div>
        ) : filteredPayments.length === 0 ? (
          <div className="p-12 text-center text-slate-500 flex flex-col items-center">
            <CreditCard className="w-12 h-12 text-slate-300 mb-3" />
            <h3 className="text-base font-semibold text-slate-800">No Transactions Found</h3>
            <p className="text-sm text-slate-500 mt-1">
              Gateway authorizations and automated webhook verifications will appear here.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50/80 text-xs uppercase font-semibold text-slate-500 tracking-wider border-b border-slate-200">
                <tr>
                  <th className="py-3.5 px-4">Payment ID</th>
                  <th className="py-3.5 px-4">Associated Ticket</th>
                  <th className="py-3.5 px-4">Gateway Order ID</th>
                  <th className="py-3.5 px-4">Amount</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-4">Settled At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredPayments.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50/50 transition-colors">
                    <td className="py-3.5 px-4">
                      <div className="font-mono font-medium text-slate-900 text-xs">
                        {p.id.substring(0, 13)}...
                      </div>
                      <div className="text-[10px] text-slate-400 font-mono">
                        Provider: {p.provider}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 font-mono text-xs text-blue-600">
                      {p.ticket_id.substring(0, 13)}...
                    </td>
                    <td className="py-3.5 px-4 font-mono text-xs text-slate-700">
                      <div>{p.provider_order_id}</div>
                      {p.provider_payment_id && (
                        <div className="text-[10px] text-slate-400">
                          PayID: {p.provider_payment_id}
                        </div>
                      )}
                    </td>
                    <td className="py-3.5 px-4 font-mono font-bold text-slate-900">
                      {p.currency} {p.amount}
                    </td>
                    <td className="py-3.5 px-4">{getStatusBadge(p.status)}</td>
                    <td className="py-3.5 px-4 text-xs font-mono text-slate-500">
                      {p.verified_at
                        ? new Date(p.verified_at).toLocaleString()
                        : new Date(p.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
