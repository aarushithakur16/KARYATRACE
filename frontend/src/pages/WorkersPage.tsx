import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Edit2, Plus, Search, X } from "lucide-react";
import {
  Card,
  InputField,
  NeutralButton,
  PageHeader,
  PrimaryButton,
  StatusBadge,
} from "../components/ui/DesignSystem";
import { api, ApiError } from "../lib/api";

interface Worker {
  id: number;
  name: string;
  contact_person?: string;
  phone?: string;
  email?: string;
  address?: string;
  city?: string;
  state?: string;
  gstin?: string;
  capabilities?: string;
  notes?: string;
  is_active: boolean;
  active_challans: number;
  total_challans: number;
  open_disputes: number;
  total_dispatched_kg: number;
  total_pending_kg: number;
}

interface WorkerHistory {
  worker: Worker;
  challans: {
    id: number;
    challan_number: string;
    process_type: string;
    dispatch_date: string;
    expected_return_date: string;
    status: string;
    unit: string;
    totals: { dispatched: number; good: number; pending: number };
  }[];
}

const EMPTY_FORM = {
  name: "",
  contact_person: "",
  phone: "",
  email: "",
  address: "",
  city: "",
  state: "",
  gstin: "",
  capabilities: "",
  notes: "",
};

export function WorkersPage() {
  const [workers, setWorkers] = useState<Worker[]>([]);
  const [search, setSearch] = useState("");
  const [capFilter, setCapFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState("");
  const [history, setHistory] = useState<WorkerHistory | null>(null);

  const loadWorkers = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set("search", search.trim());
      if (capFilter.trim()) params.set("capability", capFilter.trim());
      const res = await api.get<Worker[]>(`/api/workers?${params.toString()}`);
      setWorkers(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadWorkers();
  }, [search, capFilter]);

  const openCreate = () => {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setError("");
    setShowModal(true);
  };

  const openEdit = (w: Worker) => {
    setEditingId(w.id);
    setForm({
      name: w.name || "",
      contact_person: w.contact_person || "",
      phone: w.phone || "",
      email: w.email || "",
      address: w.address || "",
      city: w.city || "",
      state: w.state || "",
      gstin: w.gstin || "",
      capabilities: w.capabilities || "",
      notes: w.notes || "",
    });
    setError("");
    setShowModal(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      if (editingId) {
        await api.patch(`/api/workers/${editingId}`, form);
      } else {
        await api.post("/api/workers", form);
      }
      setShowModal(false);
      await loadWorkers();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save job worker.");
    }
  };

  const openHistory = async (workerId: number) => {
    const res = await api.get<WorkerHistory>(`/api/workers/${workerId}`);
    setHistory(res);
  };

  return (
    <div>
      <PageHeader
        title="Job Workers"
        subtitle="Manage external machining, plating, cutting, and finishing workshops."
        actions={
          <PrimaryButton onClick={openCreate}>
            <Plus className="h-4 w-4" /> Add Job Worker
          </PrimaryButton>
        }
      />

      <Card className="mb-6 p-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#68736D]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by workshop name, contact, city, or phone..."
              className="w-full rounded-md border border-[#DDE2DC] bg-white py-2 pl-9 pr-3 text-sm focus:border-[#315B48] focus:outline-none"
            />
          </div>
          <input
            type="text"
            value={capFilter}
            onChange={(e) => setCapFilter(e.target.value)}
            placeholder="Filter by capability (e.g., CNC, Plating, Laser)..."
            className="w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm focus:border-[#315B48] focus:outline-none"
          />
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-[#DDE2DC] bg-[#F7F6F1] text-xs font-medium text-[#68736D]">
              <tr>
                <th className="px-4 py-3">Workshop</th>
                <th className="px-4 py-3">Contact</th>
                <th className="px-4 py-3">Capabilities</th>
                <th className="px-4 py-3">Active / Total Jobs</th>
                <th className="px-4 py-3">Pending Qty</th>
                <th className="px-4 py-3">Disputes</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE2DC]">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-sm text-[#68736D]">
                    Loading job workers...
                  </td>
                </tr>
              ) : workers.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-sm text-[#68736D]">
                    No job workers found.
                  </td>
                </tr>
              ) : (
                workers.map((w) => (
                  <tr key={w.id} className="hover:bg-[#F7F6F1]/60">
                    <td className="px-4 py-3">
                      <p className="font-medium text-[#343B38]">{w.name}</p>
                      <p className="text-xs text-[#68736D]">{w.city || "—"}</p>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <p className="font-medium text-[#343B38]">{w.contact_person || "—"}</p>
                      <p className="text-[#68736D]">{w.phone || "—"}</p>
                    </td>
                    <td className="px-4 py-3 text-xs text-[#68736D]">{w.capabilities || "—"}</td>
                    <td className="px-4 py-3 text-xs font-medium text-[#343B38]">
                      {w.active_challans} active / {w.total_challans} total
                    </td>
                    <td className="px-4 py-3 text-xs font-semibold text-[#315B48]">
                      {w.total_pending_kg.toFixed(1)} kg
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {w.open_disputes > 0 ? (
                        <StatusBadge status="disputed" />
                      ) : (
                        <span className="text-[#68736D]">0 open</span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <NeutralButton onClick={() => openHistory(w.id)} className="px-2.5 py-1 text-xs">
                          History
                        </NeutralButton>
                        <button
                          type="button"
                          onClick={() => openEdit(w)}
                          className="rounded border border-[#DDE2DC] p-1.5 text-[#68736D] hover:bg-[#EAE8E0] hover:text-[#343B38]"
                          title="Edit worker"
                        >
                          <Edit2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Add/Edit Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="max-h-[90vh] w-full max-w-lg overflow-y-auto p-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold text-[#343B38]">
                {editingId ? "Edit Job Worker" : "Add Job Worker"}
              </h2>
              <button type="button" onClick={() => setShowModal(false)} className="text-[#68736D] hover:text-[#343B38]">
                <X className="h-5 w-5" />
              </button>
            </div>
            {error && (
              <div className="mb-4 rounded border border-[#E0C7C2] bg-[#F5ECEA] p-2.5 text-xs text-[#7A3E36]">
                {error}
              </div>
            )}
            <form onSubmit={handleSave} className="space-y-3.5">
              <InputField
                label="Workshop / Vendor Name *"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
              <div className="grid gap-3 sm:grid-cols-2">
                <InputField
                  label="Contact Person"
                  value={form.contact_person}
                  onChange={(e) => setForm({ ...form, contact_person: e.target.value })}
                />
                <InputField
                  label="Phone"
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <InputField
                  label="City"
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                />
                <InputField
                  label="GSTIN"
                  value={form.gstin}
                  onChange={(e) => setForm({ ...form, gstin: e.target.value })}
                />
              </div>
              <InputField
                label="Processing Capabilities (comma-separated)"
                value={form.capabilities}
                onChange={(e) => setForm({ ...form, capabilities: e.target.value })}
                placeholder="CNC Machining, Turning, Threading"
              />
              <InputField
                label="Address"
                value={form.address}
                onChange={(e) => setForm({ ...form, address: e.target.value })}
              />
              <InputField
                label="Notes"
                value={form.notes}
                onChange={(e) => setForm({ ...form, notes: e.target.value })}
              />
              <div className="flex justify-end gap-2 pt-2">
                <NeutralButton type="button" onClick={() => setShowModal(false)}>Cancel</NeutralButton>
                <PrimaryButton type="submit">{editingId ? "Update Worker" : "Create Worker"}</PrimaryButton>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* History Modal */}
      {history && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#343B38]/40 p-4">
          <Card className="max-h-[90vh] w-full max-w-2xl overflow-y-auto p-6">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h2 className="font-display text-lg font-bold text-[#343B38]">{history.worker.name}</h2>
                <p className="text-xs text-[#68736D]">Delivery & reconciliation history</p>
              </div>
              <button type="button" onClick={() => setHistory(null)} className="text-[#68736D] hover:text-[#343B38]">
                <X className="h-5 w-5" />
              </button>
            </div>
            {history.challans.length === 0 ? (
              <p className="py-6 text-center text-sm text-[#68736D]">No challans issued to this worker yet.</p>
            ) : (
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-[#DDE2DC] text-[#68736D]">
                    <th className="py-2">Challan</th>
                    <th className="py-2">Process</th>
                    <th className="py-2">Dispatched</th>
                    <th className="py-2">Good</th>
                    <th className="py-2">Pending</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#DDE2DC]">
                  {history.challans.map((c) => (
                    <tr key={c.id}>
                      <td className="py-2.5 font-medium text-[#315B48]">
                        <Link to={`/app/challans/${c.id}`} className="hover:underline">
                          {c.challan_number}
                        </Link>
                      </td>
                      <td className="py-2.5">{c.process_type}</td>
                      <td className="py-2.5">{c.totals.dispatched} {c.unit}</td>
                      <td className="py-2.5">{c.totals.good} {c.unit}</td>
                      <td className="py-2.5 font-medium">{c.totals.pending} {c.unit}</td>
                      <td className="py-2.5"><StatusBadge status={c.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
