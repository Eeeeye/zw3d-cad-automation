"""Third-angle layout; all views share one scale and the same model datums."""

from xml.etree import ElementTree as ET

from .domain import Geometry, View


def render(geometry: Geometry, views: list[View]) -> bytes:
    root = ET.Element(
        "svg",
        xmlns="http://www.w3.org/2000/svg",
        viewBox="0 0 960 640",
        width="960",
        height="640",
        role="img",
    )
    ET.SubElement(root, "title").text = "STEP review: third-angle orthographic projections"

    def label(x: int, y: int, text: str, size: int = 14, ink: str = "#29383c") -> None:
        ET.SubElement(
            root,
            "text",
            {
                "x": str(x),
                "y": str(y),
                "fill": ink,
                "font-family": "sans-serif",
                "font-size": str(size),
            },
        ).text = text

    ET.SubElement(root, "rect", width="960", height="640", fill="#fafcfc")
    ET.SubElement(
        root,
        "path",
        d="M32 80H928 M32 328H928 M480 98V564 M32 576H928",
        fill="none",
        stroke="#c7d2d4",
    )
    label(32, 36, "STEP / REVIEW", 24)
    label(32, 62, "ORTHOGRAPHIC INSPECTION", 13, "#28655c")
    label(726, 54, "01    /    GEOMETRY", 16)
    dx, dy, dz = geometry.size_mm
    # Each cell reserves a 392 x 174 model area below its label.
    scale = min(392 / dx, 392 / dy, 174 / dy, 174 / dz)
    mx, my, mz = (
        lo + (hi - lo) / 2 for lo, hi in zip(geometry.min_mm, geometry.max_mm, strict=True)
    )
    cells = {"TOP": (252, 208, mx, my), "FRONT": (252, 460, mx, mz), "RIGHT": (708, 460, my, mz)}
    for index, view in enumerate(views, 1):
        cx, cy, ox, oy = cells[view.name]
        label(cx - 212, cy - 99, f"0{index}  /  {view.name}", 14, "#28655c")
        group = ET.SubElement(
            root,
            "g",
            id=view.name.lower(),
            fill="none",
            stroke="#162e34",
            attrib={"stroke-width": "1.8", "stroke-linejoin": "round", "stroke-linecap": "round"},
        )
        for path in view.paths:
            coords = [f"{cx + (x - ox) * scale:.3f},{cy - (y - oy) * scale:.3f}" for x, y in path]
            ET.SubElement(group, "path", d="M" + " L".join(coords))

    label(512, 109, "SOLID PROPERTIES", 14, "#28655c")
    for i, (key, value) in enumerate(
        (
            ("X / Y / Z", " x ".join(f"{v:.4g}" for v in geometry.size_mm) + " mm"),
            ("VOLUME", f"{geometry.volume_mm3:.6g} mm^3"),
            ("SURFACE", f"{geometry.area_mm2:.6g} mm^2"),
            ("TOPOLOGY", f"{geometry.faces} faces / {geometry.edges} edges"),
        )
    ):
        label(512, 157 + 42 * i, key, 13)
        label(638, 157 + 42 * i, value, 18)
    label(32, 611, "THIRD ANGLE   /   VISIBLE EDGES   /   NOT TO PRINT SCALE", 14)
    label(699, 611, "REVIEW ONLY    /    1 OF 1", 14)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
