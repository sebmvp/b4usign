import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getJson } from "../api";

type Source = {
  source_id: string;
  publisher: string;
  title: string;
  layer_url: string;
  coverage_note: string;
  record_grain: string;
  status: string;
};

const GROUPS: { id: string; name: string; question: string; ids: string[]; missing: string }[] = [
  {
    id: "property",
    name: "Property and building",
    question: "Are we looking at the right property?",
    ids: ["mdc_property_points", "mdc_property_polygons", "mdc_buildings", "mdc_municipalities"],
    missing: "",
  },
  {
    id: "renovations",
    name: "Renovations and permits",
    question: "What work has been recorded?",
    ids: ["miami_permits"],
    missing: "Other city permit systems are not connected. A blank is not a clean building.",
  },
  {
    id: "flood",
    name: "Flood exposure",
    question: "What do available maps say?",
    ids: ["mdc_fema_flood"],
    missing: "The national flood map host is not used. A failed check is not “no flood zone.”",
  },
  {
    id: "condition",
    name: "Building condition",
    question: "Is there information about condition?",
    ids: ["code_enforcement", "miami_311"],
    missing: "Inspections, recertification, and maintenance complaints are not included.",
  },
  {
    id: "legal",
    name: "Legal and compliance",
    question: "Are public legal records checked?",
    ids: ["code_enforcement"],
    missing: "Liens, deeds, and code cases are not checked. That is not legal clearance.",
  },
  {
    id: "association",
    name: "Association finances",
    question: "What is known about the association's money?",
    ids: [],
    missing: "Budgets, reserve studies, and special assessments are not included. No balance is shown.",
  },
];

export function SourcesPage() {
  const [sources, setSources] = useState<Source[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    getJson<{ sources: Source[] }>("/api/v1/sources")
      .then((body) => setSources(body.sources))
      .catch((exc: Error) => setError(exc.message));
  }, []);

  const byId = Object.fromEntries(sources.map((source) => [source.source_id, source]));

  return (
    <main className="page">
      <p className="kicker">Method</p>
      <h1>What this report can and cannot say.</h1>
      <p className="lede">
        The same categories used on a property page. A source that was not searched is not a clean property.
      </p>
      <p className="muted">
        <Link to="/demo">Illustrative demo</Link> uses fictional records. It is not a real property and is not mixed into a folio report.
      </p>
      {error ? <p className="error">{error}</p> : null}
      <div className="stack" style={{ marginTop: 20 }}>
        {GROUPS.map((group) => (
          <article className="card" key={group.id}>
            <p className="theme">{group.question}</p>
            <h2>{group.name}</h2>
            {group.ids.length === 0 ? <p>Not yet included.</p> : null}
            {group.ids.map((id) => {
              const source = byId[id];
              if (!source) return <p key={id}>Not yet included.</p>;
              const integrated = source.status !== "not_covered";
              return (
                <p key={id}>
                  <strong>{source.title}.</strong> {integrated ? "Connected." : "Not yet included."} {source.coverage_note}
                </p>
              );
            })}
            {group.missing ? <p className="muted">{group.missing}</p> : null}
          </article>
        ))}
      </div>
    </main>
  );
}
