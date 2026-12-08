import { FormEvent, useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { getJson, type Finding, type Report } from "../api";
import { BandReport } from "./BandReport";

export function ReportPage() {
  const { propertyId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const intent = params.get("intent") === "rent" ? "rent" : "buy";
  const use = params.get("use") === "house" ? "house" : "condo";
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<Finding | null>(null);
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  const [question, setQuestion] = useState("What renovation work should I ask about?");
  const [answer, setAnswer] = useState<{
    answer: string;
    citations: { citation_id: string; finding_id: string; label: string; url: string | null }[];
    abstained: boolean;
    limitations: string[];
  } | null>(null);
  const [asking, setAsking] = useState(false);

  useEffect(() => {
    let cancel = false;
    setReport(null);
    setError("");
    setOpen(null);
    getJson<Report>(`/api/v1/properties/${propertyId}/report?intent=${intent}&use=${use}`)
      .then((body) => {
        if (!cancel) setReport(body);
      })
      .catch((exc: Error) => {
        if (!cancel) setError(exc.message);
      });
    return () => {
      cancel = true;
    };
  }, [propertyId, intent, use]);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setOpen(null);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  async function onAsk(event: FormEvent) {
    event.preventDefault();
    setAsking(true);
    try {
      const body = await fetch(`/api/v1/properties/${propertyId}/ask?intent=${intent}&use=${use}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const payload = await body.json();
      if (!body.ok) throw new Error(payload.detail || "Ask failed.");
      setAnswer(payload);
    } catch (exc) {
      setAnswer({
        answer: exc instanceof Error ? exc.message : "Ask failed.",
        citations: [],
        abstained: true,
        limitations: [],
      });
    } finally {
      setAsking(false);
    }
  }

  function copyChecklist() {
    if (!report) return;
    const text = report.checklist
      .map((item) => `${item.kind === "general" ? "General" : "From a record"}: ${item.text}`)
      .join("\n");
    void navigator.clipboard.writeText(text);
  }

  if (error) {
    return (
      <main className="page">
        <p className="error">{error}</p>
        <Link to="/">Back to the map</Link>
      </main>
    );
  }
  if (!report) {
    return (
      <main className="page loading">
        <p className="kicker">Checking official records</p>
        <h1>Pulling the folio, the map, and the permit file.</h1>
        <p className="lede">This reads the county and city services. It can take a few seconds. Nothing on this page is a score.</p>
        <p><Link to="/">Back to the map</Link></p>
      </main>
    );
  }

  return (
    <>
      <BandReport
        report={report}
        intent={intent}
        use={use}
        onIntent={(next) => setParams({ intent: next, use })}
        question={question}
        setQuestion={setQuestion}
        onAsk={onAsk}
        asking={asking}
        answer={answer}
        onCitation={(findingId) => setOpen(report.findings.find((finding) => finding.id === findingId) || null)}
        checked={checked}
        toggle={(id) => setChecked((current) => ({ ...current, [id]: !current[id] }))}
        onCopy={copyChecklist}
      />
      {open ? (
        <div className="drawer-back no-print" onClick={() => setOpen(null)}>
          <aside className="drawer" role="dialog" aria-label="Evidence" onClick={(event) => event.stopPropagation()}>
            <button type="button" className="ghost" onClick={() => setOpen(null)}>Close</button>
            <p className="theme">{open.source_name}</p>
            <h2>{open.title}</h2>
            <p>{open.what}</p>
            <p>{open.why}</p>
            <dl>
              <dt>Record</dt>
              <dd>{open.source_record_id || "Not published"}</dd>
              <dt>Event date</dt>
              <dd>{open.event_date || "Unknown"}</dd>
              <dt>Retrieved</dt>
              <dd>{open.retrieved_at || report.retrieved_at || "Unknown"}</dd>
              <dt>Attribution</dt>
              <dd>{open.attribution}</dd>
              {Object.entries(open.fields).map(([key, value]) => (
                <span key={key} style={{ display: "contents" }}>
                  <dt>{key}</dt>
                  <dd>{value == null ? "—" : String(value)}</dd>
                </span>
              ))}
            </dl>
            {open.caveat ? <p className="limit">{open.caveat}</p> : null}
            {open.source_url ? <p><a href={open.source_url} target="_blank" rel="noreferrer">Open the source record</a></p> : null}
          </aside>
        </div>
      ) : null}
    </>
  );
}
