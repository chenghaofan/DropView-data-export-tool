"""Export DropView (MTLa/MTC/MTCD) XML files produced by PalmSens/DropSens potentiostats."""
from __future__ import annotations

import argparse
import csv
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass
class CurveData:
    name: str
    potentials: List[str]
    currents: List[str]


def _split_values(raw: str | None) -> List[str]:
    """Split the comma-separated block into trimmed string values."""
    if not raw:
        return []
    cleaned = raw.replace("\r", "").replace("\n", "")
    values = [chunk.strip() for chunk in cleaned.split(",")]
    return [value for value in values if value]


def _extract_curves(xml_path: Path) -> List[CurveData]:
    """Parse the XML file and return every curve that has potential/current data."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    curves: List[CurveData] = []

    for curve in root.findall(".//curve"):
        name = curve.findtext("name", default="Unnamed curve")
        points = curve.find("points")
        if points is None:
            continue

        potentials = _split_values(points.findtext("potential"))
        currents = _split_values(points.findtext("i1"))

        if not potentials or not currents:
            # Skip curves without numeric data.
            continue

        if len(potentials) != len(currents):
            print(
                f"Warning: curve '{name}' has {len(potentials)} potentials and "
                f"{len(currents)} currents. Missing entries will be left blank.",
                file=sys.stderr,
            )

        curves.append(CurveData(name=name, potentials=potentials, currents=currents))

    if not curves:
        raise ValueError(f"No usable curves were found in '{xml_path}'.")

    return curves


def _build_csv_rows(curves: List[CurveData]) -> List[List[str]]:
    """Create the matrix of rows that matches the provided CSV example."""
    separator_count = max(len(curves) - 1, 0)
    row_length = len(curves) * 2 + separator_count

    def _add_separator(row: List[str], idx: int) -> None:
        if idx < len(curves) - 1:
            row.append("")

    header_row: List[str] = []
    for idx, curve in enumerate(curves):
        header_row.extend([curve.name, ""])
        _add_separator(header_row, idx)

    spacer_row = [""] * row_length

    column_row: List[str] = []
    for idx, _ in enumerate(curves):
        column_row.extend(["Potential (V)", "Current (uA)"])
        _add_separator(column_row, idx)

    data_rows: List[List[str]] = []
    max_points = max(len(curve.potentials) for curve in curves)
    for point_idx in range(max_points):
        row: List[str] = []
        for idx, curve in enumerate(curves):
            potential = curve.potentials[point_idx] if point_idx < len(curve.potentials) else ""
            current = curve.currents[point_idx] if point_idx < len(curve.currents) else ""
            row.extend([potential, current])
            _add_separator(row, idx)
        data_rows.append(row)

    return [header_row, spacer_row, column_row, *data_rows]


def convert_file(input_path: Path, output_path: Path) -> None:
    curves = _extract_curves(input_path)
    rows = _build_csv_rows(curves)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="") as csvfile:
        writer = csv.writer(csvfile, delimiter=";", quoting=csv.QUOTE_ALL)
        writer.writerows(rows)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export <potential>/<i1> data from a MTLa/MTC XML file to CSV."
    )
    parser.add_argument(
        "inputs",
        nargs="*",
        type=Path,
        help="Paths to .mtla/.mtc/.mtcd files or directories (defaults to current directory).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Destination CSV path (only valid for a single input file).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Directory to place generated CSV files (defaults to alongside each input file).",
    )
    return parser.parse_args()


def _discover_sources(paths: List[Path]) -> List[Path]:
    """Return all MTLa/MTC/MTCD files provided directly or found under directories."""
    allowed_ext = {".mtla", ".mtc", ".mtcd"}
    if not paths:
        paths = [Path.cwd()]

    discovered: List[Path] = []
    seen: set[Path] = set()

    def _add_candidate(candidate: Path) -> None:
        normalized = candidate.resolve()
        if normalized in seen:
            return
        seen.add(normalized)
        discovered.append(candidate)

    for path in paths:
        if path.is_file():
            if path.suffix.lower() in allowed_ext:
                _add_candidate(path)
            continue

        if path.is_dir():
            for candidate in sorted(path.rglob("*")):
                if candidate.is_file() and candidate.suffix.lower() in allowed_ext:
                    _add_candidate(candidate)

    if not discovered:
        raise ValueError(
            "No .mtla/.mtc/.mtcd files were found. Provide explicit paths or "
            "place the script in a directory that contains them."
        )

    return discovered


def main() -> None:
    args = _parse_args()
    try:
        sources = _discover_sources(args.inputs)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    if args.output and len(sources) != 1:
        raise SystemExit("The --output option can only be used with a single input file.")

    output_dir: Path | None = args.output_dir
    if args.output and output_dir:
        raise SystemExit("Choose either --output or --output-dir, not both.")

    failures = []
    for input_path in sources:
        if args.output:
            output_path = args.output
        elif output_dir:
            output_path = output_dir / f"{input_path.stem}.csv"
        else:
            output_path = input_path.with_suffix(".csv")

        try:
            convert_file(input_path, output_path)
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{input_path}: {exc}")
            continue

        print(f"Exported {input_path} -> {output_path}")

    if failures:
        formatted = "\n  ".join(failures)
        raise SystemExit(f"Completed with errors:\n  {formatted}")


if __name__ == "__main__":
    main()
