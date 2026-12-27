import React, { useEffect, useState } from "react";
import { GitBranch, GitMerge, X } from "lucide-react";
import {
  Card,
  InputField,
  NeutralButton,
  PageHeader,
  PrimaryButton,
  SelectField,
} from "../components/ui/DesignSystem";
import { api, ApiError } from "../lib/api";

interface BatchNode {
  id: number;
  batch_number: string;
  material_name: string;
  heat_number?: string;
  quantity_received: number;
  quantity_available: number;
  unit: string;
  stage: string;
  owner_type: string;
  owner_name: string;
  notes?: string;
}

interface LineageEdge {
  id: number;
  parent_batch_id: number;
  child_batch_id: number;
  operation_type: string;
  stage_name?: string;
  quantity_transferred: number;
  unit: string;
  notes?: string;
}

const STAGE_ORDER = ["raw", "cutting", "machining", "plating", "finishing", "finished"];

export function MaterialGenealogyPage() {
  const [nodes, setNodes] = useState<BatchNode[]>([]);
  const [edges, setEdges] = useState<LineageEdge[]>([]);
  const [selectedBatchId, setSelectedBatchId] = useState<number | null>(null);
  const [modal, setModal] = useState<"split" | "merge" | null>(null);
  const [error, setError] = useState("");

  const [splitForm, setSplitForm] = useState({
    parent_batch_id: "",
    child_batch_number: "",
    quantity: "",
    stage: "cutting",
    owner_type: "job_worker",
    owner_name: "",
    notes: "",
  });

  const [mergeForm, setMergeForm] = useState({
    batch1_id: "",
    qty1: "",
    batch2_id: "",
    qty2: "",
    merged_batch_number: "",
    stage: "finished",
    owner_name: "Apex Precision Engineering Pvt. Ltd.",
    notes: "",
  });

  const loadGraph = async () => {
    const res = await api.get<{ nodes: BatchNode[]; edges: LineageEdge[] }>("/api/ai/genealogy");
    setNodes(res.nodes);
    setEdges(res.edges);
    if (res.nodes.length > 0 && !selectedBatchId) {
      setSelectedBatchId(res.nodes[0].id);
    }
  };

  useEffect(() => {
    loadGraph();
  }, []);

  const handleSplit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/ai/genealogy/split", {
        ...splitForm,
        parent_batch_id: Number(splitForm.parent_batch_id),
        quantity: parseFloat(splitForm.quantity),
      });
      setModal(null);
      await loadGraph();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Batch split failed.");
    }
  };

  const handleMerge = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/ai/genealogy/merge", {
        sources: [
          { batch_id: Number(mergeForm.batch1_id), quantity: parseFloat(mergeForm.qty1) },
          { batch_id: Number(mergeForm.batch2_id), quantity: parseFloat(mergeForm.qty2) },
        ],
        merged_batch_number: mergeForm.merged_batch_number,
        stage: mergeForm.stage,
        owner_type: "workshop",
        owner_name: mergeForm.owner_name,
        notes: mergeForm.notes || undefined,
      });
      setModal(null);
      await loadGraph();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Batch merge failed.");
    }
  };

  const selectedNode = nodes.find((n) => n.id === selectedBatchId) || null;
  const incomingEdges = edges.filter((e) => e.child_batch_id === selectedBatchId);
  const outgoingEdges = edges.filter((e) => e.parent_batch_id === selectedBatchId);
  const nodeMap = new Map(nodes.map((n) => [n.id, n]));

  return (
    <div>
      <PageHeader
        title="Material Genealogy Engine"
        subtitle="Trace raw material batches across cutting, machining, plating, splits, and merges."
        actions={
          <>
            <NeutralButton onClick={() => { setError(""); setModal("merge"); }}>
              <GitMerge className="h-4 w-4" /> Merge Batches
            </NeutralButton>
            <PrimaryButton onClick={() => { setError(""); setModal("split"); }}>
              <GitBranch className="h-4 w-4" /> Split / Advance Batch
            </PrimaryButton>
          </>
        }
      />

      {/* Interactive Stage-by-Stage Genealogy Board */}
      <Card className="mb-6 bg-[#F7F6F1] p-5">
        <div className="mb-4 flex items-center justify-between">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">
            Multi-Stage Lineage Flow ({nodes.length} Batches • {edges.length} Transitions)
          </p>
          <span className="text-xs text-[#68736D]">Click any batch node to inspect origins & children</span>
        </div>

        <div className="grid gap-4 md:grid-cols-6">
          {STAGE_ORDER.map((stage) => {
            const stageNodes = nodes.filter((n) => (n.stage || "raw") === stage);
            return (
              <div key={stage} className="space-y-2.5">
                <div className="rounded border border-[#DDE2DC] bg-white px-2.5 py-1.5 text-center text-[11px] font-semibold uppercase tracking-wider text-[#343B38]">
                  {stage}
                </div>
                {stageNodes.length === 0 ? (
                  <div className="rounded border border-dashed border-[#DDE2DC] p-3 text-center text-[11px] text-[#68736D]">
                    —
                  </div>
                ) : (
                  stageNodes.map((node) => {
                    const isSelected = node.id === selectedBatchId;
                    const isCompleted = node.stage === "finished";
                    return (
                      <button
                        key={node.id}
                        type="button"
                        onClick={() => setSelectedBatchId(node.id)}
                        className={`w-full rounded-md border p-3 text-left transition-colors ${
                          isSelected
                            ? "border-[#315B48] bg-[#EBF1ED]"
                            : isCompleted
                            ? "border-[#779782] bg-white"
                            : "border-[#DDE2DC] bg-white hover:border-[#779782]"
                        }`}
                      >
                        <span
                          className={`inline-block rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold ${
                            isCompleted ? "bg-[#779782] text-white" : "bg-[#315B48] text-white"
                          }`}
                        >
                          {node.batch_number}
                        </span>
                        <p className="mt-1.5 truncate text-xs font-medium text-[#343B38]">{node.material_name}</p>
                        <p className="mt-0.5 text-[11px] text-[#68736D]">
                          {node.quantity_available} / {node.quantity_received} {node.unit}
                        </p>
                        <p className="mt-1 truncate text-[10px] text-[#68736D]">{node.owner_name}</p>
                      </button>
                    );
                  })
                )}
              </div>
            );
          })}
        </div>
      </Card>

      {/* Selected Batch Lineage Inspector */}
      {selectedNode && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="p-5 lg:col-span-5">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">Selected Batch</p>
            <h2 className="mt-1 font-display text-xl font-bold text-[#343B38]">{selectedNode.batch_number}</h2>
            <p className="text-xs text-[#68736D]">{selectedNode.material_name}</p>
            <div className="mt-4 space-y-2 text-xs">
              <div className="flex justify-between border-b border-[#DDE2DC] pb-1.5">
                <span className="text-[#68736D]">Stage</span>
                <span className="font-semibold capitalize">{selectedNode.stage}</span>
              </div>
              <div className="flex justify-between border-b border-[#DDE2DC] pb-1.5">
                <span className="text-[#68736D]">Current Owner</span>
                <span className="font-medium">{selectedNode.owner_name}</span>
              </div>
              <div className="flex justify-between border-b border-[#DDE2DC] pb-1.5">
                <span className="text-[#68736D]">Heat Number</span>
                <span className="font-mono">{selectedNode.heat_number || "—"}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#68736D]">Available / Initial</span>
                <span className="font-semibold text-[#315B48]">
                  {selectedNode.quantity_available} / {selectedNode.quantity_received} {selectedNode.unit}
                </span>
              </div>
            </div>
          </Card>

          <Card className="p-5 lg:col-span-7">
            <h3 className="text-sm font-semibold text-[#343B38]">Parent Origins & Downstream Children</h3>
            <div className="mt-3 grid gap-4 sm:grid-cols-2 text-xs">
              <div>
                <p className="mb-2 font-semibold text-[#68736D] uppercase">Originated From</p>
                {incomingEdges.length === 0 ? (
                  <p className="text-[#68736D]">Master incoming raw batch (no parent).</p>
                ) : (
                  <div className="space-y-2">
                    {incomingEdges.map((e) => {
                      const p = nodeMap.get(e.parent_batch_id);
                      return (
                        <div key={e.id} className="rounded border border-[#DDE2DC] bg-[#F7F6F1] p-2.5">
                          <p className="font-mono font-semibold text-[#315B48]">{p?.batch_number}</p>
                          <p className="text-[#68736D]">
                            {e.operation_type} • {e.quantity_transferred} {e.unit}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
              <div>
                <p className="mb-2 font-semibold text-[#68736D] uppercase">Transferred / Split To</p>
                {outgoingEdges.length === 0 ? (
                  <p className="text-[#68736D]">No downstream child batches yet.</p>
                ) : (
                  <div className="space-y-2">
                    {outgoingEdges.map((e) => {
                      const ch = nodeMap.get(e.child_batch_id);
                      return (
                        <div key={e.id} className="rounded border border-[#DDE2DC] bg-[#F7F6F1] p-2.5">
                          <p className="font-mono font-semibold text-[#315B48]">{ch?.batch_number}</p>
                          <p className="text-[#68736D]">
                            {e.stage_name || e.operation_type} • {e.quantity_transferred} {e.unit}
                          </p>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          </Card>
        </div>
      )}

      {/* Split Modal */}
      {modal === "split" && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Split / Advance Batch</h2>
              <button type="button" onClick={() => setModal(null)}><X className="h-5 w-5 text-[#68736D]" /></button>
            </div>
            {error && <div className="mb-3 rounded bg-[#F5ECEA] p-2 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={handleSplit} className="space-y-3">
              <SelectField label="Parent Batch *" required value={splitForm.parent_batch_id} onChange={(e) => setSplitForm({ ...splitForm, parent_batch_id: e.target.value })}>
                <option value="">Select source batch...</option>
                {nodes.filter((n) => n.quantity_available > 0).map((n) => (
                  <option key={n.id} value={n.id}>{n.batch_number} ({n.quantity_available} {n.unit} avail)</option>
                ))}
              </SelectField>
              <InputField label="New Child Batch Number *" required value={splitForm.child_batch_number} onChange={(e) => setSplitForm({ ...splitForm, child_batch_number: e.target.value })} placeholder="EN8-2612-CUT-02" />
              <div className="grid grid-cols-2 gap-3">
                <InputField label="Quantity *" type="number" step="0.01" required value={splitForm.quantity} onChange={(e) => setSplitForm({ ...splitForm, quantity: e.target.value })} />
                <SelectField label="Stage" value={splitForm.stage} onChange={(e) => setSplitForm({ ...splitForm, stage: e.target.value })}>
                  {STAGE_ORDER.map((s) => <option key={s} value={s}>{s}</option>)}
                </SelectField>
              </div>
              <InputField label="Current Owner / Workshop *" required value={splitForm.owner_name} onChange={(e) => setSplitForm({ ...splitForm, owner_name: e.target.value })} placeholder="Shree Ganesh CNC Works" />
              <InputField label="Notes" value={splitForm.notes} onChange={(e) => setSplitForm({ ...splitForm, notes: e.target.value })} />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setModal(null)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Create Child Batch</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* Merge Modal */}
      {modal === "merge" && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="w-full max-w-md p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold">Merge Batches (Preserve Origins)</h2>
              <button type="button" onClick={() => setModal(null)}><X className="h-5 w-5 text-[#68736D]" /></button>
            </div>
            {error && <div className="mb-3 rounded bg-[#F5ECEA] p-2 text-xs text-[#7A3E36]">{error}</div>}
            <form onSubmit={handleMerge} className="space-y-3">
              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-2">
                  <SelectField label="Source Batch 1 *" required value={mergeForm.batch1_id} onChange={(e) => setMergeForm({ ...mergeForm, batch1_id: e.target.value })}>
                    <option value="">Select...</option>
                    {nodes.filter((n) => n.quantity_available > 0).map((n) => (
                      <option key={n.id} value={n.id}>{n.batch_number} ({n.quantity_available})</option>
                    ))}
                  </SelectField>
                </div>
                <InputField label="Qty 1 *" type="number" step="0.01" required value={mergeForm.qty1} onChange={(e) => setMergeForm({ ...mergeForm, qty1: e.target.value })} />
              </div>
              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-2">
                  <SelectField label="Source Batch 2 *" required value={mergeForm.batch2_id} onChange={(e) => setMergeForm({ ...mergeForm, batch2_id: e.target.value })}>
                    <option value="">Select...</option>
                    {nodes.filter((n) => n.quantity_available > 0).map((n) => (
                      <option key={n.id} value={n.id}>{n.batch_number} ({n.quantity_available})</option>
                    ))}
                  </SelectField>
                </div>
                <InputField label="Qty 2 *" type="number" step="0.01" required value={mergeForm.qty2} onChange={(e) => setMergeForm({ ...mergeForm, qty2: e.target.value })} />
              </div>
              <InputField label="Merged Batch Number *" required value={mergeForm.merged_batch_number} onChange={(e) => setMergeForm({ ...mergeForm, merged_batch_number: e.target.value })} placeholder="EN8-MERGED-01" />
              <InputField label="Owner Name *" required value={mergeForm.owner_name} onChange={(e) => setMergeForm({ ...mergeForm, owner_name: e.target.value })} />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setModal(null)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">Merge Batches</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
}
