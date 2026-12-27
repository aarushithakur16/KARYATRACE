import React from "react";

export function BrandLogo({ size = "md" }: { size?: "sm" | "md" }) {
  return (
    <div className="inline-flex items-center gap-2.5">
      <div
        className={`flex items-center justify-center rounded-md bg-[#315B48] text-white font-semibold tracking-tight ${
          size === "sm" ? "h-7 w-7 text-xs" : "h-8 w-8 text-sm"
        }`}
      >
        KT
      </div>
      <div className="leading-none">
        <span className="font-display text-base font-bold tracking-tight text-[#343B38]">
          KaryaTrace
        </span>
      </div>
    </div>
  );
}

export function Card({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`rounded-lg border border-[#DDE2DC] bg-white shadow-card ${className}`}>
      {children}
    </div>
  );
}

export function PrimaryButton({
  children,
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded-md bg-[#315B48] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[#274939] disabled:cursor-not-allowed disabled:opacity-55 ${className}`}
    >
      {children}
    </button>
  );
}

export function SecondaryButton({
  children,
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded-md border border-[#315B48] bg-white px-4 py-2 text-sm font-medium text-[#315B48] transition-colors hover:bg-[#EBF1ED] disabled:cursor-not-allowed disabled:opacity-55 ${className}`}
    >
      {children}
    </button>
  );
}

export function NeutralButton({
  children,
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded-md border border-[#DDE2DC] bg-white px-3.5 py-2 text-sm font-medium text-[#343B38] transition-colors hover:bg-[#EAE8E0]/60 disabled:cursor-not-allowed disabled:opacity-55 ${className}`}
    >
      {children}
    </button>
  );
}

const STATUS_STYLES: Record<string, string> = {
  reconciled: "bg-[#EBF1ED] text-[#315B48] border-[#C6D7CC]",
  resolved: "bg-[#EBF1ED] text-[#315B48] border-[#C6D7CC]",
  accepted: "bg-[#EBF1ED] text-[#315B48] border-[#C6D7CC]",
  received: "bg-[#EEF3F0] text-[#343B38] border-[#DDE2DC]",
  dispatched: "bg-[#F4F2EA] text-[#343B38] border-[#DDE2DC]",
  partially_returned: "bg-[#E4EBE6] text-[#315B48] border-[#C6D7CC]",
  under_review: "bg-[#F3EFE2] text-[#6E5A28] border-[#DFD7BC]",
  review: "bg-[#F3EFE2] text-[#6E5A28] border-[#DFD7BC]",
  disputed: "bg-[#F5ECEA] text-[#7A3E36] border-[#E0C7C2]",
  dispute: "bg-[#F5ECEA] text-[#7A3E36] border-[#E0C7C2]",
  open: "bg-[#F5ECEA] text-[#7A3E36] border-[#E0C7C2]",
  dismissed: "bg-[#EAE8E0] text-[#68736D] border-[#DDE2DC]",
  cancelled: "bg-[#EAE8E0] text-[#68736D] border-[#DDE2DC]",
};

export function StatusBadge({ status }: { status: string }) {
  const key = status.toLowerCase();
  const style = STATUS_STYLES[key] || "bg-[#EAE8E0] text-[#343B38] border-[#DDE2DC]";
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium capitalize ${style}`}>
      {status.replace(/_/g, " ")}
    </span>
  );
}

export function InputField({
  label,
  className = "",
  ...props
}: React.InputHTMLAttributes<HTMLInputElement> & { label?: string }) {
  return (
    <label className="block">
      {label && <span className="mb-1.5 block text-xs font-medium text-[#343B38]">{label}</span>}
      <input
        {...props}
        className={`w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm text-[#343B38] placeholder-[#68736D]/70 focus:border-[#315B48] focus:outline-none focus:ring-1 focus:ring-[#315B48] ${className}`}
      />
    </label>
  );
}

export function SelectField({
  label,
  children,
  className = "",
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement> & { label?: string }) {
  return (
    <label className="block">
      {label && <span className="mb-1.5 block text-xs font-medium text-[#343B38]">{label}</span>}
      <select
        {...props}
        className={`w-full rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-sm text-[#343B38] focus:border-[#315B48] focus:outline-none focus:ring-1 focus:ring-[#315B48] ${className}`}
      >
        {children}
      </select>
    </label>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#343B38]">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-[#68736D]">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}
