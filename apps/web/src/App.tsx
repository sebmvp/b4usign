import { Link, Route, Routes, useLocation } from "react-router-dom";
import { EngineeringPage } from "./pages/Engineering";
import { ExplorerPage } from "./pages/Explorer";
import { ReportPage } from "./pages/Report";
import { SourcesPage } from "./pages/Sources";
import { DemoPage } from "./pages/Demo";

export function App() {
  const path = useLocation().pathname;
  const mapFirst = path === "/" || path.startsWith("/property/") || path === "/demo";
  return (
    <>
      {mapFirst ? null : (
        <header className="nav no-print">
          <Link to="/" className="wordmark">
            Before You Sign
          </Link>
          <nav>
            <Link to="/sources">Sources</Link>
            <Link to="/engineering">Records log</Link>
          </nav>
        </header>
      )}
      <Routes>
        <Route path="/" element={<ExplorerPage />} />
        <Route path="/property/:propertyId" element={<ReportPage />} />
        <Route path="/demo" element={<DemoPage />} />
        <Route path="/sources" element={<SourcesPage />} />
        <Route path="/engineering" element={<EngineeringPage />} />
      </Routes>
    </>
  );
}
