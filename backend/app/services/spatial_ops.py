import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import shapely
from pyproj import Transformer
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon, shape
from shapely.geometry.base import BaseGeometry
from shapely.validation import make_valid

from app.config import settings

MAX_VERTICES = 5000

# Zones géographiques (lon_min, lon_max, lat_min, lat_max, epsg) pour Métropole et DROM
FRENCH_METRIC_SRID_ZONES: tuple[tuple[float, float, float, float, int], ...] = (
    (-5.5, 10.0, 41.0, 51.5, 2154),  # France métropolitaine (RGF93 / Lambert-93)
    (-63.5, -60.5, 14.0, 18.5, 5490),  # Guadeloupe & Martinique (RGAF09 / UTM 20N)
    (-55.0, -51.0, 1.5, 6.5, 2972),  # Guyane (RGFG95 / UTM 22N)
    (55.0, 56.2, -21.6, -20.7, 2975),  # La Réunion (RGR92 / UTM 40S)
    (44.8, 45.5, -13.2, -12.5, 4471),  # Mayotte (RGM04 / UTM 38S)
)

REPAIR_WARNING_MESSAGE = (
    "La géométrie présentait une anomalie topologique et a été réparée automatiquement."
)


@dataclass(frozen=True, slots=True)
class ProcessedGeometry:
    geometry: MultiPolygon
    surface_m2: float
    metric_srid: int
    was_repaired: bool
    warning: str | None = None


@lru_cache(maxsize=16)
def get_transformer(source_epsg: int, target_epsg: int) -> Transformer:
    return Transformer.from_crs(
        f"EPSG:{source_epsg}",
        f"EPSG:{target_epsg}",
        always_xy=True,
    )


def _count_positions(coords: Any) -> int:
    if not isinstance(coords, (list, tuple)) or not coords:
        return 0
    first = coords[0]
    if isinstance(first, (int, float)) and not isinstance(first, bool):
        return 1
    return sum(_count_positions(item) for item in coords)


def count_geojson_vertices(geojson_geom: dict[str, Any]) -> int:
    geom_type = geojson_geom.get("type")
    if geom_type == "GeometryCollection":
        geometries = geojson_geom.get("geometries") or []
        return sum(count_geojson_vertices(item) for item in geometries)
    return _count_positions(geojson_geom.get("coordinates"))


def detect_metric_srid(lon: float, lat: float) -> int:
    for lon_min, lon_max, lat_min, lat_max, epsg in FRENCH_METRIC_SRID_ZONES:
        if lon_min <= lon <= lon_max and lat_min <= lat <= lat_max:
            return epsg
    return settings.metric_srid


def _extract_polygons(geom: BaseGeometry) -> list[Polygon]:
    if geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom] if geom.area > 0 else []
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        polygons: list[Polygon] = []
        for part in geom.geoms:
            polygons.extend(_extract_polygons(part))
        return polygons
    return []


def _validate_wgs84_bounds(geom: BaseGeometry) -> None:
    minx, miny, maxx, maxy = geom.bounds
    if not all(math.isfinite(coord) for coord in (minx, miny, maxx, maxy)):
        raise ValueError("La géométrie contient des coordonnées non finies.")
    if not (-180.0 <= minx <= maxx <= 180.0 and -90.0 <= miny <= maxy <= 90.0):
        raise ValueError("Les coordonnées doivent être exprimées en WGS84 (EPSG:4326).")


def compute_surface_m2(
    geom: MultiPolygon,
    metric_srid: int | None = None,
) -> tuple[float, int]:
    if metric_srid is None:
        centroid = geom.centroid
        target_srid = detect_metric_srid(centroid.x, centroid.y)
    else:
        target_srid = metric_srid

    transformer = get_transformer(4326, target_srid)

    def _project_coords(coords: Any) -> Any:
        projected_coords = coords.copy()
        projected_coords[:, 0], projected_coords[:, 1] = transformer.transform(
            coords[:, 0],
            coords[:, 1],
        )
        return projected_coords

    projected = shapely.transform(geom, _project_coords)
    surface_m2 = round(float(projected.area), 2)
    if not math.isfinite(surface_m2) or surface_m2 <= 0:
        raise ValueError("La surface calculée doit être strictement positive.")
    return surface_m2, target_srid


def validate_and_prepare_geometry(
    geojson_geom: dict[str, Any],
    *,
    max_vertices: int = MAX_VERTICES,
    metric_srid: int | None = None,
) -> ProcessedGeometry:
    if not isinstance(geojson_geom, dict) or "type" not in geojson_geom:
        raise ValueError("Objet GeoJSON de géométrie invalide.")

    vertex_count = count_geojson_vertices(geojson_geom)
    if vertex_count == 0:
        raise ValueError("La géométrie ne contient aucun sommet.")
    if vertex_count > max_vertices:
        raise ValueError(
            f"La géométrie dépasse le plafond autorisé de {max_vertices} sommets "
            f"({vertex_count} reçus)."
        )

    try:
        geom = shape(geojson_geom)
    except Exception as exc:
        raise ValueError(f"Impossible d'interpréter la géométrie GeoJSON : {exc}") from exc

    if geom.is_empty:
        raise ValueError("La géométrie est vide.")

    _validate_wgs84_bounds(geom)

    if geom.geom_type not in {"Polygon", "MultiPolygon", "GeometryCollection"}:
        raise ValueError(
            f"Type de géométrie non supporté : {geom.geom_type}. "
            "Seuls Polygon et MultiPolygon sont acceptés."
        )

    was_repaired = not geom.is_valid
    working_geom = make_valid(geom) if was_repaired else geom

    polygons = _extract_polygons(working_geom)
    if not polygons:
        raise ValueError("Aucune composante polygonale valide trouvée dans la géométrie.")

    multipolygon = MultiPolygon(polygons)
    if not multipolygon.is_valid:
        multipolygon_repaired = make_valid(multipolygon)
        repaired_polygons = _extract_polygons(multipolygon_repaired)
        if not repaired_polygons:
            raise ValueError("Impossible de produire un MultiPolygon topologiquement valide.")
        multipolygon = MultiPolygon(repaired_polygons)
        was_repaired = True

    if multipolygon.is_empty or not multipolygon.is_valid:
        raise ValueError("La géométrie finale reste invalide après réparation.")

    surface_m2, used_srid = compute_surface_m2(multipolygon, metric_srid=metric_srid)
    warning = REPAIR_WARNING_MESSAGE if was_repaired else None

    return ProcessedGeometry(
        geometry=multipolygon,
        surface_m2=surface_m2,
        metric_srid=used_srid,
        was_repaired=was_repaired,
        warning=warning,
    )