import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowUpRight,
  Clock,
  FileText,
  PackageCheck,
  Scale,
  Truck,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, PageHeader, PrimaryButton, StatusBadge } from "../components/ui/DesignSystem";
import { api } from "../lib/api";

interface DashboardData {
  kpis: {
    total_dispatched: number;
    material_outside: number;
    material_returned: number;
    good_returned: number;
    rework_qty: number;
    scrap_qty: number;
    process_loss_qty: number;
    pending_material: number;
    variance_qty: number;
    active_job_workers: number;
    open_disputes: number;
    delayed_jobs: number;
    total_challans: number;
    reconciled_challans: number;
    completion_rate_pct: number;
  };
  movement_series: { date: string; full_date: string; dispatched: number; returned: number }[];
  loss_scrap_trend: { date: string; scrap: number; process_loss: number }[];
  worker_comparison: { worker: string; dispatched: number; returned: number; pending: number }[];
  status_breakdown: { name: string; value: number; key: string }[];
  priority_alerts: {
    category: string;
    severity: string;
    challan_id: number;
    challan_number: string;
    message: string;
  }[];
  dispute_alerts: {
    id: number;
    challan_id: number;
    challan_number: string;
    dispute_type: string;
    severity: string;
    status: string;
    summary: string;
    created_at: string;
  }[];
  pending_overview: {
    challan_id: number;
    challan_number: string;
    worker_name: string;
    process_type: string;
    dispatched: number;
    pending: number;
    unit: string;
    expected_return_date: string;
    overdue_days: number;
    status: string;
  }[];
  recent_activity: {
    id: number;
    sequence_number: number;
    event_type: string;
    entity_type: string;
    actor_name: string;
    actor_type: string;
    created_at: string;
  }[];
}

interface AiOverview {
  discrepancies_detected: number;
  jobs_at_risk: number;
  high_risk_jobs: number;
  material_outside_qty: number;
  material_outside_inr: number;
  disputes_requiring_review: number;
  batch_count: number;
  lineage_links: number;
  total_verifications: number;
}

export function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [aiOverview, setAiOverview] = useState<AiOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      api.get<DashboardData>("/api/dashboard"),
      api.get<AiOverview>("/api/ai/overview").catch(() => null),
    ])
      .then(([dash, ai]) => {
        setData(dash);
        setAiOverview(ai);
      })
      .catch((e) => setError(e.message || "Failed to load dashboard"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="py-12 text-center text-sm text-[#68736D]">Loading operational metrics...</div>;
  }
  if (error || !data) {
    return (
      <Card className="p-6 text-sm text-[#7A3E36]">
        {error || "Unable to load dashboard data."}
      </Card>
    );
  }

  const { kpis } = data;

  const statCards = [
    { label: "Total Challans", value: String(kpis.total_challans), sub: `${kpis.reconciled_challans} reconciled`, icon: FileText },
    { label: "Total Dispatched", value: `${kpis.total_dispatched.toFixed(1)} kg`, sub: "Cumulative volume", icon: Truck },
    { label: "Outside Workshop", value: `${kpis.material_outside.toFixed(1)} kg`, sub: "With job workers", icon: Scale },
    { label: "Material Returned", value: `${kpis.material_returned.toFixed(1)} kg`, sub: `${kpis.good_returned.toFixed(1)} kg good`, icon: PackageCheck },
    { label: "Scrap & Loss", value: `${(kpis.scrap_qty + kpis.process_loss_qty).toFixed(1)} kg`, sub: `${kpis.scrap_qty} scrap / ${kpis.process_loss_qty} loss`, icon: AlertTriangle },
    { label: "Active Workers", value: String(kpis.active_job_workers), sub: `${kpis.delayed_jobs} delayed jobs`, icon: Users },
    { label: "Open Disputes", value: String(kpis.open_disputes), sub: "Requires review", icon: Clock },
  ];

  return (
    <div>
      <PageHeader
        title="Operations Dashboard"
        subtitle="Live material movement, job-worker balances, and exception alerts."
        actions={
          <Link to="/app/challans">
            <PrimaryButton>Issue Delivery Challan</PrimaryButton>
          </Link>
        }
      />

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <Card key={card.label} className="p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-[#68736D]">{card.label}</span>
                <Icon className="h-4 w-4 text-[#315B48]" />
              </div>
              <p className="mt-2 font-display text-xl font-bold text-[#343B38]">{card.value}</p>
              <p className="mt-1 text-[11px] text-[#68736D]">{card.sub}</p>
            </Card>
          );
        })}
      </div>

      {/* Unified AI Intelligence Strip */}
      {aiOverview && (
        <Card className="mt-6 p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <p className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">
              Unified Manufacturing Intelligence Overview
            </p>
            <div className="flex flex-wrap gap-3 text-xs">
              <Link to="/app/ai/verification" className="text-[#315B48] hover:underline">CV Verification</Link>
              <Link to="/app/ai/genealogy" className="text-[#315B48] hover:underline">Genealogy</Link>
              <Link to="/app/ai/predictions" className="text-[#315B48] hover:underline">Delay Prediction</Link>
              <Link to="/app/ai/capital" className="text-[#315B48] hover:underline">Working Capital</Link>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 text-xs">
            <Link to="/app/ai/verification" className="rounded border border-[#DDE2DC] bg-[#F7F6F1] p-3 hover:border-[#779782]">
              <p className="text-[#68736D]">AI Discrepancies</p>
              <p className="mt-1 font-display text-lg font-bold text-[#343B38]">{aiOverview.discrepancies_detected}</p>
              <p className="text-[11px] text-[#68736D]">{aiOverview.total_verifications} photo checks</p>
            </Link>
            <Link to="/app/ai/predictions" className="rounded border border-[#DDE2DC] bg-[#F7F6F1] p-3 hover:border-[#779782]">
              <p className="text-[#68736D]">Jobs at Delay Risk</p>
              <p className="mt-1 font-display text-lg font-bold text-[#6E5A28]">{aiOverview.jobs_at_risk}</p>
              <p className="text-[11px] text-[#68736D]">{aiOverview.high_risk_jobs} high risk</p>
            </Link>
            <Link to="/app/ai/capital" className="rounded border border-[#DDE2DC] bg-[#F7F6F1] p-3 hover:border-[#779782]">
              <p className="text-[#68736D]">Capital Outside (Est.)</p>
              <p className="mt-1 font-display text-lg font-bold text-[#315B48]">
                ₹{Math.round(aiOverview.material_outside_inr).toLocaleString("en-IN")}
              </p>
              <p className="text-[11px] text-[#68736D]">{aiOverview.material_outside_qty} kg pending</p>
            </Link>
            <Link to="/app/ai/disputes" className="rounded border border-[#DDE2DC] bg-[#F7F6F1] p-3 hover:border-[#779782]">
              <p className="text-[#68736D]">Disputes to Explain</p>
              <p className="mt-1 font-display text-lg font-bold text-[#7A3E36]">{aiOverview.disputes_requiring_review}</p>
              <p className="text-[11px] text-[#68736D]">Side-by-side audit</p>
            </Link>
            <Link to="/app/ai/genealogy" className="rounded border border-[#DDE2DC] bg-[#F7F6F1] p-3 hover:border-[#779782]">
              <p className="text-[#68736D]">Batch Genealogy</p>
              <p className="mt-1 font-display text-lg font-bold text-[#343B38]">{aiOverview.batch_count} batches</p>
              <p className="text-[11px] text-[#68736D]">{aiOverview.lineage_links} lineage links</p>
            </Link>
          </div>
        </Card>
      )}

      {/* Charts Row */}
      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <Card className="p-5 lg:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-[#343B38]">Material Movement (Last 15 Days)</h2>
              <p className="text-xs text-[#68736D]">Daily dispatched vs returned quantities</p>
            </div>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.movement_series} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#DDE2DC" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#68736D" }} stroke="#DDE2DC" />
                <YAxis tick={{ fontSize: 11, fill: "#68736D" }} stroke="#DDE2DC" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#FFFFFF",
                    borderColor: "#DDE2DC",
                    borderRadius: "6px",
                    fontSize: "12px",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="dispatched"
                  name="Dispatched"
                  stroke="#315B48"
                  fill="#315B48"
                  fillOpacity={0.14}
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="returned"
                  name="Returned"
                  stroke="#779782"
                  fill="#779782"
                  fillOpacity={0.18}
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5 lg:col-span-5">
          <div className="mb-4">
            <h2 className="text-base font-semibold text-[#343B38]">Dispatch vs Return by Worker</h2>
            <p className="text-xs text-[#68736D]">Cumulative material volume per external workshop</p>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.worker_comparison} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#DDE2DC" />
                <XAxis dataKey="worker" tick={{ fontSize: 10, fill: "#68736D" }} stroke="#DDE2DC" />
                <YAxis tick={{ fontSize: 11, fill: "#68736D" }} stroke="#DDE2DC" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#FFFFFF",
                    borderColor: "#DDE2DC",
                    borderRadius: "6px",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="dispatched" name="Dispatched" fill="#315B48" radius={[3, 3, 0, 0]} />
                <Bar dataKey="returned" name="Returned" fill="#779782" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Completion Statistics & Dispute Alerts */}
      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <Card className="p-5 lg:col-span-4">
          <h2 className="text-base font-semibold text-[#343B38]">Job Completion Statistics</h2>
          <p className="text-xs text-[#68736D]">Challan lifecycle & reconciliation breakdown</p>

          <div className="mt-4 rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-4">
            <div className="flex items-baseline justify-between">
              <span className="text-xs font-medium text-[#68736D]">Reconciliation Rate</span>
              <span className="font-display text-2xl font-bold text-[#315B48]">{kpis.completion_rate_pct}%</span>
            </div>
            <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-[#DDE2DC]">
              <div
                className="h-full bg-[#315B48]"
                style={{ width: `${Math.min(100, kpis.completion_rate_pct)}%` }}
              />
            </div>
            <p className="mt-2 text-xs text-[#68736D]">
              {kpis.reconciled_challans} of {kpis.total_challans} active challans fully reconciled
            </p>
          </div>

          <div className="mt-4 space-y-2">
            {data.status_breakdown.map((s) => (
              <div key={s.key} className="flex items-center justify-between text-xs">
                <StatusBadge status={s.key} />
                <span className="font-semibold text-[#343B38]">{s.value}</span>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5 lg:col-span-8">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-[#343B38]">Priority Alerts & Scrap/Loss Trend</h2>
              <p className="text-xs text-[#68736D]">Overdue returns, unconfirmed challans, mismatches, and daily scrap/loss</p>
            </div>
            <Link to="/app/disputes" className="inline-flex items-center gap-1 text-xs font-medium text-[#315B48] hover:underline">
              View disputes <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <div>
              {data.priority_alerts.length === 0 ? (
                <p className="py-8 text-center text-sm text-[#68736D]">No priority alerts.</p>
              ) : (
                <div className="divide-y divide-[#DDE2DC]">
                  {data.priority_alerts.slice(0, 5).map((a, idx) => (
                    <div key={`${a.challan_id}-${idx}`} className="py-2.5">
                      <div className="flex items-center gap-2">
                        <Link to={`/app/challans/${a.challan_id}`} className="text-xs font-semibold text-[#315B48] hover:underline">
                          {a.challan_number}
                        </Link>
                        <StatusBadge status={a.severity} />
                      </div>
                      <p className="mt-1 text-xs text-[#343B38]">{a.message}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.loss_scrap_trend} margin={{ top: 6, right: 8, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#DDE2DC" />
                  <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#68736D" }} stroke="#DDE2DC" />
                  <YAxis tick={{ fontSize: 10, fill: "#68736D" }} stroke="#DDE2DC" />
                  <Tooltip
                    contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#DDE2DC", borderRadius: "6px", fontSize: "12px" }}
                  />
                  <Bar dataKey="scrap" name="Scrap (kg)" fill="#779782" radius={[2, 2, 0, 0]} />
                  <Bar dataKey="process_loss" name="Process Loss (kg)" fill="#68736D" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </Card>
      </div>

      {/* Pending Material & Recent Activity */}
      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <Card className="p-5 lg:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-[#343B38]">Pending Material Overview</h2>
              <p className="text-xs text-[#68736D]">Challans with unreturned material balances</p>
            </div>
            <Link to="/app/reconciliation" className="inline-flex items-center gap-1 text-xs font-medium text-[#315B48] hover:underline">
              Reconcile <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#DDE2DC] text-[#68736D]">
                  <th className="pb-2 font-medium">Challan</th>
                  <th className="pb-2 font-medium">Job Worker</th>
                  <th className="pb-2 font-medium">Pending</th>
                  <th className="pb-2 font-medium">Expected</th>
                  <th className="pb-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {data.pending_overview.map((row) => (
                  <tr key={row.challan_id}>
                    <td className="py-2.5 font-medium text-[#315B48]">
                      <Link to={`/app/challans/${row.challan_id}`} className="hover:underline">
                        {row.challan_number}
                      </Link>
                    </td>
                    <td className="py-2.5 text-[#343B38]">{row.worker_name}</td>
                    <td className="py-2.5 font-semibold text-[#343B38]">
                      {row.pending.toFixed(1)} {row.unit}
                    </td>
                    <td className="py-2.5 text-[#68736D]">
                      {row.expected_return_date}
                      {row.overdue_days > 0 && (
                        <span className="ml-1.5 text-[#7A3E36]">({row.overdue_days}d late)</span>
                      )}
                    </td>
                    <td className="py-2.5">
                      <StatusBadge status={row.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="p-5 lg:col-span-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-semibold text-[#343B38]">Recent Activity</h2>
              <p className="text-xs text-[#68736D]">Latest hash-chained audit events</p>
            </div>
            <Link to="/app/evidence" className="inline-flex items-center gap-1 text-xs font-medium text-[#315B48] hover:underline">
              Audit Log <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <div className="space-y-3">
            {data.recent_activity.map((act) => (
              <div key={act.id} className="flex items-start justify-between gap-3 border-b border-[#DDE2DC] pb-2.5 last:border-0">
                <div>
                  <p className="text-xs font-medium capitalize text-[#343B38]">
                    #{act.sequence_number} • {act.event_type.replace(/_/g, " ")}
                  </p>
                  <p className="text-[11px] text-[#68736D]">
                    {act.actor_name} ({act.actor_type})
                  </p>
                </div>
                <span className="shrink-0 text-[11px] text-[#68736D]">
                  {new Date(act.created_at).toLocaleDateString()}
                </span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
