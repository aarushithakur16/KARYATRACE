import React, { useEffect, useState } from "react";
import { CheckCircle2, Download, ShieldAlert, ShieldCheck } from "lucide-react";
import { Card, NeutralButton, PageHeader } from "../components/ui/DesignSystem";
import { api, downloadAuthorizedFile } from "../lib/api";

interface EvidenceItem {
  id: number;
  challan_id?: number;
  challan_number?: string;
  file_type: string;
  original_filename: string;
  file_size_bytes: number;
  sha256_checksum: string;
  uploaded_by_type: string;
  uploaded_by_name: string;
  caption?: string;
  created_at: string;
}

interface AuditEntry {
  id: number;
  sequence_number: number;
  event_type: string;
  entity_type: string;
  actor_type: string;
  actor_name: string;
  payload_json: string;
  prev_hash: string;
  event_hash: string;
  created_at: string;
}

interface VerifyResult {
  valid: boolean;
  total_entries: number;
  head_hash: string;
  disclaimer: string;
}

export function EvidenceAuditPage() {
  const [tab, setTab] = useState<"audit" | "evidence">("audit");
  const [evidence, setEvidence] = useState<EvidenceItem[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [verify, setVerify] = useState<VerifyResult | null>(null);

  const loadAll = async () => {
    const [ev, au] = await Promise.all([
      api.get<EvidenceItem[]>("/api/evidence"),
      api.get<AuditEntry[]>("/api/audit?limit=100"),
    ]);
    setEvidence(ev);
    setAudit(au);
  };

  useEffect(() => {
    loadAll();
  }, []);

  const runVerify = async () => {
    const res = await api.get<VerifyResult>("/api/audit/verify");
    setVerify(res);
  };

  return (
    <div>
      <PageHeader
        title="Evidence & Audit Trail"
        subtitle="Uploaded weighbridge/challan evidence and SHA-256 hash-chained event history."
        actions={
          <NeutralButton onClick={runVerify}>
            <ShieldCheck className="h-4 w-4 text-[#315B48]" /> Verify Hash Chain
          </NeutralButton>
        }
      />

      {verify && (
        <Card className={`mb-5 p-4 ${verify.valid ? "border-[#C6D7CC] bg-[#EBF1ED]" : "border-[#E0C7C2] bg-[#F5ECEA]"}`}>
          <div className="flex items-start gap-2.5">
            {verify.valid ? (
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-[#315B48]" />
            ) : (
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#7A3E36]" />
            )}
            <div className="text-xs">
              <p className="font-semibold text-[#343B38]">
                {verify.valid
                  ? `Hash chain verified intact across ${verify.total_entries} audit events.`
                  : "Hash chain verification detected broken links!"}
              </p>
              <p className="mt-1 font-mono text-[11px] text-[#68736D]">Head Hash: {verify.head_hash}</p>
              <p className="mt-1 text-[#68736D]">{verify.disclaimer}</p>
            </div>
          </div>
        </Card>
      )}

      <div className="mb-4 inline-flex rounded-md border border-[#DDE2DC] bg-white p-1">
        <button
          type="button"
          onClick={() => setTab("audit")}
          className={`rounded px-3.5 py-1.5 text-xs font-medium ${
            tab === "audit" ? "bg-[#E4EBE6] text-[#315B48]" : "text-[#68736D]"
          }`}
        >
          Audit Log ({audit.length})
        </button>
        <button
          type="button"
          onClick={() => setTab("evidence")}
          className={`rounded px-3.5 py-1.5 text-xs font-medium ${
            tab === "evidence" ? "bg-[#E4EBE6] text-[#315B48]" : "text-[#68736D]"
          }`}
        >
          Evidence Vault ({evidence.length})
        </button>
      </div>

      {tab === "audit" ? (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#DDE2DC] bg-[#F7F6F1] font-medium text-[#68736D]">
                <tr>
                  <th className="px-4 py-3">Seq</th>
                  <th className="px-4 py-3">Event</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Payload</th>
                  <th className="px-4 py-3">SHA-256 Chain</th>
                  <th className="px-4 py-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {audit.map((a) => (
                  <tr key={a.id} className="hover:bg-[#F7F6F1]/60">
                    <td className="px-4 py-3 font-mono font-semibold">#{a.sequence_number}</td>
                    <td className="px-4 py-3 capitalize font-medium text-[#343B38]">{a.event_type.replace(/_/g, " ")}</td>
                    <td className="px-4 py-3 text-[#68736D]">{a.actor_name} ({a.actor_type})</td>
                    <td className="px-4 py-3 max-w-xs truncate font-mono text-[11px] text-[#68736D]" title={a.payload_json}>
                      {a.payload_json}
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-[#315B48]">
                      <div>{a.event_hash.slice(0, 14)}...</div>
                      <div className="text-[10px] text-[#68736D]">prev: {a.prev_hash.slice(0, 10)}...</div>
                    </td>
                    <td className="px-4 py-3 text-[#68736D]">{new Date(a.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#DDE2DC] bg-[#F7F6F1] font-medium text-[#68736D]">
                <tr>
                  <th className="px-4 py-3">Filename</th>
                  <th className="px-4 py-3">Challan</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Uploaded By</th>
                  <th className="px-4 py-3">SHA-256 Checksum</th>
                  <th className="px-4 py-3 text-right">Download</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {evidence.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-sm text-[#68736D]">No evidence files uploaded yet.</td>
                  </tr>
                ) : (
                  evidence.map((ev) => (
                    <tr key={ev.id}>
                      <td className="px-4 py-3 font-medium text-[#343B38]">{ev.original_filename}</td>
                      <td className="px-4 py-3 font-mono text-[#315B48]">{ev.challan_number || "—"}</td>
                      <td className="px-4 py-3 capitalize text-[#68736D]">{ev.file_type.replace(/_/g, " ")}</td>
                      <td className="px-4 py-3">{ev.uploaded_by_name}</td>
                      <td className="px-4 py-3 font-mono text-[11px] text-[#68736D]">{ev.sha256_checksum.slice(0, 16)}...</td>
                      <td className="px-4 py-3 text-right">
                        <NeutralButton
                          onClick={() => downloadAuthorizedFile(`/api/evidence/${ev.id}/download`, ev.original_filename)}
                          className="px-2.5 py-1 text-xs"
                        >
                          <Download className="h-3.5 w-3.5" /> Download
                        </NeutralButton>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
