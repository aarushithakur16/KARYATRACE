import React, { useEffect, useState } from "react";
import { Plus, Search, X } from "lucide-react";
import {
  Card,
  InputField,
  NeutralButton,
  PageHeader,
  PrimaryButton,
  SelectField,
} from "../components/ui/DesignSystem";
import { api, ApiError } from "../lib/api";

interface Material {
  id: number;
  code: string;
  name: string;
  category?: string;
  primary_unit: string;
  hsn_code?: string;
  standard_loss_pct: number;
  batch_count: number;
  available_qty: number;
}

interface Batch {
  id: number;
  material_id: number;
  material_name?: string;
  batch_number: string;
  heat_number?: string;
  supplier_name?: string;
  quantity_received: number;
  quantity_available: number;
  unit: string;
  received_date?: string;
}

interface ConversionRule {
  id: number;
  material_id?: number;
  material_name?: string;
  name: string;
  process_type: string;
  input_unit: string;
  output_unit: string;
  input_per_output_unit: number;
  expected_loss_pct: number;
}

export function MaterialsPage() {
  const [tab, setTab] = useState<"materials" | "batches" | "rules">("materials");
  const [materials, setMaterials] = useState<Material[]>([]);
  const [batches, setBatches] = useState<Batch[]>([]);
  const [rules, setRules] = useState<ConversionRule[]>([]);
  const [search, setSearch] = useState("");
  const [modal, setModal] = useState<"material" | "batch" | "rule" | null>(null);
  const [error, setError] = useState("");

  const [matForm, setMatForm] = useState({
    code: "",
    name: "",
    category: "Ferrous",
    primary_unit: "kg",
    hsn_code: "",
    standard_loss_pct: "2.0",
  });
  const [batchForm, setBatchForm] = useState({
    material_id: "",
    batch_number: "",
    heat_number: "",
    supplier_name: "",
    quantity_received: "",
  });
  const [ruleForm, setRuleForm] = useState({
    material_id: "",
    name: "",
    process_type: "CNC Machining",
    input_unit: "kg",
    output_unit: "pcs",
    input_per_output_unit: "0.23",
    expected_loss_pct: "3.0",
  });

  const loadAll = async () => {
    const [m, b, r] = await Promise.all([
      api.get<Material[]>(`/api/materials${search ? `?search=${encodeURIComponent(search)}` : ""}`),
      api.get<Batch[]>("/api/materials/batches"),
      api.get<ConversionRule[]>("/api/materials/conversion-rules"),
    ]);
    setMaterials(m);
    setBatches(b);
    setRules(r);
  };

  useEffect(() => {
    loadAll();
  }, [search]);

  const submitMaterial = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/materials", {
        ...matForm,
        standard_loss_pct: parseFloat(matForm.standard_loss_pct) || 0,
      });
      setModal(null);
      setMatForm({ code: "", name: "", category: "Ferrous", primary_unit: "kg", hsn_code: "", standard_loss_pct: "2.0" });
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to register material.");
    }
  };

  const submitBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/materials/batches", {
        material_id: Number(batchForm.material_id),
        batch_number: batchForm.batch_number,
        heat_number: batchForm.heat_number || undefined,
        supplier_name: batchForm.supplier_name || undefined,
        quantity_received: parseFloat(batchForm.quantity_received),
      });
      setModal(null);
      setBatchForm({ material_id: "", batch_number: "", heat_number: "", supplier_name: "", quantity_received: "" });
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to register batch.");
    }
  };

  const submitRule = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/materials/conversion-rules", {
        material_id: ruleForm.material_id ? Number(ruleForm.material_id) : null,
        name: ruleForm.name,
        process_type: ruleForm.process_type,
        input_unit: ruleForm.input_unit,
        output_unit: ruleForm.output_unit,
        input_per_output_unit: parseFloat(ruleForm.input_per_output_unit),
        expected_loss_pct: parseFloat(ruleForm.expected_loss_pct) || 0,
      });
      setModal(null);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create conversion rule.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Materials & Conversion Rules"
        subtitle="Register raw materials, track incoming batches, and configure kg-to-piece conversion factors."
        actions={
          <>
            <NeutralButton onClick={() => { setError(""); setModal("rule"); }}>
              <Plus className="h-4 w-4" /> Conversion Rule
            </NeutralButton>
            <NeutralButton onClick={() => { setError(""); setModal("batch"); }}>
              <Plus className="h-4 w-4" /> Receive Batch
            </NeutralButton>
            <PrimaryButton onClick={() => { setError(""); setModal("material"); }}>
              <Plus className="h-4 w-4" /> Register Material
            </PrimaryButton>
          </>
        }
      />

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-md border border-[#DDE2DC] bg-white p-1">
          {(
            [
              ["materials", "Materials"],
              ["batches", "Material Batches"],
              ["rules", "Conversion Rules"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`rounded px-3.5 py-1.5 text-xs font-medium transition-colors ${
                tab === key ? "bg-[#E4EBE6] text-[#315B48]" : "text-[#68736D] hover:text-[#343B38]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {tab === "materials" && (
          <div className="relative w-full sm:w-72">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#68736D]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search material code or name..."
              className="w-full rounded-md border border-[#DDE2DC] bg-white py-2 pl-9 pr-3 text-sm focus:border-[#315B48] focus:outline-none"
            />
          </div>
        )}
      </div>

      {tab === "materials" && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#DDE2DC] bg-[#F7F6F1] text-xs font-medium text-[#68736D]">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Material Name</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Unit</th>
                  <th className="px-4 py-3">Std. Loss %</th>
                  <th className="px-4 py-3">Available Stock</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {materials.map((m) => (
                  <tr key={m.id}>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-[#315B48]">{m.code}</td>
                    <td className="px-4 py-3 font-medium text-[#343B38]">{m.name}</td>
                    <td className="px-4 py-3 text-xs text-[#68736D]">{m.category || "—"}</td>
                    <td className="px-4 py-3 text-xs">{m.primary_unit}</td>
                    <td className="px-4 py-3 text-xs">{m.standard_loss_pct}%</td>
                    <td className="px-4 py-3 text-xs font-semibold text-[#343B38]">
                      {m.available_qty} {m.primary_unit} ({m.batch_count} batches)
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {tab === "batches" && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#DDE2DC] bg-[#F7F6F1] text-xs font-medium text-[#68736D]">
                <tr>
                  <th className="px-4 py-3">Batch No.</th>
                  <th className="px-4 py-3">Material</th>
                  <th className="px-4 py-3">Supplier / Heat No.</th>
                  <th className="px-4 py-3">Received</th>
                  <th className="px-4 py-3">Available</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {batches.map((b) => (
                  <tr key={b.id}>
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-[#315B48]">{b.batch_number}</td>
                    <td className="px-4 py-3 text-xs font-medium text-[#343B38]">{b.material_name}</td>
                    <td className="px-4 py-3 text-xs text-[#68736D]">
                      {b.supplier_name || "—"} {b.heat_number ? `• ${b.heat_number}` : ""}
                    </td>
                    <td className="px-4 py-3 text-xs">{b.quantity_received} {b.unit}</td>
                    <td className="px-4 py-3 text-xs font-semibold text-[#343B38]">{b.quantity_available} {b.unit}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {tab === "rules" && (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#DDE2DC] bg-[#F7F6F1] text-xs font-medium text-[#68736D]">
                <tr>
                  <th className="px-4 py-3">Rule Name</th>
                  <th className="px-4 py-3">Material</th>
                  <th className="px-4 py-3">Process</th>
                  <th className="px-4 py-3">Conversion Factor</th>
                  <th className="px-4 py-3">Expected Loss</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {rules.map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-3 font-medium text-[#343B38]">{r.name}</td>
                    <td className="px-4 py-3 text-xs text-[#68736D]">{r.material_name}</td>
                    <td className="px-4 py-3 text-xs">{r.process_type}</td>
                    <td className="px-4 py-3 font-mono text-xs text-[#315B48]">
                      {r.input_per_output_unit} {r.input_unit} / 1 {r.output_unit}
                    </td>
                    <td className="px-4 py-3 text-xs">{r.expected_loss_pct}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Modals */}
      {modal === "material" && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Register Raw Material</h2>
              <button type="button" onClick={() => setModal(null)}><X className="h-5 w-5 text-[#68736D]" /></button>
            </div>
            {error && <div className="mb-3 rounded bg-[#F5ECEA] p-2 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={submitMaterial} className="space-y-3">
              <InputField label="Material Code *" required value={matForm.code} onChange={(e) => setMatForm({ ...matForm, code: e.target.value })} placeholder="RM-EN8-25" />
              <InputField label="Material Name *" required value={matForm.name} onChange={(e) => setMatForm({ ...matForm, name: e.target.value })} placeholder="EN8 Steel Bar" />
              <div className="grid grid-cols-2 gap-3">
                <SelectField label="Unit" value={matForm.primary_unit} onChange={(e) => setMatForm({ ...matForm, primary_unit: e.target.value })}>
                  <option value="kg">kg</option>
                  <option value="pcs">pcs</option>
                  <option value="m">m</option>
                  <option value="L">L</option>
                </SelectField>
                <InputField label="Std. Loss %" type="number" step="0.1" value={matForm.standard_loss_pct} onChange={(e) => setMatForm({ ...matForm, standard_loss_pct: e.target.value })} />
              </div>
              <InputField label="Category" value={matForm.category} onChange={(e) => setMatForm({ ...matForm, category: e.target.value })} />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setModal(null)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Save Material</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}

      {modal === "batch" && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Receive Material Batch</h2>
              <button type="button" onClick={() => setModal(null)}><X className="h-5 w-5 text-[#68736D]" /></button>
            </div>
            {error && <div className="mb-3 rounded bg-[#F5ECEA] p-2 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={submitBatch} className="space-y-3">
              <SelectField label="Material *" required value={batchForm.material_id} onChange={(e) => setBatchForm({ ...batchForm, material_id: e.target.value })}>
                <option value="">Select material...</option>
                {materials.map((m) => (
                  <option key={m.id} value={m.id}>{m.code} — {m.name}</option>
                ))}
              </SelectField>
              <InputField label="Batch Number *" required value={batchForm.batch_number} onChange={(e) => setBatchForm({ ...batchForm, batch_number: e.target.value })} placeholder="EN8-2612-NEW" />
              <InputField label="Quantity Received *" type="number" step="0.01" required value={batchForm.quantity_received} onChange={(e) => setBatchForm({ ...batchForm, quantity_received: e.target.value })} />
              <InputField label="Supplier Name" value={batchForm.supplier_name} onChange={(e) => setBatchForm({ ...batchForm, supplier_name: e.target.value })} />
              <InputField label="Heat Number" value={batchForm.heat_number} onChange={(e) => setBatchForm({ ...batchForm, heat_number: e.target.value })} />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setModal(null)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Save Batch</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}

      {modal === "rule" && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Add Conversion Rule</h2>
              <button type="button" onClick={() => setModal(null)}><X className="h-5 w-5 text-[#68736D]" /></button>
            </div>
            {error && <div className="mb-3 rounded bg-[#F5ECEA] p-2 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={submitRule} className="space-y-3">
              <InputField label="Rule Name *" required value={ruleForm.name} onChange={(e) => setRuleForm({ ...ruleForm, name: e.target.value })} placeholder="EN8 Steel to M16 Hex Bolt" />
              <SelectField label="Material (Optional)" value={ruleForm.material_id} onChange={(e) => setRuleForm({ ...ruleForm, material_id: e.target.value })}>
                <option value="">Any Material</option>
                {materials.map((m) => (
                  <option key={m.id} value={m.id}>{m.name}</option>
                ))}
              </SelectField>
              <InputField label="Process Type *" required value={ruleForm.process_type} onChange={(e) => setRuleForm({ ...ruleForm, process_type: e.target.value })} />
              <div className="grid grid-cols-2 gap-3">
                <InputField label="Input Unit" value={ruleForm.input_unit} onChange={(e) => setRuleForm({ ...ruleForm, input_unit: e.target.value })} />
                <InputField label="Output Unit" value={ruleForm.output_unit} onChange={(e) => setRuleForm({ ...ruleForm, output_unit: e.target.value })} />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <InputField label="Input per 1 Output *" type="number" step="0.0001" required value={ruleForm.input_per_output_unit} onChange={(e) => setRuleForm({ ...ruleForm, input_per_output_unit: e.target.value })} />
                <InputField label="Expected Loss %" type="number" step="0.1" value={ruleForm.expected_loss_pct} onChange={(e) => setRuleForm({ ...ruleForm, expected_loss_pct: e.target.value })} />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setModal(null)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Save Rule</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
