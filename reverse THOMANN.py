"""
THOMAN MACHINE VALUES -> XYZ CENTERLINE  (Fusion 360 add-in)
----------------------------------------------------------------------------
Reverse of PipeAutomation.py: instead of reading a sketch and producing a
Thoman table, this reads Thoman machine values typed into a popup and
builds the centerline sketch in Fusion.

WORKFLOW
--------
1. Run this script in Fusion 360 (Scripts and Add-Ins > Run).
2. Popup 1 asks: pipe length (mm) and number of bends.
3. Popup 2 shows a table sized to that many bends, laid out like your
   Thoman sheet (Bend# / Start(mm) / Rotation(deg) / Bend Angle(deg) / CLR),
   plus a CUT field. Fill it in and press OK.
4. A messageBox shows the resulting XYZ table.
5. A new sketch is created on the XY plane with the points placed and
   connected with lines (the reconstructed centerline).

NOTES
-----
- Values entered as shown on the Thoman sheet (Start in mm, matching your
  example: "Bend 1  1200,1  0,000  -13,849  90,000"). Decimal commas or
  dots both work.
- CUT is accepted for layout completeness but does not need separate
  handling: as long as "pipe length" is the header value (which already
  includes any CUT) and "Start" values are exactly as shown (which also
  already include it), the math is self-consistent without extra steps.
- A Thoman table only stores bend angles RELATIVE to the previous bend,
  never the pipe's absolute compass direction. The rebuilt sketch will
  have the exact correct SHAPE (every length/angle matches) but may be
  rotated in space compared to any original CAD sketch. Rotate the
  resulting sketch/body afterwards if you need a specific placement.
"""

import adsk.core
import adsk.fusion
import traceback
import math

# Keep references to event handlers alive for the life of the script
handlers = []

# Carries data from popup 1 -> popup 2
_state = {}

CMD_ID_BASIC = "ThomanToXYZ_BasicInfo"
CMD_ID_TABLE = "ThomanToXYZ_TableInput"


# ─────────────────────────────────────────────────────────────
# CORE MATH (same logic validated in the standalone thoman_to_xyz.py)
# ─────────────────────────────────────────────────────────────

def vadd(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def vscale(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def vdot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def vcross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])
def vlen(a): return math.sqrt(vdot(a, a))
def vnorm(a):
    l = vlen(a)
    if l < 1e-9:
        raise ValueError("Zero-length vector - check your bend/rotation values.")
    return (a[0] / l, a[1] / l, a[2] / l)

def rotate_around_axis(v, axis, angle_deg):
    theta = math.radians(angle_deg)
    axis = vnorm(axis)
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    term1 = vscale(v, cos_t)
    term2 = vscale(vcross(axis, v), sin_t)
    term3 = vscale(axis, vdot(axis, v) * (1 - cos_t))
    return vadd(vadd(term1, term2), term3)


def validate_bends(bends, pipe_length_mm):
    problems = []
    prev_start = pipe_length_mm
    for i, b in enumerate(bends):
        if b["start_mm"] >= prev_start:
            problems.append(
                f"Bend {i + 1}: start={b['start_mm']:.3f} mm is not smaller than "
                f"the previous reference ({prev_start:.3f} mm). Each bend's start "
                f"must be smaller than the one before it (and smaller than the "
                f"pipe length for Bend 1)."
            )
        prev_start = b["start_mm"]
    if problems:
        raise ValueError(
            "INVALID Thoman data - the numbers can't correspond to a real pipe:\n  "
            + "\n  ".join(problems)
        )


def thoman_to_xyz(bends, pipe_length_mm):
    """
    bends: list of dicts {start_mm, rotation_deg, bend_angle_deg, clr_mm}
           in Thoman-table order (Bend 1 first)
    pipe_length_mm: total pipe length in mm (Thoman header value)
    Returns list of (x, y, z) points, mm.
    """
    n_bends = len(bends)
    if n_bends == 0:
        return [(0.0, 0.0, 0.0), (0.0, 0.0, pipe_length_mm)]

    validate_bends(bends, pipe_length_mm)

    rotation = [-b["rotation_deg"] for b in bends]
    bend_angle = [-b["bend_angle_deg"] for b in bends]
    clr = [b["clr_mm"] for b in bends]
    start_mm = [b["start_mm"] for b in bends]

    arc_len = [bend_angle[i] * clr[i] * math.pi / 180.0 for i in range(n_bends)]
    tgt_len = [clr[i] * math.tan(math.radians(bend_angle[i]) / 2.0) for i in range(n_bends)]

    lengths = [0.0] * n_bends
    lengths[0] = pipe_length_mm - start_mm[0]
    for b in range(1, n_bends):
        lengths[b] = start_mm[b - 1] - start_mm[b] - arc_len[b - 1]

    trailing_length = start_mm[-1] - arc_len[-1]

    seglens = [0.0] * (n_bends + 1)
    seglens[0] = lengths[0] + tgt_len[0]
    for b in range(1, n_bends):
        seglens[b] = lengths[b] + tgt_len[b] + tgt_len[b - 1]
    seglens[n_bends] = trailing_length + tgt_len[-1]

    for i, s in enumerate(seglens):
        if s < -1e-6:
            raise ValueError(
                f"INVALID Thoman data - computed segment #{i + 1} length is "
                f"negative ({s:.2f} mm). Check start/angle/CLR values and order."
            )

    D = (0.0, 0.0, 1.0)
    helper = (1.0, 0.0, 0.0) if abs(D[0]) < 0.9 else (0.0, 1.0, 0.0)
    N = vnorm(vcross(D, helper))

    points = [(0.0, 0.0, 0.0)]
    pos = points[0]

    for b in range(n_bends):
        pos = vadd(pos, vscale(D, seglens[b]))
        points.append(pos)
        if b > 0:
            N = rotate_around_axis(N, D, rotation[b])
        D = vnorm(rotate_around_axis(D, N, bend_angle[b]))

    pos = vadd(pos, vscale(D, seglens[n_bends]))
    points.append(pos)

    return points


def parse_float(text, field_name):
    """Accepts either decimal commas or dots."""
    try:
        return float(str(text).strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"'{text}' is not a valid number for {field_name}.")


# ─────────────────────────────────────────────────────────────
# POPUP 2: THOMAN TABLE INPUT
# ─────────────────────────────────────────────────────────────

class TableCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        try:
            cmd = args.command
            inputs = cmd.commandInputs

            bend_count = _state["bend_count"]
            pipe_length_mm = _state["pipe_length_mm"]

            inputs.addTextBoxCommandInput(
                "infoText", "",
                f"THOMAN MACHINE  -  Pipe length: {pipe_length_mm:.3f} mm  -  "
                f"{bend_count} bend(s)\nEnter values exactly as on your Thoman sheet.",
                2, True
            )

            table = inputs.addTableCommandInput(
                "bendTable", "Bend Values", 5, "1:2:2:2:2"
            )
            table.maximumVisibleRows = min(bend_count + 1, 12)

            headers = ["Bend#", "Start(mm)", "Rotation(deg)", "Bend Angle(deg)", "CLR(mm)"]
            for col, htext in enumerate(headers):
                h = table.commandInputs.addTextBoxCommandInput(
                    f"hdr_{col}", "", htext, 1, True
                )
                table.addCommandInput(h, 0, col)

            for row in range(1, bend_count + 1):
                label = table.commandInputs.addTextBoxCommandInput(
                    f"label_{row}", "", f"Bend {row}", 1, True
                )
                table.addCommandInput(label, row, 0)

                start_in = table.commandInputs.addStringValueInput(f"start_{row}", "", "")
                table.addCommandInput(start_in, row, 1)

                rot_in = table.commandInputs.addStringValueInput(
                    f"rot_{row}", "", "0" if row == 1 else ""
                )
                table.addCommandInput(rot_in, row, 2)

                ang_in = table.commandInputs.addStringValueInput(f"ang_{row}", "", "")
                table.addCommandInput(ang_in, row, 3)

                clr_in = table.commandInputs.addStringValueInput(f"clr_{row}", "", "38")
                table.addCommandInput(clr_in, row, 4)

            inputs.addStringValueInput("cutValue", "CUT (mm, optional)", "0")

            on_execute = TableCommandExecuteHandler()
            cmd.execute.add(on_execute)
            handlers.append(on_execute)

        except Exception:
            ui = adsk.core.Application.get().userInterface
            ui.messageBox("Failed building table dialog:\n{}".format(traceback.format_exc()))


class TableCommandExecuteHandler(adsk.core.CommandEventHandler):
    def notify(self, args):
        ui = None
        try:
            app = adsk.core.Application.get()
            ui = app.userInterface
            inputs = args.command.commandInputs

            bend_count = _state["bend_count"]
            pipe_length_mm = _state["pipe_length_mm"]

            bends = []
            for row in range(1, bend_count + 1):
                start_txt = inputs.itemById(f"start_{row}").value
                rot_txt = inputs.itemById(f"rot_{row}").value
                ang_txt = inputs.itemById(f"ang_{row}").value
                clr_txt = inputs.itemById(f"clr_{row}").value

                bends.append({
                    "start_mm": parse_float(start_txt, f"Bend {row} Start"),
                    "rotation_deg": parse_float(rot_txt, f"Bend {row} Rotation"),
                    "bend_angle_deg": parse_float(ang_txt, f"Bend {row} Bend Angle"),
                    "clr_mm": parse_float(clr_txt, f"Bend {row} CLR"),
                })

            # CUT is accepted for layout completeness; no extra math needed
            # (see note at top of file).
            _ = parse_float(inputs.itemById("cutValue").value, "CUT")

            points = thoman_to_xyz(bends, pipe_length_mm)

            # ---- show XYZ popup ----
            msg = "XYZ TABLE (mm)\n\n"
            msg += f"{'POINT':<8}{'X':>12}{'Y':>12}{'Z':>12}\n"
            for i, (x, y, z) in enumerate(points):
                msg += f"P{i + 1:<7}{x:>12.3f}{y:>12.3f}{z:>12.3f}\n"
            msg += ("\nNote: shape/lengths/angles are exact. Absolute orientation "
                    "is arbitrary (Thoman data doesn't store compass heading), so "
                    "the sketch may come out rotated vs. any original CAD sketch.")
            ui.messageBox(msg)

            # ---- build the sketch ----
            design = adsk.fusion.Design.cast(app.activeProduct)
            if not design:
                ui.messageBox("No active Fusion design found - sketch not created.")
                return
            root = design.rootComponent

            sketch = root.sketches.add(root.xYConstructionPlane)
            sketch.name = "Thoman_Reconstructed_Centerline"

            sketch_points = []
            for (x, y, z) in points:
                # Fusion's sketch API works in cm; our points are in mm.
                p = adsk.core.Point3D.create(x / 10.0, y / 10.0, z / 10.0)
                sketch_points.append(p)

            lines = sketch.sketchCurves.sketchLines
            for i in range(len(sketch_points) - 1):
                lines.addByTwoPoints(sketch_points[i], sketch_points[i + 1])

        except ValueError as ve:
            if ui:
                ui.messageBox(str(ve))
        except Exception:
            if ui:
                ui.messageBox("Error building XYZ / sketch:\n{}".format(traceback.format_exc()))


# ─────────────────────────────────────────────────────────────
# POPUP 1: PIPE LENGTH + BEND COUNT
# ─────────────────────────────────────────────────────────────

class BasicCommandCreatedHandler(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        try:
            cmd = args.command
            inputs = cmd.commandInputs

            inputs.addStringValueInput("pipeLength", "Pipe Length (mm)", "1250")
            inputs.addIntegerSpinnerCommandInput("bendCount", "Number of Bends", 1, 50, 1, 3)

            on_execute = BasicCommandExecuteHandler()
            cmd.execute.add(on_execute)
            handlers.append(on_execute)

        except Exception:
            ui = adsk.core.Application.get().userInterface
            ui.messageBox("Failed building basic-info dialog:\n{}".format(traceback.format_exc()))


class BasicCommandExecuteHandler(adsk.core.CommandEventHandler):
    def notify(self, args):
        ui = None
        try:
            app = adsk.core.Application.get()
            ui = app.userInterface
            inputs = args.command.commandInputs

            pipe_length_mm = parse_float(inputs.itemById("pipeLength").value, "Pipe Length")
            bend_count = inputs.itemById("bendCount").value

            if pipe_length_mm <= 0:
                ui.messageBox("Pipe length must be greater than 0.")
                return
            if bend_count < 1:
                ui.messageBox("Number of bends must be at least 1.")
                return

            _state["pipe_length_mm"] = pipe_length_mm
            _state["bend_count"] = int(bend_count)

            # launch popup 2
            cmd_defs = ui.commandDefinitions
            existing = cmd_defs.itemById(CMD_ID_TABLE)
            if existing:
                existing.deleteMe()
            table_cmd_def = cmd_defs.addButtonDefinition(
                CMD_ID_TABLE, "Thoman Machine Values", "Enter bend values"
            )
            on_created = TableCommandCreatedHandler()
            table_cmd_def.commandCreated.add(on_created)
            handlers.append(on_created)
            table_cmd_def.execute()

        except Exception:
            if ui:
                ui.messageBox("Error reading basic info:\n{}".format(traceback.format_exc()))


# ─────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────

def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface

        cmd_defs = ui.commandDefinitions
        existing = cmd_defs.itemById(CMD_ID_BASIC)
        if existing:
            existing.deleteMe()
        basic_cmd_def = cmd_defs.addButtonDefinition(
            CMD_ID_BASIC, "Thoman to XYZ - Pipe Info", "Pipe length and bend count"
        )
        on_created = BasicCommandCreatedHandler()
        basic_cmd_def.commandCreated.add(on_created)
        handlers.append(on_created)

        adsk.autoTerminate(False)
        basic_cmd_def.execute()

    except Exception:
        if ui:
            ui.messageBox("Failed:\n{}".format(traceback.format_exc()))
