import React, { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Camera, CheckCircle2, PackageCheck, AlertTriangle } from "lucide-react";
import { BrandLogo, Card, PrimaryButton, StatusBadge } from "../components/ui/DesignSystem";
import { api, ApiError } from "../lib/api";

interface PublicChallan {
  challan_number: string;
  process_type: string;
  status: string;
  dispatch_date: string;
  expected_return_date: string;
  vehicle_number?: string;
  remarks?: string;
  worker_confirmed_at?: string;
  worker_confirmed_by?: string;
  workshop_name: string;
  workshop_city?: string;
  workshop_phone?: string;
  worker_name: string;
  items: {
    id: number;
    material_name: string;
    batch_number?: string;
    dispatched_qty: number;
    unit: string;
    output_unit?: string;
    expected_output_qty?: number;
    input_per_output_unit?: number;
    worker_received_qty?: number;
  }[];
  reconciliation: {
    totals: {
      dispatched: number;
      good: number;
      rework: number;
      scrap: number;
      process_loss: number;
      pending: number;
    };
    unit: string;
  };
  recent_returns: {
    id: number;
    return_date: string;
    good_qty: number;
    rework_qty: number;
    scrap_qty: number;
    process_loss_qty: number;
    unit: string;
    notes?: string;
  }[];
  evidence_count: number;
}

export function WorkerPortalPage() {
  const { token } = useParams();
  const [data, setData] = useState<PublicChallan | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [actionMsg, setActionMsg] = useState("");
  const [actionErr, setActionErr] = useState("");

  // Receipt confirmation form
  const [confirmedBy, setConfirmedBy] = useState("");
  const [receivedQty, setReceivedQty] = useState("");
  const [mismatchReason, setMismatchReason] = useState("");
  const [confirmNote, setConfirmNote] = useState("");

  // Partial return form
  const [retItemId, setRetItemId] = useState<number>(0);
  const [goodQty, setGoodQty] = useState("");
  const [goodOutputQty, setGoodOutputQty] = useState("");
  const [reworkQty, setReworkQty] = useState("0");
  const [scrapQty, setScrapQty] = useState("0");
  const [lossQty, setLossQty] = useState("0");
  const [retNotes, setRetNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const loadPortal = async () => {
    setLoading(true);
    setLoadError("");
    try {
      const res = await api.get<PublicChallan>(`/api/public/qr/${token}`, false);
      setData(res);
      if (res.items.length > 0) {
        const first = res.items[0];
        setRetItemId(first.id);
        setReceivedQty(String(first.worker_received_qty ?? first.dispatched_qty));
      }
      if (res.worker_confirmed_by) {
        setConfirmedBy(res.worker_confirmed_by);
      }
    } catch (err) {
      setLoadError(err instanceof ApiError ? err.message : "Unable to load challan QR link.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPortal();
  }, [token]);

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data || !data.items.length) return;
    setActionErr("");
    setActionMsg("");
    setSubmitting(true);
    try {
      const item = data.items[0];
      const res = await api.post<{ message: string }>(
        `/api/public/qr/${token}/confirm`,
        {
          confirmed_by: confirmedBy.trim() || data.worker_name,
          note: confirmNote.trim() || undefined,
          items: [
            {
              challan_item_id: item.id,
              received_qty: parseFloat(receivedQty),
              mismatch_reason: mismatchReason.trim() || undefined,
            },
          ],
        },
        false
      );
      setActionMsg(res.message);
      await loadPortal();
    } catch (err) {
      setActionErr(err instanceof ApiError ? err.message : "Confirmation failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleReturn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data) return;
    setActionErr("");
    setActionMsg("");
    setSubmitting(true);
    try {
      const res = await api.post<{ message: string }>(
        `/api/public/qr/${token}/returns`,
        {
          challan_item_id: retItemId,
          good_qty: parseFloat(goodQty || "0"),
          good_output_qty: goodOutputQty ? parseFloat(goodOutputQty) : undefined,
          rework_qty: parseFloat(reworkQty || "0"),
          scrap_qty: parseFloat(scrapQty || "0"),
          process_loss_qty: parseFloat(lossQty || "0"),
          submitted_by_name: confirmedBy.trim() || data.worker_name,
          notes: retNotes.trim() || undefined,
          idempotency_key: `${token}-${Date.now()}`,
        },
        false
      );
      setActionMsg(res.message);
      setGoodQty("");
      setGoodOutputQty("");
      setReworkQty("0");
      setScrapQty("0");
      setLossQty("0");
      setRetNotes("");
      await loadPortal();
    } catch (err) {
      setActionErr(err instanceof ApiError ? err.message : "Return submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handlePhotoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setActionErr("");
    setActionMsg("");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("file_type", "return_image");
    fd.append("uploaded_by_name", confirmedBy.trim() || data?.worker_name || "Job Worker");
    try {
      const res = await api.post<{ message: string }>(`/api/public/qr/${token}/evidence`, fd, false);
      setActionMsg(res.message);
      await loadPortal();
    } catch (err) {
      setActionErr(err instanceof ApiError ? err.message : "Photo upload failed.");
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F7F6F1] p-4 text-sm text-[#68736D]">
        Loading challan details...
      </div>
    );
  }

  if (loadError || !data) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F7F6F1] p-4">
        <Card className="w-full max-w-md p-6 text-center">
          <BrandLogo />
          <p className="mt-4 text-sm font-medium text-[#7A3E36]">{loadError || "Invalid QR link."}</p>
        </Card>
      </div>
    );
  }

  const primaryItem = data.items[0];
  const isMismatch = primaryItem && parseFloat(receivedQty || "0") !== primaryItem.dispatched_qty;

  return (
    <div className="min-h-screen bg-[#F7F6F1] px-4 py-6 text-[#343B38]">
      <div className="mx-auto max-w-lg space-y-5">
        {/* Header */}
        <div className="flex items-center justify-between">
          <BrandLogo size="sm" />
          <span className="rounded border border-[#DDE2DC] bg-white px-2.5 py-1 text-xs font-medium text-[#68736D]">
            No-Login Worker Portal
          </span>
        </div>

        {/* Status Feedback */}
        {actionMsg && (
          <div className="flex items-start gap-2.5 rounded-lg border border-[#C6D7CC] bg-[#EBF1ED] p-3.5 text-sm text-[#315B48]">
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
            <span>{actionMsg}</span>
          </div>
        )}
        {actionErr && (
          <div className="flex items-start gap-2.5 rounded-lg border border-[#E0C7C2] bg-[#F5ECEA] p-3.5 text-sm text-[#7A3E36]">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
            <span>{actionErr}</span>
          </div>
        )}

        {/* Challan Summary */}
        <Card className="p-5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-mono text-sm font-bold text-[#315B48]">{data.challan_number}</p>
              <h1 className="mt-0.5 font-display text-xl font-bold text-[#343B38]">{data.workshop_name}</h1>
              <p className="text-xs text-[#68736D]">Job Worker: {data.worker_name}</p>
            </div>
            <StatusBadge status={data.status} />
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3.5 text-xs">
            <div>
              <p className="text-[#68736D]">Material</p>
              <p className="mt-0.5 text-sm font-semibold text-[#343B38]">{primaryItem?.material_name}</p>
              {primaryItem?.batch_number && <p className="text-[#68736D]">Batch: {primaryItem.batch_number}</p>}
            </div>
            <div>
              <p className="text-[#68736D]">Process & Due Date</p>
              <p className="mt-0.5 text-sm font-semibold text-[#343B38]">{data.process_type}</p>
              <p className="text-[#68736D]">Due: {data.expected_return_date}</p>
            </div>
          </div>

          <div className="mt-3 grid grid-cols-3 gap-2 text-center">
            <div className="rounded border border-[#DDE2DC] p-2.5">
              <p className="text-[11px] text-[#68736D]">Dispatched</p>
              <p className="text-base font-bold text-[#343B38]">
                {data.reconciliation.totals.dispatched} {data.reconciliation.unit}
              </p>
            </div>
            <div className="rounded border border-[#DDE2DC] p-2.5">
              <p className="text-[11px] text-[#68736D]">Returned</p>
              <p className="text-base font-bold text-[#315B48]">
                {data.reconciliation.totals.good} {data.reconciliation.unit}
              </p>
            </div>
            <div className="rounded border border-[#DDE2DC] p-2.5">
              <p className="text-[11px] text-[#68736D]">Pending</p>
              <p className="text-base font-bold text-[#343B38]">
                {data.reconciliation.totals.pending} {data.reconciliation.unit}
              </p>
            </div>
          </div>
        </Card>

        {/* Step 1: Confirm Received Quantity */}
        <Card className="p-5">
          <div className="mb-3 flex items-center gap-2">
            <PackageCheck className="h-5 w-5 text-[#315B48]" />
            <h2 className="font-display text-base font-bold text-[#343B38]">
              1. Confirm Received Material
            </h2>
          </div>

          <form onSubmit={handleConfirm} className="space-y-3.5">
            <label className="block">
              <span className="mb-1 block text-xs font-medium text-[#343B38]">Your Name *</span>
              <input
                type="text"
                required
                value={confirmedBy}
                onChange={(e) => setConfirmedBy(e.target.value)}
                placeholder="e.g., Mahesh Patil"
                className="w-full rounded-md border border-[#DDE2DC] bg-white px-3.5 py-2.5 text-base focus:border-[#315B48] focus:outline-none"
              />
            </label>

            <label className="block">
              <span className="mb-1 block text-xs font-medium text-[#343B38]">
                Actual Quantity Received ({primaryItem?.unit}) *
              </span>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={receivedQty}
                onChange={(e) => setReceivedQty(e.target.value)}
                className="w-full rounded-md border border-[#DDE2DC] bg-white px-3.5 py-2.5 text-base font-semibold focus:border-[#315B48] focus:outline-none"
              />
            </label>

            {isMismatch && (
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-[#7A3E36]">
                  Quantity Mismatch Reason *
                </span>
                <input
                  type="text"
                  required
                  value={mismatchReason}
                  onChange={(e) => setMismatchReason(e.target.value)}
                  placeholder="Describe shortage or weighbridge difference"
                  className="w-full rounded-md border border-[#E0C7C2] bg-[#F5ECEA]/40 px-3.5 py-2.5 text-sm focus:border-[#315B48] focus:outline-none"
                />
              </label>
            )}

            <label className="block">
              <span className="mb-1 block text-xs font-medium text-[#343B38]">Gate Note (Optional)</span>
              <input
                type="text"
                value={confirmNote}
                onChange={(e) => setConfirmNote(e.target.value)}
                placeholder="Weighed on shop-floor scale"
                className="w-full rounded-md border border-[#DDE2DC] bg-white px-3.5 py-2.5 text-sm focus:border-[#315B48] focus:outline-none"
              />
            </label>

            <PrimaryButton type="submit" disabled={submitting} className="w-full py-3 text-base">
              {data.worker_confirmed_at ? "Update Receipt Confirmation" : "Confirm Receipt"}
            </PrimaryButton>
          </form>
        </Card>

        {/* Step 2: Submit Partial Return */}
        <Card className="p-5">
          <h2 className="mb-3 font-display text-base font-bold text-[#343B38]">
            2. Submit Partial / Final Return
          </h2>
          <form onSubmit={handleReturn} className="space-y-3.5">
            <div className="grid grid-cols-2 gap-3">
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-[#343B38]">
                  Good Material ({primaryItem?.unit})
                </span>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={goodQty}
                  onChange={(e) => setGoodQty(e.target.value)}
                  placeholder="0.00"
                  className="w-full rounded-md border border-[#DDE2DC] bg-white px-3.5 py-2.5 text-base font-semibold focus:border-[#315B48] focus:outline-none"
                />
              </label>
              {primaryItem?.output_unit && (
                <label className="block">
                  <span className="mb-1 block text-xs font-medium text-[#343B38]">
                    Finished ({primaryItem.output_unit})
                  </span>
                  <input
                    type="number"
                    step="1"
                    min="0"
                    value={goodOutputQty}
                    onChange={(e) => setGoodOutputQty(e.target.value)}
                    placeholder="e.g., 160"
                    className="w-full rounded-md border border-[#DDE2DC] bg-white px-3.5 py-2.5 text-base font-semibold focus:border-[#315B48] focus:outline-none"
                  />
                </label>
              )}
            </div>

            <div className="grid grid-cols-3 gap-2.5">
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-[#343B38]">Rework ({primaryItem?.unit})</span>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={reworkQty}
                  onChange={(e) => setReworkQty(e.target.value)}
                  className="w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm focus:border-[#315B48] focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-[#343B38]">Scrap ({primaryItem?.unit})</span>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={scrapQty}
                  onChange={(e) => setScrapQty(e.target.value)}
                  className="w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm focus:border-[#315B48] focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-xs font-medium text-[#343B38]">Loss ({primaryItem?.unit})</span>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={lossQty}
                  onChange={(e) => setLossQty(e.target.value)}
                  className="w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm focus:border-[#315B48] focus:outline-none"
                />
              </label>
            </div>

            <label className="block">
              <span className="mb-1 block text-xs font-medium text-[#343B38]">Return Notes</span>
              <input
                type="text"
                value={retNotes}
                onChange={(e) => setRetNotes(e.target.value)}
                placeholder="Lot number, packaging, or vehicle details"
                className="w-full rounded-md border border-[#DDE2DC] bg-white px-3.5 py-2.5 text-sm focus:border-[#315B48] focus:outline-none"
              />
            </label>

            <PrimaryButton type="submit" disabled={submitting} className="w-full py-3 text-base">
              Submit Return Entry
            </PrimaryButton>
          </form>
        </Card>

        {/* Step 3: Photo Evidence Upload */}
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="font-display text-base font-bold text-[#343B38]">3. Upload Evidence Photo</h2>
              <p className="text-xs text-[#68736D]">Weighbridge slip or finished lot photo ({data.evidence_count} uploaded)</p>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-md border border-[#315B48] bg-white px-3.5 py-2 text-xs font-medium text-[#315B48] hover:bg-[#EBF1ED]">
              <Camera className="h-4 w-4" /> Take / Upload
              <input type="file" accept="image/*,.pdf" capture="environment" onChange={handlePhotoUpload} className="hidden" />
            </label>
          </div>
        </Card>
      </div>
    </div>
  );
}
