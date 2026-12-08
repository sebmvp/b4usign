export type Place = {
  id: string;
  name: string;
  code: string;
  lon: number;
  lat: number;
  zoom: number;
  property_id: string | null;
  fact: string;
  line: string;
};

export type MapPin = {
  property_id: string;
  folio: string;
  address: string;
  kind: string;
  lon: number | null;
  lat: number | null;
  municipality: string | null;
  code: string;
  zone: string | null;
  permit_search: "city_of_miami" | "not_applicable";
};

export type MapCoverage = {
  municipalities: { type: "FeatureCollection"; features: unknown[] };
  places: Place[];
  pins: MapPin[];
  legend: { stroke: string; label: string; detail: string }[];
  not_drawn: string;
};

export type SearchHit = {
  property_id: string;
  folio: string;
  address: string;
  condo_flag: string | null;
  parent_folio: string | null;
  lon: number | null;
  lat: number | null;
};

export type Finding = {
  id: string;
  theme: string;
  status: string;
  title: string;
  what: string;
  why: string;
  ask: string;
  source_name: string;
  source_record_id: string | null;
  source_url: string | null;
  event_date: string | null;
  retrieved_at: string | null;
  attribution: string;
  fields: Record<string, unknown>;
  caveat: string;
  synthetic?: boolean;
};

export type Topic = {
  id: string;
  name: string;
  question: string;
  summary: string;
  status: string;
  status_label: string;
  finding_count: number;
  questions: string[];
  not_integrated: string[];
  sources: {
    source_id: string;
    status: string;
    status_label: string;
    detail: string;
    checked_at: string | null;
    explain: string;
    record_count: number | null;
    integrated: boolean;
  }[];
  evidence: Finding[];
};

export type Report = {
  property: {
    property_id: string;
    address: string | null;
    folio: string;
    parent_folio: string | null;
    condo_flag: string | null;
    official_use: string;
    municipality: string | null;
    match_status: string;
    match_method: string;
    lon: number | null;
    lat: number | null;
    geometry?: { type: string; coordinates: unknown } | null;
    geometry_kind: string;
    limitations: string;
    source_url: string;
  };
  intent: string;
  official_use: string;
  findings: Finding[];
  coverage: { source_id: string; status: string; label: string; detail: string; checked_at: string | null }[];
  checklist: { id: string; kind: "evidence" | "general"; text: string }[];
  topics?: Topic[];
  overview?: string[];
  mode?: "real" | "illustrative";
  buildings: {
    ubid: string;
    folio: string;
    address: string | null;
    year_built: number | null;
    units: number | null;
    floors: number | null;
    bldg_type: string | null;
  }[];
  retrieved_at: string | null;
  refresh_error?: string;
};

export async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = typeof body.detail === "string" ? body.detail : "Request failed.";
    throw new Error(detail);
  }
  return body as T;
}
