import React, { useEffect, useState } from "react";
import { Camera, CheckCircle2, AlertTriangle, ShieldCheck } from "lucide-react";
import {
  Card,
  InputField,
  PageHeader,
  PrimaryButton,
  SelectField,
  StatusBadge,
} from "../components/ui/DesignSystem";
import { api, ApiError, getStoredToken } from "../lib/api";

interface VerificationRecord {
  id: number;
  challan_id?: number;
  evidence_file_id: number;
  annotated_filename?: string;
  material_category: string;
  reported_qty?: number;
  detected_count: number;
  confidence_score: number;
  detection_mode: string;
  model_name: string;
  mismatch_flagged: boolean;
  summary: string;
  human_confirmed: boolean;
  created_at: string;
}

interface ChallanOption {
  id: number;
  challan_number: string;
  primary_material: string;
}

function AuthorizedAnnotatedImage({ verificationId }: { verificationId: number }) {
  const [src, setSrc] = useState<string>("");

  useEffect(() => {
    let url = "";
    const token = getStoredToken();
    fetch(`/api/ai/vision/verifications/${verificationId}/annotated`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
      .then((r) => (r.ok ? r.blob() : null))
      .then((blob) => {
        if (blob) {
          url = URL.createObjectURL(blob);
          setSrc(url);
        }
      })
      .catch(() => {});
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [verificationId]);

  if (!src) {
    return (
      <div className="flex aspect-[4/3] items-center justify-center rounded border border-[#DDE2DC] bg-[#F7F6F1] text-xs text-[#68736D]">
        Loading annotated preview...
      </div>
    );
  }
  return (
    <img
      src={src}
      alt={`Annotated CV output #${verificationId}`}
      className="aspect-[4/3] w-full rounded border border-[#DDE2DC] object-contain bg-[#F7F6F1]"
    />
  );
}

export function MaterialVerificationPage() {
  const [verifications, setVerifications] = useState<VerificationRecord[]>([]);
  const [challans, setChallans] = useState<ChallanOption[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [challanId, setChallanId] = useState("");
  const [category, setCategory] = useState("bolts_fasteners");
  const [reportedQty, setReportedQty] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const loadAll = async () => {
    const [vers, chs] = await Promise.all([
      api.get<VerificationRecord[]>("/api/ai/vision/verifications"),
      api.get<ChallanOption[]>("/api/challans"),
    ]);
    setVerifications(vers);
    setChallans(chs);
    if (vers.length > 0 && !selectedId) {
      setSelectedId(vers[0].id);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Please select a product photograph (JPEG, PNG, or WebP).");
      return;
    }
    setError("");
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (challanId) fd.append("challan_id", challanId);
      fd.append("material_category", category);
      if (reportedQty) fd.append("reported_qty", reportedQty);

      const created = await api.post<VerificationRecord>("/api/ai/vision/verify", fd);
      setFile(null);
      setReportedQty("");
      await loadAll();
      setSelectedId(created.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Image analysis failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirm = async (id: number) => {
    await api.post(`/api/ai/vision/verifications/${id}/confirm`);
    await loadAll();
  };

  const active = verifications.find((v) => v.id === selectedId) || verifications[0] || null;

  return (
    <div>
      <PageHeader
        title="AI Material Verification"
        subtitle="OpenCV & YOLO-assisted visible component counting against worker-reported quantities."
      />

      <div className="mb-6 rounded-md border border-[#DDE2DC] bg-white px-4 py-3 text-xs text-[#68736D]">
        <strong className="text-[#343B38]">Engineering Scope Notice:</strong> Visual object counting assists with
        returned lot checks. It does <strong>not</strong> measure physical weight, metallurgical grade, or dimensional
        tolerances, and requires human confirmation before any ledger update.
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Upload & Parameters */}
        <Card className="p-5 lg:col-span-5">
          <h2 className="font-display text-base font-bold text-[#343B38]">Upload Lot Photograph</h2>
          <p className="mt-1 text-xs text-[#68736D]">
            Upload a top-down photo of returned bolts, bars, or machined parts on a clean bench.
          </p>

          {error && (
            <div className="mt-3 rounded border border-[#E0C7C2] bg-[#F5ECEA] p-2.5 text-xs text-[#7A3E36]">
              {error}
            </div>
          )}

          <form onSubmit={handleAnalyze} className="mt-4 space-y-3.5">
            <SelectField label="Link to Challan (Optional)" value={challanId} onChange={(e) => setChallanId(e.target.value)}>
              <option value="">Standalone Verification</option>
              {challans.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.challan_number} — {c.primary_material}
                </option>
              ))}
            </SelectField>

            <SelectField label="Component Category" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="bolts_fasteners">Bolts & Fasteners</option>
              <option value="steel_bars">Steel Bars & Shafts</option>
              <option value="sheet_brackets">Sheet Metal Brackets</option>
              <option value="flanges_rings">Machined Flanges & Rings</option>
              <option value="metal_components">General Metal Components</option>
            </SelectField>

            <InputField
              label="Worker-Reported Quantity (Optional)"
              type="number"
              min="0"
              step="1"
              value={reportedQty}
              onChange={(e) => setReportedQty(e.target.value)}
              placeholder="e.g., 16"
            />

            <label className="block rounded-md border border-dashed border-[#779782] bg-[#F7F6F1] p-4 text-center cursor-pointer hover:bg-[#EBF1ED]/60">
              <Camera className="mx-auto h-6 w-6 text-[#315B48]" />
              <span className="mt-2 block text-xs font-medium text-[#343B38]">
                {file ? file.name : "Choose JPEG, PNG, or WebP photograph"}
              </span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>

            <PrimaryButton type="submit" disabled={submitting} className="w-full py-2.5">
              {submitting ? "Running OpenCV Detection..." : "Analyze Photograph"}
            </PrimaryButton>
          </form>
        </Card>

        {/* Active Detection Output */}
        <Card className="p-5 lg:col-span-7">
          {!active ? (
            <div className="flex h-full flex-col items-center justify-center py-12 text-center">
              <img
                src="/images/steel-components.jpg"
                alt="Sample inspection bench"
                className="mb-4 h-40 w-64 rounded border border-[#DDE2DC] object-cover"
              />
              <p className="text-sm font-semibold text-[#343B38]">No visual verifications run yet</p>
              <p className="mt-1 max-w-sm text-xs text-[#68736D]">
                Upload a photo on the left to estimate visible component counts and compare against reported quantities.
              </p>
            </div>
          ) : (
            <div>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-display text-base font-bold text-[#343B38]">
                    Verification #{active.id}
                  </h2>
                  <p className="text-xs text-[#68736D]">{active.model_name}</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded border border-[#C6D7CC] bg-[#EBF1ED] px-2.5 py-0.5 text-xs font-medium text-[#315B48]">
                    {active.detection_mode === "yolo" ? "YOLO Model" : "OpenCV Demo Mode"}
                  </span>
                  <StatusBadge status={active.mismatch_flagged ? "disputed" : "accepted"} />
                </div>
              </div>

              <AuthorizedAnnotatedImage verificationId={active.id} />

              <div className="mt-4 grid grid-cols-3 gap-3">
                <div className="rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3">
                  <p className="text-[11px] text-[#68736D]">Detected Count</p>
                  <p className="mt-0.5 font-display text-xl font-bold text-[#315B48]">{active.detected_count}</p>
                </div>
                <div className="rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3">
                  <p className="text-[11px] text-[#68736D]">Reported Qty</p>
                  <p className="mt-0.5 font-display text-xl font-bold text-[#343B38]">
                    {active.reported_qty ?? "—"}
                  </p>
                </div>
                <div className="rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3">
                  <p className="text-[11px] text-[#68736D]">Avg Confidence</p>
                  <p className="mt-0.5 font-display text-xl font-bold text-[#315B48]">
                    {(active.confidence_score * 100).toFixed(1)}%
                  </p>
                </div>
              </div>

              <p className="mt-3 rounded border border-[#DDE2DC] bg-[#F7F6F1] p-3 text-xs text-[#343B38]">
                {active.summary}
              </p>

              <div className="mt-4 flex items-center justify-between">
                {active.human_confirmed ? (
                  <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#315B48]">
                    <CheckCircle2 className="h-4 w-4" /> Confirmed by Human Reviewer
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-xs text-[#68736D]">
                    <AlertTriangle className="h-4 w-4 text-[#6E5A28]" /> Awaiting human confirmation
                  </span>
                )}
                {!active.human_confirmed && (
                  <PrimaryButton onClick={() => handleConfirm(active.id)}>
                    <ShieldCheck className="h-4 w-4" /> Confirm Verification
                  </PrimaryButton>
                )}
              </div>
            </div>
          )}
        </Card>
      </div>

      {/* History */}
      {verifications.length > 0 && (
        <Card className="mt-6 overflow-hidden">
          <div className="border-b border-[#DDE2DC] bg-[#F7F6F1] px-5 py-3 text-xs font-semibold text-[#343B38]">
            Recent Visual Verification Log
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#DDE2DC] text-[#68736D]">
                <tr>
                  <th className="px-4 py-2.5">ID</th>
                  <th className="px-4 py-2.5">Category</th>
                  <th className="px-4 py-2.5">Detected</th>
                  <th className="px-4 py-2.5">Reported</th>
                  <th className="px-4 py-2.5">Confidence</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {verifications.map((v) => (
                  <tr
                    key={v.id}
                    onClick={() => setSelectedId(v.id)}
                    className={`cursor-pointer hover:bg-[#F7F6F1] ${selectedId === v.id ? "bg-[#EBF1ED]/50" : ""}`}
                  >
                    <td className="px-4 py-2.5 font-mono font-semibold text-[#315B48]">CV-{v.id}</td>
                    <td className="px-4 py-2.5 capitalize">{v.material_category.replace(/_/g, " ")}</td>
                    <td className="px-4 py-2.5 font-semibold">{v.detected_count}</td>
                    <td className="px-4 py-2.5">{v.reported_qty ?? "—"}</td>
                    <td className="px-4 py-2.5">{(v.confidence_score * 100).toFixed(1)}%</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={v.human_confirmed ? "accepted" : v.mismatch_flagged ? "disputed" : "review"} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
