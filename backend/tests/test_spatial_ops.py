import math

import pytest
from shapely.geometry import MultiPolygon

from app.services.spatial_ops import (
    MAX_VERTICES,
    REPAIR_WARNING_MESSAGE,
    detect_metric_srid,
    get_transformer,
    validate_and_prepare_geometry,
)


def _make_square_polygon(lon: float, lat: float, delta: float = 0.001) -> dict:
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [lon, lat],
                [lon + delta, lat],
                [lon + delta, lat + delta],
                [lon, lat + delta],
                [lon, lat],
            ]
        ],
    }


def test_valid_polygon_promoted_to_multipolygon() -> None:
    square = _make_square_polygon(2.35, 48.85)
    result = validate_and_prepare_geometry(square)

    assert isinstance(result.geometry, MultiPolygon)
    assert len(result.geometry.geoms) == 1
    assert result.geometry.is_valid
    assert result.was_repaired is False
    assert result.warning is None
    assert result.metric_srid == 2154
    assert result.surface_m2 > 0


def test_bowtie_polygon_repaired_without_losing_parts() -> None:
    bowtie = {
        "type": "Polygon",
        "coordinates": [
            [
                [2.350, 48.850],
                [2.352, 48.852],
                [2.352, 48.850],
                [2.350, 48.852],
                [2.350, 48.850],
            ]
        ],
    }
    result = validate_and_prepare_geometry(bowtie)

    assert isinstance(result.geometry, MultiPolygon)
    assert result.geometry.is_valid
    assert len(result.geometry.geoms) == 2
    assert result.was_repaired is True
    assert result.warning == REPAIR_WARNING_MESSAGE
    assert result.surface_m2 > 0


@pytest.mark.parametrize(
    "invalid_geojson",
    [
        {"type": "Point", "coordinates": [2.35, 48.85]},
        {"type": "LineString", "coordinates": [[2.35, 48.85], [2.36, 48.86]]},
        {"type": "Polygon", "coordinates": []},
    ],
)
def test_non_polygonal_or_empty_geometry_rejected(invalid_geojson: dict) -> None:
    with pytest.raises(ValueError):
        validate_and_prepare_geometry(invalid_geojson)


def test_vertex_limit_exceeded_rejected() -> None:
    total_points = MAX_VERTICES + 1
    ring = [
        [
            2.35 + 0.001 * math.cos(2 * math.pi * i / (total_points - 1)),
            48.85 + 0.001 * math.sin(2 * math.pi * i / (total_points - 1)),
        ]
        for i in range(total_points - 1)
    ]
    ring.append(ring[0])
    huge_polygon = {"type": "Polygon", "coordinates": [ring]}

    with pytest.raises(ValueError, match="plafond autorisé"):
        validate_and_prepare_geometry(huge_polygon)


def test_pyproj_transformer_is_cached() -> None:
    get_transformer.cache_clear()

    first = get_transformer(4326, 2154)
    second = get_transformer(4326, 2154)
    cache_info = get_transformer.cache_info()

    assert first is second
    assert cache_info.misses == 1
    assert cache_info.hits == 1


@pytest.mark.parametrize(
    ("lon", "lat", "expected_srid"),
    [
        (2.35, 48.85, 2154),  # Paris (Métropole)
        (-61.55, 16.24, 5490),  # Guadeloupe
        (-52.33, 4.92, 2972),  # Guyane
        (55.45, -20.88, 2975),  # La Réunion
        (45.23, -12.78, 4471),  # Mayotte
    ],
)
def test_metric_srid_detection_metropole_and_drom(
    lon: float,
    lat: float,
    expected_srid: int,
) -> None:
    assert detect_metric_srid(lon, lat) == expected_srid
    result = validate_and_prepare_geometry(_make_square_polygon(lon, lat))
    assert result.metric_srid == expected_srid
    assert result.surface_m2 > 0