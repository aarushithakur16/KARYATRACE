import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Clock, AlertTriangle, CheckCircle2 } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, PageHeader, StatusBadge } from "../components/ui/DesignSystem";
import { api } from "../lib/api";

interface DelayPrediction {
  challan_id: number;
  challan_number: string;
  worker_name: string;
  process_type: string;
  dispatch_date: string;
  expected_return_date: string;
  predicted_completion_date: string;
  estimated_delay_days: number;
  delay_probability: number;
  delay_risk_category: "low" | "moderate" | "high";
  pending_qty: number;
  unit: string;
  open_disputes: number;
  contributing_factors: string[];
  recommended_action: string;
  is_synthetic_model: boolean;
}

interface PredictionResponse {
  model_info: {
    models: string[];
    is_synthetic_model: boolean;
    training_samples: number;
    disclaimer: string;
  };
  summary: {
    evaluated_jobs: number;
    high_risk: number;
    moderate_risk: number;
    low_risk: number;
  };
  predictions: DelayPrediction[];
}

export function DelayPredictionPage() {
  const [data, setData] = useState<PredictionResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<PredictionResponse>("/api/ai/predictions/delays")
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading || !data) {
    return <div className="py-12 text-center text-sm text-[#68736D]">Computing job delay predictions...</div>;
  }

  const chartData = data.predictions.map((p) => ({
    challan: p.challan_number,
    risk_pct: Math.round(p.delay_probability * 100),
    delay_days: p.estimated_delay_days,
  }));

  return (
    <div>
      <PageHeader
        title="Predictive Job Completion & Delay Risk"
        subtitle="Identify at-risk external job-work challans before their expected return dates."
      />

      {/* Synthetic Model Transparency Banner */}
      <div className="mb-6 rounded-md border border-[#DDE2DC] bg-white px-4 py-3 text-xs text-[#68736D]">
        <strong className="text-[#343B38]">Model & Dataset Notice ({data.model_info.models.join(", ")}):</strong>{" "}
        {data.model_info.disclaimer}
      </div>

      {/* Summary Cards */}
      <div className="grid gap-4 sm:grid-cols-4">
        <Card className="p-4">
          <p className="text-xs font-medium text-[#68736D]">Active Jobs Evaluated</p>
          <p className="mt-1 font-display text-2xl font-bold text-[#343B38]">{data.summary.evaluated_jobs}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs font-medium text-[#68736D]">High Delay Risk</p>
          <p className="mt-1 font-display text-2xl font-bold text-[#7A3E36]">{data.summary.high_risk}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs font-medium text-[#68736D]">Moderate Risk</p>
          <p className="mt-1 font-display text-2xl font-bold text-[#6E5A28]">{data.summary.moderate_risk}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs font-medium text-[#68736D]">On Track (Low Risk)</p>
          <p className="mt-1 font-display text-2xl font-bold text-[#315B48]">{data.summary.low_risk}</p>
        </Card>
      </div>

      {/* Delay Risk Chart */}
      {chartData.length > 0 && (
        <Card className="mt-6 p-5">
          <h2 className="text-base font-semibold text-[#343B38]">Delay Probability by Active Challan (%)</h2>
          <p className="mb-4 text-xs text-[#68736D]">Synthetic-model risk score based on pending qty, worker load, and history</p>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 16, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#DDE2DC" />
                <XAxis dataKey="challan" tick={{ fontSize: 11, fill: "#68736D" }} stroke="#DDE2DC" />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#68736D" }} stroke="#DDE2DC" />
                <Tooltip
                  contentStyle={{ backgroundColor: "#FFFFFF", borderColor: "#DDE2DC", borderRadius: "6px", fontSize: "12px" }}
                />
                <Bar dataKey="risk_pct" name="Delay Risk %" fill="#315B48" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      )}

      {/* Prediction Cards */}
      <div className="mt-6 grid gap-4 md:grid-cols-2">
        {data.predictions.map((p) => (
          <Card key={p.challan_id} className="p-5">
            <div className="flex items-start justify-between gap-3">
              <div>
                <Link to={`/app/challans/${p.challan_id}`} className="font-mono text-sm font-bold text-[#315B48] hover:underline">
                  {p.challan_number}
                </Link>
                <p className="text-sm font-semibold text-[#343B38]">{p.worker_name}</p>
                <p className="text-xs text-[#68736D]">
                  {p.process_type} • {p.pending_qty} {p.unit} pending
                </p>
              </div>
              <div className="text-right">
                <StatusBadge status={p.delay_risk_category === "high" ? "disputed" : p.delay_risk_category === "moderate" ? "under_review" : "accepted"} />
                <p className="mt-1 text-xs font-semibold text-[#343B38]">
                  {(p.delay_probability * 100).toFixed(0)}% risk
                </p>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3 text-xs">
              <div>
                <p className="text-[#68736D]">Expected Return</p>
                <p className="font-semibold text-[#343B38]">{p.expected_return_date}</p>
              </div>
              <div>
                <p className="text-[#68736D]">Predicted Completion</p>
                <p className="font-semibold text-[#315B48]">
                  {p.predicted_completion_date} (+{p.estimated_delay_days}d)
                </p>
              </div>
            </div>

            <div className="mt-3">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-[#68736D]">Contributing Factors</p>
              <ul className="mt-1 space-y-1 text-xs text-[#343B38]">
                {p.contributing_factors.map((f) => (
                  <li key={f} className="flex items-start gap-1.5">
                    {p.delay_risk_category === "low" ? (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#315B48]" />
                    ) : (
                      <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#6E5A28]" />
                    )}
                    <span>{f}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-3 rounded border border-[#C6D7CC] bg-[#EBF1ED]/70 p-2.5 text-xs text-[#315B48]">
              <Clock className="mr-1.5 inline h-3.5 w-3.5" />
              <strong>Recommended Action:</strong> {p.recommended_action}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
