import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BrandLogo, Card, InputField, PrimaryButton } from "../components/ui/DesignSystem";
import { useAuth } from "../lib/auth";
import { ApiError } from "../lib/api";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    workshop_name: "",
    city: "",
    state: "",
    gstin: "",
    full_name: "",
    email: "",
    phone: "",
    password: "",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await register(form);
      navigate("/app");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-[#F7F6F1] px-4 py-10">
      <div className="mx-auto w-full max-w-lg">
        <div className="mb-8 flex justify-center">
          <Link to="/">
            <BrandLogo />
          </Link>
        </div>

        <Card className="p-6 sm:p-8">
          <h1 className="font-display text-2xl font-bold text-[#343B38]">Register Principal Workshop</h1>
          <p className="mt-1 text-sm text-[#68736D]">
            Set up your workshop account to issue QR challans and track job-work materials.
          </p>

          {error && (
            <div className="mt-4 rounded-md border border-[#E0C7C2] bg-[#F5ECEA] px-3.5 py-2.5 text-sm text-[#7A3E36]">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <InputField
              label="Workshop / Company Name *"
              required
              value={form.workshop_name}
              onChange={(e) => setForm({ ...form, workshop_name: e.target.value })}
              placeholder="e.g., Apex Precision Engineering Pvt. Ltd."
            />

            <div className="grid gap-4 sm:grid-cols-2">
              <InputField
                label="City"
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                placeholder="Pune"
              />
              <InputField
                label="State"
                value={form.state}
                onChange={(e) => setForm({ ...form, state: e.target.value })}
                placeholder="Maharashtra"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <InputField
                label="Principal Admin Name *"
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                placeholder="Rajesh Kulkarni"
              />
              <InputField
                label="Phone"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="+91 98220 44120"
              />
            </div>

            <InputField
              label="GSTIN (Optional)"
              value={form.gstin}
              onChange={(e) => setForm({ ...form, gstin: e.target.value })}
              placeholder="27AABCA4821M1Z5"
            />

            <InputField
              label="Admin Email *"
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="admin@yourworkshop.in"
            />

            <InputField
              label="Password (min 8 characters) *"
              type="password"
              required
              minLength={8}
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              placeholder="Create a strong password"
            />

            <PrimaryButton type="submit" disabled={submitting} className="w-full py-2.5">
              {submitting ? "Creating Workshop..." : "Create Workshop Account"}
            </PrimaryButton>
          </form>

          <p className="mt-5 text-center text-xs text-[#68736D]">
            Already registered?{" "}
            <Link to="/login" className="font-medium text-[#315B48] hover:underline">
              Sign in here
            </Link>
          </p>
        </Card>
      </div>
    </div>
  );
}
