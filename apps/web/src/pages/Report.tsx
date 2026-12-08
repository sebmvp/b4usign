import { FormEvent, useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { getJson, type Finding, type Report } from "../api";
import { MapPane } from "../components/MapPane";
import { buildImplications } from "../implications";

const SUGGESTED = [
  "What does the permit history suggest I should ask about?",
  "What does the flood designation mean?",
  "Which public records are available for this property?",
  "Does this condo have enough money in reserves?",
];

function displayAddress(value: string | null) {
  if (!value) return "Address not published";
  return value.toLowerCase().replace(/\b([a-z])/g, (letter) => letter.toUpperCase());
}

export function ReportPage() {
  const { propertyId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const intent = params.get("intent") === "rent" ? "rent" : "buy";
  const use = params.get("use") === "house" ? "house" : "condo";
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  const [open, setOpen] = useState<Finding | null>(null);
  const [checked, setChecked] = useState<Record<string, boolean>>({});
  const [question, setQuestion] = useState(SUGGESTED[0]);
  const [answer, setAnswer] = useState<{ answer: string; citations: { citation_id: string; finding_id: string; label: string; url: string | null }[]; abstained: boolean; limitations: string[] } | null>(null);
  const [asking, setAsking] = useState(false);
  const [picked, setPicked] = useState("");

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

  const choices = useMemo(() => (report ? buildImplications(report) : []), [report]);
  const selected = choices.find((item) => item.id === picked) || choices[0];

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
        <Link to="/">Back to search</Link>
      </main>
    );
  }
  if (!report) {
    return (
      <main className="page loading">
        <p className="kicker">Checking official records</p>
        <h1>Pulling the folio, the map, and the permit file.</h1>
        <p className="lede">This reads the county and city services. It can take a few seconds. Nothing on this page is a score.</p>
      </main>
    );
  }

  const property = report.property;
  const where = [
    property.municipality ? displayAddress(property.municipality) : "Municipality unresolved",
    report.official_use === "house" ? "house" : "condominium unit",
  ].join(" ");
  const placeNote =
    property.geometry_kind === "parent_parcel"
      ? "The gold line is the parent parcel, not the unit."
      : property.geometry_kind === "parcel"
        ? "The gold line is this parcel."
        : "The dot is a point. It is not a surveyed outline.";

  return (
    <main className="record-page">
      <div className="record-grid">
        <section className="record-body">
          <div className="record-top">
            <Link to="/" className="mark">Before You Sign</Link>
            <div className="seg" role="group" aria-label="Buy or rent">
              <button type="button" aria-pressed={intent === "buy"} onClick={() => setParams({ intent: "buy", use })}>Buy</button>
              <button type="button" aria-pressed={intent === "rent"} onClick={() => setParams({ intent: "rent", use })}>Rent</button>
            </div>
          </div>
          <div className="record-head">
            <h1>{displayAddress(property.address)}</h1>
            {selected ? <p className="record-fact">{selected.name}</p> : null}
          </div>
          <p className="where">{where}</p>
          {selected ? (
            <>
              <p className="record-say">{selected.meaning}</p>
              <p className="record-why">{selected.why}</p>
              <table className="record-table">
                <tbody>
                  {selected.rows.map((row) => (
                    <tr key={row.label}>
                      <th>{row.label}</th>
                      <td>{row.value}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {selected.lines ? (
                <ul className="record-lines">
                  {selected.lines.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
              ) : null}
              <p className="record-source">
                {selected.sourceName}
                {selected.sourceUrl ? (
                  <>
                    {" · "}
                    <a href={selected.sourceUrl} target="_blank" rel="noreferrer">Open the source</a>
                  </>
                ) : null}
              </p>
            </>
          ) : (
            <p className="record-say">No checked record is on this folio yet.</p>
          )}
          <div className="impls" role="group" aria-label="What the records imply">
            {choices.map((item) => (
              <button
                key={item.id}
                type="button"
                aria-pressed={item.id === selected?.id}
                onClick={() => setPicked(item.id)}
              >
                {item.name}
              </button>
            ))}
          </div>
        </section>
        <aside className="record-photo">
          {property.lon != null && property.lat != null ? (
            <MapPane
              lon={property.lon}
              lat={property.lat}
              geometry={property.geometry}
              geometryKind={property.geometry_kind}
            />
          ) : (
            <p className="map-missing">No coordinates were published for this folio.</p>
          )}
          <p className="record-cap">{placeNote} Esri, Maxar</p>
        </aside>
      </div>

      {property.limitations ? <p className="limit page-pad">{property.limitations}</p> : null}
      {report.refresh_error ? <p className="error page-pad">Live refresh failed. Showing the last stored report. {report.refresh_error}</p> : null}

      <div className="page-pad below">
        <div className="layout">
          <section className="side-block">
            <h2>What to ask</h2>
            {report.checklist.map((item) => (
              <label className="check" key={item.id}>
                <input
                  type="checkbox"
                  checked={Boolean(checked[item.id])}
                  onChange={() => setChecked((current) => ({ ...current, [item.id]: !current[item.id] }))}
                />
                <span>
                  <span className="kind">{item.kind === "general" ? "General guidance" : "From a record"}</span>
                  <br />
                  {item.text}
                </span>
              </label>
            ))}
            <div className="row-actions no-print">
              <button type="button" className="ghost" onClick={copyChecklist}>Copy</button>
              <button type="button" className="ghost" onClick={() => window.print()}>Print</button>
            </div>
          </section>
          <section className="side-block">
            <h2>Sources checked</h2>
            {report.coverage.map((row) => (
              <p key={row.source_id}>
                <strong>{row.label}.</strong> {row.detail}
              </p>
            ))}
            <p className="muted">Retrieved {report.retrieved_at || "unknown"}.</p>
          </section>
        </div>

        <section className="card ask-box no-print">
          <p className="kicker">Ask this property</p>
          <h2>Questions stay on this folio.</h2>
          <div className="suggestions">
            {SUGGESTED.map((item) => (
              <button key={item} type="button" onClick={() => setQuestion(item)}>{item}</button>
            ))}
          </div>
          <form onSubmit={onAsk}>
            <textarea aria-label="Question" value={question} onChange={(event) => setQuestion(event.target.value)} />
            <div className="row-actions">
              <button className="solid" type="submit" disabled={asking}>{asking ? "Checking records" : "Ask"}</button>
            </div>
          </form>
          {answer ? (
            <div>
              <p>{answer.answer}</p>
              {answer.citations.map((citation) => (
                <button
                  key={citation.citation_id}
                  className="ghost"
                  type="button"
                  onClick={() => setOpen(report.findings.find((finding) => finding.id === citation.finding_id) || null)}
                >
                  {citation.citation_id} · {citation.label}
                </button>
              ))}
              {answer.limitations.map((item) => (
                <p className="muted" key={item}>{item}</p>
              ))}
            </div>
          ) : null}
        </section>

      </div>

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
            {open.source_url ? (
              <p><a href={open.source_url} target="_blank" rel="noreferrer">Open the source record</a></p>
            ) : null}
          </aside>
        </div>
      ) : null}
    </main>
  );
}
