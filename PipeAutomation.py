import os
import sys

# Automatically find the directory where this script is running
current_dir = os.path.dirname(os.path.abspath(__file__))

# Tell Fusion 360's Python interpreter to look here for libraries
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# Now you can safely import openpyxl, even on computers without it installed
import openpyxl
import adsk.core, adsk.fusion, traceback  # Your standard Fusion 360 imports
import adsk.core
import adsk.fusion
import traceback
import math
import os
from datetime import datetime
import getpass




# ─────────────────────────────────────────────────────────────
# MATH FUNCTIONS
# ─────────────────────────────────────────────────────────────

def vector_sub(p1, p2):
    return (p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2])


def vector_length(v):
    return math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)


def dot(v1, v2):
    return v1[0] * v2[0] + v1[1] * v2[1] + v1[2] * v2[2]


def cross(v1, v2):
    return (
        v1[1] * v2[2] - v1[2] * v2[1],
        v1[2] * v2[0] - v1[0] * v2[2],
        v1[0] * v2[1] - v1[1] * v2[0],
    )


def points_equal(p1, p2, tolerance=0.01):
    """Check if two points are the same within a small tolerance (mm)."""
    return (abs(p1[0] - p2[0]) < tolerance and
            abs(p1[1] - p2[1]) < tolerance and
            abs(p1[2] - p2[2]) < tolerance)


def line_intersection_3d(p1, d1, p2, d2):
    """
    Find the closest-point intersection of two 3D lines.
    p1, p2: points on each line
    d1, d2: direction vectors of each line
    Returns the intersection point, or None if lines are parallel.
    """
    cross_d = cross(d1, d2)
    cross_len_sq = dot(cross_d, cross_d)
    if cross_len_sq < 1e-9:
        return None  # parallel lines, no unique intersection

    w = (p1[0] - p2[0], p1[1] - p2[1], p1[2] - p2[2])

    a = dot(d1, d1)
    b = dot(d1, d2)
    c = dot(d2, d2)
    d = dot(d1, w)
    e = dot(d2, w)

    denom = a * c - b * b
    if abs(denom) < 1e-9:
        return None

    t1 = (b * e - c * d) / denom
    point_on_line1 = (p1[0] + d1[0] * t1, p1[1] + d1[1] * t1, p1[2] + d1[2] * t1)
    return point_on_line1


def chain_lines_skipping_arcs(lines_data, arcs_data):
    """
    lines_data: list of (start, end) tuples for each straight line
    arcs_data: list of (start, end, center) tuples for each arc/fillet

    Builds an ordered list of TRUE bend points by extending consecutive
    straight lines until they meet (ignoring the fillet curve itself),
    matching the SOP's "extend centerlines to find intersection points" method.

    Robust version: tries connecting at EITHER end of the growing chain,
    and checks BOTH orientations of each candidate line/arc (since Fusion
    stores start/end arbitrarily, not necessarily in pipe-flow order).
    """
    remaining_lines = list(lines_data)
    remaining_arcs = list(arcs_data)

    if not remaining_lines:
        return [], remaining_lines

    ordered_lines = [remaining_lines.pop(0)]

    def try_extend():
        front_point = ordered_lines[0][0]
        back_point = ordered_lines[-1][1]

        # Try extending at the BACK using an arc
        for i, (a_start, a_end, a_center) in enumerate(remaining_arcs):
            for arc_pt, other_arc_pt in [(a_start, a_end), (a_end, a_start)]:
                if points_equal(arc_pt, back_point):
                    for j, (s, e) in enumerate(remaining_lines):
                        if points_equal(s, other_arc_pt):
                            ordered_lines.append((s, e))
                            remaining_lines.pop(j)
                            remaining_arcs.pop(i)
                            return True
                        elif points_equal(e, other_arc_pt):
                            ordered_lines.append((e, s))
                            remaining_lines.pop(j)
                            remaining_arcs.pop(i)
                            return True

        # Try extending at the FRONT using an arc
        for i, (a_start, a_end, a_center) in enumerate(remaining_arcs):
            for arc_pt, other_arc_pt in [(a_start, a_end), (a_end, a_start)]:
                if points_equal(arc_pt, front_point):
                    for j, (s, e) in enumerate(remaining_lines):
                        if points_equal(e, other_arc_pt):
                            ordered_lines.insert(0, (s, e))
                            remaining_lines.pop(j)
                            remaining_arcs.pop(i)
                            return True
                        elif points_equal(s, other_arc_pt):
                            ordered_lines.insert(0, (e, s))
                            remaining_lines.pop(j)
                            remaining_arcs.pop(i)
                            return True

        # Try extending at the BACK directly with a line (no arc between)
        for j, (s, e) in enumerate(remaining_lines):
            if points_equal(s, back_point):
                ordered_lines.append((s, e))
                remaining_lines.pop(j)
                return True
            elif points_equal(e, back_point):
                ordered_lines.append((e, s))
                remaining_lines.pop(j)
                return True

        # Try extending at the FRONT directly with a line
        for j, (s, e) in enumerate(remaining_lines):
            if points_equal(e, front_point):
                ordered_lines.insert(0, (s, e))
                remaining_lines.pop(j)
                return True
            elif points_equal(s, front_point):
                ordered_lines.insert(0, (e, s))
                remaining_lines.pop(j)
                return True

        return False

    while remaining_lines or remaining_arcs:
        if not try_extend():
            break

    # Step 2: build true bend points by intersecting consecutive line directions
    # P1 = start of first line, Pn = end of last line
    # Interior points = intersection of line i extended with line i+1 extended
    n = len(ordered_lines)
    if n == 0:
        return [], remaining_lines + remaining_arcs

    points = [ordered_lines[0][0]]  # P1 = start of first line

    for i in range(n - 1):
        line_a_start, line_a_end = ordered_lines[i]
        line_b_start, line_b_end = ordered_lines[i + 1]

        dir_a = vector_sub(line_a_start, line_a_end)
        dir_b = vector_sub(line_b_start, line_b_end)

        intersection = line_intersection_3d(line_a_start, dir_a, line_b_start, dir_b)

        if intersection is not None:
            points.append(intersection)
        else:
            points.append(line_a_end)

    points.append(ordered_lines[-1][1])  # Pn = end of last line

    leftover = remaining_lines + remaining_arcs
    return points, leftover

def collect_all_sketches(component, sketch_list, visited_components=None):
    """
    Recursively collects all sketches from the root component
    and every subcomponent.
    """

    if visited_components is None:
        visited_components = set()

    # Avoid duplicates if the same component is used multiple times
    comp_token = component.entityToken

    if comp_token in visited_components:
        return

    visited_components.add(comp_token)

    # Add sketches from this component
    for i in range(component.sketches.count):
        sketch = component.sketches.item(i)
        sketch_list.append(sketch)

    # Visit child components recursively
    for i in range(component.occurrences.count):
        occ = component.occurrences.item(i)

        if occ.component:
            collect_all_sketches(
                occ.component,
                sketch_list,
                visited_components
            )
def calculate_bending_data(points, clr):
    """
    Replicates LRT's exact XYZ_LRA formulas.
    """
    n = len(points)
    if n < 3:
        raise ValueError("Need at least 3 points to compute bends.")

    directions = []
    seglens = []
    for i in range(n - 1):
        v = vector_sub(points[i], points[i + 1])
        directions.append(v)
        seglens.append(vector_length(v))

    num_bends = n - 2

    bend_angles = [None] * num_bends
    tgt_lengths = [None] * num_bends
    arc_lengths = [None] * num_bends
    rotations = [None] * num_bends
    normals = [None] * num_bends

    for b in range(num_bends):
        v_prev = directions[b]
        v_curr = directions[b + 1]
        d = dot(v_prev, v_curr)
        len_prev = vector_length(v_prev)
        len_curr = vector_length(v_curr)

        cos_angle = d / (len_prev * len_curr)
        cos_angle = max(-1.0, min(1.0, cos_angle))
        bend_angle = math.degrees(math.acos(cos_angle))
        bend_angles[b] = bend_angle

        tgt_lengths[b] = clr * math.tan(bend_angle * math.pi / 360)
        arc_lengths[b] = bend_angle * clr * math.pi / 180

        normals[b] = cross(v_prev, v_curr)

        if b == 0:
            rotations[b] = 0.0
        else:
            n_prev = normals[b - 1]
            n_curr = normals[b]
            len_n_prev = vector_length(n_prev)
            len_n_curr = vector_length(n_curr)

            if len_n_prev == 0 or len_n_curr == 0:
                rotations[b] = 0.0
            else:
                cos_rot = dot(n_prev, n_curr) / (len_n_prev * len_n_curr)
                cos_rot = max(-1.0, min(1.0, cos_rot))
                rot_angle = math.degrees(math.acos(cos_rot))

                # More robust rotation sign calculation (like coworker's approach)
                # Check if middle vector points in direction of rotation axis
                rotation_axis = cross(n_prev, n_curr)
                sign = 1.0 if dot(directions[b], rotation_axis) >= 0 else -1.0
                rotations[b] = rot_angle * sign

    lengths = [None] * num_bends
    for b in range(num_bends):
        seg_before = seglens[b]
        tgt_curr = tgt_lengths[b]
        tgt_prev = tgt_lengths[b - 1] if b > 0 else 0.0
        lengths[b] = seg_before - tgt_curr - tgt_prev

    trailing_length = seglens[-1] - tgt_lengths[-1]
    total_length = sum(arc_lengths) + sum(lengths) + trailing_length

    xyz_table = [(f"P{i+1}", points[i][0], points[i][1], points[i][2]) for i in range(n)]

    lra_table = []
    for b in range(num_bends):
        lra_table.append({
            "bend": f"Bend {b+1}",
            "length": lengths[b],
            "rotation": rotations[b],
            "bend_angle": bend_angles[b],
            "clr": clr,
            "arc_length": arc_lengths[b],
        })

    return {
        "xyz_table": xyz_table,
        "lra_table": lra_table,
        "trailing_length": trailing_length,
        "total_length": total_length,
    }

def calculate_thoman_table(lra_result, cut_value=None):
    """
    Converts the base LRA table into THOMAN machine convention.
    
    If cut_value is provided and last bend's start < 250, adds cut_value to all starts.
    """
    lra_table = lra_result["lra_table"]
    total_length = lra_result["total_length"]
    trailing_length = lra_result["trailing_length"]

    thoman_rows = []
    cum_length = 0.0
    cum_arc_prev = 0.0
    for bend in lra_table:
        cum_length += bend["length"]
        start_mm = total_length - cum_length - cum_arc_prev
        thoman_rows.append({
            "bend": bend["bend"],
            "start_mm": start_mm,
            "rotation": -bend["rotation"],
            "bend_angle": -bend["bend_angle"],
            "clr": bend["clr"],
        })
        cum_arc_prev += bend["arc_length"]

    cut_remaining = total_length - cum_length - cum_arc_prev - trailing_length
    
    # Check if adjustment is needed
    adjustment_made = False
    if len(thoman_rows) > 0 and thoman_rows[-1]["start_mm"] < 250:
        if cut_value is not None:
            for row in thoman_rows:
                row["start_mm"] += cut_value
            adjustment_made = True
            cut_value_to_show = cut_value
        else:
            cut_value_to_show = None
    else:
        cut_value_to_show = None

    return thoman_rows, cut_remaining, adjustment_made, cut_value_to_show


# ─────────────────────────────────────────────────────────────
# EXCEL WRITER
# ─────────────────────────────────────────────────────────────

def write_pipe_excel(points, clr, output_path, part_number, cut_value=None, customer="LRT Automotive",
                      material="AISI304", tube_od="45", wall_thickness="1.5", made_by="Aziz Moualhi"):
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side

    result = calculate_bending_data(points, clr)
    thoman_rows, cut_remaining, adjustment_made, cut_value_to_show = calculate_thoman_table(result, cut_value)


    wb = Workbook()
    sheet = wb.active
    sheet.title = "PIPE_BENDING_DATA"

    bold = Font(bold=True)
    title_font = Font(bold=True, size=14)
    thin = Side(style="thin")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal="center")

    row = 1
    sheet.cell(row=row, column=2, value="PIPE BENDING DATA").font = title_font
    row += 2

    # Get today's date
    today_date = datetime.now().strftime("%d/%m/%Y")

    header_fields = [
        ("PART NUMBER:", part_number),
        ("CUSTOMER NAME:", customer),
        ("MATERIAL:", material),
        ("TUBE OD:", tube_od),
        ("WALL THICKNESS:", wall_thickness),
        ("MADE BY:", made_by),
        ("DATE:", today_date),
    ]
    for label, value in header_fields:
        sheet.cell(row=row, column=2, value=label).font = bold
        sheet.cell(row=row, column=3, value=value)
        row += 1

    row += 1
    sheet.cell(row=row, column=2, value="XYZ DATA").font = bold
    row += 1
    headers = ["POINT", "X(mm)", "Y(mm)", "Z(mm)"]
    for col, h in enumerate(headers, start=2):
        c = sheet.cell(row=row, column=col, value=h)
        c.font = bold
        c.border = border
        c.alignment = center
    row += 1

    for point_name, x, y, z in result["xyz_table"]:
        sheet.cell(row=row, column=2, value=point_name).border = border
        sheet.cell(row=row, column=3, value=round(x, 3)).border = border
        sheet.cell(row=row, column=4, value=round(y, 3)).border = border
        sheet.cell(row=row, column=5, value=round(z, 3)).border = border
        row += 1

    row += 2
    sheet.cell(row=row, column=2, value=f"LRA/YBC DATA FOR CLR R{clr}").font = bold
    row += 1
    headers = ["Bend#", "Length(L)_Y Axis(mm)", "Rotation(R)_B Axis(°)", "Bend Angle(A)_C Axis(°)", "CLR"]
    for col, h in enumerate(headers, start=2):
        c = sheet.cell(row=row, column=col, value=h)
        c.font = bold
        c.border = border
        c.alignment = center
    row += 1

    for bend_row in result["lra_table"]:
        sheet.cell(row=row, column=2, value=bend_row["bend"]).border = border
        sheet.cell(row=row, column=3, value=round(bend_row["length"], 3)).border = border
        sheet.cell(row=row, column=4, value=round(bend_row["rotation"], 3)).border = border
        sheet.cell(row=row, column=5, value=round(bend_row["bend_angle"], 3)).border = border
        sheet.cell(row=row, column=6, value=bend_row["clr"]).border = border
        row += 1

    sheet.cell(row=row, column=2, value="--").border = border
    sheet.cell(row=row, column=3, value=round(result["trailing_length"], 3)).border = border
    row += 1

    sheet.cell(row=row, column=2, value="Total length(mm)").font = bold
    sheet.cell(row=row, column=4, value=round(result["total_length"], 1)).font = bold
    row += 2

    sheet.cell(row=row, column=2,
                value="Y = length between bends;     B = rotation between bends;     C = angle of bend").font = Font(italic=True, size=9)
    row += 3

    # ── THOMAN MACHINE TABLE ──
    # Calculate total length for THOMAN header (includes CUT if applied)
    thoman_total = result["total_length"]
    if cut_value_to_show is not None:
        thoman_total += cut_value_to_show
    
    pipe_length_rounded = round(thoman_total)
    sheet.cell(row=row, column=2,
               value=f"THOMAN MACHINE: PIPE Ø{tube_od}x{wall_thickness} Length {pipe_length_rounded}").font = bold
    row += 1
    
    headers = ["Bend#", "Start(mm)", "Rotation(deg)", "Bend Angle(deg)", "CLR"]
    for col, h in enumerate(headers, start=2):
        c = sheet.cell(row=row, column=col, value=h)
        c.font = bold
        c.border = border
        c.alignment = center
    row += 1

    # Helper function to round to 1 decimal place
    def round_thoman(value):
        return round(value, 1)

    for t_row in thoman_rows:
        sheet.cell(row=row, column=2, value=t_row["bend"]).border = border
        sheet.cell(row=row, column=3, value=round_thoman(t_row["start_mm"])).border = border
        sheet.cell(row=row, column=4, value=round_thoman(t_row["rotation"])).border = border
        sheet.cell(row=row, column=5, value=round_thoman(t_row["bend_angle"])).border = border
        sheet.cell(row=row, column=6, value=t_row["clr"]).border = border
        row += 1

    sheet.cell(row=row, column=2, value="CUT").border = border
    if cut_value_to_show is not None:
        sheet.cell(row=row, column=4, value=round_thoman(cut_value_to_show)).border = border
    else:
        sheet.cell(row=row, column=4, value=round_thoman(cut_remaining)).border = border
    row += 2

    sheet.cell(row=row, column=2,
                value="Y = length between bends;     B = rotation between bends;     C = angle of bend").font = Font(italic=True, size=9)

    sheet.column_dimensions["B"].width = 24
    sheet.column_dimensions["C"].width = 20
    sheet.column_dimensions["D"].width = 22
    sheet.column_dimensions["E"].width = 22
    sheet.column_dimensions["F"].width = 10

    wb.save(output_path)
    return result

def transform_point(point, transform):
    p = adsk.core.Point3D.create(point.x, point.y, point.z)
    p.transformBy(transform)
    return p
# ─────────────────────────────────────────────────────────────
# FUSION ADD-IN ENTRY POINT
# ─────────────────────────────────────────────────────────────

def run(context):
    ui = None
    try:
        app = adsk.core.Application.get()
        ui = app.userInterface

        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            ui.messageBox('No active Fusion design found. Please open a file first.')
            return

        root = design.rootComponent

        all_sketches = []
        collect_all_sketches(root, all_sketches)

        if len(all_sketches) == 0:
            ui.messageBox('No sketches found anywhere in this design.')
            return

        # -----------------------------------------------------
        # SHOW ALL SKETCHES AND ASK USER TO CHOOSE
        # -----------------------------------------------------

        sketch_message = 'Available sketches:\n\n'

        for i, sketch in enumerate(all_sketches):

            component_name = sketch.parentComponent.name

            sketch_message += (
            f'{i}: [{component_name}] '
            f'{sketch.name}\n'
            )

        ui.messageBox(sketch_message)

        selection, cancelled = ui.inputBox(
            'Enter the sketch number containing the pipe centerline:',
            'Select Sketch',
            ''
        )

        if cancelled:
            return

        try:
            selected_index = int(selection)

            if selected_index < 0 or selected_index >= len(all_sketches):
                ui.messageBox('Invalid sketch number.')
                return

        except:
            ui.messageBox('Please enter a valid integer.')
            return

        sketch = all_sketches[selected_index]
        # ─────────────────────────────────────────────────────────────
        # ASK USER FOR SKETCH PLANE
        # ─────────────────────────────────────────────────────────────
        
            # ─────────────────────────────────────────────────────────────
        # ASK USER FOR SKETCH PLANE
        # ─────────────────────────────────────────────────────────────
        
    

        # ─────────────────────────────────────────────────────────────
        # ─────────────────────────────────────────────────────────────
        # READ ALL STRAIGHT LINES
        # ─────────────────────────────────────────────────────────────

        lines = sketch.sketchCurves.sketchLines

        if lines.count == 0:
            ui.messageBox(f'No straight lines found in sketch "{sketch.name}".')
            return

        lines_data = []

        transform = sketch.transform

        for i in range(lines.count):    
            line = lines.item(i)

            sp_local = line.startSketchPoint.geometry
            ep_local = line.endSketchPoint.geometry

            sp = transform_point(sp_local, transform)
            ep = transform_point(ep_local, transform)

            start = (sp.x * 10, sp.y * 10, sp.z * 10)
            end   = (ep.x * 10, ep.y * 10, ep.z * 10)

            lines_data.append((start, end))


        # ─────────────────────────────────────────────────────────────
        # READ ALL ARCS
        # ─────────────────────────────────────────────────────────────

        arcs = sketch.sketchCurves.sketchArcs
        arcs_data = []

        for i in range(arcs.count):
            arc = arcs.item(i)

            sp_local = arc.startSketchPoint.geometry
            ep_local = arc.endSketchPoint.geometry
            cp_local = arc.centerSketchPoint.geometry

            sp = transform_point(sp_local, transform)
            ep = transform_point(ep_local, transform)
            cp = transform_point(cp_local, transform)

            start = (sp.x * 10, sp.y * 10, sp.z * 10)
            end   = (ep.x * 10, ep.y * 10, ep.z * 10)
            center = (cp.x * 10, cp.y * 10, cp.z * 10)

            arcs_data.append((start, end, center))


# -----------------------------------------------------
# BUILD INTERSECTION POINTS
# -----------------------------------------------------


        intersection_points, leftover = chain_lines_skipping_arcs(
            lines_data,
            arcs_data
        )

        

      
        # ------------------------------------------------------------
        # LRT convention:
        # Always start the pipe from the side having the shortest
        # straight section.
        # ------------------------------------------------------------
        if len(intersection_points) >= 2:

            first_straight = vector_length(
                vector_sub(intersection_points[0],
                   intersection_points[1])
    )

            last_straight = vector_length(
                vector_sub(intersection_points[-2],
                   intersection_points[-1])
    )

            # If the first straight is longer than the last straight,
            # reverse the whole pipe definition SWAP
            if first_straight > last_straight:
                intersection_points.reverse()
         
        # Normalize points so first point is at origin (0,0,0)
        # This makes the output cleaner regardless of sketch placement
        if len(intersection_points) > 0:
            first_point = intersection_points[0]
            intersection_points = [
                (p[0] - first_point[0], p[1] - first_point[1], p[2] - first_point[2])
                for p in intersection_points
            ]


        if leftover:
            ui.messageBox(
                f'Warning: {len(leftover)} line(s)/arc(s) in sketch "{sketch.name}" '
                'did not connect to the main chain and were ignored.\n\n'
                'Continuing with the connected chain only.'
            )

        if len(intersection_points) < 3:
            ui.messageBox(
                f'Only {len(intersection_points)} points found in sketch "{sketch.name}".\n'
                'Need at least 3 (P1, one bend point, P_end).'
            )
            return

        # -----------------------------------------------------
        # USER INPUTS
        # -----------------------------------------------------
  # ─────────────────────────────────────────────────────────────
        # USER INPUTS (CLR, Part Number, Diameter, Thickness)
        # ─────────────────────────────────────────────────────────────

        clr_input, cancelled = ui.inputBox(
            'Enter the Centerline Radius (CLR) in mm:',
            'CLR Input',
            '100'
        )

        if cancelled:
            return

        clr = float(clr_input)

        part_input, cancelled = ui.inputBox(
            'Enter the Part Number:',
            'Part Number Input',
            'PART_NUMBER_HERE'
        )

        if cancelled:
            return

        diameter_input, cancelled = ui.inputBox(
            'Enter the Pipe Diameter (Ø) in mm:',
            'Pipe Diameter',
            '45'
        )

        if cancelled:
            return

        pipe_diameter = diameter_input

        thickness_input, cancelled = ui.inputBox(
            'Enter the Pipe Wall Thickness in mm:',
            'Pipe Thickness',
            '1.5'
        )

        if cancelled:
            return

        pipe_thickness = thickness_input

        # Get username automatically from PC
        made_by = getpass.getuser()

        

        # ─────────────────────────────────────────────────────────────
        # CHECK IF CUT VALUE IS NEEDED (only if last bend < 250mm)
        # ─────────────────────────────────────────────────────────────
        
        result = calculate_bending_data(intersection_points, clr)
        thoman_rows_check, _, _, _ = calculate_thoman_table(result)
        cut_value_to_use = None
        
        if len(thoman_rows_check) > 0 and thoman_rows_check[-1]["start_mm"] < 260:
            min_cut_value = 260 - thoman_rows_check[-1]["start_mm"]
            
            cut_input, cancelled = ui.inputBox(
                f'Last bend start({thoman_rows_check[-1]["start_mm"]:.3f}mm) is less than 250mm.\n\n'
                f'Minimum CUT value needed: {min_cut_value:.3f}mm\n\n'
                f'Enter CUT value to add (mm):',
                'CUT Value Input',
                f'{min_cut_value:.1f}'
            )
            
            if not cancelled:
                cut_value_to_use = float(cut_input)

        # ─────────────────────────────────────────────────────────────
        # SAVE EXCEL
        # ─────────────────────────────────────────────────────────────

        desktop = os.path.join(os.path.expanduser('~'), 'Desktop')
        output_filename = f'{part_input}_PIPE_BENDING_DATA.xlsx'
        output_path = os.path.join(desktop, output_filename)

        result = write_pipe_excel(
            intersection_points,
            clr,
            output_path,
            part_number=part_input,
            cut_value=cut_value_to_use,
            tube_od=pipe_diameter,
            wall_thickness=pipe_thickness,
            made_by=made_by
        )
        #ui.messageBox(str(sketch.transform.asArray()))
        # -----------------------------------------------------
        # SUMMARY
        # -----------------------------------------------------

        msg = f'Done! Excel file saved to:\n{output_path}\n\n'
        msg += f'Sketch used: "{sketch.name}"\n'
        msg += f'Lines: {lines.count}, Arcs: {arcs.count}\n'
        msg += f'Bend points found: {len(intersection_points)}\n'
        msg += f'Bends calculated: {len(result["lra_table"])}\n'
        msg += f'Total length: {result["total_length"]:.3f} mm'

        ui.messageBox(msg)

    except:
        if ui:
            ui.messageBox('Error:\n{}'.format(traceback.format_exc()))