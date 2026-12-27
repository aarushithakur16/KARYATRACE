import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BrandLogo, Card, InputField, PrimaryButton } from "../components/ui/DesignSystem";
import { useAuth } from "../lib/auth";
import { ApiError } from "../lib/api";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/app");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-between bg-[#F7F6F1] px-4 py-8">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-8 flex justify-center">
          <Link to="/">
            <BrandLogo />
          </Link>
        </div>

        <Card className="p-6 sm:p-8">
          <h1 className="font-display text-2xl font-bold text-[#343B38]">Workshop Sign In</h1>
          <p className="mt-1 text-sm text-[#68736D]">
            Access your challans, job workers, and reconciliation ledger.
          </p>

          {error && (
            <div className="mt-4 rounded-md border border-[#E0C7C2] bg-[#F5ECEA] px-3.5 py-2.5 text-sm text-[#7A3E36]">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <InputField
              label="Work Email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="rajesh@apexprecision.in"
            />
            <InputField
              label="Password"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter your password"
            />
            <PrimaryButton type="submit" disabled={submitting} className="w-full py-2.5">
              {submitting ? "Signing in..." : "Sign In"}
            </PrimaryButton>
          </form>

          <p className="mt-5 text-center text-xs text-[#68736D]">
            New workshop?{" "}
            <Link to="/register" className="font-medium text-[#315B48] hover:underline">
              Register your workshop
            </Link>
          </p>
        </Card>
      </div>

      <p className="mt-8 text-center text-xs text-[#68736D]">
        External job workers do not need an account — scan your challan QR code directly.
      </p>
    </div>
  );
}
