# Broadsign Creator — Django Tool

## What it does
Takes a CSV with Display Unit details, then for each row:
1. **Creates a Display Unit** (`POST /display_unit/v5`)
2. **Creates a Day Part** (`POST /day_part/v5`) linked to the new DU, with minute-mask derived from the `opening_hour` column
3. **Creates one or more Frames / Skins** (`POST /skin/v5`) linked to the new Day Part

A final **Excel report** is generated and available for download.

---

## CSV format
| Column | Example |
|---|---|
| `display_unit_name` | `4503-014-4400-01_1234863099` |
| `address` | `Morrisons Ipswich, Sproughton Road, IP1 5AF` |
| `opening_hour` | `Sunday 10:00:00 16:00:00^Monday 07:00:00 22:00:00^…` |
| `display_type_id` | `237752386` |
| `loop_policy_id` | `685833699` |
| `no_of_frames` | `1` |
| `frame_names` | `A` (use `\|` as separator for multiple: `A\|B`) |

---

## Installation & run

```bash
pip install -r requirements.txt
python manage.py runserver 8000
```

Then open **http://localhost:8000** in your browser.

---

## Usage
1. Paste your **Bearer token** (shown masked — click the eye icon to reveal)
2. Enter your **Domain ID**
3. Browse to or drag-and-drop your **CSV file**
4. Click **Run Creator**
5. Monitor the live log, then download the **Excel report** when done

---

## Output Excel columns
| Name | Display Unit ID | Day Part ID | Frame ID(s) | Status |
