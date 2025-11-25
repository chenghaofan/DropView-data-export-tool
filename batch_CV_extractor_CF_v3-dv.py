#!/usr/bin/env python3
import csv
import glob
import shutil
import time
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import pandas as pd

# ──────────── Configuration ─────────────────
script_dir = Path(__file__).resolve().parent

# By default, read data from the script’s folder; change if needed:
data_dir = script_dir
# data_dir = Path("/path/to/my/data")

# Create a subdirectory for processed outputs (one folder per source file)
out_dir = data_dir / "processed_data"
out_dir.mkdir(exist_ok=True)
last_cycle_dir = out_dir / "last_cycle"
last_cycle_dir.mkdir(exist_ok=True)


INVALID_FILENAME_CHARS = set('<>:"/\\|?*')
CURRENT_UNITS = {
    "Current (A)": 1.0,
    "Current (mA)": 1e-3,
    "Current (uA)": 1e-6,
    "Current (µA)": 1e-6,
    "Current (nA)": 1e-9,
}


def load_csv_rows(csv_path: Path) -> List[List[str]]:
    """Read the raw CSV as lists, padding each row so column counts match."""
    with csv_path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle, delimiter=";")
        rows = [row for row in reader]

    if not rows:
        return []

    width = max(len(row) for row in rows)
    for row in rows:
        if len(row) < width:
            row.extend([""] * (width - len(row)))
    return rows


def find_header_row(rows: Sequence[Sequence[str]]) -> int | None:
    """Locate the row that contains the Potential/Current markers."""
    for idx, row in enumerate(rows):
        normalized = [cell.strip() for cell in row]
        if "Potential (V)" not in normalized:
            continue
        if any(cell in CURRENT_UNITS for cell in normalized):
            return idx
    return None


def sanitize_label(raw_label: str, fallback: str, used: set[str]) -> str:
    """Convert a name to a filesystem-safe, unique label."""
    label = raw_label.strip() or fallback
    label = "".join("_" if ch in INVALID_FILENAME_CHARS else ch for ch in label)
    label = label.rstrip(" .") or fallback

    candidate = label
    suffix = 1
    while candidate in used:
        suffix += 1
        candidate = f"{label}_{suffix}"

    used.add(candidate)
    return candidate


def extract_pairs(rows: Sequence[Sequence[str]], header_idx: int) -> List[Tuple[int, int, str, str]]:
    """Determine (Potential, Current) column pairs and their labels."""
    header = [cell.strip() for cell in rows[header_idx]]
    name_row = rows[0]
    pairs: List[Tuple[int, int, str, str]] = []

    for col in range(len(header) - 1):
        if header[col] != "Potential (V)":
            continue
        current_label = header[col + 1]
        if current_label in CURRENT_UNITS:
            label = name_row[col].strip()
            pairs.append((col, col + 1, label, current_label))
    return pairs


def normalize_numeric(cell: str) -> str:
    return cell.strip().replace(",", ".")


def parse_float(cell: str) -> float | None:
    text = normalize_numeric(cell)
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def label_group(label: str) -> str:
    return label.split("#", 1)[0] if "#" in label else label


def label_order(label: str) -> int | None:
    if "#" not in label:
        return None
    suffix = label.split("#", 1)[1]
    digits = "".join(ch for ch in suffix if ch.isdigit())
    return int(digits) if digits else None


pattern = str(script_dir / "*.[cC][sS][vV]")
for csv_path in glob.glob(pattern):
    csv_path = Path(csv_path)
    base_name = csv_path.stem
    print(f"\n=== {csv_path.name} ===")

    rows = load_csv_rows(csv_path)
    if not rows:
        print("  → File is empty; skipping")
        continue

    header_idx = find_header_row(rows)
    if header_idx is None:
        print("  → Could not find the 'Potential (V)'/'Current (uA)' header; skipping")
        continue

    column_pairs = extract_pairs(rows, header_idx)
    if not column_pairs:
        print("  → No Potential/Current column pairs detected; skipping")
        continue

    data_rows = rows[header_idx + 1 :]
    used_labels: set[str] = set()
    exports: List[Dict[str, object]] = []

    for pair_index, (pot_col, cur_col, raw_label, current_label) in enumerate(column_pairs, start=1):
        fallback_label = f"{base_name}_col{pair_index:02d}"
        safe_label = sanitize_label(raw_label, fallback_label, used_labels)
        current_scale = CURRENT_UNITS.get(current_label, 1.0)

        pair_values = []
        for row in data_rows:
            pot = parse_float(row[pot_col])
            cur = parse_float(row[cur_col])
            if pot is None and cur is None:
                continue
            if cur is not None:
                cur = cur * current_scale  # convert to A
            pair_values.append((pot, cur))

        if not pair_values:
            print(f"  → {safe_label}: no data rows found; skipping export")
            continue

        df = pd.DataFrame(pair_values, columns=["Potential (V)", "Current (A)"])
        df.dropna(how="all", inplace=True)

        if df.empty:
            print(f"  → {safe_label}: data reduced to empty after cleaning; skipping export")
            continue

        combined_name = f"{csv_path.stem}_{safe_label}.csv"
        out_file = out_dir / combined_name
        df.to_csv(out_file, index=False)
        print(
            f"  → Saved {combined_name} with {len(df)} rows in {out_dir.relative_to(script_dir)}"
        )

        exports.append(
            {
                "label": safe_label,
                "rows": len(df),
                "path": out_file,
                "group": label_group(safe_label),
                "order": label_order(safe_label),
                "fallback_index": pair_index,
            }
        )

    if not exports:
        continue

    groups_present = {record["group"] for record in exports}
    has_disk_ring = {"MXN001_1", "MXN001_2"}.issubset(groups_present)

    if has_disk_ring:
        print("Attention! Find disk and ring measurements!")
        time.sleep(0)
        for record in exports:
            prefix: str | None = None
            if record["group"] == "MXN001_1":
                prefix = "DISK_"
            elif record["group"] == "MXN001_2":
                prefix = "RING_"

            if not prefix:
                continue

            src_path = record["path"]
            if not isinstance(src_path, Path):
                src_path = Path(src_path)
            dest_path = src_path.with_name(prefix + src_path.name)
            if dest_path.exists():
                dest_path.unlink()
            src_path.rename(dest_path)
            record["path"] = dest_path

    exports_by_group: Dict[str, List[Dict[str, object]]] = {}
    for record in exports:
        exports_by_group.setdefault(record["group"], []).append(record)

    for group, members in exports_by_group.items():
        max_rows = max(m["rows"] for m in members)
        complete_members = [m for m in members if m["rows"] == max_rows]
        if not complete_members:
            continue

        complete_members.sort(
            key=lambda m: (
                0 if m["order"] is not None else 1,
                m["order"] if m["order"] is not None else m["fallback_index"],
            )
        )
        last_complete = complete_members[-1]
        src_path = last_complete["path"]
        dest_path = last_cycle_dir / Path(src_path).name  # type: ignore[arg-type]
        shutil.copyfile(src_path, dest_path)
        print(
            f"  → Copied last complete cycle {last_complete['label']} to {dest_path.relative_to(script_dir)}"
        )
