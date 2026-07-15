# PipeAutomation

Automated, **bidirectional** pipe reverse engineering workflow for Autodesk Fusion 360. Reduces manual pipe measurement and calculation time from **10 minutes to 5 seconds per pipe** (120x speed improvement) — and lets you go the other way too: reconstruct 3D geometry directly from edited THOMAN machine values.

## Overview

**PipeAutomation** is a set of Fusion 360 Python tools developed at **My 2026 Summer Internship** that automate the pipe reverse engineering process in both directions:

- **Forward (`PipeAutomation.py`):** CAD sketch → centerline geometry → THOMAN machine table
- **Reverse (`thoman_to_xyz.py` / `ThomanToXYZ_FusionAddin.py`):** THOMAN machine values → reconstructed 3D centerline

The reverse tool exists because THOMAN values are frequently hand-edited after export (rounding to machine-achievable increments, standardizing a CLR, correcting a value from a fixture test) — this closes the loop by letting you see the geometric effect of an edit before cutting a real pipe.

## Key Features

### Forward: CAD → Machine Values
✅ Automatically extracts centerline geometry from Fusion 360 sketches  
✅ Calculates bend parameters (Length, Rotation, Bend Angle)  
✅ Generates machine-ready instructions for THOMAN bending machines  
✅ Processes each pipe in ~5 seconds (vs. 10 minutes manually)  
✅ 120x speed improvement  
✅ Zero transcription errors

### Reverse: Machine Values → CAD
✅ Reconstructs the 3D centerline directly from THOMAN Start/Rotation/Bend Angle/CLR values  
✅ Validates input geometry and flags physically inconsistent values before building anything  
✅ Round-trip self-check: re-derives THOMAN values from its own output to confirm correctness  
✅ Fusion 360 add-in UI: enter values in a THOMAN-style table, get a live sketch with points and connecting lines placed directly in Fusion  
✅ Standalone script also available for offline testing outside Fusion (XYZ table + Excel export + 3D preview image)

## Installation

### Forward tool (`PipeAutomation.py`)
1. Copy `PipeAutomation.py` to:
```
%APPDATA%\Autodesk\Autodesk Fusion 360\API\Scripts\
```
2. Install openpyxl (admin command prompt):
```bash
"C:\Program Files\Autodesk\webdeploy\production\[HASH]\Python\python.exe" -m pip install openpyxl
```
3. Reload Fusion 360 and run from the Scripts menu

### Reverse tool

**Standalone script** (`thoman_to_xyz.py`) — no Fusion required:
```bash
pip install openpyxl matplotlib
python thoman_to_xyz.py
```

**Fusion 360 add-in** (`ThomanToXYZ_FusionAddin.py`):
1. Copy it to the same Scripts folder as above
2. Reload Fusion 360 and run from the Scripts menu — no extra dependencies needed (uses only the built-in Fusion API)

## Usage

### Forward: generate THOMAN values from a sketch
1. Create/open a Fusion 360 sketch with centerline geometry
2. Run `PipeAutomation` from the Scripts menu
3. Enter: CLR, Part Number, Diameter, Wall Thickness
4. An Excel file is generated on the Desktop with the XYZ coordinate table and THOMAN machine table

### Reverse: reconstruct geometry from THOMAN values
**Standalone script:** edit the `BENDS` list and `PIPE_LENGTH_MM` at the top of `thoman_to_xyz.py` with your (possibly edited) THOMAN values, then run it. Outputs an XYZ table (console + Excel) and a 3D preview image.

**Fusion add-in:** run `ThomanToXYZ_FusionAddin` from the Scripts menu.
1. Popup 1 — enter pipe length (mm) and number of bends
2. Popup 2 — fill in the THOMAN table (Start, Rotation, Bend Angle, CLR per bend, plus CUT)
3. A summary popup shows the resulting XYZ table, and a new sketch (`Thoman_Reconstructed_Centerline`) is created in Fusion with the points connected by lines

> **Note:** THOMAN values only store bend/rotation angles *relative* to the previous bend, never the pipe's absolute orientation in space. The reconstructed shape (every length and angle) is exact, but may come out rotated compared to an original CAD sketch — rotate the result afterward if you need a specific placement.

## Author

**Aziz Moualhi** — INSAT (Instrumentation and Industrial Maintenance, 4th Year)
