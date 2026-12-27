import React, { useEffect, useState } from "react";
import { Card, InputField, PageHeader, PrimaryButton, SelectField } from "../components/ui/DesignSystem";
import { api, ApiError } from "../lib/api";
import { useAuth } from "../lib/auth";

interface StaffMember {
  id: number;
  full_name: string;
  email: string;
  role: string;
  phone?: string;
}

export function SettingsPage() {
  const { user, workshop, refreshMe } = useAuth();
  const isAdmin = user?.role === "admin";

  const [form, setForm] = useState({
    name: workshop?.name || "",
    city: workshop?.city || "",
    state: workshop?.state || "",
    gstin: workshop?.gstin || "",
    phone: workshop?.phone || "",
    process_loss_tolerance_pct: String(workshop?.process_loss_tolerance_pct ?? 3),
    review_threshold_pct: String(workshop?.review_threshold_pct ?? 5),
    dispute_threshold_pct: String(workshop?.dispute_threshold_pct ?? 8),
    receipt_mismatch_tolerance_pct: String(workshop?.receipt_mismatch_tolerance_pct ?? 1),
    conversion_tolerance_pct: String(workshop?.conversion_tolerance_pct ?? 3),
    late_days_grace: String(workshop?.late_days_grace ?? 1),
  });

  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [newStaff, setNewStaff] = useState({ full_name: "", email: "", phone: "", password: "", role: "staff" });
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    if (isAdmin) {
      api.get<StaffMember[]>("/api/auth/users").then(setStaff).catch(() => {});
    }
  }, [isAdmin]);

  const saveWorkshop = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await api.patch("/api/auth/workshop", {
        name: form.name,
        city: form.city || undefined,
        state: form.state || undefined,
        gstin: form.gstin || undefined,
        phone: form.phone || undefined,
        process_loss_tolerance_pct: parseFloat(form.process_loss_tolerance_pct),
        review_threshold_pct: parseFloat(form.review_threshold_pct),
        dispute_threshold_pct: parseFloat(form.dispute_threshold_pct),
        receipt_mismatch_tolerance_pct: parseFloat(form.receipt_mismatch_tolerance_pct),
        conversion_tolerance_pct: parseFloat(form.conversion_tolerance_pct),
        late_days_grace: parseInt(form.late_days_grace, 10),
      });
      await refreshMe();
      setMsg("Workshop settings and tolerance rules updated.");
    } catch (error) {
      setErr(error instanceof ApiError ? error.message : "Failed to save settings.");
    }
  };

  const addStaff = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await api.post("/api/auth/users", newStaff);
      setNewStaff({ full_name: "", email: "", phone: "", password: "", role: "staff" });
      const users = await api.get<StaffMember[]>("/api/auth/users");
      setStaff(users);
      setMsg("Team member added.");
    } catch (error) {
      setErr(error instanceof ApiError ? error.message : "Failed to add user.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Workshop Settings & Tolerances"
        subtitle="Configure workshop identity, automated dispute thresholds, and staff accounts."
      />

      {msg && <div className="mb-4 rounded-md border border-[#C6D7CC] bg-[#EBF1ED] p-3 text-xs text-[#315B48]">{msg}</div>}
      {err && <div className="mb-4 rounded-md border border-[#E0C7C2] bg-[#F5ECEA] p-3 text-xs text-[#7A3E36]">{err}</div>}

      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="p-6 lg:col-span-7">
          <h2 className="font-display text-base font-bold text-[#343B38]">Workshop Profile & Tolerance Rules</h2>
          <p className="mt-1 text-xs text-[#68736D]">
            {isAdmin ? "Adjust automated dispute & review thresholds." : "Only Principal Administrators can edit tolerance rules."}
          </p>

          <form onSubmit={saveWorkshop} className="mt-4 space-y-4">
            <InputField label="Workshop Name" disabled={!isAdmin} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            <div className="grid gap-3 sm:grid-cols-3">
              <InputField label="City" disabled={!isAdmin} value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
              <InputField label="State" disabled={!isAdmin} value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value })} />
              <InputField label="GSTIN" disabled={!isAdmin} value={form.gstin} onChange={(e) => setForm({ ...form, gstin: e.target.value })} />
            </div>

            <div className="border-t border-[#DDE2DC] pt-4">
              <p className="mb-3 text-xs font-semibold uppercase tracking-wide text-[#315B48]">Dispute Rule Thresholds</p>
              <div className="grid gap-3 sm:grid-cols-3">
                <InputField label="Process Loss Tolerance (%)" type="number" step="0.1" disabled={!isAdmin} value={form.process_loss_tolerance_pct} onChange={(e) => setForm({ ...form, process_loss_tolerance_pct: e.target.value })} />
                <InputField label="Manager Review (%)" type="number" step="0.1" disabled={!isAdmin} value={form.review_threshold_pct} onChange={(e) => setForm({ ...form, review_threshold_pct: e.target.value })} />
                <InputField label="Auto-Dispute (%)" type="number" step="0.1" disabled={!isAdmin} value={form.dispute_threshold_pct} onChange={(e) => setForm({ ...form, dispute_threshold_pct: e.target.value })} />
                <InputField label="Receipt Mismatch (%)" type="number" step="0.1" disabled={!isAdmin} value={form.receipt_mismatch_tolerance_pct} onChange={(e) => setForm({ ...form, receipt_mismatch_tolerance_pct: e.target.value })} />
                <InputField label="Conversion Tolerance (%)" type="number" step="0.1" disabled={!isAdmin} value={form.conversion_tolerance_pct} onChange={(e) => setForm({ ...form, conversion_tolerance_pct: e.target.value })} />
                <InputField label="Late Return Grace (Days)" type="number" step="1" disabled={!isAdmin} value={form.late_days_grace} onChange={(e) => setForm({ ...form, late_days_grace: e.target.value })} />
              </div>
            </div>

            {isAdmin && <PrimaryButton type="submit">Save Settings</PrimaryButton>}
          </form>
        </Card>

        <Card className="p-6 lg:col-span-5">
          <h2 className="font-display text-base font-bold text-[#343B38]">Workshop Team</h2>
          <p className="mt-1 text-xs text-[#68736D]">Principal administrators and workshop staff accounts.</p>

          {isAdmin ? (
            <>
              <div className="mt-4 divide-y divide-[#DDE2DC]">
                {staff.map((s) => (
                  <div key={s.id} className="flex items-center justify-between py-2.5 text-xs">
                    <div>
                      <p className="font-medium text-[#343B38]">{s.full_name}</p>
                      <p className="text-[#68736D]">{s.email}</p>
                    </div>
                    <span className="rounded bg-[#EBF1ED] px-2 py-0.5 text-[11px] font-medium capitalize text-[#315B48]">
                      {s.role}
                    </span>
                  </div>
                ))}
              </div>

              <form onSubmit={addStaff} className="mt-5 space-y-3 border-t border-[#DDE2DC] pt-4">
                <p className="text-xs font-semibold text-[#343B38]">Add Staff Member</p>
                <InputField label="Full Name *" required value={newStaff.full_name} onChange={(e) => setNewStaff({ ...newStaff, full_name: e.target.value })} />
                <InputField label="Email *" type="email" required value={newStaff.email} onChange={(e) => setNewStaff({ ...newStaff, email: e.target.value })} />
                <div className="grid grid-cols-2 gap-3">
                  <InputField label="Password *" type="password" minLength={8} required value={newStaff.password} onChange={(e) => setNewStaff({ ...newStaff, password: e.target.value })} />
                  <SelectField label="Role" value={newStaff.role} onChange={(e) => setNewStaff({ ...newStaff, role: e.target.value })}>
                    <option value="staff">Staff</option>
                    <option value="admin">Admin</option>
                  </SelectField>
                </div>
                <PrimaryButton type="submit" className="w-full">Create Team Account</PrimaryButton>
              </form>
            </>
          ) : (
            <p className="mt-4 text-xs text-[#68736D]">Signed in as Workshop Staff ({user?.email}).</p>
          )}
        </Card>
      </div>
    </div>
  );
}
