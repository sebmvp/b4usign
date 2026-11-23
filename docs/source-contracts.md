# Source contracts

Checked live on 23 November 2026 from this machine. A metadata page loading is not the same as a query. Counts below are `returnCountOnly` from the audit run that evening. They are layer totals, not rows stored in this app.

## Miami-Dade property points

- URL: `https://gisfs.miamidade.gov/mdarcgis/rest/services/MD_PA_PropertySearch/MapServer/0`
- Grain: one point per folio. A condominium unit is its own folio.
- Count that evening: 944,376. Page size cap: 1,000. The app stores the folio that was opened, not this count.
- Fields used: `FOLIO` (string, 13), `TRUE_SITE_ADDR`, `CONDO_FLAG`, `PARENT_FOLIO`, point geometry.
- Request `outSR=4326`. The service's native reference is Florida State Plane (latest wkid 2236).

## Miami-Dade property polygons

- URL: same MapServer, layer 1.
- Count that evening: 596,657.
- Fields used: `FOLIO`, `CONDOFLG`.
- Condo units often have no polygon. The parent folio polygon is the parcel, not the unit interior.

## Building footprints

- URL: `https://services.arcgis.com/8Pc9XBTAsYuxx9Ny/ArcGIS/rest/services/BuildingFootprintUBIDFolio_gdb/FeatureServer/0`
- Count that evening: 605,762. Page cap: 2,000. `dataLastEditDate` was 2026-11-23T20:34:34Z.
- A folio query for `0141210131000` returns one footprint, `C4XVX7XW+XQX-0-0-0-0`. An earlier local run at 18:55Z stored none, before that edit stamp.
- A folio query for Brickell parent `0141381500001` returns none. A spatial intersect of that parent polygon hit folio `0102100001070`, which the identity rules already refuse. That footprint is not linked.
- Fields used: `UBID`, `FOLIO`, `PARENT_FOLIO`, `ADDRESS`, `CITY`, `MUNICIPAL_CODE`, `UNITS`, `FLOORS`, `YEAR_BUILT`, `BLDG_TYPE`.
- A folio can return more than one footprint. Do not collapse them into one building.
- `YEAR_BUILT` of 0 is treated as unpublished.

## Municipal boundaries

- URL: `https://services1.arcgis.com/1IKiqhM3CGiJICh6/ArcGIS/rest/services/MiamiDade_Municipalities_CITT/FeatureServer/0`
- 48 polygons. 34 distinct `MUNICID` values. South Miami (`09`) is 12 parts. The local table keeps one row per code and unions those parts. City of Miami code is `01`. Coral Gables is `03`.
- Jurisdiction for a report comes from a point-in-polygon query against the live layer. The local PostGIS copy is one row per municipal code, with the source parts unioned. On 23 November 2026 that copy had 34 rows, 4 of them multipart, and none missing geometry.

## City of Miami permits

- URL: `https://gis.miami.gov/gis/rest/services/Maps/AllCityPermits/MapServer/0`
- Count that evening: 319,540. Page cap: 2,000.
- Fields used: `OBJECTID`, `PermitNumber`, `Folio`, `FULLADDR`, `PermitStatus`, `PermitType`, `ApplicationType`, `ApplicationStatus`, `ScopeOfWork`, `PermitStatusDate`.
- Status values include Active, Final, Issued, Expired, Pending, Hold, Cancelled, Revoked, InAdjustment. Some values have trailing spaces. They are stored as published.
- Records with a blank `PermitNumber` are rejected and not shown as findings.
- This layer is City of Miami only. It is not queried for any other municipality.
- An issued or active permit is not proof the work is finished. No rows is not proof of no work.

## FEMA flood zones, county copy

- URL: `https://services5.arcgis.com/wI5GZmCtnUU8ueya/ArcGIS/rest/services/Miami_Dade_County_FEMA_Flood_Zones/FeatureServer/8`
- Layer count that evening: 3,560. `dataLastEditDate` was 2025-07-29T15:43:08Z. The report samples this layer at the property point and does not store the zone polygon.
- `ELEV` of -9999 is a sentinel. It is stored as unknown, not as an elevation. The field metadata retrieved that day did not state a unit, so a real elevation is quoted as the field value only.
- `hazards.fema.gov` reset the connection from this machine that day. It is not called at runtime.

## Not ingested

City of Miami 311, code enforcement, Miami Beach permits, association financials, recorded liens. Coverage for those is `not_covered` or absent. Absence is not a clean result.
