import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRightLeft, PlusCircle, SlidersHorizontal, X } from "lucide-react";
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

interface ReconItem {
  challan_item_id: number;
  material_name: string;
  unit: string;
  output_unit?: string;
  dispatched: number;
  good: number;
  good_output_qty?: number;
  rework: number;
  scrap: number;
  process_loss: number;
  pending: number;
  variance: number;
  balanced: boolean;
}

interface ReconChallan {
  challan_id: number;
  challan_number: string;
  worker_name: string;
  process_type: string;
  status: string;
  unit: string;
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
  items: ReconItem[];
}

interface ReconOverview {
  formula: string;
  aggregate: {
    dispatched: number;
    good: number;
    rework: number;
    scrap: number;
    process_loss: number;
    pending: number;
    variance: number;
    balanced: boolean;
  };
  challans: ReconChallan[];
}

export function ReconciliationPage() {
  const [data, setData] = useState<ReconOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [modal, setModal] = useState<"rework" | "correction" | "return" | null>(null);
  const [selectedItem, setSelectedItem] = useState<ReconItem | null>(null);
  const [selectedChallanId, setSelectedChallanId] = useState<number>(0);
  const [error, setError] = useState("");

  // Rework transfer state
  const [xferQty, setXferQty] = useState("");
  const [xferTarget, setXferTarget] = useState<"good" | "scrap">("good");
  const [xferReason, setXferReason] = useState("");

  // Manual correction state
  const [corrCat, setCorrCat] = useState("good");
  const [corrDelta, setCorrDelta] = useState("");
  const [corrReason, setCorrReason] = useState("");

  // Return entry state
  const [retGood, setRetGood] = useState("0");
  const [retGoodOut, setRetGoodOut] = useState("");
  const [retRework, setRetRework] = useState("0");
  const [retScrap, setRetScrap] = useState("0");
  const [retLoss, setRetLoss] = useState("0");
  const [retNotes, setRetNotes] = useState("");

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await api.get<ReconOverview>("/api/reconciliation");
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const openModal = (type: "rework" | "correction" | "return", challanId: number, item: ReconItem) => {
    setError("");
    setSelectedChallanId(challanId);
    setSelectedItem(item);
    setXferQty(String(item.rework));
    setXferReason("");
    setCorrDelta("");
    setCorrReason("");
    setRetGood("0");
    setRetGoodOut("");
    setRetRework("0");
    setRetScrap("0");
    setRetLoss("0");
    setRetNotes("");
    setModal(type);
  };

  const submitRework = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedItem) return;
    setError("");
    try {
      await api.post("/api/reconciliation/rework-transfer", {
        challan_item_id: selectedItem.challan_item_id,
        qty: parseFloat(xferQty),
        target_category: xferTarget,
        reason: xferReason,
      });
      setModal(null);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Transfer failed.");
    }
  };

  const submitCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedItem) return;
    setError("");
    try {
      await api.post("/api/reconciliation/correction", {
        challan_item_id: selectedItem.challan_item_id,
        category: corrCat,
        delta_qty: parseFloat(corrDelta),
        reason: corrReason,
      });
      setModal(null);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Correction failed.");
    }
  };

  const submitReturn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedItem) return;
    setError("");
    try {
      await api.post(`/api/reconciliation/${selectedChallanId}/returns`, {
        challan_item_id: selectedItem.challan_item_id,
        good_qty: parseFloat(retGood || "0"),
        good_output_qty: retGoodOut ? parseFloat(retGoodOut) : undefined,
        rework_qty: parseFloat(retRework || "0"),
        scrap_qty: parseFloat(retScrap || "0"),
        process_loss_qty: parseFloat(retLoss || "0"),
        notes: retNotes || undefined,
      });
      setModal(null);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Return entry failed.");
    }
  };

  if (loading || !data) {
    return <div className="py-12 text-center text-sm text-[#68736D]">Loading reconciliation ledger...</div>;
  }

  const { aggregate } = data;

  return (
    <div>
      <PageHeader
        title="Material Reconciliation Engine"
        subtitle="Deterministic ledger: Dispatched = Good + Rework + Scrap + Process Loss + Pending + Variance."
      />

      {/* Aggregate Formula Strip */}
      <Card className="mb-6 p-5">
        <div className="mb-3 flex items-center justify-between">
          <p className="text-xs font-semibold uppercase tracking-wide text-[#315B48]">Workshop Balance Identity</p>
          <StatusBadge status={aggregate.balanced ? "accepted" : "disputed"} />
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
          {[
            ["Dispatched", aggregate.dispatched],
            ["Good", aggregate.good],
            ["Rework", aggregate.rework],
            ["Scrap", aggregate.scrap],
            ["Process Loss", aggregate.process_loss],
            ["Pending", aggregate.pending],
            ["Variance", aggregate.variance],
          ].map(([label, val]) => (
            <div key={String(label)} className="rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3">
              <p className="text-[11px] text-[#68736D]">{label}</p>
              <p className="mt-1 font-display text-lg font-bold text-[#343B38]">{val}</p>
            </div>
          ))}
        </div>
      </Card>

      {/* Challan-by-Challan Table */}
      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#DDE2DC] bg-[#F7F6F1] font-medium text-[#68736D]">
              <tr>
                <th className="px-4 py-3">Challan & Material</th>
                <th className="px-4 py-3">Worker</th>
                <th className="px-4 py-3">Dispatched</th>
                <th className="px-4 py-3">Good</th>
                <th className="px-4 py-3">Rework</th>
                <th className="px-4 py-3">Scrap</th>
                <th className="px-4 py-3">Loss</th>
                <th className="px-4 py-3">Pending</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE2DC]">
              {data.challans.map((c) =>
                c.items.map((item) => (
                  <tr key={item.challan_item_id} className="hover:bg-[#F7F6F1]/60">
                    <td className="px-4 py-3">
                      <Link to={`/app/challans/${c.challan_id}`} className="font-mono font-semibold text-[#315B48] hover:underline">
                        {c.challan_number}
                      </Link>
                      <p className="text-[#343B38]">{item.material_name}</p>
                    </td>
                    <td className="px-4 py-3 text-[#68736D]">{c.worker_name}</td>
                    <td className="px-4 py-3 font-semibold">{item.dispatched} {item.unit}</td>
                    <td className="px-4 py-3 text-[#315B48] font-medium">
                      {item.good} {item.unit}
                      {item.good_output_qty ? (
                        <span className="block text-[11px] text-[#68736D]">
                          ({item.good_output_qty} {item.output_unit})
                        </span>
                      ) : null}
                    </td>
                    <td className="px-4 py-3">{item.rework} {item.unit}</td>
                    <td className="px-4 py-3">{item.scrap} {item.unit}</td>
                    <td className="px-4 py-3">{item.process_loss} {item.unit}</td>
                    <td className="px-4 py-3 font-semibold">{item.pending} {item.unit}</td>
                    <td className="px-4 py-3"><StatusBadge status={c.status} /></td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <NeutralButton
                          onClick={() => openModal("return", c.challan_id, item)}
                          className="px-2 py-1 text-[11px]"
                          title="Log return"
                        >
                          <PlusCircle className="h-3.5 w-3.5" /> Return
                        </NeutralButton>
                        {item.rework > 0 && (
                          <NeutralButton
                            onClick={() => openModal("rework", c.challan_id, item)}
                            className="px-2 py-1 text-[11px]"
                            title="Transfer rework without double counting"
                          >
                            <ArrowRightLeft className="h-3.5 w-3.5" /> Rework
                          </NeutralButton>
                        )}
                        <NeutralButton
                          onClick={() => openModal("correction", c.challan_id, item)}
                          className="px-2 py-1 text-[11px]"
                          title="Manual correction"
                        >
                          <SlidersHorizontal className="h-3.5 w-3.5" />
                        </NeutralButton>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Modals */}
      {modal === "rework" && selectedItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Transfer Rework</h2>
              <button type="button" onClick={() => setModal(null)}><X className="h-5 w-5 text-[#68736D]" /></button>
            </div>
            <p className="mb-3 text-xs text-[#68736D]">
              Available in Rework: <strong>{selectedItem.rework} {selectedItem.unit}</strong>. Rework is subtracted before adding to the target category so it is never double-counted.
            </p>
            {error && <div className="mb-3 rounded bg-[#F5ECEA] p-2 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={submitRework} className="space-y-3">
              <InputField label={`Quantity (${selectedItem.unit}) *`} type="number" step="0.01" required value={xferQty} onChange={(e) => setXferQty(e.target.value)} />
              <SelectField label="Target Category" value={xferTarget} onChange={(e) => setXferTarget(e.target.value as "good" | "scrap")}>
                <option value="good">Good Material (Reworked & Passed QC)</option>
                <option value="scrap">Scrap (Rejected after Rework)</option>
              </SelectField>
              <InputField label="Reason *" required value={xferReason} onChange={(e) => setXferReason(e.target.value)} placeholder="Re-threaded and passed QC inspection" />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setModal(null)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Transfer Rework</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}

      {modal === "correction" && selectedItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Manual Ledger Correction</h2>
              <button type="button" onClick={() => setModal(null)}><X className="h-5 w-5 text-[#68736D]" /></button>
            </div>
            {error && <div className="mb-3 rounded bg-[#F5ECEA] p-2 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={submitCorrection} className="space-y-3">
              <SelectField label="Category" value={corrCat} onChange={(e) => setCorrCat(e.target.value)}>
                <option value="good">Good Material</option>
                <option value="rework">Rework</option>
                <option value="scrap">Scrap</option>
                <option value="process_loss">Process Loss</option>
                <option value="variance">Variance</option>
              </SelectField>
              <InputField label={`Delta Quantity (${selectedItem.unit}, +/-) *`} type="number" step="0.01" required value={corrDelta} onChange={(e) => setCorrDelta(e.target.value)} placeholder="-1.5 or +2.0" />
              <InputField label="Recorded Reason *" required minLength={6} value={corrReason} onChange={(e) => setCorrReason(e.target.value)} placeholder="Scale recalibration / physical count audit" />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setModal(null)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Append Correction</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}

      {modal === "return" && selectedItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Record Return ({selectedItem.material_name})</h2>
              <button type="button" onClick={() => setModal(null)}><X className="h-5 w-5 text-[#68736D]" /></button>
            </div>
            {error && <div className="mb-3 rounded bg-[#F5ECEA] p-2 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={submitReturn} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <InputField label={`Good (${selectedItem.unit})`} type="number" step="0.01" min="0" value={retGood} onChange={(e) => setRetGood(e.target.value)} />
                {selectedItem.output_unit && (
                  <InputField label={`Good (${selectedItem.output_unit})`} type="number" step="1" min="0" value={retGoodOut} onChange={(e) => setRetGoodOut(e.target.value)} />
                )}
              </div>
              <div className="grid grid-cols-3 gap-2">
                <InputField label="Rework" type="number" step="0.01" min="0" value={retRework} onChange={(e) => setRetRework(e.target.value)} />
                <InputField label="Scrap" type="number" step="0.01" min="0" value={retScrap} onChange={(e) => setRetScrap(e.target.value)} />
                <InputField label="Loss" type="number" step="0.01" min="0" value={retLoss} onChange={(e) => setRetLoss(e.target.value)} />
              </div>
              <InputField label="Notes" value={retNotes} onChange={(e) => setRetNotes(e.target.value)} />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setModal(null)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Record Return</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
