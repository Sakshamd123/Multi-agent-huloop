"use client";

import { useEffect, useState } from "react";
import { supabase } from "../lib/supabase";

type ChangeEvent = {
  id: number;
  table_name: string;
  op: string;
  status: string;
  created_at: string;
  impact_reports: { summary_text: string; affected_services: any[] }[];
  decisions: { decision: string; decided_at: string }[];
  pr_status: { pr_number: number | null; repo: string | null }[];
};

const STATUS_COLOR: Record<string, string> = {
  pending: "#9ca3af",
  queued: "#9ca3af",
  analyzing: "#f59e0b",
  awaiting_decision: "#3b82f6",
  accepted: "#22c55e",
  rejected: "#ef4444",
  merged: "#16a34a",
  reverted: "#dc2626",
};

export default function Home() {
  const [events, setEvents] = useState<ChangeEvent[]>([]);

  const load = async () => {
    const { data } = await supabase
      .from("change_events")
      .select("*, impact_reports(*), decisions(*), pr_status(*)")
      .order("created_at", { ascending: false })
      .limit(50);
    if (data) setEvents(data as ChangeEvent[]);
  };

  useEffect(() => {
    load();
    const interval = setInterval(load, 10000);
    return () => clearInterval(interval);
  }, []);

  return (
    <main style={{ maxWidth: 900, margin: "0 auto", padding: "2rem", fontFamily: "system-ui" }}>
      <h1>DML Change Impact Timeline</h1>
      <p style={{ color: "#6b7280" }}>
        Live feed of database changes analyzed and routed through the multi-agent
        approval pipeline.
      </p>

      {events.map((e) => {
        const report = e.impact_reports?.[0];
        const decision = e.decisions?.[0];
        const pr = e.pr_status?.[0];

        return (
          <div
            key={e.id}
            style={{
              border: "1px solid #e5e7eb",
              borderRadius: 8,
              padding: "1rem",
              marginBottom: "1rem",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <b>
                {e.op} on {e.table_name}
              </b>
              <span
                style={{
                  background: STATUS_COLOR[e.status] ?? "#9ca3af",
                  color: "white",
                  borderRadius: 4,
                  padding: "2px 8px",
                  fontSize: 12,
                }}
              >
                {e.status}
              </span>
            </div>
            <div style={{ fontSize: 12, color: "#6b7280" }}>{e.created_at}</div>

            {report && <p style={{ marginTop: 8 }}>{report.summary_text}</p>}

            {report?.affected_services?.length > 0 && (
              <ul style={{ fontSize: 13 }}>
                {report.affected_services.map((s: any, i: number) => (
                  <li key={i}>
                    {s.service} — {s.function} ({s.file}:{s.line})
                  </li>
                ))}
              </ul>
            )}

            {decision && (
              <div style={{ fontSize: 13 }}>
                Decision: <b>{decision.decision}</b> at {decision.decided_at}
              </div>
            )}

            {pr?.pr_number && (
              <div style={{ fontSize: 13 }}>
                PR: {pr.repo}#{pr.pr_number}
              </div>
            )}
          </div>
        );
      })}
    </main>
  );
}
