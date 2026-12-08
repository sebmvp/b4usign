import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { getJson, type MapCoverage, type MapPin, type SearchHit } from "../api";
import { ExplorerMap } from "../components/ExplorerMap";

export function ExplorerPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [coverage, setCoverage] = useState<MapCoverage | null>(null);
  const [error, setError] = useState("");
  const [intent, setIntent] = useState<"buy" | "rent">("buy");
  const [use, setUse] = useState<"house" | "condo">("condo");
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [searchError, setSearchError] = useState("");
  const [pin, setPin] = useState<MapPin | null>(null);

  const placeId = params.get("place") || "brickell";

  useEffect(() => {
    getJson<MapCoverage>("/api/v1/map/coverage")
      .then((body) => {
        setCoverage(body);
        setError("");
      })
      .catch((exc: Error) => setError(exc.message));
  }, []);

  const place = coverage?.places.find((item) => item.id === placeId) || coverage?.places[0];

  useEffect(() => {
    if (!coverage || !place?.property_id) {
      if (place && !place.property_id) setPin(null);
      return;
    }
    const match = coverage.pins.find((item) => item.property_id === place.property_id);
    if (match) setPin(match);
  }, [coverage, place]);

  useEffect(() => {
    if (query.trim().length < 3) {
      setHits([]);
      return;
    }
    const handle = window.setTimeout(() => {
      getJson<{ results: SearchHit[] }>(`/api/v1/properties/search?q=${encodeURIComponent(query)}`)
        .then((body) => {
          setHits(body.results);
          setSearchError("");
        })
        .catch((exc: Error) => setSearchError(exc.message));
    }, 280);
    return () => window.clearTimeout(handle);
  }, [query]);

  function choosePlace(id: string) {
    setParams({ place: id });
  }

  function openHit(hit: SearchHit) {
    const nextUse = hit.condo_flag === "Y" ? "condo" : use;
    navigate(`/property/${hit.property_id}?intent=${intent}&use=${nextUse}`);
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (hits.length === 1) openHit(hits[0]);
  }

  function investigate(item: MapPin) {
    const nextUse = item.kind === "house" ? "house" : "condo";
    navigate(`/property/${item.property_id}?intent=${intent}&use=${nextUse}`);
  }

  return (
    <main className="explorer">
      <div className="explorer-bar">
        <Link to="/" className="explorer-mark">
          Before You Sign
        </Link>
        <nav className="places" aria-label="Neighborhoods">
          {(coverage?.places || []).map((item) => (
            <button
              key={item.id}
              type="button"
              aria-pressed={item.id === place?.id}
              onClick={() => choosePlace(item.id)}
            >
              {item.name}
            </button>
          ))}
        </nav>
        {place ? (
          <p className="place-fact">
            <strong>{place.name}</strong>
            <span>{place.fact}</span>
          </p>
        ) : null}
        <span className="explorer-links">
          <Link to="/sources">Sources</Link>
          <Link to="/engineering">Records log</Link>
        </span>
      </div>

      {coverage && place ? (
        <ExplorerMap
          coverage={coverage}
          place={place}
          selectedPin={pin?.property_id || null}
          onPin={(next) => {
            setPin(next);
            const owner = coverage.places.find((item) => item.property_id === next.property_id);
            if (owner) setParams({ place: owner.id });
          }}
        />
      ) : (
        <p className="explorer-wait">{error || "Loading the satellite and the city limits."}</p>
      )}

      <form className="explorer-search" onSubmit={onSubmit}>
        <input
          aria-label="Address"
          placeholder="Miami-Dade address"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          autoComplete="off"
        />
        <div className="explorer-toggles">
          <div className="sea-seg" role="group" aria-label="Buy or rent">
            <button type="button" aria-pressed={intent === "buy"} onClick={() => setIntent("buy")}>
              Buy
            </button>
            <button type="button" aria-pressed={intent === "rent"} onClick={() => setIntent("rent")}>
              Rent
            </button>
          </div>
          <div className="sea-seg" role="group" aria-label="House or condo">
            <button type="button" aria-pressed={use === "house"} onClick={() => setUse("house")}>
              House
            </button>
            <button type="button" aria-pressed={use === "condo"} onClick={() => setUse("condo")}>
              Condo
            </button>
          </div>
        </div>
        {searchError ? <p className="explorer-note">{searchError}</p> : null}
        {hits.length > 0 ? (
          <ul className="explorer-hits">
            {hits.map((hit) => (
              <li key={hit.property_id}>
                <button type="button" onClick={() => openHit(hit)}>
                  <span>{hit.address}</span>
                  <small>
                    Folio {hit.folio}
                    {hit.condo_flag === "Y" ? " · condo unit" : ""}
                  </small>
                </button>
              </li>
            ))}
          </ul>
        ) : null}
      </form>

      {place ? <p className="explorer-line">{place.line}</p> : null}

      <aside className="explorer-legend">
        <p>
          <i className="swatch" /> Miami. County records and City of Miami permits.
        </p>
        <p>
          <i className="swatch dashed" /> Other cities. County records. Miami permits do not apply.
        </p>
        <p className="explorer-note">
          {coverage?.not_drawn || "Flood is a point class, not an outline."} The line is the city limit, including water.
        </p>
        <p className="explorer-note">Esri, Maxar, Earthstar Geographics</p>
      </aside>

      {pin ? (
        <aside className="explorer-card">
          <div className="explorer-card-top">
            <h1>{pin.address}</h1>
            <span>{pin.zone ? `Zone ${pin.zone}` : "No zone stored"}</span>
          </div>
          <p>
            {pin.municipality} {pin.kind}.{" "}
            {pin.permit_search === "city_of_miami"
              ? "City of Miami permits are searched here."
              : "City of Miami permits were not searched."}
          </p>
          <p className="explorer-folio">Folio {pin.folio}. Listing price was not retrieved.</p>
          <button type="button" className="sea-cta" onClick={() => investigate(pin)}>
            Investigate this property
          </button>
        </aside>
      ) : null}
    </main>
  );
}
