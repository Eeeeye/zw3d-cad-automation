"""Types shared between inspection and sheet layout."""

from dataclasses import dataclass

Point = tuple[float, float]
Path2D = list[Point]
Vec3 = tuple[float, float, float]


class ReviewError(Exception):
    """An expected failure with a stable CLI exit code."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class Geometry:
    min_mm: Vec3
    max_mm: Vec3
    size_mm: Vec3
    volume_mm3: float
    area_mm2: float
    faces: int
    edges: int


@dataclass
class View:
    name: str
    paths: list[Path2D]
