import type { Finding, Report } from "./api";

export type Implication = {
  id: string;
  name: string;
  meaning: string;
  why: string;
  rows: { label: string; value: string }[];
  lines?: string[];
  sourceName: string;
  sourceUrl: string | null;
};

function placeNoun(officialUse: string) {
  return officialUse === "house" ? "house" : "unit";
}

function statusOf(finding: Finding) {
  return String(finding.fields.PermitStatus || "").trim().toLowerCase();
}

function unique(findings: Finding[], attribution: string) {
  const seen = new Set<string>();
  const out: Finding[] = [];
  for (const finding of findings) {
    if (finding.attribution !== attribution) continue;
    const key = finding.source_record_id || finding.id;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(finding);
  }
  return out;
}

function leadPermit(permits: Finding[]) {
  return (
    permits.find(
      (item) => statusOf(item) === "active" && /remodel/i.test(String(item.fields.ScopeOfWork || "")),
    ) ||
    permits.find((item) => statusOf(item) === "approved") ||
    permits[0]
  );
}

function permitName(permit: Finding, place: string) {
  const status = statusOf(permit);
  const scope = String(permit.fields.ScopeOfWork || "");
  if (status === "active" && /remodel/i.test(scope)) return `Remodel on this ${place}`;
  if (status === "approved") return `Permit approved on this ${place}`;
  if (status === "final") return `Final permit on this ${place}`;
  const word = status ? status.charAt(0).toUpperCase() + status.slice(1) : "Permit";
  return `${word} permit on this ${place}`;
}

export function buildImplications(report: Report): Implication[] {
  const place = placeNoun(report.official_use);
  const items: Implication[] = [];
  const unit = unique(report.findings, "unit_folio");
  const parent = unique(report.findings, "parent_folio");
  const flood = report.findings.find((item) => item.theme.startsWith("Flood"));
  const refused = report.findings.find((item) => item.attribution === "refused_address_match");
  const permitsNa = report.coverage.find(
    (row) => row.source_id === "miami_permits" && row.status === "not_applicable",
  );

  if (unit.length) {
    const main = leadPermit(unit);
    const others = unit.filter((item) => item !== main);
    const status = String(main.fields.PermitStatus || "Not published");
    const type = String(main.fields.PermitType || "not published");
    const scope = String(main.fields.ScopeOfWork || "not published");
    items.push({
      id: "work",
      name: permitName(main, place),
      meaning:
        status.toLowerCase() === "active"
          ? `A city permit for this work is Active on this ${place}. Ask if it is finished.`
          : `A city permit on this ${place} is recorded as ${status}. That is the city's word, not an inspection.`,
      why: "Active, Final, and Approved do not prove the work is finished, or that the building is sound.",
      rows: [
        { label: "Agency", value: main.source_name },
        { label: "Record", value: String(main.source_record_id || "Not published") },
        { label: "Classification", value: `${status} · ${type} · ${scope}` },
        { label: "Attached to", value: `This ${place}, folio ${report.property.folio}` },
        { label: "Does not prove", value: "That the work is finished, or that the property has no problems." },
        ...(others.length
          ? [
              {
                label: "Also on file",
                value: others
                  .map((item) => `${item.fields.PermitStatus || "Permit"} · ${item.source_record_id}`)
                  .join("; "),
              },
            ]
          : []),
      ],
      sourceName: main.source_name,
      sourceUrl: main.source_url,
    });
  } else if (permitsNa) {
    items.push({
      id: "permits-na",
      name: "Miami permits not searched",
      meaning: "City of Miami permits were not searched here. That is not a clean building.",
      why: "A zero from the wrong city would look like a clean result, so that city was not queried.",
      rows: [
        { label: "Agency", value: "City of Miami" },
        { label: "Status", value: "Not applicable" },
        { label: "Why", value: permitsNa.detail },
      ],
      sourceName: "City of Miami All City Permits",
      sourceUrl: null,
    });
  }

  if (parent.length) {
    items.push({
      id: "parent",
      name: `${parent.length} on the building, not this ${place}`,
      meaning: `${parent.length} permit records are on the larger property, not this ${place}.`,
      why: "A permit on the parent parcel is not automatically about the place you selected.",
      rows: [
        {
          label: "Attached to",
          value: `Parent folio ${report.property.parent_folio || "not published"}`,
        },
        {
          label: "Count",
          value: `${parent.length} distinct permit numbers. Repeated copies in the file are shown once.`,
        },
      ],
      lines: parent.map(
        (item) => `${item.fields.PermitStatus || "Permit"} · ${item.source_record_id}`,
      ),
      sourceName: parent[0].source_name,
      sourceUrl: parent[0].source_url,
    });
  }

  if (refused) {
    const other = String(refused.fields.folio || refused.source_record_id || "").trim();
    items.push({
      id: "refused",
      name: "Different folio, not linked",
      meaning: "Another official folio on this street was not attached to this property.",
      why: "The same street address is not a match. Only this folio, and its parent, belong here.",
      rows: [
        { label: "Not linked", value: other || refused.what },
        { label: "This folio", value: report.property.folio },
        { label: "Match", value: "Official folio. Not street-address similarity." },
      ],
      sourceName: refused.source_name,
      sourceUrl: refused.source_url,
    });
  }

  if (flood) {
    const failed = flood.status === "temporarily_unavailable" || flood.attribution === "source_failed";
    const zone = String(flood.fields.FZONE || flood.fields.prior_zone || "").trim();
    if (failed) {
      items.push({
        id: "flood",
        name: "Flood map not checked",
        meaning: zone
          ? `The flood map could not be checked today. An older result said ${zone}. It was not reconfirmed.`
          : "The flood map could not be checked today. That is not a property with no flood zone.",
        why: "A failed check is not a clean result. A zone code is not a forecast.",
        rows: [
          { label: "Agency", value: flood.source_name },
          { label: "Status", value: "Not checked today" },
          { label: "Older result", value: zone ? `${zone}, not reconfirmed` : "None stored" },
          { label: "Does not prove", value: "That there is no flood zone, or that the property will not flood." },
        ],
        sourceName: flood.source_name,
        sourceUrl: flood.source_url,
      });
    } else {
      const code = String(flood.fields.FZONE || "").toUpperCase();
      const outside = code === "X";
      items.push({
        id: "flood",
        name: outside ? "Outside the mapped floodplain" : "Mapped flood hazard",
        meaning: outside
          ? "The county flood layer places this point in zone X. That is not a promise it will not flood."
          : `The county flood layer places this point in zone ${code || "an unpublished code"}. That is a map class, not a forecast.`,
        why: "The zone is the map class at this point. It is not a prediction and not an elevation certificate.",
        rows: [
          { label: "Agency", value: flood.source_name },
          { label: "Zone", value: code || "Not published" },
          { label: "Subtype", value: String(flood.fields.ZONESUBTY || "Not published") },
          { label: "Map date", value: "Not published on this layer" },
        ],
        sourceName: flood.source_name,
        sourceUrl: flood.source_url,
      });
    }
  }

  const gaps = report.coverage.filter((row) => row.status === "not_covered");
  const held = report.coverage.find(
    (row) => row.source_id === "miami_permits" && /Held back/.test(row.detail || ""),
  );
  const noFootprint = report.findings.find(
    (item) => item.status === "checked_none" && item.title.toLowerCase().includes("footprint"),
  );
  if (gaps.length || held || noFootprint) {
    const rows = gaps.map((row) => ({
      label: row.source_id === "code_enforcement" ? "Code enforcement" : row.source_id === "miami_311" ? "311" : row.label,
      value: row.detail,
    }));
    if (held) rows.push({ label: "Held back", value: held.detail });
    if (noFootprint) {
      rows.push({
        label: "Building outline",
        value: "No footprint was linked to this folio or its parent. That does not mean there is no building.",
      });
    }
    items.push({
      id: "gaps",
      name: "Not in this report",
      meaning: "Some public records were not checked. Missing records are not a clean property.",
      why: "This page is research support. It is not a safety certification or a legal clearance.",
      rows,
      sourceName: "Source coverage",
      sourceUrl: null,
    });
  }

  return items;
}
