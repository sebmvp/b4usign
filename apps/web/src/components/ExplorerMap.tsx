import { useEffect, useRef } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import type { MapCoverage, MapPin, Place } from "../api";

type Props = {
  coverage: MapCoverage;
  place: Place;
  selectedPin: string | null;
  onPin: (pin: MapPin) => void;
};

const IMAGERY = {
  version: 8 as const,
  sources: {
    imagery: {
      type: "raster" as const,
      tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
      tileSize: 256,
      attribution: "Esri, Maxar, Earthstar Geographics",
    },
  },
  layers: [{ id: "imagery", type: "raster" as const, source: "imagery" }],
};

export function ExplorerMap({ coverage, place, selectedPin, onPin }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const onPinRef = useRef(onPin);
  onPinRef.current = onPin;

  useEffect(() => {
    if (!ref.current) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const map = new maplibregl.Map({
      container: ref.current,
      style: IMAGERY,
      center: [place.lon, place.lat],
      zoom: place.zoom,
      attributionControl: false,
    });
    mapRef.current = map;
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");

    map.on("load", () => {
      map.addSource("munis", {
        type: "geojson",
        data: coverage.municipalities as GeoJSON.FeatureCollection,
        promoteId: "code",
      });
      map.addLayer({
        id: "muni-casing",
        type: "line",
        source: "munis",
        paint: { "line-color": "#ffffff", "line-width": 8, "line-opacity": 0.95 },
      });
      map.addLayer({
        id: "muni-other",
        type: "line",
        source: "munis",
        filter: ["!=", ["get", "code"], "01"],
        paint: {
          "line-color": "#7fd4ef",
          "line-width": 3.5,
          "line-dasharray": [1.2, 0.8],
        },
      });
      map.addLayer({
        id: "muni-miami",
        type: "line",
        source: "munis",
        filter: ["==", ["get", "code"], "01"],
        paint: { "line-color": "#1cb4e0", "line-width": 5 },
      });
      map.addLayer({
        id: "muni-selected-fill",
        type: "fill",
        source: "munis",
        filter: ["==", ["get", "code"], place.code],
        paint: { "fill-color": "#1cb4e0", "fill-opacity": 0.14 },
      });
      map.addLayer({
        id: "muni-selected",
        type: "line",
        source: "munis",
        filter: ["==", ["get", "code"], place.code],
        paint: { "line-color": "#0a6f96", "line-width": 6.5 },
      });

      for (const pin of coverage.pins) {
        if (pin.lon == null || pin.lat == null) continue;
        const el = document.createElement("button");
        el.type = "button";
        el.className = pin.property_id === selectedPin ? "pin sel" : "pin";
        el.dataset.id = pin.property_id;
        el.innerHTML = `<span>${pin.zone ? `Zone ${pin.zone}` : "No zone"}</span><small>${pin.address.split(" ").slice(0, 2).join(" ")}</small>`;
        el.addEventListener("click", () => onPinRef.current(pin));
        new maplibregl.Marker({ element: el, anchor: "bottom" }).setLngLat([pin.lon, pin.lat]).addTo(map);
      }
      map.easeTo({
        center: [place.lon, place.lat],
        zoom: place.zoom,
        duration: reduce ? 0 : 650,
      });
    });

    return () => {
      map.remove();
      mapRef.current = null;
    };
    // The map is created once per coverage payload. Camera updates are separate.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [coverage]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const apply = () => {
      if (!map.getLayer("muni-selected")) return;
      const filter: maplibregl.FilterSpecification = ["==", ["get", "code"], place.code];
      map.setFilter("muni-selected", filter);
      if (map.getLayer("muni-selected-fill")) map.setFilter("muni-selected-fill", filter);
      map.easeTo({
        center: [place.lon, place.lat],
        zoom: place.zoom,
        duration: reduce ? 0 : 700,
      });
    };
    if (map.isStyleLoaded() && map.getLayer("muni-selected")) apply();
    else map.once("idle", apply);
    return () => {
      map.off("idle", apply);
    };
  }, [place]);

  useEffect(() => {
    ref.current?.querySelectorAll<HTMLButtonElement>(".pin").forEach((el) => {
      el.classList.toggle("sel", el.dataset.id === selectedPin);
    });
  }, [selectedPin, coverage]);

  return <div ref={ref} className="explorer-map" role="img" aria-label="Miami satellite map with municipality coverage lines" />;
}
