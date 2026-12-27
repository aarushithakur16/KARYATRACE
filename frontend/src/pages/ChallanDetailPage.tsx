import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Copy,
  Download,
  Edit2,
  ExternalLink,
  Printer,
  RefreshCw,
  ShieldOff,
  Upload,
  X,
} from "lucide-react";
import {
  Card,
  InputField,
  NeutralButton,
  PageHeader,
  PrimaryButton,
  SecondaryButton,
  StatusBadge,
} from "../components/ui/DesignSystem";
import { api, ApiError, downloadAuthorizedFile } from "../lib/api";

interface ChallanDetail {
  id: number;
  challan_number: string;
  process_type: string;
  status: string;
  dispatch_date: string;
  expected_return_date: string;
  actual_return_date?: string;
  vehicle_number?: string;
  remarks?: string;
  qr_token: string;
  qr_token_active: boolean;
  qr_url: string;
  qr_image_data_url: string;
  worker_confirmed_at?: string;
  worker_confirmed_by?: string;
  worker_confirmation_note?: string;
  workshop: { name: string; gstin?: string; address?: string; city?: string; phone?: string };
  worker?: { id: number; name: string; contact_person?: string; phone?: string; city?: string; gstin?: string };
  items: {
    id: number;
    material_name_snapshot: string;
    batch_number_snapshot?: string;
    dispatched_qty: number;
    unit: string;
    output_unit?: string;
    expected_output_qty?: number;
    worker_received_qty?: number;
    mismatch_reported: boolean;
    mismatch_reason?: string;
  }[];
  reconciliation: {
    totals: {
      dispatched: number;
      good: number;
      rework: number;
      scrap: number;
      process_loss: number;
      pending: number;
      variance: number;
      balanced: boolean;
    };
    unit: string;
    items: {
      challan_item_id: number;
      material_name: string;
      dispatched: number;
      good: number;
      good_output_qty?: number;
      rework: number;
      scrap: number;
      process_loss: number;
      pending: number;
      variance: number;
      unit: string;
      output_unit?: string;
    }[];
  };
  evidence_files: {
    id: number;
    original_filename: string;
    file_type: string;
    uploaded_by_name: string;
    sha256_checksum: string;
    created_at: string;
  }[];
  disputes: {
    id: number;
    dispute_type: string;
    severity: string;
    status: string;
    summary: string;
  }[];
}

export function ChallanDetailPage() {
  const { id } = useParams();
  const [detail, setDetail] = useState<ChallanDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [copied, setCopied] = useState(false);
  const [uploadMsg, setUploadMsg] = useState("");
  const [error, setError] = useState("");
  const [showEdit, setShowEdit] = useState(false);
  const [editForm, setEditForm] = useState({
    process_type: "",
    expected_return_date: "",
    vehicle_number: "",
    remarks: "",
  });

  const loadDetail = async () => {
    setLoading(true);
    try {
      const data = await api.get<ChallanDetail>(`/api/challans/${id}`);
      setDetail(data);
      setEditForm({
        process_type: data.process_type,
        expected_return_date: data.expected_return_date,
        vehicle_number: data.vehicle_number || "",
        remarks: data.remarks || "",
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load challan.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDetail();
  }, [id]);

  const copyLink = async () => {
    if (!detail) return;
    await navigator.clipboard.writeText(detail.qr_url);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const regenerateQr = async () => {
    if (!detail) return;
    await api.post(`/api/challans/${detail.id}/qr/regenerate`);
    await loadDetail();
  };

  const revokeQr = async () => {
    if (!detail) return;
    await api.post(`/api/challans/${detail.id}/qr/revoke`);
    await loadDetail();
  };

  const handleEditSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    setError("");
    try {
      await api.patch(`/api/challans/${detail.id}`, editForm);
      setShowEdit(false);
      await loadDetail();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update challan.");
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !detail) return;
    setUploadMsg("");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("challan_id", String(detail.id));
    fd.append("file_type", "challan_image");
    fd.append("caption", `Signed challan document for ${detail.challan_number}`);
    try {
      await api.post("/api/evidence/upload", fd);
      setUploadMsg("Evidence file uploaded.");
      await loadDetail();
    } catch (err) {
      setUploadMsg(err instanceof ApiError ? err.message : "Upload failed.");
    }
  };

  if (loading) return <div className="py-12 text-center text-sm text-[#68736D]">Loading challan...</div>;
  if (error || !detail) return <Card className="p-6 text-sm text-[#7A3E36]">{error || "Challan not found."}</Card>;

  const { totals } = detail.reconciliation;

  return (
    <div>
      <div className="no-print mb-4">
        <Link to="/app/challans" className="inline-flex items-center gap-1.5 text-xs font-medium text-[#68736D] hover:text-[#343B38]">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Challans
        </Link>
      </div>

      <PageHeader
        title={`Challan ${detail.challan_number}`}
        subtitle={`${detail.process_type} • Issued to ${detail.worker?.name || "Job Worker"}`}
        actions={
          <div className="no-print flex flex-wrap gap-2">
            <StatusBadge status={detail.status} />
            {detail.status !== "reconciled" && (
              <NeutralButton onClick={() => setShowEdit(true)}>
                <Edit2 className="h-4 w-4" /> Edit
              </NeutralButton>
            )}
            <SecondaryButton onClick={() => window.print()}>
              <Printer className="h-4 w-4" /> Print Challan
            </SecondaryButton>
            <PrimaryButton
              onClick={() => downloadAuthorizedFile(`/api/challans/${detail.id}/qr.png`, `${detail.challan_number}-qr.png`)}
            >
              <Download className="h-4 w-4" /> Download QR PNG
            </PrimaryButton>
          </div>
        }
      />

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Printable Challan Sheet */}
        <Card className="print-only-card p-6 lg:col-span-8">
          <div className="flex flex-col justify-between gap-4 border-b border-[#DDE2DC] pb-4 sm:flex-row">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">Job-Work Delivery Challan</p>
              <h2 className="mt-1 font-display text-xl font-bold text-[#343B38]">{detail.workshop.name}</h2>
              <p className="text-xs text-[#68736D]">
                {detail.workshop.address} {detail.workshop.city ? `• ${detail.workshop.city}` : ""}
              </p>
              {detail.workshop.gstin && <p className="text-xs text-[#68736D]">GSTIN: {detail.workshop.gstin}</p>}
            </div>
            <div className="text-left sm:text-right text-xs">
              <p className="font-mono text-sm font-bold text-[#343B38]">{detail.challan_number}</p>
              <p className="mt-1 text-[#68736D]">Dispatch: {detail.dispatch_date}</p>
              <p className="text-[#68736D]">Expected Return: {detail.expected_return_date}</p>
              {detail.vehicle_number && <p className="text-[#68736D]">Vehicle: {detail.vehicle_number}</p>}
            </div>
          </div>

          <div className="mt-4 grid gap-4 border-b border-[#DDE2DC] pb-4 sm:grid-cols-2 text-xs">
            <div>
              <p className="font-semibold text-[#68736D] uppercase">Consignee (Job Worker)</p>
              <p className="mt-1 text-sm font-semibold text-[#343B38]">{detail.worker?.name}</p>
              <p className="text-[#68736D]">Attn: {detail.worker?.contact_person || "—"} • {detail.worker?.phone || "—"}</p>
              <p className="text-[#68736D]">{detail.worker?.city || ""}</p>
            </div>
            <div>
              <p className="font-semibold text-[#68736D] uppercase">Worker Receipt Confirmation</p>
              {detail.worker_confirmed_at ? (
                <div className="mt-1">
                  <p className="font-medium text-[#315B48]">Confirmed by {detail.worker_confirmed_by}</p>
                  <p className="text-[#68736D]">{new Date(detail.worker_confirmed_at).toLocaleString()}</p>
                  {detail.worker_confirmation_note && <p className="mt-1 italic text-[#68736D]">"{detail.worker_confirmation_note}"</p>}
                </div>
              ) : (
                <p className="mt-1 text-[#68736D]">Awaiting worker scan & confirmation.</p>
              )}
            </div>
          </div>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#DDE2DC] text-[#68736D]">
                  <th className="py-2">Material</th>
                  <th className="py-2">Batch</th>
                  <th className="py-2">Dispatched</th>
                  <th className="py-2">Worker Received</th>
                  <th className="py-2">Expected Output</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {detail.items.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2.5 font-medium text-[#343B38]">{item.material_name_snapshot}</td>
                    <td className="py-2.5 font-mono text-[#68736D]">{item.batch_number_snapshot || "—"}</td>
                    <td className="py-2.5 font-semibold">{item.dispatched_qty} {item.unit}</td>
                    <td className="py-2.5">
                      {item.worker_received_qty !== null && item.worker_received_qty !== undefined
                        ? `${item.worker_received_qty} ${item.unit}`
                        : "Pending"}
                    </td>
                    <td className="py-2.5 text-[#68736D]">
                      {item.expected_output_qty ? `${item.expected_output_qty} ${item.output_unit}` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {detail.remarks && (
            <p className="mt-4 rounded bg-[#F7F6F1] p-3 text-xs text-[#68736D]">
              <strong className="text-[#343B38]">Remarks:</strong> {detail.remarks}
            </p>
          )}
        </Card>

        {/* QR Access Panel */}
        <Card className="p-6 lg:col-span-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-[#343B38]">Worker QR Portal</h3>
            <StatusBadge status={detail.qr_token_active ? "accepted" : "cancelled"} />
          </div>
          <p className="mt-1 text-xs text-[#68736D]">
            External job workers scan this code to confirm receipt and log partial returns without logging in.
          </p>

          <div className="my-4 flex justify-center rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-4">
            <img src={detail.qr_image_data_url} alt={`QR for ${detail.challan_number}`} className="h-44 w-44 rounded bg-white p-2" />
          </div>

          <div className="no-print space-y-2">
            <Link
              to={`/qr/${detail.qr_token}`}
              target="_blank"
              className="flex w-full items-center justify-center gap-2 rounded-md bg-[#315B48] px-3 py-2 text-xs font-medium text-white hover:bg-[#274939]"
            >
              <ExternalLink className="h-3.5 w-3.5" /> Open Worker Portal Link
            </Link>
            <div className="grid grid-cols-2 gap-2">
              <NeutralButton onClick={copyLink} className="text-xs">
                <Copy className="h-3.5 w-3.5" /> {copied ? "Copied!" : "Copy URL"}
              </NeutralButton>
              <NeutralButton onClick={regenerateQr} className="text-xs">
                <RefreshCw className="h-3.5 w-3.5" /> Rotate Token
              </NeutralButton>
            </div>
            {detail.qr_token_active && (
              <button
                type="button"
                onClick={revokeQr}
                className="flex w-full items-center justify-center gap-1.5 rounded-md border border-[#E0C7C2] bg-[#F5ECEA] px-3 py-1.5 text-xs font-medium text-[#7A3E36] hover:bg-[#EEDCD8]"
              >
                <ShieldOff className="h-3.5 w-3.5" /> Revoke QR Access
              </button>
            )}
          </div>
        </Card>
      </div>

      {/* Deterministic Reconciliation Summary */}
      <Card className="mt-6 p-6">
        <div className="mb-4 flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
          <div>
            <h3 className="text-base font-semibold text-[#343B38]">Material Reconciliation Ledger</h3>
            <p className="text-xs text-[#68736D]">
              Dispatched ({totals.dispatched}) = Good ({totals.good}) + Rework ({totals.rework}) + Scrap ({totals.scrap}) + Process Loss ({totals.process_loss}) + Pending ({totals.pending}) + Variance ({totals.variance})
            </p>
          </div>
          <Link to="/app/reconciliation" className="no-print text-xs font-medium text-[#315B48] hover:underline">
            Manage Returns & Rework →
          </Link>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-6">
          {[
            ["Dispatched", totals.dispatched],
            ["Good", totals.good],
            ["Rework", totals.rework],
            ["Scrap", totals.scrap],
            ["Process Loss", totals.process_loss],
            ["Pending", totals.pending],
          ].map(([label, val]) => (
            <div key={String(label)} className="rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3">
              <p className="text-[11px] text-[#68736D]">{label}</p>
              <p className="mt-1 font-display text-lg font-bold text-[#343B38]">
                {val} <span className="text-xs font-normal text-[#68736D]">{detail.reconciliation.unit}</span>
              </p>
            </div>
          ))}
        </div>
      </Card>

      {/* Evidence & Disputes */}
      <div className="no-print mt-6 grid gap-6 lg:grid-cols-2">
        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-base font-semibold text-[#343B38]">Challan Evidence Files</h3>
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-[#315B48] bg-white px-3 py-1.5 text-xs font-medium text-[#315B48] hover:bg-[#EBF1ED]">
              <Upload className="h-3.5 w-3.5" /> Upload Photo/PDF
              <input type="file" accept=".jpg,.jpeg,.png,.webp,.pdf" onChange={handleUpload} className="hidden" />
            </label>
          </div>
          {uploadMsg && <p className="mb-2 text-xs text-[#315B48]">{uploadMsg}</p>}
          {detail.evidence_files.length === 0 ? (
            <p className="py-6 text-center text-xs text-[#68736D]">No evidence uploaded yet.</p>
          ) : (
            <div className="divide-y divide-[#DDE2DC]">
              {detail.evidence_files.map((ev) => (
                <div key={ev.id} className="flex items-center justify-between py-2.5 text-xs">
                  <div>
                    <p className="font-medium text-[#343B38]">{ev.original_filename}</p>
                    <p className="text-[#68736D]">
                      {ev.uploaded_by_name} • SHA-256: {ev.sha256_checksum.slice(0, 12)}...
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => downloadAuthorizedFile(`/api/evidence/${ev.id}/download`, ev.original_filename)}
                    className="text-xs font-medium text-[#315B48] hover:underline"
                  >
                    Download
                  </button>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h3 className="mb-3 text-base font-semibold text-[#343B38]">Flagged Disputes</h3>
          {detail.disputes.length === 0 ? (
            <p className="py-6 text-center text-xs text-[#68736D]">No disputes on this challan.</p>
          ) : (
            <div className="space-y-3">
              {detail.disputes.map((d) => (
                <div key={d.id} className="rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3 text-xs">
                  <div className="flex items-center gap-2">
                    <StatusBadge status={d.severity} />
                    <StatusBadge status={d.status} />
                  </div>
                  <p className="mt-1.5 font-medium text-[#343B38]">{d.summary}</p>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {showEdit && (
        <div className="no-print fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Edit Challan Details</h2>
              <button type="button" onClick={() => setShowEdit(false)}>
                <X className="h-5 w-5 text-[#68736D]" />
              </button>
            </div>
            <form onSubmit={handleEditSave} className="space-y-3">
              <InputField
                label="Process Operation *"
                required
                value={editForm.process_type}
                onChange={(e) => setEditForm({ ...editForm, process_type: e.target.value })}
              />
              <InputField
                label="Expected Return Date *"
                type="date"
                required
                value={editForm.expected_return_date}
                onChange={(e) => setEditForm({ ...editForm, expected_return_date: e.target.value })}
              />
              <InputField
                label="Vehicle Number"
                value={editForm.vehicle_number}
                onChange={(e) => setEditForm({ ...editForm, vehicle_number: e.target.value })}
              />
              <InputField
                label="Remarks"
                value={editForm.remarks}
                onChange={(e) => setEditForm({ ...editForm, remarks: e.target.value })}
              />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setShowEdit(false)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Save Changes</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
