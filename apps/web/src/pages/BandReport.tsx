import { FormEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import type { Report, Topic } from "../api";
import { MapPane } from "../components/MapPane";

const SUGGESTED = [
  "What renovation work should I ask about?",
  "What flood information is available here?",
  "What was not checked?",
];

type Props = {
  report: Report;
  intent: "buy" | "rent";
  use: "house" | "condo";
  onIntent: (intent: "buy" | "rent") => void;
  question: string;
  setQuestion: (value: string) => void;
  onAsk: (event: FormEvent) => void;
  asking: boolean;
  answer: { answer: string; citations: { citation_id: string; finding_id: string; label: string }[]; limitations: string[] } | null;
  onCitation: (findingId: string) => void;
  checked: Record<string, boolean>;
  toggle: (id: string) => void;
  onCopy: () => void;
};

function groupOf(id: string) {
  if (id.includes("permit") || id.includes("parent")) return "Renovations";
  if (id.includes("flood")) return "Flood";
  if (id.includes("reserve") || id.includes("estoppel") || id.includes("rent-condo")) return "Association";
  if (id.includes("enforcement") || id.includes("other-city")) return "Legal and permits";
  return "Property";
}

export function BandReport({
  report,
  intent,
  use,
  onIntent,
  question,
  setQuestion,
  onAsk,
  asking,
  answer,
  onCitation,
  checked,
  toggle,
  onCopy,
}: Props) {
  const property = report.property;
  const topics = report.topics || [];
  const official = report.official_use || report.property.official_use;
  const overview = report.overview || topics.slice(0, 3).map((topic) => topic.summary);
  const fact = report.mode === "illustrative" && !topics.some((topic) => topic.id === "renovations")
    ? "Synthetic example"
    : shortFact(topics, official);
  const [height, setHeight] = useState(() => Number(sessionStorage.getItem("bys-map-h")) || 380);
  const drag = useRef<{ y: number; h: number } | null>(null);

  useEffect(() => {
    sessionStorage.setItem("bys-map-h", String(height));
  }, [height]);

  function onPointerDown(event: React.PointerEvent) {
    drag.current = { y: event.clientY, h: height };
    (event.target as HTMLElement).setPointerCapture(event.pointerId);
  }

  function onPointerMove(event: React.PointerEvent) {
    if (!drag.current) return;
    const next = Math.min(window.innerHeight * 0.7, Math.max(220, drag.current.h + event.clientY - drag.current.y));
    setHeight(next);
  }

  function onKey(event: React.KeyboardEvent) {
    if (event.key === "ArrowUp") setHeight((value) => Math.max(220, value - 24));
    if (event.key === "ArrowDown") setHeight((value) => Math.min(window.innerHeight * 0.7, value + 24));
  }

  const placeNote =
    property.geometry_kind === "parent_parcel"
      ? "The gold line is the parent parcel, not the unit."
      : property.geometry_kind === "parcel"
        ? "The gold line is this parcel."
        : "No surveyed outline was published.";

  return (
    <main className="band-page">
      {report.mode === "illustrative" ? (
        <p className="demo-banner">
          Illustrative demo: Some records and findings are fictional examples. They do not describe a real property.
        </p>
      ) : null}
      {property.lon != null && property.lat != null ? (
        <div className="band-map" style={{ height }}>
          <MapPane lon={property.lon} lat={property.lat} geometry={property.geometry} geometryKind={property.geometry_kind} />
          <Link to="/" className="back-map">Back to the map</Link>
          <p className="record-cap">{placeNote} Esri, Maxar</p>
        </div>
      ) : (
        <p className="band-empty">
          No aerial photo was published for this record.{" "}
          <Link to="/" className="back-map back-map-inline">Back to the map</Link>
        </p>
      )}
      <div
        className="band-handle"
        role="separator"
        aria-orientation="horizontal"
        aria-label="Resize the map"
        tabIndex={0}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={() => {
          drag.current = null;
        }}
        onKeyDown={onKey}
      >
        <span>Drag to resize the map</span>
        <button type="button" onClick={() => setHeight(380)}>Reset</button>
      </div>

      <div className="band-body">
        <div className="band-head">
          <div>
            <div className="record-top">
              <Link to="/" className="mark">Back to the map</Link>
              <Link to="/sources">Sources</Link>
              <Link to="/engineering">Records log</Link>
            </div>
            <h1>{display(property.address)}</h1>
            <p className="where">
              {property.municipality ? display(property.municipality) : "Municipality unresolved"}{" "}
              {official === "house" ? "house" : "condominium unit"}
            </p>
          </div>
          <p className="band-fact">{fact}</p>
          <div className="seg" role="group" aria-label="Buy or rent">
            <button type="button" aria-pressed={intent === "buy"} onClick={() => onIntent("buy")}>Buy</button>
            <button type="button" aria-pressed={intent === "rent"} onClick={() => onIntent("rent")}>Rent</button>
          </div>
        </div>
        <ul className="know">
          {overview.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
        <p className="muted">Ask about the public records available for this property. This is not a document search.</p>
        <form className="ask-row" onSubmit={onAsk}>
          <input aria-label="Question" value={question} onChange={(event) => setQuestion(event.target.value)} />
          <button type="submit" disabled={asking}>{asking ? "Checking" : "Ask"}</button>
        </form>
        <div className="chips">
          {SUGGESTED.map((item) => (
            <button key={item} type="button" onClick={() => setQuestion(item)}>{item}</button>
          ))}
        </div>
        {answer ? (
          <div className="ask-answer">
            <p>{answer.answer}</p>
            {answer.citations.map((citation) => (
              <button key={citation.citation_id} type="button" onClick={() => onCitation(citation.finding_id)}>
                {citation.label}
              </button>
            ))}
            {answer.limitations.map((item) => (
              <p className="muted" key={item}>{item}</p>
            ))}
          </div>
        ) : null}

        <h2>Explore the records</h2>
        {topics.map((topic) => (
          <TopicBlock key={topic.id} topic={topic} />
        ))}

        <details className="topic">
          <summary>Questions to take with you <small>Checklist</small></summary>
          {(report.checklist || []).map((item) => (
            <label className="check" key={item.id}>
              <input type="checkbox" checked={Boolean(checked[item.id])} onChange={() => toggle(item.id)} />
              <span>
                <span className="kind">{item.kind === "general" ? "General guidance" : "From a record"} · {groupOf(item.id)}</span>
                <br />
                {item.text}
              </span>
            </label>
          ))}
          <div className="row-actions no-print">
            <button type="button" className="ghost" onClick={onCopy}>Copy</button>
            <button type="button" className="ghost" onClick={() => window.print()}>Print</button>
          </div>
        </details>
        <p className="muted">Use is {use}. This report is research support, not a safety score or a legal opinion.</p>
        {property.limitations ? <p className="limit">{property.limitations}</p> : null}
        {report.refresh_error ? <p className="error">Live refresh failed. Showing the last stored report. {report.refresh_error}</p> : null}
      </div>
    </main>
  );
}

function TopicBlock({ topic }: { topic: Topic }) {
  const [openSource, setOpenSource] = useState<string | null>(null);
  return (
    <details className="topic">
      <summary>
        {topic.name}
        <small>{topic.status_label}</small>
      </summary>
      <p className="topic-q">{topic.question}</p>
      <p>{topic.summary}</p>
      {topic.sources.map((source) => (
        <div key={source.source_id}>
          <button
            type="button"
            className="source-line"
            aria-expanded={openSource === source.source_id}
            onClick={() => setOpenSource(openSource === source.source_id ? null : source.source_id)}
          >
            <b>{source.explain.split(".")[0] || source.source_id}</b>
            <span>{source.status_label}{source.record_count != null ? ` · ${source.record_count}` : ""}</span>
          </button>
          {openSource === source.source_id ? (
            <p className="muted">{source.explain} {source.detail}</p>
          ) : null}
        </div>
      ))}
      {topic.not_integrated.length ? (
        <p className="muted">Not yet included: {topic.not_integrated.join(", ")}.</p>
      ) : null}
      {topic.questions.map((item) => (
        <p key={item} className="muted">Ask: {item}</p>
      ))}
      {topic.evidence.slice(0, 4).map((item) => (
        <p key={item.id} className="evidence-line">
          {item.synthetic ? "Synthetic example. " : ""}
          {item.source_record_id ? `${item.source_record_id}. ` : ""}
          {item.what}
          {item.source_url ? (
            <>
              {" "}
              <a href={item.source_url} target="_blank" rel="noreferrer">Open the source</a>
            </>
          ) : null}
        </p>
      ))}
      {topic.evidence.length > 4 ? (
        <p className="muted">{topic.evidence.length - 4} more records are in this category. They are not all printed here.</p>
      ) : null}
    </details>
  );
}

function shortFact(topics: Topic[], official: string) {
  const place = official === "house" ? "house" : "unit";
  const reno = topics.find((topic) => topic.id === "renovations");
  if (!reno) return "Records not loaded";
  if (reno.status === "not_applicable") return "Miami permits not searched";
  const lead = reno.evidence[0];
  const status = String(lead?.fields?.PermitStatus || "");
  const scope = String(lead?.fields?.ScopeOfWork || lead?.title || "");
  if (/remodel/i.test(scope)) return "Remodel on record";
  if (status) return `Permit ${status.toLowerCase()} on this ${place}`;
  if (reno.finding_count === 0) return "No permit published";
  return "Permit on record";
}

function display(value: string | null) {
  if (!value) return "Address not published";
  return value.toLowerCase().replace(/\b([a-z])/g, (letter) => letter.toUpperCase());
}
