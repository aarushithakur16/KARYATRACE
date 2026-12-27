import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Plus, QrCode, Search, X } from "lucide-react";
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

interface ChallanSummary {
  id: number;
  challan_number: string;
  worker_name: string;
  process_type: string;
  status: string;
  dispatch_date: string;
  expected_return_date: string;
  primary_material: string;
  unit: string;
  totals: {
    dispatched: number;
    good: number;
    rework: number;
    scrap: number;
    process_loss: number;
    pending: number;
  };
  open_disputes: number;
  worker_confirmed_at?: string;
}

interface WorkerOption {
  id: number;
  name: string;
}
interface MaterialOption {
  id: number;
  name: string;
  primary_unit: string;
}
interface BatchOption {
  id: number;
  material_id: number;
  batch_number: string;
  quantity_available: number;
  unit: string;
}
interface RuleOption {
  id: number;
  material_id?: number;
  name: string;
  output_unit: string;
  input_per_output_unit: number;
}

export function ChallansPage() {
  const navigate = useNavigate();
  const [challans, setChallans] = useState<ChallanSummary[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);

  const [workers, setWorkers] = useState<WorkerOption[]>([]);
  const [materials, setMaterials] = useState<MaterialOption[]>([]);
  const [batches, setBatches] = useState<BatchOption[]>([]);
  const [rules, setRules] = useState<RuleOption[]>([]);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const todayStr = new Date().toISOString().slice(0, 10);
  const nextWeekStr = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);

  const [form, setForm] = useState({
    worker_id: "",
    process_type: "CNC Machining",
    dispatch_date: todayStr,
    expected_return_date: nextWeekStr,
    vehicle_number: "",
    remarks: "",
    material_id: "",
    batch_id: "",
    batch_number: "",
    conversion_rule_id: "",
    dispatched_qty: "100",
    unit: "kg",
  });

  const loadChallans = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set("search", search.trim());
      if (statusFilter !== "all") params.set("status", statusFilter);
      const data = await api.get<ChallanSummary[]>(`/api/challans?${params.toString()}`);
      setChallans(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadChallans();
  }, [search, statusFilter]);

  const openCreateModal = async () => {
    setError("");
    const [w, m, b, r] = await Promise.all([
      api.get<WorkerOption[]>("/api/workers?active_only=true"),
      api.get<MaterialOption[]>("/api/materials"),
      api.get<BatchOption[]>("/api/materials/batches"),
      api.get<RuleOption[]>("/api/materials/conversion-rules"),
    ]);
    setWorkers(w);
    setMaterials(m);
    setBatches(b);
    setRules(r);
    if (w.length && !form.worker_id) {
      setForm((prev) => ({ ...prev, worker_id: String(w[0].id) }));
    }
    if (m.length && !form.material_id) {
      setForm((prev) => ({ ...prev, material_id: String(m[0].id), unit: m[0].primary_unit }));
    }
    setShowCreate(true);
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const created = await api.post<{ id: number }>("/api/challans", {
        worker_id: Number(form.worker_id),
        process_type: form.process_type,
        dispatch_date: form.dispatch_date,
        expected_return_date: form.expected_return_date,
        vehicle_number: form.vehicle_number || undefined,
        remarks: form.remarks || undefined,
        items: [
          {
            material_id: Number(form.material_id),
            batch_id: form.batch_id ? Number(form.batch_id) : null,
            batch_number: form.batch_number || undefined,
            conversion_rule_id: form.conversion_rule_id ? Number(form.conversion_rule_id) : null,
            dispatched_qty: parseFloat(form.dispatched_qty),
            unit: form.unit,
          },
        ],
      });
      setShowCreate(false);
      navigate(`/app/challans/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create challan.");
    } finally {
      setSubmitting(false);
    }
  };

  const filteredBatches = batches.filter((b) => !form.material_id || b.material_id === Number(form.material_id));

  return (
    <div>
      <PageHeader
        title="Delivery Challans"
        subtitle="Issue QR-enabled job-work challans and track material status in real time."
        actions={
          <PrimaryButton onClick={openCreateModal}>
            <Plus className="h-4 w-4" /> Create Delivery Challan
          </PrimaryButton>
        }
      />

      <Card className="mb-6 p-4">
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#68736D]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search challan number, job worker, or process..."
              className="w-full rounded-md border border-[#DDE2DC] bg-white py-2 pl-9 pr-3 text-sm focus:border-[#315B48] focus:outline-none"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm text-[#343B38] focus:border-[#315B48] focus:outline-none"
          >
            <option value="all">All Statuses</option>
            <option value="dispatched">Dispatched</option>
            <option value="received">Received</option>
            <option value="partially_returned">Partially Returned</option>
            <option value="reconciled">Reconciled</option>
            <option value="disputed">Disputed</option>
          </select>
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[#DDE2DC] bg-[#F7F6F1] text-xs font-medium text-[#68736D]">
              <tr>
                <th className="px-4 py-3">Challan No.</th>
                <th className="px-4 py-3">Job Worker</th>
                <th className="px-4 py-3">Material & Process</th>
                <th className="px-4 py-3">Dispatched</th>
                <th className="px-4 py-3">Pending</th>
                <th className="px-4 py-3">Expected Return</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">QR / Open</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE2DC]">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-sm text-[#68736D]">Loading challans...</td>
                </tr>
              ) : challans.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-sm text-[#68736D]">No challans match your filter.</td>
                </tr>
              ) : (
                challans.map((c) => (
                  <tr key={c.id} className="hover:bg-[#F7F6F1]/60">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-[#315B48]">
                      <Link to={`/app/challans/${c.id}`} className="hover:underline">
                        {c.challan_number}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-xs font-medium text-[#343B38]">{c.worker_name}</td>
                    <td className="px-4 py-3 text-xs">
                      <p className="font-medium text-[#343B38]">{c.primary_material}</p>
                      <p className="text-[#68736D]">{c.process_type}</p>
                    </td>
                    <td className="px-4 py-3 text-xs font-medium">
                      {c.totals.dispatched} {c.unit}
                    </td>
                    <td className="px-4 py-3 text-xs font-semibold text-[#315B48]">
                      {c.totals.pending} {c.unit}
                    </td>
                    <td className="px-4 py-3 text-xs text-[#68736D]">{c.expected_return_date}</td>
                    <td className="px-4 py-3 text-xs">
                      <StatusBadge status={c.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/app/challans/${c.id}`}
                        className="inline-flex items-center gap-1.5 rounded border border-[#DDE2DC] bg-white px-2.5 py-1 text-xs font-medium text-[#343B38] hover:bg-[#EBF1ED]"
                      >
                        <QrCode className="h-3.5 w-3.5 text-[#315B48]" /> Details
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="max-h-[92vh] w-full max-w-xl overflow-y-auto p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Issue New Delivery Challan</h2>
              <button type="button" onClick={() => setShowCreate(false)}>
                <X className="h-5 w-5 text-[#68736D]" />
              </button>
            </div>
            {error && <div className="mb-4 rounded bg-[#F5ECEA] p-2.5 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={handleCreate} className="space-y-3.5">
              <div className="grid gap-3 sm:grid-cols-2">
                <SelectField
                  label="Job Worker *"
                  required
                  value={form.worker_id}
                  onChange={(e) => setForm({ ...form, worker_id: e.target.value })}
                >
                  <option value="">Select worker...</option>
                  {workers.map((w) => (
                    <option key={w.id} value={w.id}>{w.name}</option>
                  ))}
                </SelectField>
                <InputField
                  label="Process Operation *"
                  required
                  value={form.process_type}
                  onChange={(e) => setForm({ ...form, process_type: e.target.value })}
                  placeholder="CNC Machining"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <InputField
                  label="Dispatch Date *"
                  type="date"
                  required
                  value={form.dispatch_date}
                  onChange={(e) => setForm({ ...form, dispatch_date: e.target.value })}
                />
                <InputField
                  label="Expected Return Date *"
                  type="date"
                  required
                  value={form.expected_return_date}
                  onChange={(e) => setForm({ ...form, expected_return_date: e.target.value })}
                />
              </div>

              <div className="rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3.5 space-y-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-[#315B48]">Material Dispatch Line</p>
                <SelectField
                  label="Material *"
                  required
                  value={form.material_id}
                  onChange={(e) => {
                    const mat = materials.find((m) => m.id === Number(e.target.value));
                    setForm({
                      ...form,
                      material_id: e.target.value,
                      unit: mat?.primary_unit || "kg",
                      batch_id: "",
                    });
                  }}
                >
                  <option value="">Select material...</option>
                  {materials.map((m) => (
                    <option key={m.id} value={m.id}>{m.name} ({m.primary_unit})</option>
                  ))}
                </SelectField>

                <div className="grid gap-3 sm:grid-cols-2">
                  <SelectField
                    label="Existing Batch (Optional)"
                    value={form.batch_id}
                    onChange={(e) => setForm({ ...form, batch_id: e.target.value })}
                  >
                    <option value="">Manual / No stock batch</option>
                    {filteredBatches.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.batch_number} ({b.quantity_available} {b.unit} avail)
                      </option>
                    ))}
                  </SelectField>
                  <InputField
                    label="Or Batch Reference"
                    value={form.batch_number}
                    onChange={(e) => setForm({ ...form, batch_number: e.target.value })}
                    placeholder="e.g., EN8-LOT-12"
                  />
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <InputField
                    label="Quantity *"
                    type="number"
                    step="0.01"
                    min="0.01"
                    required
                    value={form.dispatched_qty}
                    onChange={(e) => setForm({ ...form, dispatched_qty: e.target.value })}
                  />
                  <InputField
                    label="Unit *"
                    required
                    value={form.unit}
                    onChange={(e) => setForm({ ...form, unit: e.target.value })}
                  />
                  <SelectField
                    label="Conversion Rule"
                    value={form.conversion_rule_id}
                    onChange={(e) => setForm({ ...form, conversion_rule_id: e.target.value })}
                  >
                    <option value="">None (Same unit)</option>
                    {rules.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.name} ({r.input_per_output_unit} kg/{r.output_unit})
                      </option>
                    ))}
                  </SelectField>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <InputField
                  label="Vehicle Number"
                  value={form.vehicle_number}
                  onChange={(e) => setForm({ ...form, vehicle_number: e.target.value })}
                  placeholder="MH-14-GH-4821"
                />
                <InputField
                  label="Remarks"
                  value={form.remarks}
                  onChange={(e) => setForm({ ...form, remarks: e.target.value })}
                  placeholder="Drawing ref / tolerances"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setShowCreate(false)}>Cancel</NeutralButton>
                <PrimaryButton type="submit" disabled={submitting}>
                  {submitting ? "Generating Challan & QR..." : "Issue Challan & Generate QR"}
                </PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
