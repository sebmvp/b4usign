import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getJson, type Report } from "../api";
import { BandReport } from "./BandReport";

export function DemoPage() {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getJson<Report>("/api/v1/demo/report")
      .then(setReport)
      .catch((exc: Error) => setError(exc.message));
  }, []);

  if (error) {
    return (
      <main className="page">
        <p className="error">{error}</p>
        <Link to="/">Back to the map</Link>
      </main>
    );
  }
  if (!report) return <main className="page"><p>Loading the illustrative sample.</p></main>;

  return (
    <BandReport
      report={report}
      intent="buy"
      use="condo"
      onIntent={() => undefined}
      question=""
      setQuestion={() => undefined}
      onAsk={(event) => event.preventDefault()}
      asking={false}
      answer={null}
      onCitation={() => undefined}
      checked={{}}
      toggle={() => undefined}
      onCopy={() => undefined}
    />
  );
}
