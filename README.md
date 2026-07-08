# PipeAutomation

Automated pipe reverse engineering workflow for Autodesk Fusion 360. Reduces manual pipe measurement and calculation time from **10 minutes to 5 seconds per pipe** (120x speed improvement).

## Overview

**PipeAutomation** is a Fusion 360 Python add-in developed at **LRT Innovation Labs** that automates the pipe reverse engineering process.

## Key Features

✅ Automatically extracts centerline geometry from Fusion 360 sketches  
✅ Calculates bend parameters (Length, Rotation, Bend Angle)  
✅ Generates machine-ready instructions for THOMAN bending machines  
✅ Processes each pipe in ~5 seconds (vs. 10 minutes manually)  
✅ 120x speed improvement  
✅ Zero transcription errors  

## Installation

1. Copy `PipeAutomation.py` to:
2. Install openpyxl (admin command prompt):
```bash
   "C:\Program Files\Autodesk\webdeploy\production\[HASH]\Python\python.exe" -m pip install openpyxl
```

3. Reload Fusion 360 and run from Scripts menu

## Usage

1. Create/open a Fusion 360 sketch with centerline geometry
2. Run PipeAutomation from Scripts menu
3. Enter: CLR, Part Number, Diameter, Wall Thickness
4. Excel file is generated on Desktop with XYZ coordinates and THOMAN machine table

## Author

**Aziz Moualhi** — LRT Innovation Labs  
INSAT (Instrumentation and Industrial Maintenance, 4th Year)

## Supervisor

**Adel Ayari** — LRT Innovation Labs, Tunis
