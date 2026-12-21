"""Distance metrics."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Sequence, Tuple


def euclidean_distance(first: Sequence[float], second: Sequence[float]) -> float:
    if len(first) != len(second):
        raise ValueError("Points must have equal dimensions")
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(first, second)))


def _rectangle_corners(
    center: Sequence[float],
    heading_rad: float,
    length_m: float,
    width_m: float,
) -> list:
    forward_x = math.cos(heading_rad)
    forward_y = math.sin(heading_rad)
    right_x = -forward_y
    right_y = forward_x
    half_length = length_m / 2.0
    half_width = width_m / 2.0
    offsets = (
        (half_length, half_width),
        (half_length, -half_width),
        (-half_length, half_width),
        (-half_length, -half_width),
    )
    return [
        (
            float(center[0]) + forward_x * length_offset + right_x * width_offset,
            float(center[1]) + forward_y * length_offset + right_y * width_offset,
        )
        for length_offset, width_offset in offsets
    ]


def _convex_hull(points: Sequence[Tuple[float, float]]) -> list:
    unique_points = sorted(set(points))
    if len(unique_points) < 3:
        return []

    def cross(
        origin: Tuple[float, float],
        first: Tuple[float, float],
        second: Tuple[float, float],
    ) -> float:
        return (
            (first[0] - origin[0]) * (second[1] - origin[1])
            - (first[1] - origin[1]) * (second[0] - origin[0])
        )

    lower = []
    for point in unique_points:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)

    upper = []
    for point in reversed(unique_points):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)

    return lower[:-1] + upper[:-1]


def _polygon_clearance(
    first: Sequence[Tuple[float, float]],
    second: Sequence[Tuple[float, float]],
) -> Tuple[float, str]:
    axes = []
    for polygon in (first, second):
        for index, point_a in enumerate(polygon):
            point_b = polygon[(index + 1) % len(polygon)]
            dx = point_b[0] - point_a[0]
            dy = point_b[1] - point_a[1]
            length = math.hypot(dx, dy)
            if length > 1e-9:
                axes.append((-dy / length, dx / length))

    gaps = []
    separated = False
    for axis_x, axis_y in axes:
        first_projection = [point[0] * axis_x + point[1] * axis_y for point in first]
        second_projection = [point[0] * axis_x + point[1] * axis_y for point in second]
        interval_overlap = (
            min(max(first_projection), max(second_projection))
            - max(min(first_projection), min(second_projection))
        )
        if interval_overlap <= 0:
            separated = True
            gaps.append(-interval_overlap)

    if separated:
        return (float(min(gaps)), "separated")
    return (0.0, "overlapping")


def _polygon_relation(
    first: Sequence[Tuple[float, float]],
    second: Sequence[Tuple[float, float]],
) -> str:
    touching = False
    for polygon in (first, second):
        for index, point_a in enumerate(polygon):
            point_b = polygon[(index + 1) % len(polygon)]
            dx = point_b[0] - point_a[0]
            dy = point_b[1] - point_a[1]
            length = math.hypot(dx, dy)
            if length <= 1e-9:
                continue
            axis = (-dy / length, dx / length)
            first_projection = [
                point[0] * axis[0] + point[1] * axis[1]
                for point in first
            ]
            second_projection = [
                point[0] * axis[0] + point[1] * axis[1]
                for point in second
            ]
            overlap = (
                min(max(first_projection), max(second_projection))
                - max(min(first_projection), min(second_projection))
            )
            if overlap < -1e-9:
                return "separated"
            if overlap <= 1e-9:
                touching = True
    return "touching" if touching else "overlapping"


def _point_segment_distance(
    point: Tuple[float, float],
    start: Tuple[float, float],
    end: Tuple[float, float],
) -> float:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length_squared = dx * dx + dy * dy
    if length_squared <= 1e-18:
        return math.hypot(point[0] - start[0], point[1] - start[1])
    projection = (
        (point[0] - start[0]) * dx + (point[1] - start[1]) * dy
    ) / length_squared
    projection = min(1.0, max(0.0, projection))
    closest = (start[0] + projection * dx, start[1] + projection * dy)
    return math.hypot(point[0] - closest[0], point[1] - closest[1])


def _orientation(
    first: Tuple[float, float],
    second: Tuple[float, float],
    third: Tuple[float, float],
) -> float:
    return (
        (second[0] - first[0]) * (third[1] - first[1])
        - (second[1] - first[1]) * (third[0] - first[0])
    )


def _on_segment(
    first: Tuple[float, float],
    point: Tuple[float, float],
    second: Tuple[float, float],
) -> bool:
    return (
        min(first[0], second[0]) - 1e-9 <= point[0] <= max(first[0], second[0]) + 1e-9
        and min(first[1], second[1]) - 1e-9 <= point[1] <= max(first[1], second[1]) + 1e-9
    )


def _segments_intersect(
    first_start: Tuple[float, float],
    first_end: Tuple[float, float],
    second_start: Tuple[float, float],
    second_end: Tuple[float, float],
) -> bool:
    first_orientation = _orientation(first_start, first_end, second_start)
    second_orientation = _orientation(first_start, first_end, second_end)
    third_orientation = _orientation(second_start, second_end, first_start)
    fourth_orientation = _orientation(second_start, second_end, first_end)
    if (
        first_orientation * second_orientation < 0
        and third_orientation * fourth_orientation < 0
    ):
        return True
    return (
        abs(first_orientation) <= 1e-9
        and _on_segment(first_start, second_start, first_end)
        or abs(second_orientation) <= 1e-9
        and _on_segment(first_start, second_end, first_end)
        or abs(third_orientation) <= 1e-9
        and _on_segment(second_start, first_start, second_end)
        or abs(fourth_orientation) <= 1e-9
        and _on_segment(second_start, first_end, second_end)
    )


def _euclidean_polygon_boundary_distance(
    first: Sequence[Tuple[float, float]],
    second: Sequence[Tuple[float, float]],
) -> float:
    distances = []
    for first_index, first_start in enumerate(first):
        first_end = first[(first_index + 1) % len(first)]
        for second_index, second_start in enumerate(second):
            second_end = second[(second_index + 1) % len(second)]
            if _segments_intersect(
                first_start,
                first_end,
                second_start,
                second_end,
            ):
                return 0.0
            distances.extend(
                (
                    _point_segment_distance(first_start, second_start, second_end),
                    _point_segment_distance(first_end, second_start, second_end),
                    _point_segment_distance(second_start, first_start, first_end),
                    _point_segment_distance(second_end, first_start, first_end),
                )
            )
    return float(min(distances))


@dataclass(frozen=True)
class BoundingBoxGeometry:
    projection_gap_m: Optional[float]
    projection_status: str
    euclidean_boundary_distance_m: Optional[float]
    relation: str
    overlap: Optional[bool]


def bounding_box_geometry_from_vertices(
    first_vertices: Sequence[object],
    second_vertices: Sequence[object],
) -> BoundingBoxGeometry:
    """Measure legacy SAT projection gap and Euclidean XY footprint separation."""
    try:
        first_points = [
            (float(vertex.x), float(vertex.y))
            for vertex in first_vertices
        ]
        second_points = [
            (float(vertex.x), float(vertex.y))
            for vertex in second_vertices
        ]
    except (AttributeError, TypeError, ValueError):
        return BoundingBoxGeometry(
            None, "insufficient_evidence", None, "insufficient_evidence", None
        )

    if any(
        not math.isfinite(value)
        for point in first_points + second_points
        for value in point
    ):
        return BoundingBoxGeometry(
            None, "insufficient_evidence", None, "insufficient_evidence", None
        )

    first_hull = _convex_hull(first_points)
    second_hull = _convex_hull(second_points)
    if not first_hull or not second_hull:
        return BoundingBoxGeometry(
            None, "insufficient_evidence", None, "insufficient_evidence", None
        )

    projection_gap, projection_status = _polygon_clearance(
        first_hull,
        second_hull,
    )
    relation = _polygon_relation(first_hull, second_hull)
    euclidean_boundary_distance = _euclidean_polygon_boundary_distance(
        first_hull,
        second_hull,
    )
    return BoundingBoxGeometry(
        projection_gap,
        projection_status,
        euclidean_boundary_distance,
        relation,
        relation == "overlapping",
    )


def oriented_bounding_box_clearance_from_vertices(
    first_vertices: Sequence[object],
    second_vertices: Sequence[object],
) -> Tuple[float, str]:
    """Estimate planar clearance from CARLA bounding-box world vertices."""
    try:
        first_points = [
            (float(vertex.x), float(vertex.y))
            for vertex in first_vertices
        ]
        second_points = [
            (float(vertex.x), float(vertex.y))
            for vertex in second_vertices
        ]
    except (AttributeError, TypeError, ValueError):
        return (float("nan"), "insufficient_evidence")

    if any(
        not math.isfinite(value)
        for point in first_points + second_points
        for value in point
    ):
        return (float("nan"), "insufficient_evidence")

    first_hull = _convex_hull(first_points)
    second_hull = _convex_hull(second_points)
    if not first_hull or not second_hull:
        return (float("nan"), "insufficient_evidence")

    return _polygon_clearance(first_hull, second_hull)


def oriented_bounding_box_clearance(
    first_center: Sequence[float],
    first_heading_rad: float,
    first_length_m: float,
    first_width_m: float,
    second_center: Sequence[float],
    second_heading_rad: float,
    second_length_m: float,
    second_width_m: float,
) -> Tuple[float, str]:
    """Minimum 2D separating distance between two oriented vehicle rectangles."""
    values = (
        *first_center,
        first_heading_rad,
        first_length_m,
        first_width_m,
        *second_center,
        second_heading_rad,
        second_length_m,
        second_width_m,
    )
    if len(first_center) != 2 or len(second_center) != 2 or any(
        not math.isfinite(float(value)) for value in values
    ) or min(first_length_m, first_width_m, second_length_m, second_width_m) <= 0:
        return (float("nan"), "insufficient_evidence")

    first = _rectangle_corners(first_center, first_heading_rad, first_length_m, first_width_m)
    second = _rectangle_corners(second_center, second_heading_rad, second_length_m, second_width_m)
    return _polygon_clearance(_convex_hull(first), _convex_hull(second))
