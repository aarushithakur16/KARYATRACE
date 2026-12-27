import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, PageHeader } from "../components/ui/DesignSystem";
import { api } from "../lib/api";

interface WorkingCapitalData {
  kpis: {
    total_dispatched_inr: number;
    material_outside_inr: number;
    material_returned_inr: number;
    pending_material_inr: number;
    disputed_material_inr: number;
    delayed_job_inr: number;
    estimated_exposure_inr: number;
  };
  worker_summaries: {
    worker_id: number;
    worker_name: string;
    city: string;
    dispatched_inr: number;
    returned_inr: number;
    outside_inr: number;
    disputed_inr: number;
    active_challans: number;
  }[];
  delayed_jobs: {
    challan_id: number;
    challan_number: string;
    worker_name: string;
    expected_return_date: string;
    overdue_days: number;
    locked_value_inr: number;
  }[];
  valuation_note: string;
}

const formatINR = (val: number) =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 }).format(val);

export function WorkingCapitalPage() {
  const [data, setData] = useState<WorkingCapitalData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<WorkingCapitalData>("/api/ai/working-capital")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading || !data) {
    return <div className="py-12 text-center text-sm text-[#68736D]">Calculating working capital exposure...</div>;
  }

  const { kpis } = data;
  const chartData = data.worker_summaries.map((w) => ({
    worker: w.worker_name.slice(0, 16),
    outside: w.outside_inr,
    returned: w.returned_inr,
  }));

  return (
    <div>
      <PageHeader
        title="Working Capital Risk Intelligence"
        subtitle="Estimated INR capital locked in external job-work operations based on material unit costs."
      />

      <div className="mb-6 rounded-md border border-[#DDE2DC] bg-white px-4 py-3 text-xs text-[#68736D]">
        <strong className="text-[#343B38]">Estimated Valuation Notice:</strong> {data.valuation_note}
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {[
          ["Dispatched Value", kpis.total_dispatched_inr, "text-[#343B38]"],
          ["Currently Outside", kpis.material_outside_inr, "text-[#315B48]"],
          ["Returned Value", kpis.material_returned_inr, "text-[#315B48]"],
          ["Pending Material", kpis.pending_material_inr, "text-[#343B38]"],
          ["Disputed Value", kpis.disputed_material_inr, "text-[#7A3E36]"],
          ["Delayed Job Value", kpis.delayed_job_inr, "text-[#6E5A28]"],
        ].map(([label, value, color]) => (
          <Card key={String(label)} className="p-4">
            <p className="text-xs font-medium text-[#68736D]">{label}</p>
            <p className={`mt-1.5 font-display text-xl font-bold ${color}`}>{formatINR(Number(value))}</p>
            <p className="mt-1 text-[10px] text-[#68736D]">Operational estimate</p>
          </Card>
        ))}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-12">
        <Card className="p-5 lg:col-span-7">
          <h2 className="text-base font-semibold text-[#343B38]">Worker-Wise Capital Exposure (INR)</h2>
          <p className="mb-4 text-xs text-[#68736D]">Material value currently outside vs returned per job worker</p>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#DDE2DC" />
                <XAxis dataKey="worker" tick={{ fontSize: 10, fill: "#68736D" }} stroke="#DDE2DC" />
                <YAxis tick={{ fontSize: 11, fill: "#68736D" }} stroke="#DDE2DC" />
                <Tooltip
                  formatter={(v: number) => formatINR(v)}
                  contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#DDE2DC", borderRadius: "6px", fontSize: "12px" }}
                />
                <Bar dataKey="outside" name="Outside (Locked)" fill="#315B48" radius={[3, 3, 0, 0]} />
                <Bar dataKey="returned" name="Returned" fill="#779782" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5 lg:col-span-5">
          <h2 className="text-base font-semibold text-[#343B38]">Delayed-Job Financial Exposure</h2>
          <p className="mb-3 text-xs text-[#68736D]">Overdue challans locking working capital outside</p>
          {data.delayed_jobs.length === 0 ? (
            <p className="py-10 text-center text-xs text-[#68736D]">No overdue capital exposure.</p>
          ) : (
            <div className="divide-y divide-[#DDE2DC]">
              {data.delayed_jobs.map((j) => (
                <div key={j.challan_id} className="flex items-center justify-between py-2.5 text-xs">
                  <div>
                    <Link to={`/app/challans/${j.challan_id}`} className="font-mono font-semibold text-[#315B48] hover:underline">
                      {j.challan_number}
                    </Link>
                    <p className="text-[#68736D]">
                      {j.worker_name} • {j.overdue_days}d overdue
                    </p>
                  </div>
                  <span className="font-semibold text-[#7A3E36]">{formatINR(j.locked_value_inr)}</span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Worker Summary Table */}
      <Card className="mt-6 overflow-hidden">
        <div className="border-b border-[#DDE2DC] bg-[#F7F6F1] px-5 py-3 text-xs font-semibold text-[#343B38]">
          Worker-Wise Working Capital Summary
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#DDE2DC] text-[#68736D]">
              <tr>
                <th className="px-4 py-3">Job Worker</th>
                <th className="px-4 py-3">Active Jobs</th>
                <th className="px-4 py-3">Dispatched Value</th>
                <th className="px-4 py-3">Returned Value</th>
                <th className="px-4 py-3">Outside (Locked)</th>
                <th className="px-4 py-3">Disputed Value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE2DC]">
              {data.worker_summaries.map((w) => (
                <tr key={w.worker_id}>
                  <td className="px-4 py-3 font-medium text-[#343B38]">{w.worker_name}</td>
                  <td className="px-4 py-3">{w.active_challans}</td>
                  <td className="px-4 py-3">{formatINR(w.dispatched_inr)}</td>
                  <td className="px-4 py-3 text-[#315B48]">{formatINR(w.returned_inr)}</td>
                  <td className="px-4 py-3 font-semibold text-[#343B38]">{formatINR(w.outside_inr)}</td>
                  <td className="px-4 py-3 text-[#7A3E36]">{formatINR(w.disputed_inr)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
