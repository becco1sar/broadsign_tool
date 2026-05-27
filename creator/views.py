import csv, io, os
from pathlib import Path
from datetime import datetime
import requests
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from django.shortcuts import render
from django.http import HttpResponse, JsonResponse, FileResponse, Http404
from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from .broadsign_api import create_display_unit, create_day_part, create_frame, update_day_part


def index(request):
    return render(request, "creator/index.html")


@csrf_exempt
def run(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST only"}, status=405)

    token     = request.POST.get("token", "").strip()
    domain_id = request.POST.get("domain_id", "").strip()
    csv_file  = request.FILES.get("csv_file")

    if not token:
        return JsonResponse({"error": "Bearer token is required."}, status=400)
    if not domain_id:
        return JsonResponse({"error": "Domain ID is required."}, status=400)
    if not csv_file:
        return JsonResponse({"error": "CSV file is required."}, status=400)

    try:
        domain_id = int(domain_id)
    except ValueError:
        return JsonResponse({"error": "Domain ID must be an integer."}, status=400)

    # ── parse CSV ────────────────────────────────────────────────────────────
    try:
        text    = csv_file.read().decode("utf-8-sig")
        reader  = csv.DictReader(io.StringIO(text))
        rows    = list(reader)
    except Exception as e:
        return JsonResponse({"error": f"CSV parse error: {e}"}, status=400)

    required_cols = {"display_unit_name", "address", "opening_hour",
                     "display_type_id", "loop_policy_id", "no_of_frames", "frame_names"}
    if not required_cols.issubset(set(reader.fieldnames or [])):
        return JsonResponse(
            {"error": f"CSV missing columns. Required: {required_cols}"},
            status=400,
        )

    # ── process each row ─────────────────────────────────────────────────────
    results = []
    errors  = []

    for i, row in enumerate(rows, start=2):          # row 1 = header
        name          = row["display_unit_name"].strip()
        address       = row["address"].strip()
        opening       = row["opening_hour"].strip()
        frame_names_s = row["frame_names"].strip()

        try:
            display_type_id = int(row["display_type_id"])
            loop_policy_id  = int(row["loop_policy_id"])
            # no_of_frames    = int(row["no_of_frames"])
        except ValueError as e:
            errors.append({"row": i, "name": name, "error": str(e)})
            continue
        frame_name_list = [f.strip() for f in frame_names_s.split(",") if f.strip()]
        # # pad / trim to no_of_frames
        # while len(frame_name_list) < no_of_frames:
        #     frame_name_list.append(f"Frame_{len(frame_name_list)+1}")
        # frame_name_list = frame_name_list[:no_of_frames]

        # 1. Create Display Unit
        try:
            du = create_display_unit(token, name, address,
                                     display_type_id, domain_id)
            du_id = du.get("id")
        except requests.HTTPError as e:
            errors.append({"row": i, "name": name, "error": f"DU creation: {e} – {e.response.text[:200]}"})
            continue
        except Exception as e:
            errors.append({"row": i, "name": name, "error": f"DU creation: {e}"})
            continue

        # 2. Create Day Part
        try:
            dp_name = f"{name}_daypart"
            dp = create_day_part(token, dp_name, domain_id, du_id, opening)
            dp_id = dp.get("id")

            # Update Day Part with minute mask
            update_day_part(token, dp_id, dp_name, domain_id, opening)
        except requests.HTTPError as e:
            errors.append({"row": i, "name": name, "error": f"DayPart creation/update: {e} – {e.response.text[:200]}"})
            continue
        except Exception as e:
            errors.append({"row": i, "name": name, "error": f"DayPart creation/update: {e}"})
            continue

        # 3. Create Frame(s) / Skin(s)
        frame_ids = []

        for fname in frame_name_list:
            try:
                sk = create_frame(token, fname, domain_id, dp_id, loop_policy_id)
                print(sk) #DEBUG
                frame_ids.append(sk.get("id"))
                print(frame_ids) #DEBUG
            except requests.HTTPError as e:
                errors.append({"row": i, "name": name,
                               "error": f"Frame '{fname}': {e} – {e.response.text[:200]}"})
            except Exception as e:
                errors.append({"row": i, "name": name, "error": f"Frame '{fname}': {e}"})

        results.append({
            "row":           i,
            "name":          name,
            "display_unit_id": du_id,
            "day_part_id":   dp_id,
            "frame_ids":     frame_ids,
        })

    # ── build Excel ──────────────────────────────────────────────────────────
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Created Items"

    header_font  = Font(bold=True, color="FFFFFF", size=11)
    header_fill  = PatternFill("solid", fgColor="01696F")
    center       = Alignment(horizontal="center", vertical="center")
    thin         = Side(style="thin", color="D4D1CA")
    border       = Border(left=thin, right=thin, top=thin, bottom=thin)
    alt_fill     = PatternFill("solid", fgColor="F0F9F9")

    headers = ["Name", "Display Unit ID", "Day Part ID", "Frame IDs", "Status"]
    ws.append(headers)
    for col, cell in enumerate(ws[1], 1):
        cell.font      = header_font
        cell.fill      = header_fill
        cell.alignment = center
        cell.border    = border

    # success rows
    for r in results:
        frame_str = ", ".join(str(f) for f in r["frame_ids"])
        ws.append([r["name"], r["display_unit_id"], r["day_part_id"],
                   frame_str, "✅ Success"])

    # error rows
    for e in errors:
        ws.append([e.get("name", ""), "", "", "", f"❌ {e['error']}"])

    # style data rows
    for row_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
        fill = alt_fill if row_idx % 2 == 0 else None
        for cell in row:
            cell.border    = border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if fill:
                cell.fill = fill

    # column widths
    col_widths = [45, 18, 14, 35, 30]
    for i, w in enumerate(col_widths, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ws.row_dimensions[1].height = 22

    # save
    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"broadsign_output_{ts}.xlsx"
    out_path = settings.MEDIA_ROOT / filename
    wb.save(out_path)

    return JsonResponse({
        "success":  True,
        "created":  len(results),
        "errors":   len(errors),
        "results":  results,
        "error_list": errors,
        "filename": filename,
    })


def download_file(request, filename):
    path = settings.MEDIA_ROOT / filename
    if not path.exists():
        raise Http404("File not found")
    response = FileResponse(open(path, "rb"),
                            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
