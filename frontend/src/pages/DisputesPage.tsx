import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw, X } from "lucide-react";
import {
  Card,
  InputField,
  NeutralButton,
  PageHeader,
  PrimaryButton,
  SelectField,
  StatusBadge,
} from "../components/ui/DesignSystem";
import { api, ApiError } from "../lib/api";

interface Dispute {
  id: number;
  challan_id: number;
  challan_number?: string;
  worker_name?: string;
  dispute_type: string;
  severity: string;
  status: string;
  expected_value?: number;
  actual_value?: number;
  variance_value?: number;
  variance_pct?: number;
  unit?: string;
  threshold_applied?: number;
  summary: string;
  details?: string;
  resolution_note?: string;
  resolved_by_name?: string;
  created_at: string;
}

export function DisputesPage() {
  const [disputes, setDisputes] = useState<Dispute[]>([]);
  const [statusFilter, setStatusFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [scanMsg, setScanMsg] = useState("");
  const [activeDispute, setActiveDispute] = useState<Dispute | null>(null);
  const [newStatus, setNewStatus] = useState("resolved");
  const [resNote, setResNote] = useState("");
  const [error, setError] = useState("");

  const loadDisputes = async () => {
    setLoading(true);
    try {
      const params = statusFilter !== "all" ? `?status=${statusFilter}` : "";
      const res = await api.get<Dispute[]>(`/api/disputes${params}`);
      setDisputes(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDisputes();
  }, [statusFilter]);

  const handleRescan = async () => {
    const res = await api.post<{ message: string }>("/api/disputes/rescan");
    setScanMsg(res.message);
    await loadDisputes();
  };

  const handleResolve = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDispute) return;
    setError("");
    try {
      await api.patch(`/api/disputes/${activeDispute.id}`, {
        status: newStatus,
        resolution_note: resNote,
      });
      setActiveDispute(null);
      await loadDisputes();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update dispute.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Dispute Management"
        subtitle="Automated mismatch, excess loss, and overdue alerts. Disputes are never settled silently."
        actions={
          <NeutralButton onClick={handleRescan}>
            <RefreshCw className="h-4 w-4" /> Rescan Active Challans
          </NeutralButton>
        }
      />

      {scanMsg && (
        <div className="mb-4 rounded-md border border-[#C6D7CC] bg-[#EBF1ED] px-4 py-2.5 text-xs text-[#315B48]">
          {scanMsg}
        </div>
      )}

      <Card className="mb-5 flex items-center justify-between p-4">
        <span className="text-xs font-medium text-[#68736D]">Filter by status:</span>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-md border border-[#DDE2DC] bg-white px-3 py-1.5 text-sm focus:border-[#315B48] focus:outline-none"
        >
          <option value="all">All Disputes</option>
          <option value="open">Open</option>
          <option value="under_review">Under Review</option>
          <option value="resolved">Resolved</option>
          <option value="dismissed">Dismissed</option>
        </select>
      </Card>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#DDE2DC] bg-[#F7F6F1] font-medium text-[#68736D]">
              <tr>
                <th className="px-4 py-3">Challan & Worker</th>
                <th className="px-4 py-3">Dispute Type</th>
                <th className="px-4 py-3">Expected</th>
                <th className="px-4 py-3">Actual</th>
                <th className="px-4 py-3">Variance</th>
                <th className="px-4 py-3">Severity</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE2DC]">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-sm text-[#68736D]">Loading disputes...</td>
                </tr>
              ) : disputes.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-sm text-[#68736D]">No disputes found.</td>
                </tr>
              ) : (
                disputes.map((d) => (
                  <tr key={d.id} className="hover:bg-[#F7F6F1]/60">
                    <td className="px-4 py-3">
                      <Link to={`/app/challans/${d.challan_id}`} className="font-mono font-semibold text-[#315B48] hover:underline">
                        {d.challan_number}
                      </Link>
                      <p className="text-[#68736D]">{d.worker_name}</p>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium capitalize text-[#343B38]">{d.dispute_type.replace(/_/g, " ")}</p>
                      <p className="mt-0.5 max-w-xs text-[11px] text-[#68736D]">{d.summary}</p>
                    </td>
                    <td className="px-4 py-3">{d.expected_value ?? "—"} {d.unit || ""}</td>
                    <td className="px-4 py-3">{d.actual_value ?? "—"} {d.unit || ""}</td>
                    <td className="px-4 py-3 font-semibold text-[#7A3E36]">
                      {d.variance_value !== null && d.variance_value !== undefined ? `${d.variance_value > 0 ? "+" : ""}${d.variance_value}` : "—"}
                      {d.variance_pct !== null && d.variance_pct !== undefined ? ` (${d.variance_pct.toFixed(1)}%)` : ""}
                    </td>
                    <td className="px-4 py-3"><StatusBadge status={d.severity} /></td>
                    <td className="px-4 py-3"><StatusBadge status={d.status} /></td>
                    <td className="px-4 py-3 text-right">
                      <NeutralButton
                        onClick={() => {
                          setActiveDispute(d);
                          setNewStatus(d.status === "open" ? "under_review" : "resolved");
                          setResNote(d.resolution_note || "");
                          setError("");
                        }}
                        className="px-2.5 py-1 text-xs"
                      >
                        Review
                      </NeutralButton>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {activeDispute && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Review Dispute #{activeDispute.id}</h2>
              <button type="button" onClick={() => setActiveDispute(null)}><X className="h-5 w-5 text-[#68736D]" /></button>
            </div>
            <p className="mb-3 text-xs text-[#68736D]">{activeDispute.details || activeDispute.summary}</p>
            {error && <div className="mb-3 rounded bg-[#F5ECEA] p-2 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={handleResolve} className="space-y-3">
              <SelectField label="Decision Status" value={newStatus} onChange={(e) => setNewStatus(e.target.value)}>
                <option value="under_review">Mark Under Review</option>
                <option value="resolved">Resolved (Agreed with Worker)</option>
                <option value="rejected">Rejected (Invalid Claim)</option>
                <option value="dismissed">Dismissed (False Positive)</option>
              </SelectField>
              <InputField
                label="Resolution Note (Required) *"
                required
                minLength={5}
                value={resNote}
                onChange={(e) => setResNote(e.target.value)}
                placeholder="Document commercial or QC decision..."
              />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setActiveDispute(null)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Save Decision</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
