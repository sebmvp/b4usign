# State for the next agent

Read this before changing the demo. Code and `docs/` win if this note drifts. Do not invent a listing, a price, a phone layout, or a clean result from a failed source.

## What is on screen

The homepage is a desktop satellite explorer. There is no phone layout. The old narrow-screen rules were removed on purpose.

Open http://127.0.0.1:5173/ after the database and API are up. The page is the map. Neighborhoods are the navigation, across the top.

The brand color is ocean blue, `#1cb4e0`, not Stripe purple. Selected city stroke is `#0a6f96`. Other cities are a light dashed line, `#7fd4ef`, with a white casing so the line reads on the photo. The legend uses a darker dash, `#1496c8`, because the light line disappears on a white card.

The solid line is the City of Miami limit, including water. County records and City of Miami permits are searched there. A dashed line is another city: county records still apply, and City of Miami permits do not. That is not a clean building. Flood is a point class. It is not drawn. Code enforcement and 311 are not on this map.

Brickell, Downtown, and Coconut Grove are cameras inside Miami. They are not official city polygons. Miami Beach (`02`) and Coral Gables (`03`) are official municipalities. Selecting one flies the camera and thickens that city's line.

A pin is one of the three folios already stored. The fact on the pin is the flood zone, or "No zone" if none is stored. Listing price was not retrieved. Do not draw one.

The investigation page is the record. Implication buttons open the government fields they came from. A house does not say "this unit." Repeated copies of the same permit number are shown once.

`apps/web/src/pages/Landing.tsx` is no longer routed. Do not bring it back as the homepage.

## Demo records

These three identities are what the map pins. Queried from the existing volume on 8 December 2026. The database had 3 property identities, 34 jurisdictions, and 79 permit rows.

| Address | Folio | City | Zone stored | Permits |
|---|---|---|---|---|
| 495 Brickell Ave 401 | `0141381500010` | Miami `01` | AE | City of Miami permits are searched. The unit has an Active remodel. Active is not finished work. |
| 3598 Avocado Ave | `0141210131000` | Miami `01` | X | A Miami house. Zone X is not a promise it will not flood. |
| 1 Alhambra Cir 201 | `0341080770010` | Coral Gables `03` | X, not reconfirmed on the last live check | City of Miami permits were not searched. That is not a clean building. |

Search `495 Brickell` and pick folio `0141381500010`. Folio `0102100001070` is the same street and must stay unlinked.

## What failed on the last live check

On 8 December 2026 the county flood service answered `Token Required` for the Alhambra report. The sheet must say the layer could not be checked, and that a previous check recorded zone X and was not reconfirmed. It must not paste the raw service object into the sentence. A failed check is not "no flood zone."

## What is not built

- No marketplace listings. No prices. No buy/rent inventory.
- No phone screen.
- No flood polygon.
- No code enforcement, 311, association budget, or reserve study.
- Document upload is off.
- Answers are assembled from stored findings unless `BYS_USE_OLLAMA=1`. That flag is not the default.

## How to run

From the repository root. Do not recreate the database volume. Compose project name is `before-you-sign`, so the volume stays `before-you-sign_bys_pg`.

```bash
docker compose up -d
uv run --project backend uvicorn bys.api.app:app --host 127.0.0.1 --port 8000
npm --prefix apps/web run dev -- --host 127.0.0.1 --port 5173
```

PostGIS is on `127.0.0.1:5433`. User `bys`, database `before_you_sign`, development password `bys`. Do not use port 5432.

The explorer reads `GET /api/v1/map/coverage`. Municipality geometry is `core.jurisdictions`, simplified for the line. Pins are only the three folios above.

## Git

`main` was 4 commits ahead of `origin/main` before this explorer work. That work is local and uncommitted. Do not push unless asked. Do not commit `.hermes/`.

The capture of the homepage is `docs/screenshots/explorer.jpg`. The investigation sheet capture is `docs/screenshots/report.jpg`.
