# DropView MTLa/MTC/MTCD Exporter

This repository contains two utilities for working with data exported from DropView (PalmSens/DropSens potentiostats):

- `convert_mt_to_csv.py`: Converts MTLa/MTC/MTCD files to the RRDE-style CSV layout used in the provided example.
- `batch_CV_extractor_CF_v3-dv.py`: Reads those CSVs (or any DropView CSV with paired `Potential (V)`/`Current` columns), splits each channel into its own file, and copies the last complete cycle per label.

## Requirements

- **Python**: Version 3.10 or newer. The script uses features such as `dataclasses`, type hints, and Ice Cream's modern standard library APIs.
- **Operating system**: Tested on Windows but should also run wherever Python 3.10+ is available.

No external packages are required—only the Python standard library.

## Installing Python (if not already installed)

1. Download the Windows installer from <https://www.python.org/downloads/> (choose Python 3.10 or later).
2. Run the installer:
   - Check **"Add Python to PATH"** on the first screen so the `python` command works everywhere.
   - Choose **Customize installation** if you want to change the install location; otherwise, the defaults are fine.
3. Complete the installation and reopen any terminals so they pick up the updated PATH.
4. Verify by running `python --version` in PowerShell or Command Prompt. It should report the version you just installed.

For macOS or Linux, use the platform package manager (e.g., `brew install python@3.11` or `sudo apt install python3.11`) and ensure `python3 --version` shows 3.10+.

## Usage

### `convert_mt_to_csv.py`

Run the script from the directory that contains your MTLa/MTC/MTCD files:

```powershell
python convert_mt_to_csv.py
```

- By default, the script scans the current directory (and subdirectories) for all `.mtla`, `.mtc`, and `.mtcd` files and writes CSV files next to each input.
- Pass explicit files or directories to limit the scope, e.g., `python convert_mt_to_csv.py sample.mtla data\batch_runs`.
- Use `--output-dir exported_csv` to place all generated CSV files into a dedicated folder.
- When converting a single file, `-o custom_name.csv` lets you choose the exact output path.

Each exported CSV gets two columns per curve—`Potential (V)` and `Current (uA)`—matching the DropView layout captured in the provided example. If any curves have mismatched point counts, the script warns you and leaves missing cells blank so the column alignment stays intact.

### `batch_CV_extractor_CF_v3-dv.py`

This helper expects CSV files structured like the ones produced by DropView or by `convert_mt_to_csv.py`. Run it from the folder that contains the CSV files you want to split:

```powershell
python batch_CV_extractor_CF_v3-dv.py
```

Behavior highlights:

- Scans the current directory for every `.csv`.
- Identifies column pairs labeled `Potential (V)` and `Current (A/mA/uA/µA/nA)`; each pair becomes a cleaned CSV with two columns (`Potential (V)`, `Current (A)`).
- Creates `processed_data` and `processed_data/last_cycle` directories to store results.
- Auto-detects disk (`MXN001_1#...`) and ring (`MXN001_2#...`) channels, prepends `DISK_`/`RING_` to their filenames, and copies the last complete cycle per label into `processed_data/last_cycle`.

Tip: Run `convert_mt_to_csv.py` first if your data is still in MTLa/MTC/MTCD form, then feed the generated CSVs to `batch_CV_extractor_CF_v3-dv.py` to split channels and isolate the final cycle automatically.

---

_These tools were developed with coding assistance from the Codex GPT-5 agent._
