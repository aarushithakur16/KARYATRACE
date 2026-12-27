import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, Search, X } from "lucide-react";
import { api } from "../lib/api";

interface SearchResults {
  query: string;
  challans: { id: number; challan_number: string; worker_name: string; status: string; url: string }[];
  workers: { id: number; name: string; city?: string; url: string }[];
  materials: { id: number; code: string; name: string; url: string }[];
  batches: { id: number; batch_number: string; material_name: string; url: string }[];
  disputes: { id: number; code: string; summary: string; status: string; url: string }[];
}

interface NotificationItem {
  id: string;
  type: string;
  severity: string;
  title: string;
  message: string;
  url: string;
  timestamp: string;
}

export function TopUtilityBar() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResults | null>(null);
  const [showSearch, setShowSearch] = useState(false);

  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [showNotifs, setShowNotifs] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api
      .get<{ count: number; notifications: NotificationItem[] }>("/api/notifications")
      .then((res) => setNotifications(res.notifications))
      .catch(() => {});
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      setResults(null);
      return;
    }
    const timer = setTimeout(() => {
      api
        .get<SearchResults>(`/api/search?q=${encodeURIComponent(trimmed)}`)
        .then((res) => {
          setResults(res);
          setShowSearch(true);
        })
        .catch(() => {});
    }, 220);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    const onClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setShowSearch(false);
        setShowNotifs(false);
      }
    };
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, []);

  const totalMatches = results
    ? results.challans.length +
      results.workers.length +
      results.materials.length +
      results.batches.length +
      results.disputes.length
    : 0;

  return (
    <div
      ref={containerRef}
      className="no-print mb-6 flex items-center justify-between gap-4 border-b border-[#DDE2DC] pb-4"
    >
      {/* Global Search */}
      <div className="relative flex-1 max-w-md">
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#68736D]" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => results && setShowSearch(true)}
          placeholder="Search challans, workers, materials, batches, or DSP ID..."
          className="w-full rounded-md border border-[#DDE2DC] bg-white py-2 pl-9 pr-8 text-xs text-[#343B38] placeholder-[#68736D]/70 focus:border-[#315B48] focus:outline-none"
        />
        {query && (
          <button
            type="button"
            onClick={() => {
              setQuery("");
              setResults(null);
              setShowSearch(false);
            }}
            className="absolute right-2.5 top-2.5 text-[#68736D] hover:text-[#343B38]"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}

        {showSearch && results && (
          <div className="absolute left-0 right-0 top-10 z-40 max-h-80 overflow-y-auto rounded-md border border-[#DDE2DC] bg-white p-3 shadow-md">
            {totalMatches === 0 ? (
              <p className="py-3 text-center text-xs text-[#68736D]">No matches for "{results.query}"</p>
            ) : (
              <div className="space-y-3 text-xs">
                {results.challans.length > 0 && (
                  <div>
                    <p className="mb-1 text-[10px] font-semibold uppercase text-[#68736D]">Challans</p>
                    {results.challans.map((c) => (
                      <Link
                        key={`c-${c.id}`}
                        to={c.url}
                        onClick={() => setShowSearch(false)}
                        className="flex items-center justify-between rounded px-2 py-1.5 hover:bg-[#F7F6F1]"
                      >
                        <span className="font-mono font-semibold text-[#315B48]">{c.challan_number}</span>
                        <span className="text-[#68736D]">{c.worker_name}</span>
                      </Link>
                    ))}
                  </div>
                )}
                {results.workers.length > 0 && (
                  <div>
                    <p className="mb-1 text-[10px] font-semibold uppercase text-[#68736D]">Job Workers</p>
                    {results.workers.map((w) => (
                      <Link
                        key={`w-${w.id}`}
                        to={w.url}
                        onClick={() => setShowSearch(false)}
                        className="flex items-center justify-between rounded px-2 py-1.5 hover:bg-[#F7F6F1]"
                      >
                        <span className="font-medium text-[#343B38]">{w.name}</span>
                        <span className="text-[#68736D]">{w.city}</span>
                      </Link>
                    ))}
                  </div>
                )}
                {results.materials.length > 0 && (
                  <div>
                    <p className="mb-1 text-[10px] font-semibold uppercase text-[#68736D]">Materials</p>
                    {results.materials.map((m) => (
                      <Link
                        key={`m-${m.id}`}
                        to={m.url}
                        onClick={() => setShowSearch(false)}
                        className="flex items-center justify-between rounded px-2 py-1.5 hover:bg-[#F7F6F1]"
                      >
                        <span className="font-medium text-[#343B38]">{m.name}</span>
                        <span className="font-mono text-[#68736D]">{m.code}</span>
                      </Link>
                    ))}
                  </div>
                )}
                {results.batches.length > 0 && (
                  <div>
                    <p className="mb-1 text-[10px] font-semibold uppercase text-[#68736D]">Batches</p>
                    {results.batches.map((b) => (
                      <Link
                        key={`b-${b.id}`}
                        to={b.url}
                        onClick={() => setShowSearch(false)}
                        className="flex items-center justify-between rounded px-2 py-1.5 hover:bg-[#F7F6F1]"
                      >
                        <span className="font-mono font-semibold text-[#315B48]">{b.batch_number}</span>
                        <span className="text-[#68736D]">{b.material_name}</span>
                      </Link>
                    ))}
                  </div>
                )}
                {results.disputes.length > 0 && (
                  <div>
                    <p className="mb-1 text-[10px] font-semibold uppercase text-[#68736D]">Disputes</p>
                    {results.disputes.map((d) => (
                      <Link
                        key={`d-${d.id}`}
                        to={d.url}
                        onClick={() => setShowSearch(false)}
                        className="block rounded px-2 py-1.5 hover:bg-[#F7F6F1]"
                      >
                        <span className="font-mono font-semibold text-[#7A3E36]">{d.code}</span>
                        <span className="ml-2 text-[#343B38]">{d.summary}</span>
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Notifications Bell */}
      <div className="relative">
        <button
          type="button"
          onClick={() => setShowNotifs((v) => !v)}
          className="relative inline-flex items-center gap-1.5 rounded-md border border-[#DDE2DC] bg-white px-3 py-2 text-xs font-medium text-[#343B38] hover:bg-[#F7F6F1]"
        >
          <Bell className="h-4 w-4 text-[#315B48]" />
          <span className="hidden sm:inline">Alerts</span>
          {notifications.length > 0 && (
            <span className="rounded-full bg-[#315B48] px-1.5 py-0.5 text-[10px] font-semibold text-white">
              {notifications.length}
            </span>
          )}
        </button>

        {showNotifs && (
          <div className="absolute right-0 top-11 z-40 w-80 max-h-96 overflow-y-auto rounded-md border border-[#DDE2DC] bg-white p-3 shadow-md">
            <div className="mb-2 flex items-center justify-between border-b border-[#DDE2DC] pb-2">
              <span className="text-xs font-semibold text-[#343B38]">Operational Notifications</span>
              <button type="button" onClick={() => setShowNotifs(false)}>
                <X className="h-3.5 w-3.5 text-[#68736D]" />
              </button>
            </div>
            {notifications.length === 0 ? (
              <p className="py-4 text-center text-xs text-[#68736D]">No active alerts.</p>
            ) : (
              <div className="divide-y divide-[#DDE2DC]">
                {notifications.map((n) => (
                  <Link
                    key={n.id}
                    to={n.url}
                    onClick={() => setShowNotifs(false)}
                    className="block py-2.5 hover:bg-[#F7F6F1] px-1.5 rounded"
                  >
                    <p className="text-xs font-semibold text-[#343B38]">{n.title}</p>
                    <p className="mt-0.5 text-[11px] text-[#68736D]">{n.message}</p>
                  </Link>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
