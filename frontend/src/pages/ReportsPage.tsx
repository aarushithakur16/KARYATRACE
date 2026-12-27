import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { Card, PageHeader, PrimaryButton, SecondaryButton } from "../components/ui/DesignSystem";
import { api, downloadAuthorizedFile } from "../lib/api";

const REPORT_OPTIONS = [
  { key: "challan_register", title: "Challan Register" },
  { key: "dispatch", title: "Material Dispatch Report" },
  { key: "returns", title: "Material Return Report" },
  { key: "pending", title: "Pending Material Outside Workshop" },
  { key: "scrap_loss", title: "Scrap & Process Loss Report" },
  { key: "worker_performance", title: "Job Worker Performance Report" },
  { key: "disputes", title: "Dispute & Discrepancy Report" },
  { key: "challan_history", title: "Complete Challan History" },
];

interface ReportPreview {
  title: string;
  headers: string[];
  rows: string[][];
  metadata: {
    workshop_name: string;
    generated_at: string;
    row_count: number;
    gst_note: string;
  };
}

export function ReportsPage() {
  const [reportType, setReportType] = useState("challan_history");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [workerId, setWorkerId] = useState("");
  const [materialId, setMaterialId] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const [workers, setWorkers] = useState<{ id: number; name: string }[]>([]);
  const [materials, setMaterials] = useState<{ id: number; name: string }[]>([]);
  const [preview, setPreview] = useState<ReportPreview | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.get<{ id: number; name: string }[]>("/api/workers").then(setWorkers).catch(() => {});
    api.get<{ id: number; name: string }[]>("/api/materials").then(setMaterials).catch(() => {});
  }, []);

  const buildQuery = () => {
    const params = new URLSearchParams();
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    if (workerId) params.set("worker_id", workerId);
    if (materialId) params.set("material_id", materialId);
    if (statusFilter !== "all") params.set("status", statusFilter);
    return params.toString();
  };

  const loadPreview = async () => {
    setLoading(true);
    try {
      const qs = buildQuery();
      const res = await api.get<ReportPreview>(`/api/reports/${reportType}${qs ? `?${qs}` : ""}`);
      setPreview(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPreview();
  }, [reportType, startDate, endDate, workerId, materialId, statusFilter]);

  const exportFile = (format: "csv" | "pdf") => {
    const qs = buildQuery();
    const sep = qs ? "&" : "";
    downloadAuthorizedFile(
      `/api/reports/${reportType}/export?format=${format}${sep}${qs}`,
      `karyatrace-${reportType}.${format}`
    );
  };

  return (
    <div>
      <PageHeader
        title="Operational Reports"
        subtitle="Generate and export challan registers, dispatch, pending, scrap, worker performance, and history reports."
        actions={
          <>
            <SecondaryButton onClick={() => exportFile("csv")}>
              <FileSpreadsheet className="h-4 w-4" /> Export CSV
            </SecondaryButton>
            <PrimaryButton onClick={() => exportFile("pdf")}>
              <Download className="h-4 w-4" /> Export PDF
            </PrimaryButton>
          </>
        }
      />

      <Card className="mb-6 p-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <label className="block lg:col-span-2">
            <span className="mb-1 block text-xs font-medium text-[#343B38]">Report Type</span>
            <select
              value={reportType}
              onChange={(e) => setReportType(e.target.value)}
              className="w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm focus:border-[#315B48] focus:outline-none"
            >
              {REPORT_OPTIONS.map((opt) => (
                <option key={opt.key} value={opt.key}>{opt.title}</option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-[#343B38]">From Date</span>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm focus:border-[#315B48] focus:outline-none"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-[#343B38]">To Date</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm focus:border-[#315B48] focus:outline-none"
            />
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-[#343B38]">Job Worker</span>
            <select
              value={workerId}
              onChange={(e) => setWorkerId(e.target.value)}
              className="w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm focus:border-[#315B48] focus:outline-none"
            >
              <option value="">All Workers</option>
              {workers.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
            </select>
          </label>
          <label className="block">
            <span className="mb-1 block text-xs font-medium text-[#343B38]">Material / Status</span>
            <div className="grid grid-cols-2 gap-1.5">
              <select
                value={materialId}
                onChange={(e) => setMaterialId(e.target.value)}
                className="w-full rounded-md border border-[#DDE2DC] bg-white px-2 py-2 text-xs focus:border-[#315B48] focus:outline-none"
              >
                <option value="">All Mat.</option>
                {materials.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
              </select>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="w-full rounded-md border border-[#DDE2DC] bg-white px-2 py-2 text-xs focus:border-[#315B48] focus:outline-none"
              >
                <option value="all">All Status</option>
                <option value="dispatched">Dispatched</option>
                <option value="partially_returned">Partial</option>
                <option value="reconciled">Reconciled</option>
                <option value="disputed">Disputed</option>
              </select>
            </div>
          </label>
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="flex items-center justify-between border-b border-[#DDE2DC] bg-[#F7F6F1] px-5 py-3">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-[#315B48]" />
            <span className="text-sm font-semibold text-[#343B38]">{preview?.title || "Report Preview"}</span>
          </div>
          <span className="text-xs text-[#68736D]">{preview?.metadata.row_count ?? 0} rows</span>
        </div>

        <div className="overflow-x-auto">
          {loading ? (
            <p className="py-10 text-center text-sm text-[#68736D]">Generating report preview...</p>
          ) : !preview || preview.rows.length === 0 ? (
            <p className="py-10 text-center text-sm text-[#68736D]">No records found for selected filters.</p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#DDE2DC] bg-white font-medium text-[#68736D]">
                <tr>
                  {preview.headers.map((h) => (
                    <th key={h} className="px-4 py-2.5">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {preview.rows.map((row, idx) => (
                  <tr key={idx} className="hover:bg-[#F7F6F1]/60">
                    {row.map((cell, cidx) => (
                      <td key={cidx} className="px-4 py-2.5 text-[#343B38]">{cell}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        {preview?.metadata.gst_note && (
          <div className="border-t border-[#DDE2DC] bg-[#F7F6F1] px-5 py-3 text-[11px] text-[#68736D]">
            {preview.metadata.gst_note}
          </div>
        )}
      </Card>
    </div>
  );
}
