import React, { useEffect, useState } from "react";
import { Download, FileSearch, ShieldAlert } from "lucide-react";
import { Card, PageHeader, PrimaryButton, StatusBadge } from "../components/ui/DesignSystem";
import { api, downloadAuthorizedFile } from "../lib/api";

interface DisputeListItem {
  id: number;
  challan_number?: string;
  worker_name?: string;
  dispute_type: string;
  severity: string;
  status: string;
  summary: string;
}

interface ExplanationData {
  dispute_id: number;
  challan_id: number;
  challan_number: string;
  dispute_type: string;
  severity: string;
  status: string;
  engine_used: string;
  root_cause_stage: string;
  explanation_summary: string;
  possible_causes: string[];
  missing_evidence: string[];
  principal_record: {
    dispatched_qty: number;
    unit: string;
    dispatch_date: string;
    expected_return_date: string;
    expected_loss_pct?: number;
  };
  worker_record: {
    worker_name: string;
    confirmed_at?: string;
    confirmed_by?: string;
    worker_received_qty?: number;
    mismatch_reason?: string;
    returned_good: number;
    returned_rework: number;
    returned_scrap: number;
    reported_process_loss: number;
    pending: number;
  };
  reconciliation_totals: {
    dispatched: number;
    good: number;
    rework: number;
    scrap: number;
    process_loss: number;
    pending: number;
    variance: number;
  };
  evidence_files: { id: number; filename: string; file_type: string; uploaded_by: string }[];
  genealogy_links_count: number;
  governance_note: string;
}

export function IntelligentDisputesPage() {
  const [disputes, setDisputes] = useState<DisputeListItem[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [explanation, setExplanation] = useState<ExplanationData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<DisputeListItem[]>("/api/disputes")
      .then((list) => {
        setDisputes(list);
        if (list.length > 0) setSelectedId(list[0].id);
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    api.get<ExplanationData>(`/api/ai/disputes/${selectedId}/explain`).then(setExplanation);
  }, [selectedId]);

  if (loading) {
    return <div className="py-12 text-center text-sm text-[#68736D]">Loading intelligent dispute analysis...</div>;
  }

  return (
    <div>
      <PageHeader
        title="Explainable Intelligent Dispute Resolution"
        subtitle="Side-by-side record comparison, divergence stage isolation, and evidence gap analysis."
        actions={
          explanation && (
            <PrimaryButton
              onClick={() =>
                downloadAuthorizedFile(
                  `/api/ai/disputes/${explanation.dispute_id}/report`,
                  `dispute-${explanation.dispute_id}-report.pdf`
                )
              }
            >
              <Download className="h-4 w-4" /> Download Dispute Report (PDF)
            </PrimaryButton>
          )
        }
      />

      {disputes.length === 0 ? (
        <Card className="p-8 text-center text-sm text-[#68736D]">
          No disputes recorded. All challans are currently within configured tolerances.
        </Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Dispute Selector */}
          <Card className="p-4 lg:col-span-4">
            <h2 className="mb-3 text-sm font-semibold text-[#343B38]">Select Dispute to Analyze</h2>
            <div className="space-y-2">
              {disputes.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => setSelectedId(d.id)}
                  className={`w-full rounded-md border p-3 text-left transition-colors ${
                    selectedId === d.id
                      ? "border-[#315B48] bg-[#EBF1ED]"
                      : "border-[#DDE2DC] bg-white hover:bg-[#F7F6F1]"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-[#315B48]">{d.challan_number}</span>
                    <StatusBadge status={d.severity} />
                  </div>
                  <p className="mt-1 text-xs font-medium text-[#343B38]">{d.worker_name}</p>
                  <p className="mt-0.5 line-clamp-2 text-[11px] text-[#68736D]">{d.summary}</p>
                </button>
              ))}
            </div>
          </Card>

          {/* Explanation Panel */}
          <div className="space-y-5 lg:col-span-8">
            {explanation && (
              <>
                <Card className="p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">
                        {explanation.root_cause_stage}
                      </p>
                      <h2 className="mt-1 font-display text-lg font-bold text-[#343B38]">
                        {explanation.challan_number} — {explanation.dispute_type.replace(/_/g, " ")}
                      </h2>
                    </div>
                    <span className="rounded border border-[#DDE2DC] bg-[#F7F6F1] px-2.5 py-1 text-xs font-medium text-[#68736D]">
                      Engine: {explanation.engine_used === "llm_assisted" ? "LLM Assisted" : "Deterministic Rule Engine"}
                    </span>
                  </div>
                  <p className="mt-3 rounded-md border border-[#DDE2DC] bg-[#F7F6F1] p-3.5 text-sm leading-relaxed text-[#343B38]">
                    {explanation.explanation_summary}
                  </p>
                  <p className="mt-2 text-[11px] text-[#68736D]">{explanation.governance_note}</p>
                </Card>

                {/* Side-by-Side Principal vs Worker */}
                <div className="grid gap-4 sm:grid-cols-2">
                  <Card className="p-5">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#315B48]">
                      Principal Dispatch Record
                    </h3>
                    <div className="mt-3 space-y-2 text-xs">
                      <div className="flex justify-between">
                        <span className="text-[#68736D]">Dispatched Qty</span>
                        <span className="font-semibold text-[#343B38]">
                          {explanation.principal_record.dispatched_qty} {explanation.principal_record.unit}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#68736D]">Dispatch Date</span>
                        <span>{explanation.principal_record.dispatch_date}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#68736D]">Expected Return</span>
                        <span>{explanation.principal_record.expected_return_date}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#68736D]">Expected Loss %</span>
                        <span>{explanation.principal_record.expected_loss_pct ?? "—"}%</span>
                      </div>
                    </div>
                  </Card>

                  <Card className="p-5">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#6E5A28]">
                      Job Worker Record
                    </h3>
                    <div className="mt-3 space-y-2 text-xs">
                      <div className="flex justify-between">
                        <span className="text-[#68736D]">Confirmed Receipt</span>
                        <span className="font-semibold text-[#343B38]">
                          {explanation.worker_record.worker_received_qty ?? "Not confirmed"} {explanation.principal_record.unit}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#68736D]">Returned Good</span>
                        <span>{explanation.worker_record.returned_good} {explanation.principal_record.unit}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#68736D]">Scrap + Process Loss</span>
                        <span>
                          {explanation.worker_record.returned_scrap + explanation.worker_record.reported_process_loss}{" "}
                          {explanation.principal_record.unit}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-[#68736D]">Pending</span>
                        <span className="font-semibold text-[#315B48]">
                          {explanation.worker_record.pending} {explanation.principal_record.unit}
                        </span>
                      </div>
                    </div>
                  </Card>
                </div>

                {/* Causes & Missing Evidence */}
                <div className="grid gap-4 sm:grid-cols-2">
                  <Card className="p-5">
                    <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase text-[#343B38]">
                      <FileSearch className="h-4 w-4 text-[#315B48]" /> Suggested Root Causes
                    </div>
                    <ul className="space-y-2 text-xs text-[#343B38]">
                      {explanation.possible_causes.map((c) => (
                        <li key={c} className="rounded bg-[#F7F6F1] p-2.5">{c}</li>
                      ))}
                    </ul>
                  </Card>

                  <Card className="p-5">
                    <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase text-[#6E5A28]">
                      <ShieldAlert className="h-4 w-4 text-[#6E5A28]" /> Evidence Gaps & Context
                    </div>
                    {explanation.missing_evidence.length === 0 ? (
                      <p className="text-xs text-[#315B48]">Supporting gate & return evidence files are present.</p>
                    ) : (
                      <ul className="space-y-2 text-xs text-[#6E5A28]">
                        {explanation.missing_evidence.map((m) => (
                          <li key={m} className="rounded border border-[#DFD7BC] bg-[#F3EFE2]/60 p-2.5">{m}</li>
                        ))}
                      </ul>
                    )}
                    <p className="mt-3 text-[11px] text-[#68736D]">
                      Evidence files attached: {explanation.evidence_files.length} • Genealogy links: {explanation.genealogy_links_count}
                    </p>
                  </Card>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
