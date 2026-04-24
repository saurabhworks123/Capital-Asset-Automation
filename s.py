# from pathlib import Path
# from flask import Flask, request, send_from_directory, jsonify, send_file, abort
# from werkzeug.utils import secure_filename
# import os
# import pandas as pd
# import fitz
# import cv2
# import numpy as np
# import base64
# from PIL import Image
# from typing import List, Dict, Any
# import json
# import io
# import logging
# import PyPDF2
# from datetime import datetime
# from utils.pdf_utils import extract_table_from_pdf, convert_pdf_to_markdown, markdown_to_excel
# from utils.excel_utils import process_gl_file, get_ca_add_del_columns
# from utils.variance_utils import preprocess_excel_data, calculate_variance, generate_pdf_to_gl_mapping_with_gemini, generate_pdf_to_listing_mapping_with_gemini
# from concurrent.futures import ThreadPoolExecutor, as_completed
# import time
# import re
# from openpyxl import Workbook
# from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
# from openpyxl.utils import get_column_letter
# from io import BytesIO
# import ast
# from functools import reduce
# import google.generativeai as genai
# from dotenv import load_dotenv
# from rag_system import CategoryRAG

# load_dotenv()

# app = Flask(__name__)
# UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploaded_data')
# INDEX_HTML = os.path.join(os.path.dirname(__file__), 'i.html')
# app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
# app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB

# CARDS_FILE = os.path.join(os.path.dirname(__file__), 'cards.json')

# GEMINI_API_KEY = os.getenv("GOOGLE_API_KEY")
# if not GEMINI_API_KEY:
#     raise ValueError("GOOGLE_API_KEY not found in environment variables or .env file.")

# # configure Gemini
# genai.configure(api_key=GEMINI_API_KEY)
# model = genai.GenerativeModel("gemini-2.5-flash")
# model1 = genai.GenerativeModel("gemini-3-flash-preview")

# # Configure logging
# logging.basicConfig(level=logging.DEBUG)
# log_dir = "./logs"
# log_file = os.path.join(log_dir, "cap_logs.log")
# if not os.path.exists(log_dir):
#     os.makedirs(log_dir)
# logger = logging.getLogger("Capital_Asset")
# logger.setLevel(logging.INFO)
# logger.handlers.clear()
# fh = logging.FileHandler(log_file, mode='a')
# fh.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
# logger.addHandler(fh)
# logger.propagate = False
# logger.info("Logging initialized. Starting Flask server.")

# if not os.path.exists(UPLOAD_FOLDER):
#     os.makedirs(UPLOAD_FOLDER)


# def load_cards():
#     if not os.path.exists(CARDS_FILE):
#         return []
#     with open(CARDS_FILE, 'r', encoding='utf-8') as f:
#         try:
#             return json.load(f)
#         except Exception:
#             return []

# def save_cards(cards):
#     with open(CARDS_FILE, 'w', encoding='utf-8') as f:
#         json.dump(cards, f)


# def detect_amount_columns(headers: list[str]) -> list[int]:
#     columns_preview = "\n".join([f"{i}: {h}" for i, h in enumerate(headers)])

#     prompt = f"""
#     You are an expert accountant. Identify the columns that represent a monetary or amount field such as:
#     Amount, Ending Balance, Beginning Balance, Cost, Deletions, Additions, Value, Balance, Amortization, Depreciation.

#     The data columns list (0-based index):
#     {columns_preview}

#     Return ONLY JSON:
#     {{
#         "amount_columns": [indexes...]
#     }}

#     Respond with JSON only.
#     """

#     res = model.generate_content([prompt])
#     raw = res.text.strip()
#     if raw.startswith("```json"):
#         raw = raw[7:-3].strip()
#     try:
#         return json.loads(raw).get("amount_columns", [])
#     except:
#         return []


# from openpyxl.styles import numbers

# def apply_amount_format(sheet, amount_col_indices):
#     for idx in amount_col_indices:
#         col_letter = get_column_letter(idx + 2)  # +2 because your data starts at column B
#         for cell in sheet[col_letter]:
#             if isinstance(cell.value, (int, float)) or (isinstance(cell.value, str) and cell.value.replace(',', '').replace('.', '').isdigit()):
#                 cell.number_format = "#,##0.00"

# # --------------------------- MATERIALITY LOGIC ---------------------------
# MATERIALITY_BRACKETS = [
#     {"lower": 0, "upper": 100000.0, "base": 2500, "pct": 0.02},
#     {"lower": 100000, "upper": 500000.0, "base": 5000, "pct": 0.02},
#     {"lower": 500000, "upper": 1000000.0, "base": 10000, "pct": 0.01},
#     {"lower": 1000000, "upper": 5000000.0, "base": 16000, "pct": 0.009},
#     {"lower": 5000000, "upper": 50000000.0, "base": 28000, "pct": 0.007},
#     {"lower": 50000000, "upper": 500000000.0, "base": 88000, "pct": 0.006},
#     {"lower": 500000000, "upper": np.inf, "base": 185000, "pct": 0.005},
# ]

# def calculate_materiality(benchmark: float) -> float:
#     if benchmark <= 0:
#         return 0.0
#     for row in MATERIALITY_BRACKETS:
#         if row["lower"] < benchmark <= row["upper"]:
#             materiality = row["base"] + (row["pct"] * benchmark)
#             return float((materiality // 1000) * 1000)  # Round down to nearest 1,000
#     return 0.0

# def perform_materiality_calculation(tb_df: pd.DataFrame) -> dict:
#     """
#     Calculates materiality based on Revenue and Total Assets (excluding Land & CIP etc.)
#     Same logic as in investment_tool.py
#     """
#     df = tb_df.copy()
#     df.columns = df.columns.str.strip()

#     # Ensure AMOUNTS is numeric
#     if 'AMOUNTS' not in df.columns:
#         return {"error": "AMOUNTS column missing in TB"}

#     df['AMOUNTS'] = pd.to_numeric(df['AMOUNTS'], errors='coerce').fillna(0)
#     df['Type_lower'] = df.get('Type', '').astype(str).str.lower()
#     df['GL_Title_lower'] = df.get('ACCOUNT_DESCRIPTION', '').astype(str).str.lower()

#     amt = df['AMOUNTS'].abs()  # Use absolute values for benchmark

#     # Revenue
#     revenue_mask = df['Type_lower'].str.contains('revenue|grant', na=False)
#     total_revenue = amt[revenue_mask].sum()
#     logger.info(f"The Toatal revenue: {total_revenue}")

#     # Total Assets
#     asset_mask = df['Type_lower'].str.contains('asset', na=False)
#     total_assets = amt[asset_mask].sum()
#     logger.info(f"The total asset: {total_assets}")

#     # Exclude Land, CIP, etc.
#     exclude_keywords = ['land', 'cip', 'construction in progress', 'construction in process', 'inter fund receivable']
#     exclude_mask = asset_mask & df['GL_Title_lower'].str.contains('|'.join(exclude_keywords), case=False, na=False)
#     land_cip_amount = amt[exclude_mask].sum()
#     logger.info(f"The total land anoumr: {land_cip_amount}")

#     total_assets_adjusted = total_assets - land_cip_amount
#     benchmark = max(total_revenue, total_assets_adjusted)
#     logger.info(f"The benchmark is: {benchmark}")

#     planning_materiality = calculate_materiality(benchmark)
#     logger.info(f"The PM values calculated is: {planning_materiality}")
#     tolerable_misstatement = 0.75 * planning_materiality
#     individual_significance = tolerable_misstatement / 3
#     trivial_level = 0.05 * planning_materiality

#     return {
#         "total_revenue": float(total_revenue),
#         "total_assets": float(total_assets),
#         "land_cip_amount": float(land_cip_amount),
#         "total_assets_adjusted": float(total_assets_adjusted),
#         "benchmark": float(benchmark),
#         "planning_materiality": float(planning_materiality),
#         "tolerable_misstatement": float(tolerable_misstatement),
#         "individual_significance": float(individual_significance),
#         "trivial_level": float(trivial_level),
#     }


# # ---------------------------
# # Styling variables
# # ---------------------------
# header_font = Font(bold=True)
# header_fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
# client_fill = PatternFill(start_color="C0C0C0", end_color="C0C0C0", fill_type="solid")
# row_fill_even = PatternFill(start_color="F8F9F9", end_color="F8F9F9", fill_type="solid")
# row_fill_odd = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
# center_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
# left_wrap = Alignment(horizontal='left', vertical='center', wrap_text=True, shrink_to_fit=True)
# right_wrap = Alignment(horizontal='right', vertical='center', wrap_text=True)
# top_alignment = Alignment(vertical='top', wrap_text=True)
# thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
# blue_font = Font(color="0000FF")
# blue_bold_font = Font(bold=True, color="0000FF")
# gray_accent3_fill = PatternFill(start_color="A6A6A6", end_color="A6A6A6", fill_type="solid")
# thick_border = Border(left=Side(style='thick'), right=Side(style='thick'), top=Side(style='thick'), bottom=Side(style='thick'))

# # header row constant (start header block at row 2)
# HEADER_ROW = 2

# # ---------------------------
# # Helpers
# # ---------------------------
# def format_fiscal_year(date_str: str) -> str:
#     if not date_str:
#         return ""
#     month_names = ["January","February","March","April","May","June","July","August","September","October","November","December"]
#     try:
#         parts = [p.strip() for p in str(date_str).split("/")]
#         if len(parts) != 3:
#             try:
#                 dt = pd.to_datetime(date_str)
#                 day = dt.day
#                 return dt.strftime(f"%B {day}, %Y")
#             except Exception:
#                 return str(date_str)
#         month_num = int(parts[0])
#         day = int(parts[1])
#         year = parts[2]
#         if not (1 <= month_num <= 12):
#             return date_str
#         month_name = month_names[month_num - 1]
#         day_str = str(day).lstrip("0") if day else "0"
#         return f"{month_name} {day_str}, {year}"
#     except Exception:
#         return str(date_str)

# def apply_thin_border(cell):
#     cell.border = thin_border

# def apply_thick_border(cell):
#     cell.border = thick_border


# def add_header_to_sheet(sheet, start_row, client_name=None, work=None, fiscal_end_year=None):
#         r = start_row
#         sheet.cell(row=r, column=2, value="Client Name:").font = header_font
#         sheet.cell(row=r, column=3, value=client_name).font = header_font
#         r += 1
#         sheet.cell(row=r, column=2, value="Work Paper:").font = header_font
#         sheet.cell(row=r, column=3, value=work).font = header_font
#         r += 1
        
#         if fiscal_end_year:
#             formatted_fiscal_year = format_fiscal_year(fiscal_end_year)
#             sheet.cell(row=r, column=2, value="Fiscal End Year:").font = header_font
#             sheet.cell(row=r, column=3, value=formatted_fiscal_year).font = header_font
#             r += 1
#         r += 1
#         return r

# def _apply_common_column_widths(ws):
#     widths = {
#         1: 4,
#         2: 36,
#         3: 28,  # make column C wider (client value)
#         4: 16,
#         5: 14,
#         6: 16,
#         7: 2,
#         8: 16,
#         9: 14,
#         10: 14,
#     }
#     for idx, w in widths.items():
#         ws.column_dimensions[get_column_letter(idx)].width = w

# # ---------------------------
# # Excel writing - bracket table
# # ---------------------------
# def write_bracket_table_in_place(ws, start_row: int, start_col: int, benchmark: float) -> int:
#     headers = ["Lower Bound","Upper Bound","Base","Percentage","Materiality (if benchmark)"]
#     for i,h in enumerate(headers):
#         c = start_col + i
#         cell = ws.cell(row=start_row, column=c, value=h)
#         cell.font = header_font
#         cell.fill = header_fill
#         cell.alignment = center_alignment
#         apply_thin_border(cell)
#     r = start_row + 1
#     odd = True
#     for br in MATERIALITY_BRACKETS:
#         fill = row_fill_odd if odd else row_fill_even
#         odd = not odd
#         low = br["lower"]; high = br["upper"]; base = br["base"]; pct = br["pct"]
#         # lower
#         cell = ws.cell(row=r, column=start_col, value=float(low)); cell.fill = fill
#         cell.number_format = '#,##0.00'; cell.alignment = right_wrap; apply_thin_border(cell)
#         # upper
#         val = "INF" if np.isinf(high) else float(high)
#         cell = ws.cell(row=r, column=start_col+1, value=val); cell.fill = fill
#         if not np.isinf(high):
#             cell.number_format = '#,##0.00'; cell.alignment = right_wrap
#         else:
#             cell.alignment = center_alignment
#         apply_thin_border(cell)
#         # base
#         cell = ws.cell(row=r, column=start_col+2, value=float(base)); cell.fill = fill
#         cell.number_format = '#,##0.00'; cell.alignment = right_wrap; apply_thin_border(cell)
#         # pct
#         cell = ws.cell(row=r, column=start_col+3, value=float(pct)); cell.fill = fill
#         cell.number_format = '0.00%'; cell.alignment = center_alignment; apply_thin_border(cell)
#         # materiality if benchmark
#         if (low < benchmark) and (benchmark <= high):
#             matval = base + pct * benchmark
#             cell = ws.cell(row=r, column=start_col+4, value=float(matval))
#             cell.number_format = '#,##0.00'; cell.alignment = right_wrap
#         else:
#             cell = ws.cell(row=r, column=start_col+4, value=""); cell.alignment = center_alignment
#         cell.fill = fill; apply_thin_border(cell)
#         r += 1
#     return 1 + len(MATERIALITY_BRACKETS)

# # ---------------------------
# # Write TB Formatted sheet: copy TB data and summary table (summary placed with 2-column gap)
# # ---------------------------
# def write_tb_formatted_sheet(wb: Workbook, tb_df: pd.DataFrame, results: dict, sheet_name: str = "TB Formatted"):
#     ws = wb.create_sheet(sheet_name)
#     rupee_fmt = '#,##0.00_);(#,##0.00)'
#     # 1) Write TB dataframe starting at row 1, column A
#     headers = tb_df.columns.tolist()
#     for c_idx, h in enumerate(headers, 1):
#         cell = ws.cell(row=1, column=c_idx, value=h)
#         cell.font = header_font
#         cell.fill = header_fill
#         cell.alignment = center_alignment
#         apply_thin_border(cell)

#     # Write data rows
#     for r_idx, row in enumerate(tb_df.itertuples(index=False), start=2):
#         for c_idx, value in enumerate(row, 1):
#             cell = ws.cell(row=r_idx, column=c_idx, value=value)

#             if isinstance(value, (int, float, np.floating, np.integer)):
#                 cell.number_format = rupee_fmt
#                 cell.alignment = right_wrap
#             else:
#                 cell.alignment = left_wrap
#             apply_thin_border(cell)

#     # Auto-adjust the TB data columns widths
#     max_tb_cols = len(headers)
#     for col in ws.columns:
#         max_length = 0
#         col_letter = col[0].column_letter
#         for cell in col:
#             try:
#                 v = str(cell.value) if cell.value is not None else ""
#             except Exception:
#                 v = ""
#             if len(v) > max_length:
#                 max_length = len(v)
#         ws.column_dimensions[col_letter].width = min(max(10, max_length + 2), 60)

#     # 2) Build the summary table placed two blank columns to the right of the TB table
#     # Determine start column: TB uses columns 1..max_tb_cols -> leave 2 blank columns -> start at max_tb_cols + 3
#     summary_start_row = 2
#     summary_start_col = max_tb_cols + 3  # this leaves exactly two blank columns between TB table and summary

#     # Summary table header
#     table_headers = ["Row Labels", "Sum of Net Amount", "Less_Land", "AMOUNT"]
#     for i, h in enumerate(table_headers):
#         cell = ws.cell(row=summary_start_row, column=summary_start_col + i, value=h)
#         cell.font = header_font
#         cell.fill = header_fill
#         cell.alignment = center_alignment
#         apply_thin_border(cell)

#     # Aggregate sums by Type (case-insensitive normalized)
#     # NOTE: we now use 'Type' and 'Amount' column names after renaming
#     logger.info(f"The columns in the tb df are: {tb_df.columns.tolist()}")
#     tb_df['Type_norm'] = tb_df['Type'].astype(str).str.strip().str.title()
#     group = tb_df.groupby('Type_norm', dropna=False)['AMOUNT'].apply(lambda s: pd.to_numeric(s, errors='coerce').fillna(0).sum())

#     # Diagnostic prints
#     print("=== DIAGNOSTIC: TB Group index (unique Type_norm values) ===")
#     try:
#         print(list(group.index))
#     except Exception:
#         print("Could not enumerate group.index")
#     print("=== DIAGNOSTIC: group (label -> sum) head ===")
#     try:
#         print(group.head(50).to_dict())
#     except Exception:
#         print("Could not show group values")
#     print("=== DIAGNOSTIC: materiality results values ===")
#     print(" total_assets:", results.get("total_assets"))
#     print(" land_amount:", results.get("land_amount"))
#     print(" total_assets_adjusted:", results.get("total_assets_adjusted"))
#     print(" summary_start_col (numeric):", summary_start_col)
#     print(" summary_start_col (letter):", get_column_letter(summary_start_col))
#     print(" max_tb_cols:", max_tb_cols)
#     print("=== END DIAGNOSTIC ===")

#     # Preferred display order (if present)
#     preferred_order = ["Assets", "Equity", "Expenses", "Liability", "Revenue"]
#     present_labels = [lbl for lbl in preferred_order if lbl in group.index]
#     other_labels = [lbl for lbl in group.index if lbl not in present_labels]
#     labels = present_labels + sorted(other_labels)

#     # Use the computed amounts to override for Assets per your instruction
#     total_assets = float(results.get("total_assets", 0.0))
#     land_amount = float(results.get("land_amount", 0.0))
#     total_assets_adjusted = float(results.get("total_assets_adjusted", 0.0))

#     r = summary_start_row + 1
#     for lbl in labels:
#         # Sum of Net Amount normally comes from group
#         sum_net = float(group.get(lbl, 0.0))

#         # For Assets row, override to show total_assets (from calculation),
#         # Less_Land = land_amount, Amount = total_assets_adjusted
#         lbl_lower = str(lbl).strip().lower()
#         # Use tolerant check - if any 'asset' substring present use override
#         if "asset" in lbl_lower:
#             sum_val = total_assets
#             less_land = land_amount
#             amount_val = total_assets_adjusted
#         else:
#             sum_val = sum_net
#             less_land = 0.0
#             amount_val = sum_net

#         # write cells
#         lab_cell = ws.cell(row=r, column=summary_start_col, value=lbl)
#         lab_cell.font = Font(size=11)
#         lab_cell.alignment = left_wrap
#         apply_thin_border(lab_cell)

#         sum_cell = ws.cell(row=r, column=summary_start_col + 1, value=sum_val)
#         sum_cell.number_format = '#,##0.00'
#         sum_cell.alignment = right_wrap
#         apply_thin_border(sum_cell)

#         # Less_Land column - only show for Assets
#         less_cell = ws.cell(row=r, column=summary_start_col + 2, value=(less_land if less_land else None))
#         if less_land:
#             less_cell.number_format = '#,##0.00'
#             less_cell.alignment = right_wrap
#         else:
#             less_cell.value = ""
#             less_cell.alignment = center_alignment
#         apply_thin_border(less_cell)

#         amt_cell = ws.cell(row=r, column=summary_start_col + 3, value=amount_val)
#         amt_cell.number_format = '#,##0.00'
#         amt_cell.alignment = right_wrap
#         apply_thin_border(amt_cell)

#         # alternating row fill
#         if (r - summary_start_row) % 2 == 0:
#             for c in range(summary_start_col, summary_start_col + 4):
#                 ws.cell(row=r, column=c).fill = row_fill_even
#         else:
#             for c in range(summary_start_col, summary_start_col + 4):
#                 ws.cell(row=r, column=c).fill = row_fill_odd

#         r += 1

#     last_row = r - 1
#     # Thick box border around summary table
#     for rr in range(summary_start_row, last_row + 1):
#         for cc in range(summary_start_col, summary_start_col + 4):
#             apply_thick_border(ws.cell(row=rr, column=cc))

#     # Adjust widths for summary columns
#     ws.column_dimensions[get_column_letter(summary_start_col)].width = 18   # Row Labels
#     ws.column_dimensions[get_column_letter(summary_start_col + 1)].width = 18  # Sum
#     ws.column_dimensions[get_column_letter(summary_start_col + 2)].width = 14  # Less_Land
#     ws.column_dimensions[get_column_letter(summary_start_col + 3)].width = 18  # Amount

#     return ws

# # ---------------------------
# # Main workbook writer
# # ---------------------------
# def write_materiality_sheets_to_workbook(wb: Workbook, results: dict,
#                               client_name: str="Client Name", workpaper: str="Preliminary Materiality Worksheet",
#                               fiscal_end_year: str=None, fund_name: str="ENTITY"):
#     """
#     Writes the 'Materiality' and 'TB Formatted' sheets to the provided Workbook (wb).
#     It DOES NOT save the workbook.
#     """
#     # Create the Materiality sheet
#     mat = wb.create_sheet("Materiality")

#     # Put header block starting at HEADER_ROW (row 2)
#     next_row = add_header_to_sheet(mat, HEADER_ROW, client_name=client_name, work=workpaper, fiscal_end_year=fiscal_end_year)

#     # Place fund header AFTER header block (no overlap)
#     start_row = next_row
#     headers = {2:"Fund", 3:"Revenue", 4:"Assets", 5:"Base Amount", 6:"Materiality"}
#     for col_idx, txt in headers.items():
#         cell = mat.cell(row=start_row, column=col_idx, value=txt)
#         cell.font = header_font; cell.fill = header_fill; cell.alignment = center_alignment; apply_thin_border(cell)

#     # Fund row
#     fr = start_row + 1
#     mat.cell(row=fr, column=2, value=fund_name)
#     mat.cell(row=fr, column=3, value=results.get("total_revenue",0.0)).number_format = '#,##0.00'
#     mat.cell(row=fr, column=4, value=results.get("total_assets_adjusted",0.0)).number_format = '#,##0.00'
#     mat.cell(row=fr, column=5, value=results.get("benchmark",0.0)).number_format = '#,##0.00'
#     mat.cell(row=fr, column=6, value=results.get("planning_materiality",0.0)).number_format = '#,##0.00'
#     for c in range(2,7):
#         apply_thin_border(mat.cell(row=fr, column=c))
#         if c in (3,4,5,6):
#             mat.cell(row=fr, column=c).alignment = right_wrap

#     # Note
#     note_row = fr + 1
#     note_cell = mat.cell(row=note_row, column=2, value="The following information details how the above chart was calculated.")
#     note_cell.font = Font(italic=True, size=10)
#     note_cell.alignment = left_wrap
#     apply_thin_border(note_cell)

#     # Planning Materiality heading
#     pm_row = note_row + 1
#     mat.cell(row=pm_row, column=1, value=1).font = Font(bold=True)
#     mat.cell(row=pm_row, column=2, value="Planning Materiality").font = Font(bold=True)
#     mat.cell(row=pm_row, column=2).alignment = left_wrap

#     # Bracket table under planning materiality (columns B..F)
#     bracket_start_row = pm_row + 1; bracket_start_col = 2
#     rows_written = write_bracket_table_in_place(mat, bracket_start_row, bracket_start_col, results.get("benchmark",0.0))
#     after_bracket = bracket_start_row + rows_written

#     # A. Base Amount section after bracket
#     a_row = after_bracket + 1
#     a_cell = mat.cell(row=a_row, column=2, value="A. BASE AMOUNT (larger of total revenues or total assets)")
#     a_cell.font = Font(bold=True); a_cell.alignment = left_wrap

#     tr_row = a_row + 2
#     lab = mat.cell(row=tr_row, column=2, value="Total Revenue"); lab.font = Font(size=11); lab.alignment = left_wrap
#     v = mat.cell(row=tr_row, column=3, value=results.get("total_revenue",0.0)); v.number_format = '#,##0.00'; v.alignment = right_wrap

#     ta_row = tr_row + 1
#     lab = mat.cell(row=ta_row, column=2, value="Total Assets"); lab.font = Font(size=11); lab.alignment = left_wrap
#     v = mat.cell(row=ta_row, column=3, value=results.get("total_assets_adjusted",0.0)); v.number_format = '#,##0.00'; v.alignment = right_wrap

#     base_row = ta_row + 1
#     base_lab = mat.cell(row=base_row, column=2, value="Base Amount"); base_lab.font = Font(bold=True); base_lab.alignment = left_wrap
#     base_val = mat.cell(row=base_row, column=3, value=results.get("benchmark",0.0)); base_val.number_format = '#,##0.00'; base_val.font = Font(bold=True); base_val.alignment = right_wrap

#     # Provide one blank column gap, then place Land label/value beside Base Amount
#     land_label_cell = mat.cell(row=base_row, column=5, value="Land / Special GLs excluded from assets")
#     land_label_cell.font = Font(size=11)
#     land_label_cell.alignment = left_wrap
#     apply_thin_border(land_label_cell)
#     land_val_cell = mat.cell(row=base_row, column=6, value=results.get("land_amount", 0.0))
#     land_val_cell.number_format = '#,##0.00'
#     land_val_cell.font = Font(bold=True)
#     land_val_cell.alignment = right_wrap
#     apply_thin_border(land_val_cell)

#     # Calculations block (kept simple, wrapped labels)
#     calc_row = base_row + 3
#     mat.cell(row=calc_row, column=1, value=2).font = Font(bold=True)
#     calc_lab = mat.cell(row=calc_row, column=2, value="Calculations"); calc_lab.font = Font(bold=True); calc_lab.alignment = left_wrap

#     pm_val_row = calc_row + 2
#     lab = mat.cell(row=pm_val_row, column=2, value="Planning Materiality"); lab.font = Font(size=11); lab.alignment = left_wrap
#     val = mat.cell(row=pm_val_row, column=3, value=results.get("planning_materiality",0.0)); val.number_format = '#,##0.00'; val.font = Font(bold=True); val.alignment = right_wrap

#     tm_row = pm_val_row + 1
#     lab = mat.cell(row=tm_row, column=2, value="Tolerable Misstatement"); lab.font = Font(size=11); lab.alignment = left_wrap
#     val = mat.cell(row=tm_row, column=3, value=results.get("tolerable_misstatement",0.0)); val.number_format = '#,##0.00'; val.alignment = right_wrap
#     fx = mat.cell(row=tm_row, column=4, value="X"); fx.alignment = center_alignment; fx.font = Font(size=11)
#     fv = mat.cell(row=tm_row, column=5, value=0.75); fv.number_format = '0.00'; fv.alignment = center_alignment

#     # Individually Significant block
#     indi_header_row = tm_row + 3
#     mat.cell(row=indi_header_row, column=1, value=3).font = Font(bold=True)
#     h = mat.cell(row=indi_header_row, column=2, value="Individually Significant Items"); h.font = Font(bold=True); h.alignment = left_wrap

#     indi_row = indi_header_row + 2
#     lab = mat.cell(row=indi_row, column=2, value="Individually Significant"); lab.font = Font(size=11); lab.alignment = left_wrap
#     val = mat.cell(row=indi_row, column=3, value=results.get("individual_significance",0.0)); val.number_format = '#,##0.00'; val.alignment = right_wrap
#     fcell = mat.cell(row=indi_row, column=4, value="Factor"); fcell.font = Font(size=11); fcell.alignment = center_alignment
#     desc = mat.cell(row=indi_row, column=5, value="= Tolerable * 0.33"); desc.font = Font(italic=True, size=10); desc.alignment = left_wrap

#     # Trivial Level block
#     trivial_header_row = indi_row + 3
#     mat.cell(row=trivial_header_row, column=1, value=4).font = Font(bold=True)
#     t = mat.cell(row=trivial_header_row, column=2, value="Trivial Level"); t.font = Font(bold=True); t.alignment = left_wrap

#     trivial_row = trivial_header_row + 2
#     lab = mat.cell(row=trivial_row, column=2, value="Trivial Level"); lab.font = Font(size=11); lab.alignment = left_wrap
#     val = mat.cell(row=trivial_row, column=3, value=results.get("trivial_level",0.0)); val.number_format = '#,##0.00'; val.alignment = right_wrap
#     fac = mat.cell(row=trivial_row, column=4, value="Factor"); fac.alignment = center_alignment
#     desc = mat.cell(row=trivial_row, column=5, value="= Planning * 0.05"); desc.font = Font(italic=True, size=10); desc.alignment = left_wrap

#     # Column widths & freeze
#     _apply_common_column_widths(mat)
#     mat.freeze_panes = mat['B{}'.format(HEADER_ROW)]

#     # # Add TB Formatted sheet (copy TB and add summary with 2-column gap)
#     # tb_df = results.get("tb_df", pd.DataFrame())
#     # write_tb_formatted_sheet(wb, tb_df, results, sheet_name="TB Formatted")
    
#     # We do not save, we just write to the workbook.
#     return wb

# def generate_excel_output_capital_assets(
#         variance_df, gl_data, tb_data, card_id, year, ca_addition_df=None, ca_deletion_df=None, pdf_table_df=None,
#         client_name=None, fiscal_end_date=None, 
#         addition_analysis=None, matched_gl_lines=None,   # ← ADD THIS
#         materiality=None # ← ADD THIS PARAMETER
#     ):
#     """
#     Generate an Excel file with borders on tables and Column A fixed to width 20.
#     """
#     wb = Workbook()
    
#     # --- Styles ---
#     header_font = Font(bold=True)
#     header_fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
#     row_fill_even = PatternFill(start_color="F8F9F9", end_color="F8F9F9", fill_type="solid")
#     row_fill_odd = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
#     rupee_fmt = '#,##0.00_);(#,##0.00)'
    
#     # Define the border style
#     thin_border = Border(
#         left=Side(style='thin'), 
#         right=Side(style='thin'), 
#         top=Side(style='thin'), 
#         bottom=Side(style='thin')
#     )

#     # --- Helper Functions ---
#     # def format_fiscal_year(date_str: str) -> str:
#     #     if not date_str:
#     #         return ""
#     #     month_names = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
#     #     try:
#     #         parts = [p.strip() for p in date_str.split("/")]
#     #         if len(parts) != 3:
#     #             return date_str
#     #         month_num = int(parts[0])
#     #         day = int(parts[1])
#     #         year = parts[2]
#     #         if not (1 <= month_num <= 12):
#     #             return date_str
#     #         month_name = month_names[month_num - 1]
#     #         day_str = str(day).lstrip("0") if day else "0"
#     #         return f"{month_name} {day_str}, {year}"
#     #     except Exception:
#     #         return date_str

#     def add_header(sheet, start_row, work=None):
#         r = start_row
#         sheet.cell(row=r, column=2, value="Client Name:").font = header_font
#         sheet.cell(row=r, column=3, value=client_name).font = header_font
#         r += 1
#         sheet.cell(row=r, column=2, value="Work Paper:").font = header_font
#         sheet.cell(row=r, column=3, value=work).font = header_font
#         r += 1
        
#         if fiscal_end_date:
#             formatted_fiscal_year = format_fiscal_year(fiscal_end_date)
#             sheet.cell(row=r, column=2, value="Fiscal End Year:").font = header_font
#             sheet.cell(row=r, column=3, value=formatted_fiscal_year).font = header_font
#             r += 1
#         r += 1
#         return r

#     def format_sheet_layout(sheet):
#         """Sets Column A width to 20 and auto-sizes the rest."""
#         # 1. Set Column A fixed width
#         sheet.column_dimensions['A'].width = 10
        
#         # 2. Auto-size other columns (starting from B)
#         for col in sheet.columns:
#             col_letter = col[0].column_letter
#             if col_letter == 'A': 
#                 continue # Skip A, we set it manually
            
#             max_length = 0
#             for cell in col:
#                 try:
#                     if cell.value:
#                         max_length = max(max_length, len(str(cell.value)))
#                 except:
#                     pass
#             sheet.column_dimensions[col_letter].width = (max_length + 6)


#     # --- Sheet Processing Logic ---

#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     meta_path = os.path.join(card_folder, "meta.json")

#     with open(meta_path, "r") as f:
#         meta_data = json.load(f)

#         pm = meta_data.get("PM")
#         tm = meta_data.get("TM")
#         isi = meta_data.get("ISI")
#         tl = meta_data.get("TL")

#     # 1. Testwork Sheet
#     tw_sheet = wb.create_sheet("Capital Asset Rollforward")
#     row = 2
#     row = add_header(tw_sheet, row, work="Capital Test Work")
#     # --- ADD MATERIALITY SUMMARY TO TESTWORK ---
#     thresholds = [("Materiality", pm), ("TM", tm), ("ISI", isi), ("TL", tl)]
#     for idx, (label, value) in enumerate(thresholds, start=2):
#         if value is not None:
#             label_cell = tw_sheet.cell(row=idx, column=5, value=label)
#             value_cell = tw_sheet.cell(row=idx, column=6, value=value)
#             if isinstance(value_cell.value, (int, float)):
#                 value_cell.number_format = rupee_fmt
#             label_cell.font = blue_font
#             label_cell.border = thin_border
#             value_cell.font = blue_font
#             value_cell.border = thin_border
#             value_cell.number_format = '#,##0.00'

#     tw_sheet.append([])
#     tw_sheet.append([])

#     formatted_fiscal_year = format_fiscal_year(fiscal_end_date) if fiscal_end_date else "N/A"

#     # --- Audit Text Block (with placeholder for Result & Conclusion) ---
#     audit_text_block = [
#         ("Source:", ["We obtained the Asset listings from the client and checked with the GL and TB balances."]),
#         ("Purpose:", ["To test whether capital assets are stated fairly."]),
#         ("Scope:", ["We obtained the fixed assets listing from the client. Then we confirmed beginning balances of listing from PY Audited Report, We also, checked/verified calculation of depreciation, additions/deletions (if, any) with the supporting documentation and cross checked fixed assets balance with the current year trial balance to verify whether listing is in compliance. Depreciation is determined by SL method on the basis of cost and economic life."]),
#         ("Procedure:", [
#             f"For Fiscal year end date: {formatted_fiscal_year}.",
#             "1) Utilizing the GL and evidence provided by the client, we compiled the rollforward of capital assets and associated accumulated depreciation. We then compared the rollforward to the TB and the client's detailed capital asset listing at year-end.",
#             "2) Inquired about the governmental unit's capitalization policy.",
#             "Response from Client: PDW Name, Title, and per review of the client's capitalization policy at PF-B-5, the client capitalizes expenditures with a cost of $5,000.",
#             "3) Inquired whether there have been any changes in depreciation lives or methods.",
#             "Response from Client: PDW Name, Title, and per review of the client's capitalization policy at PF-B-5, there have been no changes in depreciation lives or methods.",
#             "4) Scanned the client's detailed listing of capital assets and depreciation for any material fully depreciated assets. Inquired if any material fully depreciated assets are still in use. See w/p F-1-4.",
#             "Response from Client: PDW Name, Title, all fully depreciated assets are still in use.",
#             "5) Inquired and reviewed available information for possible impairment or declines in the useful lives or service utility of capital assets.",
#             "Results: PDW Name, Title, review of board minutes, and review of all available information, there have been no impairments or declines in useful lives or service utility of capital assets.",
#             "6) Cross-referenced depreciation charged to the various functions. See w/p F-1-4.",
#             "7) We tested capital asset additions of scope at w/p F-2."
#         ]),
#         ("Result & Conclusion :", ["Ending balance as per listing are tie with trial balance, so we consider it for preparation of report and note to FS."])
#     ]

#     # Define fonts once
#     blue_bold_font = Font(color="0000FF", bold=True)   # Blue bold for section headers
#     red_bold_font  = Font(color="FF0000", bold=True)   # Red bold for responses/results

#     for idx, (label, lines) in enumerate(audit_text_block):
#         # Write label + first line
#         tw_sheet.append([None, label, lines[0]])
        
#         # Apply blue bold to the label (Column B)
#         label_cell = tw_sheet.cell(row=row, column=2)
#         label_cell.font = blue_bold_font
#         label_cell.alignment = Alignment(vertical="top")
        
#         # Format text in Column C-J
#         text_cell = tw_sheet.cell(row=row, column=3)
#         text_cell.alignment = Alignment(wrap_text=True, vertical="top")
#         tw_sheet.merge_cells(start_row=row, start_column=3, end_row=row, end_column=10)
#         row += 1

#         # Write remaining lines
#         for line in lines[1:]:
#             line_text = line.strip()
#             is_response = line_text.startswith(("Response from Client:", "Results:"))
            
#             if is_response:
#                 # Split to preserve bold red only on keyword part if desired (optional)
#                 parts = line_text.split(":", 1)
#                 full_text = line_text
#                 tw_sheet.append([None, None, full_text])
#                 cell = tw_sheet.cell(row=row, column=3)
#                 cell.font = red_bold_font
#             else:
#                 tw_sheet.append([None, None, line_text])
#                 cell = tw_sheet.cell(row=row, column=3)
            
#             cell.alignment = Alignment(wrap_text=True, vertical="top")
#             tw_sheet.merge_cells(start_row=row, start_column=3, end_row=row, end_column=10)
#             row += 1

#         # === SPACING RULES ===
#         # Always 1 blank row after each section
#         tw_sheet.append([])
#         row += 1

#         # After "Result & Conclusion :", add ONE MORE blank row → total 2 before table
#         if label.strip() == "Result & Conclusion :":
#             tw_sheet.append([])
#             row += 1

#     # → Now row points exactly where the variance table header should start
#     # (2 full blank rows after conclusion)

#     # Capture result cell for future updates if needed
#     result_text_cell = tw_sheet.cell(row=row - 3, column=3)  # first line of conclusion

#     tw_sheet.append([])
#     row += 1
#     tw_sheet.append([])
#     row += 1

#     # ==============================================================================
#     # LOGIC TO ADD SUBTOTALS AND NET TOTALS (SLICE & CONCAT METHOD)
#     # ==============================================================================

#     if not variance_df.empty:
#         # Identify key separator rows
#         # dep_start = variance_df[variance_df['Description'] == "── Capital assets, being depreciated ──"].index[0]
#         # accdep_start = variance_df[variance_df['Description'] == "── Less: accumulated depreciation ──"].index[0]

#         # Safe lookup for section headers
#         dep_rows = variance_df[variance_df['Description'].str.contains("Capital assets.*being depreciated", na=False, regex=True)]
#         accdep_rows = variance_df[variance_df['Description'].str.contains("accumulated depreciation", na=False, regex=True)]

#         if not dep_rows.empty and not accdep_rows.empty:
#             dep_start = dep_rows.index[0]
#             accdep_start = accdep_rows.index[0]

#         # Helper: subtotal row constructor
#         def subtotal_row(desc, bold=True):
#             row = {col: "" for col in variance_df.columns}
#             row['Description'] = desc
#             return row

#         # Determine row groups BEFORE inserting any rows
#         dep_mask = (variance_df.index > dep_start) & (variance_df.index < accdep_start)
#         accdep_mask = (variance_df.index > accdep_start)

#         # Compute totals
#         dep_sum = variance_df.loc[dep_mask].select_dtypes(include='number').sum()
#         accdep_sum = variance_df.loc[accdep_mask].select_dtypes(include='number').sum()

#         total_dep_row = subtotal_row("Total assets being depreciated")
#         total_accdep_row = subtotal_row("Total accumulated depreciation")
#         net_dep_row = subtotal_row("Total capital assets, being depreciated, net")
#         final_net_row = subtotal_row("Capital assets, net")

#         for col in dep_sum.index:
#             total_dep_row[col] = dep_sum[col]
#             net_dep_row[col] = dep_sum[col] + accdep_sum[col]   # net = cost + (neg acc dep)
#             final_net_row[col] = net_dep_row[col]

#         for col in accdep_sum.index:
#             total_accdep_row[col] = accdep_sum[col]

#         # Define insert positions BEFORE changing dataframe
#         pos_total_dep = accdep_start           # directly before Less: acc dep block
#         pos_total_accdep = len(variance_df)    # end of acc dep section
#         pos_net_dep = pos_total_accdep + 1
#         pos_final_net = pos_net_dep + 1

#         # Insert bottom-to-top so indices stay valid
#         insertions = [
#             (pos_final_net, final_net_row),
#             (pos_net_dep, net_dep_row),
#             (pos_total_accdep, total_accdep_row),
#             (pos_total_dep, total_dep_row),
#         ]

#         for pos, row_data in insertions:
#             variance_df = pd.concat([
#                 variance_df.iloc[:pos],
#                 pd.DataFrame([row_data]),
#                 variance_df.iloc[pos:]
#             ]).reset_index(drop=True)

#         row += 1  # move down to put blank row AFTER totals

        
#     # ==============================================================================
#     # END LOGIC - PROCEED TO WRITE EXCEL
#     # ==============================================================================

#     red_font = Font(color="FF0000")

#     # Define fonts once (outside loop)
#     bold_font       = Font(bold=True)
#     red_font        = Font(color="FF0000")
#     red_bold_font   = Font(color="FF0000", bold=True)
#     normal_font      = Font()  # default

#     # List of keywords that trigger bold in Description column only
#     bold_triggers = [
#         "── Capital assets, being depreciated ──",
#         "── Less: accumulated depreciation ──",
#         "Total assets being depreciated",
#         "Total accumulated depreciation",
#         "Total capital assets, being depreciated, net",
#         "Capital assets, net",
#         "Buildings and improvements",
#         "Vehicles",
#         "Office equipment",
#         "Furniture, machinery and other equipment"
#     ]

#     if not variance_df.empty:
#         headers = list(variance_df.columns)
        
#         # Write empty row + header row (your existing code)
#         for col_idx in range(2, 2 + len(headers)):
#             cell = tw_sheet.cell(row=row, column=col_idx, value="")
#             cell.border = thin_border
#         row += 1

#         for col_idx, header in enumerate(headers, 2):
#             cell = tw_sheet.cell(row=row, column=col_idx, value=header)
#             cell.font = header_font
#             cell.fill = header_fill
#             cell.border = thin_border
#             cell.alignment = Alignment(horizontal='center', vertical='center')
#         row += 1

#         # === MAIN DATA ROW LOOP ===
#         for data_row in variance_df.itertuples(index=False):
#             description_text = str(getattr(data_row, 'Description', data_row[0])).strip()

#             # Determine if THIS row's Description should be bold
#             is_description_bold = any(trigger in description_text for trigger in bold_triggers)

#             for col_idx, value in enumerate(data_row, start=2):  # start at column 2 (B = index, C = first data)
#                 cell = tw_sheet.cell(row=row, column=col_idx, value=value)
#                 if isinstance(cell.value, (int, float)):
#                     cell.number_format = rupee_fmt
#                 cell.border = thin_border
#                 cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd

#                 # Default font
#                 cell.font = normal_font

#                 # 1. Only bold the Description column (column C = col_idx 3) if condition met
#                 if col_idx == 3:  # Column C = Description
#                     if is_description_bold:
#                         cell.font = bold_font

#                 # 2. Special: Red (or red+bold) for "PY FS" in TM column
#                 col_name = variance_df.columns[col_idx - 2]
#                 if col_name == "TM" and str(value).strip() == "PY FS":
#                     cell.font = red_bold_font if is_description_bold else red_font

#                 # Optional: center-align amount columns, etc. (your existing logic)
            
#             row += 1

#         # Detect and apply international format AFTER writing values
#         amount_cols = detect_amount_columns(headers)
#         apply_amount_format(tw_sheet, amount_cols)

#     # Add Tickmarks block below table correctly
#     bold_font = Font(bold=True)
#     red_bold_font = Font(color="FF0000", bold=True)
#     tw_sheet.append([])
#     tw_sheet.append([])

#     tickmarks_row = tw_sheet.max_row + 1
#     tw_sheet.append([None, "Tickmarks:", None])
#     # Make "Tickmarks:" bold
#     tickmarks_cell = tw_sheet.cell(row=tickmarks_row, column=2)
#     tickmarks_cell.font = bold_font

#     pyfs_row = tw_sheet.max_row + 1
#     tw_sheet.append([None, "PY FS", "Materially agrees to prior year audited financial statements."])

#     # Apply red to "PY FS" cell
#     tm_tickmark_cell = tw_sheet.cell(row=pyfs_row, column=2)
#     tm_tickmark_cell.font = red_font
#     tm_tickmark_cell.font = red_bold_font

#     # Adjust column widths
#     format_sheet_layout(tw_sheet)
#     tw_sheet.column_dimensions['C'].width = 50 

#     # --- WRITE MATERIALITY SHEETS TO THE MAIN WORKBOOK ---
#     # Note: 'materiality' from generate_excel_output arguments is the results dict
#     # We assume a default fund_name of 'ENTITY' as it's not passed in
#     write_materiality_sheets_to_workbook(
#         wb, # Pass the existing Workbook
#         results=materiality,
#         client_name=client_name,
#         workpaper="Preliminary Materiality Worksheet", # hardcoded in original `write_materiality_workbook`
#         fiscal_end_year=format_fiscal_year(fiscal_end_date),
#         fund_name="ENTITY" # default as it's not passed to `generate_excel_output`
#     )


#     # 2. GL_Extract Sheet
#     gl_sheet = wb.create_sheet("GL Extract")
#     row = 2
#     row = add_header(gl_sheet, row, work="GL Extract")
#     if gl_data is not None and not gl_data.empty:
#         headers = list(gl_data.columns)
#         for col_idx, header in enumerate(headers, 2):
#             cell = gl_sheet.cell(row=row, column=col_idx, value=header)
#             cell.font = header_font
#             cell.fill = header_fill
#             cell.border = thin_border  # Add Border
#         row += 1
#         for i, data_row in enumerate(gl_data.itertuples(index=False), 1):
#             for col_idx, value in enumerate(data_row, 2):
#                 cell = gl_sheet.cell(row=row, column=col_idx, value=value)
#                 if isinstance(cell.value, (int, float)):
#                     cell.number_format = rupee_fmt
#                 cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
#                 cell.border = thin_border  # Add Border
#             row += 1
#         # Detect and apply international format AFTER writing values
#         amount_cols = detect_amount_columns(headers)
#         apply_amount_format(gl_sheet, amount_cols)
#     format_sheet_layout(gl_sheet)

#     # 3. TB_Extract Sheet
#     tb_sheet = wb.create_sheet("TB Extract")
#     row = 2
#     row = add_header(tb_sheet, row, work="TB Extract")
#     if tb_data is not None and not tb_data.empty:
#         headers = list(tb_data.columns)
#         for col_idx, header in enumerate(headers, 2):
#             cell = tb_sheet.cell(row=row, column=col_idx, value=header)
#             cell.font = header_font
#             cell.fill = header_fill
#             cell.border = thin_border  # Add Border
#         row += 1
#         for i, data_row in enumerate(tb_data.itertuples(index=False), 1):
#             for col_idx, value in enumerate(data_row, 2):
#                 cell = tb_sheet.cell(row=row, column=col_idx, value=value)
#                 if isinstance(cell.value, (int, float)):
#                     cell.number_format = rupee_fmt
#                 cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
#                 cell.border = thin_border  # Add Border
#             row += 1
#         # Detect and apply international format AFTER writing values
#         amount_cols = detect_amount_columns(headers)
#         apply_amount_format(tb_sheet, amount_cols)
#     format_sheet_layout(tb_sheet)

#     # 4. CA_Addition Sheet
#     ca_add_sheet = wb.create_sheet("CA Addition")
#     row = 2
#     row = add_header(ca_add_sheet, row, work="CA Addition")
#     if ca_addition_df is not None and not ca_addition_df.empty:
#         headers = list(ca_addition_df.columns)
#         for col_idx, header in enumerate(headers, 2):
#             cell = ca_add_sheet.cell(row=row, column=col_idx, value=header)
#             cell.font = header_font
#             cell.fill = header_fill
#             cell.border = thin_border  # Add Border
#         row += 1
#         for i, data_row in enumerate(ca_addition_df.itertuples(index=False), 1):
#             for col_idx, value in enumerate(data_row, 2):
#                 cell = ca_add_sheet.cell(row=row, column=col_idx, value=value)
#                 if isinstance(cell.value, (int, float)):
#                     cell.number_format = rupee_fmt
#                 cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
#                 cell.border = thin_border  # Add Border
#             row += 1
#         # Detect and apply international format AFTER writing values
#         amount_cols = detect_amount_columns(headers)
#         apply_amount_format(ca_add_sheet, amount_cols)
#     format_sheet_layout(ca_add_sheet)

#     # 5. CA_Deletion Sheet
#     ca_del_sheet = wb.create_sheet("CA Deletion")
#     row = 2
#     row = add_header(ca_del_sheet, row, work="CA Deletion")
#     if ca_deletion_df is not None and not ca_deletion_df.empty:
#         headers = list(ca_deletion_df.columns)
#         for col_idx, header in enumerate(headers, 2):
#             cell = ca_del_sheet.cell(row=row, column=col_idx, value=header)
#             cell.font = header_font
#             cell.fill = header_fill
#             cell.border = thin_border  # Add Border
#         row += 1
#         for i, data_row in enumerate(ca_deletion_df.itertuples(index=False), 1):
#             for col_idx, value in enumerate(data_row, 2):
#                 cell = ca_del_sheet.cell(row=row, column=col_idx, value=value)
#                 if isinstance(cell.value, (int, float)):
#                     cell.number_format = rupee_fmt
#                 cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
#                 cell.border = thin_border  # Add Border
#             row += 1
#         # Detect and apply international format AFTER writing values
#         amount_cols = detect_amount_columns(headers)
#         apply_amount_format(ca_del_sheet, amount_cols)
#     format_sheet_layout(ca_del_sheet)

#     # 6. CA Addition Analysis Sheet (WITH SUPPORTING GL LINES BELOW EACH ASSET)
#     analysis_sheet = wb.create_sheet("CA Addition Analysis")
#     row = 2
#     row = add_header(analysis_sheet, row, work="CA Addition Analysis")

#     if addition_analysis is not None and not addition_analysis.empty:
#         # Write main analysis headers
#         headers = list(addition_analysis.columns)
#         for col_idx, header in enumerate(headers, 2):
#             cell = analysis_sheet.cell(row=row, column=col_idx, value=header)
#             cell.font = header_font
#             cell.fill = header_fill
#             cell.border = thin_border
#         row += 1

#         # Write main analysis rows
#         for i, data_row in enumerate(addition_analysis.itertuples(index=False), 1):
#             for col_idx, value in enumerate(data_row, 2):
#                 cell = analysis_sheet.cell(row=row, column=col_idx, value=value)
#                 if isinstance(cell.value, (int, float)):
#                     cell.number_format = rupee_fmt
#                 cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
#                 cell.border = thin_border
#             row += 1

#         row+=2

#         # ===============================================
#         # WRITE MATCHED GL LINES GROUPED BY IDENTIFIER
#         # ===============================================
#         if matched_gl_lines is not None and not matched_gl_lines.empty:
#             logger.info("Appending grouped GL lines below analysis table...")

#             grouped = matched_gl_lines.groupby("Matched_Asset_Identifier")

#             for asset_name, group_df in grouped:
#                 # Title Row: Asset Identifier
#                 label_cell = analysis_sheet.cell(row=row, column=2, value=f"Matched_Asset_Identifier: {asset_name}")
#                 label_cell.font = Font(bold=True, color="000080")
#                 # label_cell.fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
#                 analysis_sheet.merge_cells(start_row=row, start_column=2, end_row=row, end_column=10)
#                 row += 1

#                 # Headers for GL rows
#                 gl_headers = group_df.columns.tolist()
#                 for col_idx, h in enumerate(gl_headers, 2):
#                     cell = analysis_sheet.cell(row=row, column=col_idx, value=h)
#                     cell.font = header_font
#                     cell.fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
#                     cell.border = thin_border
#                 row += 1

#                 # Data rows
#                 for _, gl_row in group_df.iterrows():
#                     for col_idx, h in enumerate(gl_headers, 2):
#                         val = gl_row[h]
#                         if h == "AMOUNTS" and isinstance(val, (int, float)):
#                             val = f"{val:,.2f}"
#                         cell = analysis_sheet.cell(row=row, column=col_idx, value=val)
#                         if isinstance(cell.value, (int, float)):
#                             cell.number_format = rupee_fmt
#                         cell.border = thin_border
#                     row += 1

#                 row += 1  # separator blank line

#         # Format amount columns in the main analysis
#         amount_cols = detect_amount_columns(headers)
#         apply_amount_format(analysis_sheet, amount_cols)

#     format_sheet_layout(analysis_sheet)


#     # 7. Audit_Table Sheet
#     audit_sheet = wb.create_sheet("PY Report Extract")
#     row = 2
#     row = add_header(audit_sheet, row, work="PY Report Extract")
#     pdf_table_df = pdf_table_df.rename(columns={'pdf_amount': 'Balance'})
#     if pdf_table_df is not None and not pdf_table_df.empty:
#         headers = list(pdf_table_df.columns)
#         for col_idx, header in enumerate(headers, 2):
#             cell = audit_sheet.cell(row=row, column=col_idx, value=header)
#             cell.font = header_font
#             cell.fill = header_fill
#             cell.border = thin_border  # Add Border
#         row += 1
#         for i, data_row in enumerate(pdf_table_df.itertuples(index=False), 1):
#             for col_idx, value in enumerate(data_row, 2):
#                 cell = audit_sheet.cell(row=row, column=col_idx, value=value)
#                 if isinstance(cell.value, (int, float)):
#                     cell.number_format = rupee_fmt
#                 cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
#                 cell.border = thin_border  # Add Border
#             row += 1
#         # Detect and apply international format AFTER writing values
#         amount_cols = detect_amount_columns(headers)
#         apply_amount_format(audit_sheet, amount_cols)
#     format_sheet_layout(audit_sheet)

#     # Remove default sheet if present
#     if 'Sheet' in wb.sheetnames:
#         wb.remove(wb['Sheet'])
        
#     # Finalize
#     excel_buffer = BytesIO()
#     wb.save(excel_buffer)
#     excel_buffer.seek(0)
#     return excel_buffer

# def fmt_date(col):
#     parsed = pd.to_datetime(col, errors="coerce")
#     formatted = parsed.dt.strftime("%m/%d/%Y")
#     return col.where(parsed.isna(), formatted)

# def subset_sum(nums: list[float], target: float, tol: float = 0.01):
#     # Round to 2 decimals to avoid floating point errors
#     target = round(target, 2)
#     # Only consider positive numbers and those not larger than target + tolerance
#     indexed_nums = [(round(n, 2), i) for i, n in enumerate(nums) if n > 0 and n <= target + tol]
    
#     results = []
#     def backtrack(start, cur_sum, path_indices):
#         if abs(cur_sum - target) <= tol:
#             results.append([nums[i] for i in path_indices])
#             return True # Found one, exit early
        
#         if cur_sum > target + tol or len(results) > 0:
#             return False
            
#         for i in range(start, len(indexed_nums)):
#             val, original_idx = indexed_nums[i]
#             if backtrack(i + 1, cur_sum + val, path_indices + [original_idx]):
#                 return True
#         return False

#     backtrack(0, 0.0, [])
#     return results

# # --- New LLM Function for Document Number Detection ---

# def detect_document_number_column(headers: List[str]) -> int | None:
#     """
#     Given a list of header strings, asks Gemini to return the 0-based index 
#     of the column that represents the 'Document Number' or 'Reference Number'.
#     Returns the index (int) or None if uncertain.
#     """
#     columns_preview = "\n".join([f"{i}: {h}" for i, h in enumerate(headers)])
    
#     prompt = f"""
#     You are an expert financial data processor. You need to identify the column that contains the transaction's unique **Document Number**, **Reference**, **Journal**, or **Check Number** from the list of column headers below. This column typically links a GL entry back to a source document.

#     Here is a list of column headers (0-based index):
#     {columns_preview}

#     Return ONLY a JSON object mapping the standardized field name to its column index (integer) or null if not found.

#     {{
#       "Document_Number": <index|null>
#     }}

#     ---
#     Respond strictly with a valid JSON object and no other text.
#     """

#     res = _call_gemini(prompt)
    
#     if isinstance(res, dict) and "Document_Number" in res:
#         v = res.get("Document_Number")
#         if isinstance(v, (int, float)):
#             try:
#                 # Ensure the index is a valid integer
#                 index = int(v)
#                 if 0 <= index < len(headers):
#                     return index
#             except Exception:
#                 pass
    
#     return None

# # --- End New LLM Function ---

# def get_capital_asset_descriptions_via_llm(map_descriptions: list[str]) -> list[str]:
#     """
#     Uses Gemini to classify which Map_Description values relate to capital/fixed assets.
#     Falls back to keyword matching if the LLM call fails.
#     """
#     FALLBACK_KEYWORDS = [
#         "property and equipment", "fixed assets", "capital assets",
#         "machinery", "vehicles", "building", "land"
#     ]

#     if not map_descriptions:
#         return []

#     descriptions_text = "\n".join(f"- {d}" for d in map_descriptions)

#     prompt = f"""You are an expert accountant specializing in capital asset identification.

#     Below is a list of account Map_Description values from a Trial Balance (TB).
#     Your task: identify which of these descriptions relate to capital assets / fixed assets
#     (e.g. property, plant & equipment, machinery, vehicles, buildings, land, leasehold improvements,
#     construction in progress, intangible assets, etc.)

#     IMPORTANT EXCLUSIONS - Do NOT include descriptions related to:
#     - Investments (stocks, bonds, securities, mutual funds, portfolios, investment pools) or any financial assets that are not capital assets and contain investment-related keywords
#     - Financial instruments or derivatives
#     - Receivables or payables
#     - Cash or cash equivalents

#     Map_Descriptions:
#     {descriptions_text}

#     Return ONLY a JSON object with this exact structure:
#     {{
#         "capital_asset_descriptions": ["description1", "description2", ...]
#     }}

#     Include only descriptions from the list above that are capital asset related.
#     Respond with JSON only, no explanation, no markdown.
#     """

#     try:
#         res = model.generate_content([prompt])
#         raw = res.text.strip()
#         # Strip markdown fences if present
#         if raw.startswith("```"):
#             raw = raw.split("```")[1]
#             if raw.startswith("json"):
#                 raw = raw[4:]
#         parsed = json.loads(raw.strip())
#         matched = parsed.get("capital_asset_descriptions", [])
#         logger.info(f"LLM identified {len(matched)} capital asset Map_Descriptions: {matched}")
#         return matched
#     except Exception as e:
#         logger.warning(f"LLM keyword extraction failed: {e}. Falling back to hardcoded keywords.")
#         # Fallback: filter using hardcoded keywords
#         pattern = '|'.join(FALLBACK_KEYWORDS)
#         return [d for d in map_descriptions if re.search(pattern, d, re.IGNORECASE)]


# def ca_addition_analysis(listing_df, tb_df, gl_df, fiscal_end_date):
#     """
#     Analyzes capital asset additions by matching asset listings to GL entries.
#     Returns:
#         analysis_df   → Summary per asset (for CA_Addition_Analysis sheet)
#         matched_gl_df → All GL lines used in matches (for Matched GL Lines sheet)
#     """
#     import pandas as pd
#     import numpy as np
#     from pathlib import Path

#     # ------------------------------------------------------------------
#     # Initial setup and Date preparation
#     # ------------------------------------------------------------------
#     list_df = listing_df.copy()
#     list_df['ACQUISITION_DATE'] = pd.to_datetime(list_df['ACQUISITION_DATE'], errors='coerce')
#     fiscal_end_date_dt = pd.to_datetime(fiscal_end_date, format="%m-%d-%Y")
#     one_year_ago = fiscal_end_date_dt - pd.Timedelta(days=365)

#     # ------------------------------------------------------------------
#     # 1. CAPITAL-ASSET GL CODES (from trial-balance)
#     # ------------------------------------------------------------------

#     # # Ensure we match keywords in Map_Description
#     # map_keywords = ["property and equipment", "fixed assets", "capital assets", "machinery", "vehicles", "building", "land"]
#     # keyword_pattern = '|'.join(map_keywords)
    
#     # # Ensure Map_Description is string and handle NaN
#     # if 'Map_Description' not in tb_df.columns:
#     #     logger.warning("CRITICAL: 'Map_Description' column missing in TB. No GL codes will be selected.")
#     #     cap_gl_codes = set()
#     # else:
#     #     tb_filtered = tb_df[tb_df['Map_Description'].astype(str).str.contains(keyword_pattern, case=False, na=False)]
        
#     #     cap_gl_codes = (
#     #         tb_filtered["GL_CODE"]
#     #         .fillna("")
#     #         .astype(str)
#     #         .str.replace('nan', '', regex=False)
#     #         .str.strip()
#     #         .str.extract(r'(\d+)')[0]
#     #         .astype(str)
#     #         .str.zfill(6)
#     #         .fillna("")
#     #     )
#     #     cap_gl_codes = set(cap_gl_codes)

#     # logger.info(f"Found {len(cap_gl_codes)} Capital Asset GL Codes from TB.")

#     # Ensure Map_Description is string and handle NaN
#     if 'Map_Description' not in tb_df.columns:
#         logger.warning("CRITICAL: 'Map_Description' column missing in TB. No GL codes will be selected.")
#         cap_gl_codes = set()
#     else:
#         # Get unique descriptions and let LLM classify which are capital asset related
#         unique_descriptions = tb_df['Map_Description'].dropna().astype(str).unique().tolist()
#         capital_descriptions = get_capital_asset_descriptions_via_llm(unique_descriptions)

#         if capital_descriptions:
#             tb_filtered = tb_df[tb_df['Map_Description'].astype(str).isin(capital_descriptions)]
#         else:
#             logger.warning("LLM returned no capital asset descriptions. TB filter will be empty.")
#             tb_filtered = tb_df.iloc[0:0]  # empty DataFrame

#         cap_gl_codes = (
#             tb_filtered["GL_CODE"]
#             .fillna("")
#             .astype(str)
#             .str.replace('nan', '', regex=False)
#             .str.strip()
#             .str.extract(r'(\d+)')[0]
#             .astype(str)
#             .str.zfill(6)
#             .fillna("")
#         )
#         cap_gl_codes = set(cap_gl_codes)

#     logger.info(f"Found {len(cap_gl_codes)} Capital Asset GL Codes from TB.")
    

    

#     print(f"{len(cap_gl_codes)} capital-asset GL codes found")

#     # Filter GL
#     gl_df["GL Code Clean"] = (
#         gl_df["GL_CODE"]
#         .fillna("")
#         .astype(str)
#         .str.replace('nan', '', regex=False)
#         .str.strip()
#         .str.extract(r'(\d+)')[0]
#         .astype(str)
#         .str.zfill(6)
#         .fillna("")
#     )
#     gl_df = gl_df[gl_df["GL Code Clean"].isin(cap_gl_codes)].copy()
#     print(f"GL rows after filtering -> {len(gl_df):,}")
#     logger.info(f"GL rows after filtering -> {len(gl_df):,}")

#     # ------------------------------------------------------------------
#     # 2. CLEAN DATE COLUMNS
#     # ------------------------------------------------------------------
#     list_df["ACQUISITION_DATE"] = fmt_date(list_df["ACQUISITION_DATE"])
#     gl_df["Date"] = fmt_date(gl_df["DATE"])

#     list_df["Date_dt"] = pd.to_datetime(list_df["ACQUISITION_DATE"], errors="coerce")
#     gl_df["EffDate_dt"] = pd.to_datetime(gl_df["Date"], errors="coerce")

#     # ------------------------------------------------------------------
#     # 3. FILTER LISTINGS TO CURRENT FISCAL YEAR
#     # ------------------------------------------------------------------
#     mask = (list_df["Date_dt"] >= one_year_ago) & (list_df["Date_dt"] <= fiscal_end_date_dt)
#     list_df = list_df.loc[mask].copy()
#     print(f"Assets acquired in FY -> {len(list_df):,}")
#     logger.info(f"Assets acquired in FY -> {len(list_df):,}")

#     # ------------------------------------------------------------------
#     # 4. PREPARE NUMERIC COLUMNS
#     # ------------------------------------------------------------------
#     list_df["COST"] = pd.to_numeric(list_df["COST"], errors="coerce").fillna(0)
#     gl_df["AMOUNTS"] = pd.to_numeric(gl_df["AMOUNTS"], errors="coerce").fillna(0)
#     # Standardize all currency to 2 decimal places early
#     list_df["COST"] = list_df["COST"].round(2)
#     gl_df["AMOUNTS"] = gl_df["AMOUNTS"].round(2)

#     # ------------------------------------------------------------------
#     # 5. DYNAMICALLY DETECT DOCUMENT NUMBER COLUMN
#     # ------------------------------------------------------------------
#     gl_headers = list(gl_df.columns)
#     doc_num_index = detect_document_number_column(gl_headers)
#     logger.info(f"The doument_number index is: {doc_num_index}")
#     DOC_NUM_COL = "DOC_NUM"
#     if doc_num_index is not None:
#         gl_df.rename(columns={gl_headers[doc_num_index]: DOC_NUM_COL}, inplace=True)
#         logger.info(f"The renamed gl columns are: \n{gl_df.columns.tolist()}")
#     else:
#         DOC_NUM_COL = None
#         gl_df[DOC_NUM_COL] = "N/A"

#     # ------------------------------------------------------------------
#     # 6. MATCH EACH ASSET + COLLECT SUPPORTING GL LINES
#     # ------------------------------------------------------------------
#     records = []
#     gl_match_records = []

#     logger.info("Starting asset-to-GL matching process...")

#     for _, asset in list_df.iterrows():
#         asset_item = asset.get("Item", "")
#         desc = asset.get("Category", "")
#         cost = asset["COST"]
#         date_str = asset["ACQUISITION_DATE"]
#         date_dt = asset["Date_dt"]

#         gl_same_day = gl_df[gl_df["EffDate_dt"] == date_dt].copy()

#         amounts_day = gl_same_day["AMOUNTS"].tolist()
#         docs_day = gl_same_day[DOC_NUM_COL].astype(str).tolist()

#         match_found = False

#         def record_gl_lines(gl_subset, indices, match_type):
#             for idx in indices:
#                 row = gl_subset.iloc[idx].copy()
#                 row_dict = row.to_dict()
#                 row_dict.update({
#                     "Matched_Asset_Identifier": asset_item,
#                     "Matched_Asset_Category": desc,
#                     "Matched_Asset_Cost": cost,
#                     "Matched_Asset_Date": date_str,
#                     "Match_Type": match_type
#                 })
#                 gl_match_records.append(row_dict)
#         # ——— Exact match on same day ———
#         exact_day_idx = [i for i, a in enumerate(amounts_day) if abs(a - cost) < 1e-2]
#         logger.info(f'Exact day indices for Asset {asset_item}: {exact_day_idx}')
#         if exact_day_idx:
#             logger.info(f"Processing Asset: {asset_item}, Cost: {cost}, Date: {date_str} with {len(gl_same_day)} GL lines on same day.")
#             record_gl_lines(gl_same_day, exact_day_idx, "Exact Match (Same Day)")
#             records.append({
#                 "Asset Identifier": asset_item,
#                 "Asset Category": desc,
#                 "Cost": cost,
#                 "Date": date_str,
#                 "Match Type": "Exact single (Same Day)",
#                 "GL Amounts": ", ".join(f"{amounts_day[i]:,.2f}" for i in exact_day_idx),
#                 "GL Docs": ", ".join(docs_day[i] for i in exact_day_idx)
#             })
#             continue
        
#         # ——— Subset match on same day ———
#         # combos = subset_sum(amounts_day, cost)
#         # Inside the loop, before calling subset_sum:
#         if 0 < len(amounts_day) <= 20:  # Threshold to prevent hanging
#             combos = subset_sum(amounts_day, cost)
#         else:
#             logger.warning(f"Too many GL lines ({len(amounts_day)}) for subset sum on Asset {asset_item}. Skipping subset match.")
#             combos = None
#         if combos:
#             logger.info(f"No exact single match found for Asset: {asset_item}. Trying subset sum on same day.")

#             combo = combos[0]
#             idxs = [i for i, a in enumerate(amounts_day) if a in combo]
#             record_gl_lines(gl_same_day, idxs, f"Subset Match ({len(combo)} lines, Same Day)")
#             records.append({
#                 "Asset Identifier": asset_item,
#                 "Asset Category": desc,
#                 "Cost": cost,
#                 "Date": date_str,
#                 "Match Type": f"Subset ({len(combo)} lines / Same Day)",
#                 "GL Amounts": ", ".join(f"{v:,.2f}" for v in combo),
#                 "GL Docs": ", ".join(docs_day[i] for i in idxs)
#             })
#             continue
        
#         # ——— Fallback: Exact anywhere in filtered GL ———
#         exact_any = gl_df[abs(gl_df["AMOUNTS"] - cost) < 1e-2]
#         if not exact_any.empty:
#             logger.info(f"No subset match found for Asset: {asset_item} on same day. Trying fallbacks.")

#             indices = exact_any.index.tolist()
#             subset_df = gl_df.loc[indices]
#             record_gl_lines(subset_df, range(len(indices)), "Exact Match (Any Date)")
#             records.append({
#                 "Asset Identifier": asset_item,
#                 "Asset Category": desc,
#                 "Cost": cost,
#                 "Date": date_str,
#                 "Match Type": "Exact single (Fallback)",
#                 "GL Amounts": ", ".join(f"{a:,.2f}" for a in exact_any["AMOUNTS"]),
#                 "GL Docs": ", ".join(exact_any[DOC_NUM_COL].astype(str))
#             })
#             continue
#         # ——— Fallback: Subset anywhere ———
#         # combos_all = subset_sum(gl_df["AMOUNTS"].tolist(), cost)
#         # ADD THIS GUARD:
#         if 0 < len(gl_df) <= 20: 
#             combos_all = subset_sum(gl_df["AMOUNTS"].tolist(), cost)
#         else:
#             logger.warning(f"GL too large ({len(gl_df)} rows) for global subset sum. Skipping.")
#             combos_all = None
#         if combos_all:
#             logger.info(f"No exact single match found for Asset: {asset_item} anywhere. Trying subset sum fallback.")

#             combo = combos_all[0]
#             idxs = [i for i, a in enumerate(gl_df["AMOUNTS"]) if a in combo]
#             subset_df = gl_df.iloc[idxs]
#             record_gl_lines(subset_df, range(len(idxs)), f"Subset Match ({len(combo)} lines, Any Date)")
#             records.append({
#                 "Asset Identifier": asset_item,
#                 "Asset Category": desc,
#                 "Cost": cost,
#                 "Date": date_str,
#                 "Match Type": f"Subset ({len(combo)} lines / Fallback)",
#                 "GL Amounts": ", ".join(f"{v:,.2f}" for v in combo),
#                 "GL Docs": ", ".join(subset_df[DOC_NUM_COL].astype(str))
#             })
#             continue
#         # ——— No match ———
#         logger.info(f"No matches found for Asset: {asset_item}. Recording as No Match.")
#         records.append({
#             "Asset Identifier": asset_item,
#             "Asset Category": desc,
#             "Cost": cost,
#             "Date": date_str,
#             "Match Type": "No match",
#             "GL Amounts": "",
#             "GL Docs": ""
#         })

#     # ------------------------------------------------------------------
#     # 7. BUILD FINAL DATAFRAMES
#     # ------------------------------------------------------------------
#     analysis_df = pd.DataFrame(records)

#     matched_gl_df = pd.DataFrame(gl_match_records)

#     # Reorder columns: Matched columns at front, rest of GL row unchanged
#     if not matched_gl_df.empty:
#         front_cols = [
#             "Matched_Asset_Identifier"
#         ]
#         other_cols = [c for c in matched_gl_df.columns if c not in front_cols]
#         matched_gl_df = matched_gl_df[front_cols + other_cols]

#     matched_gl_df.to_excel("matched.xlsx", index=False, engine='openpyxl')
#     return analysis_df, matched_gl_df


# @app.route('/')
# def serve_index():
#     return send_from_directory(os.path.dirname(INDEX_HTML), 'i.html')


# @app.route('/add_year/<card_id>', methods=['POST'])
# def add_year(card_id):
#     data = request.get_json()
#     year = data.get('year')
#     if not year:
#         return jsonify({'error': 'Missing year'}), 400
#     cards = load_cards()
#     for card in cards:
#         if card['id'] == card_id:
#             if 'years' not in card:
#                 card['years'] = []
#             if year not in card['years']:
#                 card['years'].append(year)
#                 save_cards(cards)
#                 card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#                 if not os.path.exists(card_folder):
#                     os.makedirs(card_folder)
#                 return jsonify({'success': True})
#             else:
#                 return jsonify({'error': 'Year already exists'}), 400
#     return jsonify({'error': 'Card not found'}), 404


# @app.route('/upload/<card_id>/<year>', methods=['POST'])
# def upload_files(card_id, year):
#     files = request.files.getlist('files')
#     print(files)
 
#     # pdfs = request.files.getlist('pdfs')
#     pdfs = request.files.getlist("pdfs")
#     print(pdfs)
 
#     slot = request.form.get('slot')
#     pdf_slot = request.form.get('pdf_slot')
#     excel_columns = request.form.get('excel_columns')
#     excel_header_row = request.form.get('excel_header_row')
#     tb_columns = request.form.get('tb_columns')
#     tb_header_row = request.form.get('tb_header_row')
#     ca_add_columns = request.form.get('ca_add_columns')
#     ca_add_header_row = request.form.get('ca_add_header_row')
#     ca_del_columns = request.form.get('ca_del_columns')
#     ca_del_header_row = request.form.get('ca_del_header_row')
#     meta_client_name = request.form.get('meta_client_name')
 
#     meta_fiscal_end_date = request.form.get('meta_fiscal_end_date')
   
#     # req_data = request.get_json()
 
#     # slot = request.form.get("slot")
#     if request.is_json:
#         data = request.get_json()
#         slot = data.get("slot")   # slot from JSON
#         processed_data = data.get("data")
#         print("JSON slot:", slot)
 
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     if not os.path.exists(card_folder):
#         os.makedirs(card_folder)
 
#     meta_path = os.path.join(card_folder, 'meta.json')
 
#     saved_files = []
#     print(slot)
#     if slot:
#         idx = int(slot)
#         file = files[0] if files else None
#         # if file and file.filename:
#         if True:
#             # filename = secure_filename(file.filename)
#             # file_path = os.path.join(card_folder, filename)
#             # file.save(file_path)
#             try:
#                 if idx == 1:  # Client Info & Audit PDF
 
                   
#                     # Save metadata
#                     meta_path = os.path.join(card_folder, 'meta.json')
#                         # collect values
#                     meta_data = {
#                         'client_name': meta_client_name,
#                         'fiscal_end_date': meta_fiscal_end_date,
#                         'plan_type': request.form.get('meta_plan_type'),
#                     }
#                     # meta_data = {'client_name': meta_client_name, 'fiscal_end_date': meta_fiscal_end_date}
#                     with open(meta_path, 'w', encoding='utf-8') as f:
#                         json.dump(meta_data, f)
 
#                     saved_files = []
#                     if pdfs:
#                         pdf = pdfs[0]
#                         if pdf and pdf.filename:
#                             pdf_filename = 'audit.pdf'
#                             pdf_path = os.path.join(card_folder, pdf_filename)
#                             pdf.save(pdf_path)
#                             search_terms = ["Capital Assets", "Net Assets", "Property and Equipment", "PROPERTY A ND EQUIPMENT", "PROPERTY, PLANT, AND EQUIPMENT"]
#                             result = extract_table_from_pdf(pdf_path, search_terms)
#                             # print(result)
#                             if "dataframe" in result:
#                                 pdf_df = pd.DataFrame(result["dataframe"])
#                                 pdf_df = pdf_df.fillna("")
#                                 pdf_df.to_excel(os.path.join(card_folder, 'pdf_table.xlsx'), index=False)
#                                 print(f"pdf_df: {pdf_df}")
#                             with open(os.path.join(card_folder, f'{pdf_filename}.meta.json'), 'w', encoding='utf-8') as meta_f:
#                                 json.dump({'original': pdf.filename}, meta_f)
 
#                             saved_files.append({'slot': idx, 'original': pdf.filename, 'pdf': os.path.basename(pdf_path)})
#                     else:
#                         saved_files.append({'slot': idx, 'message': 'Metadata saved successfully'})
                
                
#                 elif idx == 2:  # GL File
#                     print(idx)
#                     df = pd.DataFrame(processed_data)
#                     excel_path = os.path.join(card_folder, "GL_2.xlsx")
#                     print(excel_path)
#                     df.to_excel(excel_path, index=False)

#                 elif idx == 3:  # TB File

#                     tb_df = pd.DataFrame(processed_data)
#                     excel_path = os.path.join(card_folder, "TB_3.xlsx")
#                     tb_df.to_excel(excel_path, index=False)

#                 else:
#                     return jsonify({'error': 'Invalid slot'}), 400

#             except Exception as e:
#                 # logger.error(f"Failed to process {filename}: {str(e)}")
#                 # return jsonify({'error': f'Failed to process {filename}: {str(e)}'}), 500
#                 logger.error(f"Failed to process : {str(e)}")
#                 return jsonify({'error': f'Failed to process : {str(e)}'}), 500
 

#     return jsonify({'saved': saved_files}), 200


# # ==============================================================================
# # 2. ADD NEW ROUTE: generate_final_report (Add to s.py)
# # ==============================================================================

# # ---------------------------------------------------------------------------
# # RAG-based category mapping helper
# # ---------------------------------------------------------------------------
# def _build_rag_mapping(
#     audit_descriptions: list[str],
#     listing_categories: list[str],
#     chroma_path: str,
# ) -> dict[str, list[str]]:
#     """
#     Use the CategoryRAG pipeline to map audit report descriptions to
#     asset-listing categories.

#     Returns a dict of the form:
#         { "Audit Description": ["Listing Category A", ...], ... }

#     The ChromaDB index is rebuilt on every call (force_rebuild=True) so the
#     mapping always reflects the categories supplied, even if they change
#     between runs.
#     """
#     rag = CategoryRAG(
#         embed_model="BAAI/bge-small-en-v1.5",
#         chroma_path=chroma_path,
#         gemini_model="gemini-2.5-flash",
#         top_k=5,
#     )
#     rag.load_from_lists(
#         report_categories=audit_descriptions,
#         listing_categories=listing_categories,
#     )
#     rag.build_index(force_rebuild=True)

#     results = rag.map_all()

#     mapping = {
#         r["report_category"]: r["matched_listing_categories"]
#         for r in results
#     }
#     logger.info("RAG mapping built: %d audit categories mapped.", len(mapping))
#     return mapping


# @app.route('/generate_final_report/<card_id>/<year>', methods=['POST'])
# def generate_final_report(card_id, year):
#     try:
#         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))

#         # 1. Load TB Data
#         tb_path = os.path.join(card_folder, "TB_3.xlsx")
#         if not os.path.exists(tb_path):
#             return jsonify({'error': 'TB file not found. Please upload TB first.'}), 400

#         filtered_tb_data = pd.read_excel(tb_path)
#         tb_df = filtered_tb_data.copy()
#         logger.info(f"The tb data loaded is: \n{tb_df.head(5)}")

#         # -------------------------------------------------
#         # Create addition and deletion files
#         # -------------------------------------------------
#         client_id = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year))
#         listing_path = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year), 'asset_addition.xlsx')
#         print(f"File path : \n {listing_path}")
#         if not os.path.exists(listing_path):
#             return jsonify({'exists': False})

#         listing_df = pd.read_excel(listing_path)
#         listing_df = listing_df.replace([np.nan, np.inf, -np.inf], "")
#         print(listing_df.head())

#         # ----------------------
#         # CA Addition
#         # ----------------------
#         for col in ['COST', 'LIFE']:
#             if col in listing_df.columns:
#                 listing_df[col] = listing_df[col].astype(str).apply(
#                     lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
#                 )
#                 listing_df[col] = pd.to_numeric(listing_df[col], errors='coerce').fillna(0)

#         listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'], errors='coerce')
#         print(listing_df['ACQUISITION_DATE'].head(10))

#         meta_path = os.path.join(card_folder, 'meta.json')
#         with open(meta_path, 'r', encoding='utf-8') as f:
#             meta = json.load(f)
#             meta_fiscal_end_date = meta.get('fiscal_end_date', None)

#         print(f"meta_fiscal_end_date : {meta_fiscal_end_date}")
#         fiscal_end_date_dt = pd.to_datetime(meta_fiscal_end_date, format="%m-%d-%Y")
#         print("fiscal_end_date_dt:", fiscal_end_date_dt.date())
#         print(f"fiscal_end_date_dt : {fiscal_end_date_dt}")

#         fiscal_end_date_minus_12m = fiscal_end_date_dt - pd.DateOffset(months=12)
#         print(f"fiscal_end_date_minus_12m : {fiscal_end_date_minus_12m}")

#         listing_df_within_12m = listing_df[
#             listing_df['ACQUISITION_DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt)
#         ]

#         is_category_header = pd.Series([False] * len(listing_df), index=listing_df.index)

#         is_data_row_and_before_12m = pd.Series([False] * len(listing_df), index=listing_df.index)
#         if 'ACQUISITION_DATE' in listing_df.columns:
#             is_data_row_and_before_12m = (
#                 listing_df['ACQUISITION_DATE'].notna() &
#                 (~listing_df['ACQUISITION_DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt))
#             )

#         listing_df_before_12m = listing_df[is_category_header | is_data_row_and_before_12m]

#         # -------------------------------------------------
#         # Add CATEGORY header rows
#         # -------------------------------------------------
#         def add_category_header_rows(df: pd.DataFrame) -> pd.DataFrame:
#             if df.empty or 'Category' not in df.columns:
#                 return df

#             df = df.sort_values('Category').reset_index(drop=True)
#             group_start = df['Category'] != df['Category'].shift(1)
#             group_indices = df.index[group_start].tolist()

#             new_rows = []
#             for i, idx in enumerate(group_indices):
#                 category = df.loc[idx, 'Category']

#                 header_row = {col: '' for col in df.columns}
#                 header_row['CATEGORY'] = category
#                 header_row['Category'] = ''
#                 new_rows.append(header_row)

#                 end_idx = group_indices[i + 1] if i < len(group_indices) - 1 else len(df)
#                 group_df = df.iloc[idx:end_idx].copy()
#                 group_df['CATEGORY'] = ''
#                 group_df['Category'] = category
#                 new_rows.extend(group_df.to_dict('records'))

#             result_df = pd.DataFrame(new_rows)
#             other_cols = [c for c in df.columns if c not in ('CATEGORY', 'Category')]
#             result_df = result_df[['CATEGORY', 'Category'] + other_cols]
#             return result_df

#         listing_df_within_12m = add_category_header_rows(listing_df_within_12m)
#         listing_df_before_12m = add_category_header_rows(listing_df_before_12m)

#         listing_df_within_12m.to_csv(os.path.join(card_folder, 'ca_add_within_12m.csv'), index=False)
#         print("Ca Addition within 12 months saved.")
#         listing_df_before_12m.to_csv(os.path.join(card_folder, 'ca_add_before_12m.csv'), index=False)

#         # -------------------------------------------------
#         # End of CA Addition files creation
#         # -------------------------------------------------

#         audit_df_path = os.path.join(card_folder, "pdf_table.xlsx")
#         audit_df = pd.read_excel(audit_df_path)
#         audit_mask = audit_df['Description'].notna() & (audit_df['Description'].astype(str).str.strip() != '')
#         audit_unique_descriptions = audit_df.loc[audit_mask, 'Description'].unique()
#         print(audit_df['Description'])

#         mask = listing_df['Category'].notna() & (listing_df['Category'].astype(str).str.strip() != '')
#         unique_categories = listing_df.loc[mask, 'Category'].unique()
#         print(unique_categories)

#         # -------------------------------------------------
#         # MAPPING 1: Audit descriptions → listing categories via RAG
#         # Replaces the old raw Gemini prompt.
#         # ChromaDB is stored per-card/year so clients never share indices.
#         # force_rebuild=True ensures the index always reflects the current categories.
#         # -------------------------------------------------
#         chroma_path = os.path.join(card_folder, "chroma_db")
#         logger.info("Building RAG mapping (additions / depreciation / deletions)...")
#         mapping = _build_rag_mapping(
#             audit_descriptions=audit_unique_descriptions.tolist(),
#             listing_categories=unique_categories.tolist(),
#             chroma_path=chroma_path,
#         )
#         print(f"RAG mapping: {json.dumps(mapping, indent=2)}")
#         with open(os.path.join(card_folder, "rag_mapping.json"), "w") as f:
#             json.dump(mapping, f, indent=2)

#         # ---------------------------------------------------------
#         # 1. SETUP & DATA CLEANING
#         # ---------------------------------------------------------
#         if 'ACQUISITION_DATE' not in listing_df.columns:
#             return jsonify({"error": "Column 'ACQUISITION_DATE' not found"}), 400

#         def is_valid_date(val):
#             if pd.isna(val):
#                 return False
#             s = str(val).strip().lower()
#             invalid_texts = {
#                 "on going", "ongoing", "n/a", "na", "tbd", "in progress",
#                 "", "none", "unknown", "in-progress", "continuous", "tba"
#             }
#             if s in invalid_texts:
#                 print(f"Invalid date text found: {val}")
#                 return False
#             try:
#                 print(f"Trying to parse date: {val}")
#                 pd.to_datetime(s, errors='raise')
#                 return True
#             except:
#                 print(f"Date parsing failed for: {val}")
#                 return False

#         original_rows = len(listing_df)
#         print(f"Type of ACQUISITION_DATE column before validation: {listing_df['ACQUISITION_DATE'].dtype}")
#         valid_mask = listing_df['ACQUISITION_DATE'].apply(is_valid_date)
#         skipped_rows = original_rows - valid_mask.sum()

#         if skipped_rows > 0:
#             print(f"Skipping {skipped_rows} rows with invalid acquisition dates")

#         listing_df = listing_df[valid_mask].copy()

#         if listing_df.empty:
#             return jsonify({
#                 "success": False,
#                 "error": "No rows with valid acquisition dates found."
#             }), 400

#         listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'], errors='coerce')

#         listing_df['COST'] = (
#             listing_df['COST']
#             .astype(str)
#             .str.replace(',', '', regex=False)
#             .str.replace('$', '', regex=False)
#             .str.replace('₹', '', regex=False)
#             .str.strip()
#         )
#         listing_df['COST'] = pd.to_numeric(listing_df['COST'], errors='coerce').fillna(0)

#         if fiscal_end_date_dt:
#             end_date = pd.to_datetime(fiscal_end_date_dt)
#             print(f"Using fiscal end date from metadata: {end_date}")

#         start_date = end_date - pd.DateOffset(years=1) + pd.Timedelta(days=1)
#         print(f"Calculating additions between: {start_date.date()} and {end_date.date()}")

#         # ---------------------------------------------------------
#         # 2. CALCULATE ADDITIONS
#         # ---------------------------------------------------------
#         calculated_additions = {}
#         for audit_cat, listing_cats_list in mapping.items():
#             cat_mask = listing_df['Category'].astype(str).str.strip().isin(listing_cats_list)
#             date_mask = (
#                 (listing_df['ACQUISITION_DATE'] >= start_date) &
#                 (listing_df['ACQUISITION_DATE'] <= end_date)
#             )
#             relevant_assets = listing_df[cat_mask & date_mask]
#             calculated_additions[audit_cat] = relevant_assets['COST'].sum()

#         print("\n--- Stored Calculations (Within 12 Months) ---")
#         print(json.dumps(calculated_additions, indent=4, default=str))

#         # ---------------------------------------------------------
#         # 3. CALCULATE DEPRECIATION
#         # ---------------------------------------------------------
#         if 'Cal_Acc_CY' in listing_df.columns:
#             listing_df['Cal_Acc_CY'] = pd.to_numeric(listing_df['Cal_Acc_CY'], errors='coerce').fillna(0)
#         else:
#             print("Warning: 'Cal_Acc_CY' column not found. Depreciation calc will be 0.")
#             listing_df['Cal_Acc_CY'] = 0

#         calculated_depreciation = {}
#         for audit_cat, listing_cats_list in mapping.items():
#             cat_mask = listing_df['Category'].astype(str).str.strip().isin(listing_cats_list)
#             print(f"Calculating depreciation for Audit Category: {audit_cat}")
#             date_mask_old = listing_df['ACQUISITION_DATE'] < start_date
#             relevant_assets_old = listing_df[cat_mask & date_mask_old]
#             calculated_depreciation[audit_cat] = relevant_assets_old['Cal_Acc_CY'].sum()

#         print("\n--- Stored Depreciation (Older Assets) ---")
#         print(json.dumps(calculated_depreciation, indent=4, default=str))

#         # ---------------------------------------------------------
#         # 4. LOAD AND FILTER GL
#         # ---------------------------------------------------------
#         gl_path = os.path.join(card_folder, "GL_2.xlsx")
#         if not os.path.exists(gl_path):
#             return jsonify({"error": "GL_2.xlsx not found"}), 404
#         gl_df = pd.read_excel(gl_path)
#         def _prepare_gl(df: pd.DataFrame) -> pd.DataFrame:
#             """
#             Normalise a GL DataFrame into one row per GL_CODE with a net AMOUNTS balance.

#             Two supported formats:
#               • Label-based  – some rows have DATE == 'Opening Balance' / 'Current Balance'.
#                                Keep only those rows (already pre-summarised by the client).
#               • Timestamp-based – every row is a transaction (real date).
#                                Aggregate AMOUNTS by GL_CODE to get the net balance.

#             In both cases we then keep only rows whose ACCOUNT_TYPE contains 'asset'.
#             """
#             result = df.copy()

#             # --- clean AMOUNTS to numeric first (handles commas, $, parentheses) ---
#             result['AMOUNTS'] = (
#                 result['AMOUNTS']
#                 .astype(str)
#                 .str.strip()
#                 .str.replace(r'^\s*\(\s*(.*?)\s*\)\s*$', r'-\1', regex=True)
#                 .str.replace(',', '', regex=False)
#                 .str.replace('$', '', regex=False)
#                 .str.replace('₹', '', regex=False)
#             )
#             result['AMOUNTS'] = pd.to_numeric(result['AMOUNTS'], errors='coerce').fillna(0)

#             # --- DATE format detection ---
#             if 'DATE' in result.columns:
#                 label_mask = result['DATE'].astype(str).str.contains(
#                     'Opening Balance|Current Balance|Beginning Balance', case=False, na=False
#                 )
#                 if label_mask.any():
#                     # Label-based GL — use labelled rows directly
#                     result = result[label_mask]
#                     print(f"GL DATE filter (label mode): {len(result)} rows retained.")
#                 else:
#                     # Timestamp-based GL — aggregate to net balance per GL_CODE
#                     print("GL: timestamp dates detected — aggregating to net balance per GL_CODE.")
#                     agg_cols = {c: 'first' for c in result.columns if c not in ('GL_CODE', 'AMOUNTS')}
#                     agg_cols['AMOUNTS'] = 'sum'
#                     result = result.groupby('GL_CODE', as_index=False).agg(agg_cols)
#                     result['DATE'] = 'Current Balance'   # synthetic label for downstream compat
#                     print(f"GL aggregated: {len(result)} unique GL_CODE rows.")

#             # --- ACCOUNT_TYPE filter (keep asset accounts; fall back to all if nothing matches) ---
#             if 'ACCOUNT_TYPE' in result.columns:
#                 asset_rows = result[
#                     result['ACCOUNT_TYPE'].astype(str).str.contains(
#                         'fixed assets|assets|asset|fixed asset', case=False, na=False
#                     )
#                 ]
#                 if not asset_rows.empty:
#                     result = asset_rows
#                     print(f"GL ACCOUNT_TYPE filter: {len(result)} asset rows retained.")
#                 else:
#                     print("Warning: ACCOUNT_TYPE asset filter returned 0 rows — keeping all.")

#             return result.reset_index(drop=True)

#         gl_filtered = _prepare_gl(gl_df)
#         gl_filtered_path = os.path.join(card_folder, "gl_filtered.xlsx")
#         gl_filtered.to_excel(gl_filtered_path, index=False)
#         print("Initial gl_filtered saved.")

#         gl_df = _prepare_gl(gl_df)

#         # ---------------------------------------------------------
#         # 5. GENERATE PDF→GL MAPPING & CALCULATE VARIANCE
#         # Note: GL mapping keeps using generate_pdf_to_gl_mapping_with_gemini
#         # because it maps to GL account descriptions, not listing categories.
#         # ---------------------------------------------------------
#         pdf_descriptions = audit_df["Description"].dropna().unique().tolist()
#         gl_descriptions = gl_df["ACCOUNT_DESCRIPTION"].dropna().unique().tolist()
#         mapping = generate_pdf_to_gl_mapping_with_gemini(pdf_descriptions, gl_descriptions)

#         client_folder = os.path.join(UPLOAD_FOLDER, client_id)
#         os.makedirs(client_folder, exist_ok=True)
#         with open(os.path.join(client_folder, "pdf_to_gl_mapping.json"), "w") as f:
#             json.dump(mapping, f, indent=2)

#         try:
#             variance_result = calculate_variance(gl_df=gl_df, pdf_df=audit_df, mapping=mapping)

#             if "error" in variance_result:
#                 return jsonify({"error": variance_result["error"]}), 500

#             variance_df = pd.DataFrame(variance_result.get("variances", []))
#             variance_df.to_csv(os.path.join(card_folder, "variance_debug.csv"), index=False)

#             if "Additions" not in variance_df.columns:
#                 variance_df["Additions"] = 0

#             variance_df = variance_df.fillna("")

#             def update_additions(row):
#                 desc = str(row.get("Description", "")).strip()
#                 py_begin = row.get("PY_Report Beginning", None)

#                 # Derive section from sign of PY_Report Beginning:
#                 # positive (or zero) → capital assets; negative → accumulated depreciation
#                 try:
#                     py_val = float(py_begin) if py_begin not in (None, "", "nan") else None
#                 except (ValueError, TypeError):
#                     py_val = None

#                 is_accum_dep = (py_val is not None and py_val < 0)

#                 if not is_accum_dep:
#                     # Capital assets section — apply new-asset cost additions
#                     if desc in calculated_additions:
#                         try:
#                             return float(calculated_additions[desc])
#                         except:
#                             return row.get("Additions", 0)
#                 else:
#                     # Accumulated depreciation section — apply depreciation expense
#                     if desc in calculated_depreciation:
#                         try:
#                             return float(calculated_depreciation[desc])
#                         except:
#                             return row.get("Additions", 0)
#                 return row.get("Additions", 0)

#             variance_df["Additions"] = variance_df.apply(update_additions, axis=1)

#             def split_gl_codes(cell):
#                 if pd.isna(cell):
#                     return []
#                 s = str(cell).strip()
#                 if s in ['', '—', 'nan']:
#                     return []
#                 return [p.strip() for p in s.split(',') if p.strip()]

#             gl_filtered_path = os.path.join(card_folder, "gl_filtered.xlsx")
#             gl_filtered = pd.read_excel(gl_filtered_path)

#             all_codes = set()
#             for cell in variance_df['GL_CODE']:
#                 all_codes.update(split_gl_codes(cell))

#             gl_codes_var = sorted(all_codes, key=lambda x: int(x) if x.isdigit() else x)
#             existing_codes = set(gl_filtered['GL_CODE'].astype(str).unique())
#             missing_codes = list(set(gl_codes_var) - existing_codes)
#             print("Missing codes:", missing_codes)

#             if missing_codes:
#                 gl_original = pd.read_excel(os.path.join(card_folder, "GL_2.xlsx"))
#                 gl_missing_rows = gl_original[
#                     gl_original['GL_CODE'].astype(str).isin(missing_codes)
#                 ].copy()
#                 gl_filtered_updated = pd.concat([gl_filtered, gl_missing_rows], ignore_index=True)
#                 gl_filtered_updated = gl_filtered_updated.drop_duplicates(subset=['GL_CODE'], keep='first')
#                 gl_filtered_updated.to_excel(gl_filtered_path, index=False)
#                 print("Missing GL codes successfully appended to gl_filtered.xlsx")
#             else:
#                 print("No missing GL codes to append.")

#             tb_df['GL_CODE'] = tb_df['GL_CODE'].astype(str).str.strip()
#             variance_df['GL_CODE'] = variance_df['GL_CODE'].astype(str).str.strip()

#             if 'AMOUNTS' not in tb_df.columns:
#                 return jsonify({"error": "Column 'AMOUNTS' not found in TB file"}), 500

#             tb_df['AMOUNTS'] = (
#                 tb_df['AMOUNTS']
#                 .astype(str)
#                 .str.strip()
#                 .str.replace(r'^\s*\(\s*(.*?)\s*\)\s*$', r'-\1', regex=True)  # (1,234.56) → -1234.56
#                 .str.replace(',', '', regex=False)
#                 .str.replace('$', '', regex=False)
#                 .str.replace('₹', '', regex=False)
#                 .str.strip()
#             )
#             tb_df['AMOUNTS'] = pd.to_numeric(tb_df['AMOUNTS'], errors='coerce').fillna(0)

#             filtered_tb_list = []

#             def get_tb_balance(gl_code_cell):
#                 if pd.isna(gl_code_cell):
#                     return 0
#                 codes = [c.strip() for c in str(gl_code_cell).split(',') if c.strip()]
#                 filtered_tb = tb_df[tb_df['GL_CODE'].isin(codes)].copy()
#                 filtered_tb['Source_GL_CODE'] = str(gl_code_cell)
#                 filtered_tb_list.append(filtered_tb)
#                 return float(filtered_tb['AMOUNTS'].sum())

#             # ---------------------------------------------------------
#             # 6. CALCULATE BEGINNING AS PER LISTING
#             # ---------------------------------------------------------
#             calculated_beginning_listing = {}
#             asset_listing_path = os.path.join(
#                 app.config['UPLOAD_FOLDER'], card_id, str(year), 'asset_listing.xlsx'
#             )
#             asset_listing_df = pd.read_excel(asset_listing_path)
#             asset_listing_df = pd.read_excel(listing_path)
#             asset_listing_df = asset_listing_df.replace([np.nan, np.inf, -np.inf], "")

#             for col in ['COST', 'LIFE']:
#                 if col in asset_listing_df.columns:
#                     asset_listing_df[col] = asset_listing_df[col].astype(str).apply(
#                         lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
#                     )
#                     asset_listing_df[col] = pd.to_numeric(
#                         asset_listing_df[col], errors='coerce'
#                     ).fillna(0)

#             asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(
#                 asset_listing_df['ACQUISITION_DATE'], errors='coerce'
#             )

#             if asset_listing_df.empty:
#                 return jsonify({
#                     "success": False,
#                     "error": "No rows with valid acquisition dates found."
#                 }), 400

#             asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(
#                 asset_listing_df['ACQUISITION_DATE'], errors='coerce'
#             )

#             asset_listing_df['COST'] = (
#                 asset_listing_df['COST']
#                 .astype(str)
#                 .str.replace(',', '', regex=False)
#                 .str.replace('$', '', regex=False)
#                 .str.replace('₹', '', regex=False)
#                 .str.strip()
#             )
#             asset_listing_df['COST'] = pd.to_numeric(
#                 asset_listing_df['COST'], errors='coerce'
#             ).fillna(0)

#             # -------------------------------------------------
#             # MAPPING 2: Audit descriptions → listing categories for Beginning balance
#             # Replaces generate_pdf_to_listing_mapping_with_gemini().
#             # Uses the same per-card ChromaDB path; force_rebuild=True inside
#             # _build_rag_mapping ensures it reflects the current category set.
#             # -------------------------------------------------
#             listing_categories_for_beginning = (
#                 asset_listing_df["Category"].dropna().unique().tolist()
#             )
#             logger.info("Building RAG mapping (beginning balance)...")
#             listing_mapping = _build_rag_mapping(
#                 audit_descriptions=pdf_descriptions,
#                 listing_categories=listing_categories_for_beginning,
#                 chroma_path=chroma_path,
#             )
#             print(f"RAG listing_mapping (beginning): {json.dumps(listing_mapping, indent=2)}")
#             with open(os.path.join(client_folder, "pdf_to_listing_mapping.json"), "w") as f:
#                 json.dump(listing_mapping, f, indent=2)

#             print("Categories found in Excel:", asset_listing_df['Category'].unique().tolist())
#             print("Categories searched in listing_mapping:", listing_mapping)

#             excel_categories = set(asset_listing_df['Category'].unique())

#             for audit_cat, listing_cats_list in listing_mapping.items():
#                 valid_categories = [c for c in listing_cats_list if c in excel_categories]
#                 print(f"\nAudit Category: {audit_cat}")
#                 print("Valid categories used:", valid_categories)

#                 cat_mask = asset_listing_df['Category'].isin(valid_categories)
#                 date_mask_old = asset_listing_df['ACQUISITION_DATE'] < pd.to_datetime(start_date)
#                 relevant_assets_beginning = asset_listing_df[cat_mask & date_mask_old]
#                 print(relevant_assets_beginning[['Category', 'ACQUISITION_DATE', 'COST']])

#                 calculated_beginning_listing[audit_cat] = relevant_assets_beginning['COST'].sum()

#             print("\n--- Beginning As Per Listing (Old Assets Cost) ---")
#             print(json.dumps(calculated_beginning_listing, indent=4, default=str))

#             def update_beginning_as_per_listing(row):
#                 desc = str(row.get("Description", "")).strip()
#                 if desc in calculated_beginning_listing:
#                     try:
#                         return float(calculated_beginning_listing[desc])
#                     except:
#                         return 0.0
#                 return 0.0

#             variance_df["Beginning as per Listing"] = variance_df.apply(
#                 update_beginning_as_per_listing, axis=1
#             )

#             variance_df['PY_Report Beginning'] = pd.to_numeric(
#                 variance_df['PY_Report Beginning'].astype(str).str.replace(',', ''),
#                 errors='coerce'
#             )
#             variance_df['Beginning as per Listing'] = pd.to_numeric(
#                 variance_df['Beginning as per Listing'].astype(str).str.replace(',', ''),
#                 errors='coerce'
#             )

#             variance_df['Variance(PY v.s. Listing)'] = (
#                 variance_df['PY_Report Beginning'] - variance_df['Beginning as per Listing']
#             )

#             cols = variance_df.columns.tolist()
#             cols.insert(
#                 cols.index('Beginning as per GL') + 1,
#                 cols.pop(cols.index('Beginning as per Listing'))
#             )
#             cols.insert(
#                 cols.index('Variance(PY v.s. GL)') + 1,
#                 cols.pop(cols.index('Variance(PY v.s. Listing)'))
#             )
#             variance_df = variance_df[cols]

#             variance_df.to_excel(os.path.join(card_folder, "variance.xlsx"), index=False)

#         except Exception as e:
#             logger.error(f"Error calculating variance: {str(e)}")
#             return jsonify({"error": f"Error calculating variance: {str(e)}"}), 500

#         # -------------------------------------------------
#         # 7. CAPITAL ASSET DELETIONS — handles missing OR empty disposed file
#         # -------------------------------------------------
#         disposed_path = os.path.join(card_folder, 'disposed_assets.xlsx')
#         variance_path = os.path.join(card_folder, "variance.xlsx")

#         if os.path.exists(variance_path):
#             variance_df = pd.read_excel(variance_path)
#         else:
#             variance_df = pd.DataFrame()

#         if "Deletions" not in variance_df.columns:
#             variance_df["Deletions"] = 0
#         else:
#             variance_df["Deletions"] = variance_df["Deletions"].fillna(0)

#         # Load disposed_df safely — treat missing OR empty file the same way
#         disposed_df = pd.DataFrame()
#         if os.path.exists(disposed_path):
#             try:
#                 disposed_df = pd.read_excel(disposed_path)
#             except Exception as e:
#                 print(f"Could not read disposed_assets.xlsx: {e}. Treating as empty.")
#                 disposed_df = pd.DataFrame()

#         if disposed_df.empty:
#             print("disposed_assets.xlsx not found or empty. Setting all deletions to 0.")

#             # Accumulated depreciation rows have negative PY_Report Beginning
#             dep_mask = pd.to_numeric(variance_df["PY_Report Beginning"], errors="coerce").fillna(0) < 0
#             variance_df.loc[dep_mask, "Additions"] = variance_df.loc[dep_mask, "Additions"].abs() * -1

#             variance_df["Ending_Balance"] = (
#                 variance_df['PY_Report Beginning'] +
#                 variance_df['Additions'] +
#                 variance_df['Deletions']
#             )
#             variance_df["Ending_Balance as per TB"] = variance_df["GL_CODE"].apply(get_tb_balance)
#             variance_df['Ending_Variance'] = (
#                 variance_df["Ending_Balance"] - variance_df["Ending_Balance as per TB"]
#             )
#             if "Section" in variance_df.columns:
#                 variance_df = variance_df.drop(["Section"], axis=1)
#             variance_df.to_excel(variance_path, index=False)
#             print("Successfully saved variance.xlsx with deletions set to 0")

#             if filtered_tb_list:
#                 pd.concat(filtered_tb_list, ignore_index=True).to_excel(
#                     os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
#                 )
#             else:
#                 pd.DataFrame().to_excel(
#                     os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
#                 )

#         else:
#             print("Disposed assets found. Processing deletions...")

#             for col in ['COST', 'LIFE']:
#                 if col in disposed_df.columns:
#                     disposed_df[col] = disposed_df[col].astype(str).apply(
#                         lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
#                     )
#                     disposed_df[col] = pd.to_numeric(disposed_df[col], errors='coerce').fillna(0)

#             date_col = 'DISPOSAL_DATE' if 'DISPOSAL_DATE' in disposed_df.columns else 'ACQUISITION_DATE'
#             disposed_df[date_col] = pd.to_datetime(disposed_df[date_col], errors='coerce')

#             def is_valid_date_disp(val):
#                 if pd.isna(val):
#                     return False
#                 s = str(val).strip().lower()
#                 invalid_texts = {
#                     "on going", "ongoing", "n/a", "na", "tbd", "in progress",
#                     "", "none", "unknown", "in-progress", "continuous", "tba"
#                 }
#                 if s in invalid_texts:
#                     return False
#                 try:
#                     pd.to_datetime(s, errors='raise')
#                     return True
#                 except:
#                     return False

#             valid_mask_disp = disposed_df[date_col].apply(is_valid_date_disp)
#             disposed_calc_df = disposed_df[valid_mask_disp].copy()

#             disposed_calc_df['COST'] = (
#                 disposed_calc_df['COST'].astype(str)
#                 .str.replace(',', '', regex=False)
#                 .str.replace('$', '', regex=False)
#                 .str.replace('₹', '', regex=False)
#                 .str.strip()
#             )
#             disposed_calc_df['COST'] = pd.to_numeric(
#                 disposed_calc_df['COST'], errors='coerce'
#             ).fillna(0)

#             # Deletions reuse the RAG mapping built in step 1 (audit → listing categories)
#             calculated_deletions = {}
#             for audit_cat, listing_cats_list in mapping.items():
#                 cat_mask = disposed_calc_df['Category'].astype(str).str.strip().isin(listing_cats_list)
#                 relevant_assets = disposed_calc_df[cat_mask]
#                 calculated_deletions[audit_cat] = relevant_assets['COST'].sum()

#             def update_deletions(row):
#                 desc = str(row.get("Description", "")).strip()
#                 py_begin = row.get("PY_Report Beginning", None)

#                 # Positive PY_Report Beginning → capital assets section
#                 try:
#                     py_val = float(py_begin) if py_begin not in (None, "", "nan") else None
#                 except (ValueError, TypeError):
#                     py_val = None

#                 is_capital_asset = (py_val is not None and py_val >= 0)

#                 if is_capital_asset and desc in calculated_deletions:
#                     return float(calculated_deletions[desc])
#                 return row.get("Deletions", 0)

#             if not variance_df.empty:
#                 variance_df["Deletions"] = variance_df.apply(update_deletions, axis=1)

#                 # Capital assets deletions are negative (cost removed)
#                 cap_mask = pd.to_numeric(variance_df["PY_Report Beginning"], errors="coerce").fillna(0) >= 0
#                 variance_df.loc[cap_mask, "Deletions"] = variance_df.loc[cap_mask, "Deletions"].abs() * -1

#                 # Accumulated depreciation deletions are positive (dep removed), additions are negative
#                 dep_mask = pd.to_numeric(variance_df["PY_Report Beginning"], errors="coerce").fillna(0) < 0
#                 variance_df.loc[dep_mask, "Deletions"] = variance_df.loc[dep_mask, "Deletions"].abs()
#                 variance_df.loc[dep_mask, "Additions"] = variance_df.loc[dep_mask, "Additions"].abs() * -1

#                 variance_df["Ending_Balance"] = (
#                     variance_df['PY_Report Beginning'] +
#                     variance_df['Additions'] +
#                     variance_df['Deletions']
#                 )
#                 variance_df["Ending_Balance as per TB"] = variance_df["GL_CODE"].apply(get_tb_balance)
#                 variance_df['Ending_Variance'] = (
#                     variance_df["Ending_Balance"] - variance_df["Ending_Balance as per TB"]
#                 )
#                 if "Section" in variance_df.columns:
#                     variance_df = variance_df.drop(["Section"], axis=1)
#                 variance_df.to_excel(variance_path, index=False)
#                 print("Successfully updated Deletions in variance.xlsx")

#                 if filtered_tb_list:
#                     pd.concat(filtered_tb_list, ignore_index=True).to_excel(
#                         os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
#                     )
#                 else:
#                     pd.DataFrame().to_excel(
#                         os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
#                     )

#         # -------------------------------------------------
#         # 8. LOAD ALL DATAFRAMES AND BUILD FINAL OUTPUT
#         # -------------------------------------------------
#         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#         print(f"Path for client card folder: {card_folder}")

#         variance_df      = pd.read_excel(os.path.join(card_folder, "variance.xlsx"))
#         gl_data_1        = pd.read_excel(os.path.join(card_folder, "gl_filtered.xlsx"))
#         gl_data_2        = pd.read_excel(os.path.join(card_folder, "GL_2.xlsx"))
#         filtered_tb_data = pd.read_excel(os.path.join(card_folder, "filtered_tb_used.xlsx"))
#         tb_data          = pd.read_excel(os.path.join(card_folder, "TB_3.xlsx"))

#         ca_addition_path = os.path.join(card_folder, "ca_add_within_12m.csv")
#         pdf_table_path   = os.path.join(card_folder, "pdf_table.xlsx")
#         listing_path     = os.path.join(card_folder, "asset_listing.xlsx")

#         ca_addition_df = pd.read_csv(ca_addition_path) if os.path.exists(ca_addition_path) else None
#         ca_deletion_df = pd.read_excel(disposed_path)  if os.path.exists(disposed_path)   else None
#         pdf_table_df   = pd.read_excel(pdf_table_path) if os.path.exists(pdf_table_path)  else None
#         listing_df     = pd.read_excel(listing_path)   if os.path.exists(listing_path)    else None

#         if pdf_table_df is not None:
#             pdf_table_df = pdf_table_df.fillna("")

#         client_name = "Client_" + card_id
#         print(f"Client name: {client_name}")

#         meta_path = os.path.join(card_folder, 'meta.json')
#         with open(meta_path, 'r', encoding='utf-8') as f:
#             meta_data = json.load(f)
#             client_value = meta_data.get('client_name')
#             fiscal_date  = meta_data.get('fiscal_end_date')
#             fiscal_date  = pd.to_datetime(fiscal_date, format="%m-%d-%Y")

#         mask = (
#             variance_df['Description']
#             .fillna('')
#             .str.replace(r'\s+', ' ', regex=True)
#             .str.contains(r'nan', case=False, regex=True)
#         )
#         variance_df = variance_df[~mask]

#         mask = (
#             variance_df['Description']
#             .fillna('')
#             .str.replace(r'\s+', ' ', regex=True)
#             .str.contains(r'Total capital assets, depreciated net', case=False, regex=True)
#         )
#         variance_df = variance_df[~mask]

#         section_headers = [
#             "── Capital assets, being depreciated ──",
#             "── Less: accumulated depreciation ──"
#         ]

#         rows_to_insert = []
#         for header in section_headers:
#             idx_list = variance_df.index[
#                 variance_df['Description'].fillna('').str.contains(header, regex=False)
#             ].tolist()
#             rows_to_insert.extend(idx_list)

#         rows_to_insert = sorted(rows_to_insert, reverse=True)
#         for idx in rows_to_insert:
#             empty_row = pd.DataFrame({col: [None] for col in variance_df.columns})
#             variance_df = pd.concat(
#                 [variance_df.iloc[:idx], empty_row, variance_df.iloc[idx:]]
#             ).reset_index(drop=True)

#         addition_analysis, matched_gl_lines = ca_addition_analysis(
#             listing_df, tb_data, gl_data_2, fiscal_date
#         )

#         logger.info(f"The data for the addition_analysis is: \n{addition_analysis.head(5)}")
#         logger.info(f"The data for the matched_gl_lines is: \n{matched_gl_lines.head(5)}")

#         logger.info("Calling the materiality calculation")
#         materiality_result = perform_materiality_calculation(filtered_tb_data)

#         meta_path = os.path.join(card_folder, "meta.json")
#         if os.path.exists(meta_path):
#             with open(meta_path, "r") as f:
#                 existing_meta = json.load(f)
#         else:
#             existing_meta = {}

#         existing_meta.update({
#             "PM":  materiality_result["planning_materiality"],
#             "TM":  materiality_result["tolerable_misstatement"],
#             "ISI": materiality_result["individual_significance"],
#             "TL":  materiality_result["trivial_level"]
#         })

#         with open(meta_path, "w") as f:
#             json.dump(existing_meta, f, indent=4)

#         excel_buffer = generate_excel_output_capital_assets(
#             variance_df,
#             gl_data_1,
#             filtered_tb_data,
#             card_id, year,
#             ca_addition_df=ca_addition_df,
#             ca_deletion_df=ca_deletion_df,
#             pdf_table_df=pdf_table_df,
#             client_name=client_name,
#             addition_analysis=addition_analysis,
#             matched_gl_lines=matched_gl_lines,
#             fiscal_end_date=fiscal_date,
#             materiality=materiality_result,
#         )

#         excel_buffer.seek(0)
#         result_path = os.path.join(card_folder, 'results')
#         os.makedirs(result_path, exist_ok=True)
#         with open(os.path.join(result_path, f'{client_value}.xlsx'), 'wb') as debug_f:
#             debug_f.write(excel_buffer.read())

#         excel_buffer.seek(0)
#         return jsonify({'success': True, 'message': 'Final report generated successfully'})

#     except Exception as e:
#         logger.error(f"Failed to generate final report: {str(e)}")
#         import traceback
#         traceback.print_exc()
#         return jsonify({'error': f'Failed to generate final report: {str(e)}'}), 500

# # @app.route('/save_gl_data/<card_id>/<year>', methods=['POST'])
# # def save_gl_data_route(card_id, year):
# #     try:
# #         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
# #         data = request.get_json()

# #         # Tabulator sends data wrapped in a dict, usually { "data": [...] }
# #         rows = data.get('data', [])

# #         if not rows:
# #             return jsonify({"error": "No data received"}), 400

# #         output_path = os.path.join(card_folder, "GL_2.xlsx")

# #         # If process_gl_manual already saved the full GL file, don't overwrite it
# #         # with the truncated Tabulator preview (which only shows 50 rows).
# #         # Only write when the incoming data is larger than what's on disk.
# #         if os.path.exists(output_path):
# #             existing_rows = len(pd.read_excel(output_path))
# #             if existing_rows > len(rows):
# #                 logger.info(
# #                     f"save_gl_data: existing GL_2.xlsx has {existing_rows} rows, "
# #                     f"incoming has {len(rows)} — keeping full file on disk."
# #                 )
# #                 return jsonify({"success": True, "message": "GL data already saved (full dataset preserved)"})

# #         df = pd.DataFrame(rows)
# #         df.to_excel(output_path, index=False)

# #         return jsonify({"success": True, "message": "GL Data saved successfully"})
# #     except Exception as e:
# #         logger.error(f"Error saving GL data: {e}")
# #         return jsonify({"error": str(e)}), 500

# @app.route('/save_tb_data/<card_id>/<year>', methods=['POST'])
# def save_tb_data_route(card_id, year):
#     try:
#         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#         data = request.get_json()

#         rows = data.get('data', [])

#         if not rows:
#             return jsonify({"error": "No data received"}), 400

#         df = pd.DataFrame(rows)

#         # Clean AMOUNTS: handle parentheses notation (1,234.56) → -1234.56
#         if 'AMOUNTS' in df.columns:
#             df['AMOUNTS'] = (
#                 df['AMOUNTS']
#                 .astype(str)
#                 .str.strip()
#                 .str.replace(r'^\s*\(\s*(.*?)\s*\)\s*$', r'-\1', regex=True)  # (1,234.56) → -1234.56
#                 .str.replace(',', '', regex=False)
#                 .str.replace('$', '', regex=False)
#                 .str.replace('₹', '', regex=False)
#             )
#             df['AMOUNTS'] = pd.to_numeric(df['AMOUNTS'], errors='coerce').fillna(0)

#         output_path = os.path.join(card_folder, "TB_3.xlsx")
#         df.to_excel(output_path, index=False)

#         return jsonify({"success": True, "message": "TB Data saved successfully"})
#     except Exception as e:
#         logger.error(f"Error saving TB data: {e}")
#         return jsonify({"error": str(e)}), 500


# @app.route('/pdf_table/<card_id>/<year>', methods=['GET'])
# def get_pdf_table(card_id, year):
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     csv_path = os.path.join(card_folder, "pdf_table.xlsx")
#     if not os.path.exists(csv_path):
#         return jsonify({"error": "Capital Asset Note not found in the Audit Report."}), 404
#         # return jsonify({"error": "pdf_table.xlsx not found"}), 404

#     try:
#         df = pd.read_excel(csv_path)
#         df = df.fillna("")
#         # Send back first 50 rows (adjust as needed)
#         print(f"df columns: {df.columns.tolist()}")
#         print(f"df head: {df.head()}")
#         print({"columns": df.columns.tolist(), "rows": df.head(5).to_dict(orient="records")})
#         return jsonify({
#             "columns": df.columns.tolist(),
#             "rows": df.head(5).to_dict(orient="records")
#         })
#     except Exception as e:
#         return jsonify({"error": str(e)}), 500


# @app.route('/files/<card_id>/<year>', methods=['GET'])
# def list_files(card_id, year):
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     if not os.path.exists(card_folder):
#         return jsonify({'files': []})
#     files = [f for f in os.listdir(card_folder) if f.endswith('.pkl') or f.endswith('.pdf')]
#     return jsonify({'files': files})


# @app.route('/uploaded_data/<card_id>/<filename>')
# def get_uploaded_file(card_id, filename):
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id))
#     return send_from_directory(card_folder, filename)


# @app.route('/preview/<card_id>/<year>', methods=['GET'])
# def preview_dataframes(card_id, year):
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     previews = []
#     slot_names = [
#         (1, 'Audit_PDF_1.pdf', 'pdf'),
#         (2, 'GL_2.pkl', 'dataframe'),
#         (3, 'TB_3.pkl', 'dataframe'),
#         (4, 'CA_Addition_4.pkl', 'dataframe'),
#         (5, 'CA_Deletion_5.pkl', 'dataframe')
#     ]
#     for idx, fname, ftype in slot_names:
#         file_path = os.path.join(card_folder, fname)
#         if os.path.exists(file_path):
#             if ftype == 'pdf':
#                 meta_path = os.path.join(card_folder, f'{fname}.meta.json')
#                 original_name = ''
#                 if os.path.exists(meta_path):
#                     with open(meta_path, 'r', encoding='utf-8') as meta_f:
#                         meta = json.load(meta_f)
#                         original_name = meta.get('original', '')
#                 previews.append({'name': fname, 'text': f'Successfully uploaded: {original_name}'})
#             else:
#                 try:
#                     df = pd.read_pickle(file_path)
#                     html = df.head(5).to_html(index=False)
#                     previews.append({'name': fname, 'html': html})
#                 except Exception as e:
#                     previews.append({'name': fname, 'html': f'<div style="color:red">Error loading {fname}: {str(e)}</div>'})
#         else:
#             previews.append({'name': fname, 'html': '' if ftype == 'dataframe' else '', 'text': '' if ftype == 'pdf' else ''})
#     return jsonify({'previews': previews})


# @app.route('/meta/<card_id>/<year>', methods=['GET'])
# def get_meta(card_id, year):
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     meta_path = os.path.join(card_folder, 'meta.json')
#     if not os.path.exists(meta_path):
#         return jsonify({}), 404
#     try:
#         with open(meta_path, 'r', encoding='utf-8') as f:
#             data = json.load(f)
#         return jsonify(data)
#     except Exception as e:
#         logger.error(f"Failed to read metadata: {str(e)}")
#         return jsonify({'error': str(e)}), 500


# @app.route('/meta/<card_id>/<year>', methods=['POST'])
# def save_meta(card_id, year):
#     meta_client_name = request.form.get('meta_client_name')
#     meta_fiscal_end_date = request.form.get('meta_fiscal_end_date')
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     if not os.path.exists(card_folder):
#         os.makedirs(card_folder)
#     meta_path = os.path.join(card_folder, 'meta.json')
#     meta_data = {'client_name': meta_client_name, 'fiscal_end_date': meta_fiscal_end_date}
#     try:
#         with open(meta_path, 'w', encoding='utf-8') as f:
#             json.dump(meta_data, f)
#         return jsonify({'success': True})
#     except Exception as e:
#         logger.error(f"Failed to save metadata: {str(e)}")
#         return jsonify({'error': f'Failed to save metadata: {str(e)}'}), 500


# @app.route('/result_files/<card_id>/<year>', methods=['GET'])
# def list_result_files(card_id, year):
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year), 'result')
#     if not os.path.exists(card_folder):
#         return jsonify({'files': []})
#     files = [f for f in os.listdir(card_folder) if f.endswith('.xlsx')]
#     return jsonify({'files': files})


# @app.route('/result_excel/<card_id>/<year>/<name>')
# def get_result_excel(card_id, year, name):
#     result_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year), 'result')
#     xlsx_path = os.path.join(result_folder, name)
#     if not os.path.exists(xlsx_path):
#         return abort(404)
#     return send_file(
#         xlsx_path,
#         as_attachment=True,
#         download_name=name,
#         mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
#     )


# @app.route('/cards', methods=['GET'])
# def get_cards():
#     return jsonify({'cards': load_cards()})


# @app.route('/cards', methods=['POST'])
# def add_card():
#     data = request.get_json()
#     if not data or 'id' not in data or 'name' not in data or 'date' not in data:
#         return jsonify({'error': 'Missing card data'}), 400
#     cards = load_cards()
#     new_card = {'id': data['id'], 'name': data['name'], 'date': data['date']}
#     if 'tenant' in data and data['tenant']:
#         new_card['tenant'] = data['tenant']
#     cards.append(new_card)
#     save_cards(cards)
#     return jsonify({'success': True})


# @app.route('/delete_card/<card_id>', methods=['DELETE'])
# def delete_card(card_id):
#     cards = load_cards()
#     cards = [card for card in cards if card['id'] != card_id]
#     save_cards(cards)
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id))
#     if os.path.exists(card_folder):
#         import shutil
#         shutil.rmtree(card_folder)
#     return jsonify({'success': True})


# @app.route('/delete_year/<card_id>/<year>', methods=['DELETE'])
# def delete_year(card_id, year):
#     cards = load_cards()
#     updated = False
#     for card in cards:
#         if card['id'] == card_id and 'years' in card:
#             if year in card['years']:
#                 card['years'].remove(year)
#                 updated = True
#                 break
#     if updated:
#         save_cards(cards)
#         year_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#         import shutil
#         if os.path.exists(year_folder):
#             shutil.rmtree(year_folder)
#         return jsonify({'success': True})
#     return jsonify({'error': 'Card or year not found'}), 404

# @app.route('/case6_ca_addition/<card_id>/<year>', methods=['GET'])
# def case6_ca_addition(card_id, year):
#     card_folder = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(card_id), str(year))
#     file_path = os.path.join(card_folder, "CA_Addition_4.pkl")
#     if not os.path.exists(file_path):
#         return jsonify({'error': 'CA Addition file not found'}), 404

#     try:
#         df = pd.read_pickle(file_path)
#         # Replace NaN with empty string for frontend
#         df = df.fillna("")
#         data = df.to_dict(orient="records")
#         return jsonify({"rows": data})
#     except Exception as e:
#         return jsonify({'error': str(e)}), 500


# @app.route('/case_uploaded_data/<card_id>/<year>/<filename>')
# def case_get_uploaded_file(card_id, year, filename):
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     print(f"from case_get_uploaded_file card_folder: {card_folder}, filename: {filename}")
#     return send_from_directory(card_folder, filename)

# def clean_record(record):
#     import numpy as np
#     """Convert numpy types to Python native types for JSON serialization"""
#     clean = {}
#     for k, v in record.items():
#         if isinstance(v, (np.int64, np.int32)):
#             clean[k] = int(v)
#         elif isinstance(v, (np.float64, np.float32)):
#             clean[k] = float(v)
#         elif pd.isna(v):
#             clean[k] = None
#         else:
#             clean[k] = v
#     return clean

# @app.route('/ca_addition_match/<card_id>/<year>', methods=['POST'])
# def ca_addition_match(card_id, year):
#     data = request.get_json()
#     divisions = data.get("divisions", [])
#     print(f"division: {divisions}")

#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     gl_file = os.path.join(card_folder, "GL_2.xlsx")

#     if not os.path.exists(gl_file):
#         return jsonify({"error": "GL_2.xlsx not found"}), 404

#     AMOUNT_MATCH_TOLERANCE = 1.00

#     try:
#         df_gl = pd.read_excel(gl_file)

#         if "AMOUNTS" not in df_gl.columns:
#             return jsonify({"error": "GL file missing AMOUNTS column"}), 400

#         # ?? Clean AMOUNTS
#         df_gl["AMOUNTS"] = (
#             df_gl["AMOUNTS"]
#             .astype(str)
#             .str.replace(r"[,$]", "", regex=True)
#             .str.replace(r"\((.*)\)", r"-\1", regex=True)
#         )
#         df_gl["AMOUNTS"] = pd.to_numeric(df_gl["AMOUNTS"], errors="coerce")
#         df_gl = df_gl.dropna(subset=["AMOUNTS"])

#         results = []
#         for div in divisions:  # ?? multiple divisions supported
#             total = pd.to_numeric(div.get("total", 0), errors="coerce")
#             if pd.isna(total):
#                 total = 0

#             print(f"Processing division: {div.get('division')} with total: {total}")

#             # ? Match rows
#             matched_rows = df_gl.loc[
#                 (df_gl["AMOUNTS"].sub(total).abs() < AMOUNT_MATCH_TOLERANCE) |
#                 (df_gl["AMOUNTS"].sub(-total).abs() < AMOUNT_MATCH_TOLERANCE)
#             ]

#             # ? Keep required cols
#             cols_to_keep = ["GL_CODE", "ACCOUNT_DESCRIPTION", "AMOUNTS"]
#             available_cols = [c for c in cols_to_keep if c in matched_rows.columns]
#             matched_rows = matched_rows[available_cols].reset_index(drop=True)

#             matches = matched_rows.to_dict(orient="records")

#             results.append({
#                 "section": div.get("section"),
#                 "division": div.get("division"),
#                 "total": total,
#                 "category": div.get("category"),
#                 "period": div.get("period"),
#                 "matches": matches
#             })

#         return jsonify({"results": results})

#     except Exception as e:
#         import traceback
#         print("ERROR:", e)
#         print(traceback.format_exc())
#         return jsonify({"error": str(e), "results": []}), 500



# @app.route('/ca_addition_save/<card_id>/<year>', methods=['POST'])
# def ca_addition_save(card_id, year):
#     data = request.get_json()
#     selections = data.get("selections", [])

#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     gl_file = os.path.join(card_folder, "GL_2.xlsx")
#     output_file = os.path.join(card_folder, "final_ca_addition.csv")

#     if not os.path.exists(gl_file):
#         return jsonify({"error": "GL_2.xlsx not found"}), 404

#     try:
#         df_gl = pd.read_excel(gl_file)

#         # Normalize AMOUNTS column
#         df_gl["AMOUNTS"] = (
#             df_gl["AMOUNTS"].astype(str)
#             .str.replace(r"[,$]", "", regex=True)
#             .str.replace(r"\((.*)\)", r"-\1", regex=True)
#         )
#         df_gl["AMOUNTS"] = pd.to_numeric(df_gl["AMOUNTS"], errors="coerce")

#         final_rows = []

#         for sel in selections:
#             gl_code = sel.get("GL_CODE")
#             desc = sel.get("ACCOUNT_DESCRIPTION", "").strip()
#             amt = pd.to_numeric(sel.get("AMOUNTS"), errors="coerce")

#             # strict match on all 3
#             matched = df_gl.loc[
#                 (df_gl["GL_CODE"] == gl_code) &
#                 (df_gl["ACCOUNT_DESCRIPTION"].astype(str).str.strip() == desc) &
#                 (df_gl["AMOUNTS"] == amt)
#             ]

#             if matched.empty:
#                 continue

#             matched = matched.copy()
#             matched["Division"] = sel.get("division")
#             final_rows.append(matched)

#         if not final_rows:
#             return jsonify({"error": "No matching rows found in GL"}), 400

#         final_df = pd.concat(final_rows, ignore_index=True)
#         final_df.to_csv(output_file, index=False)

#         return jsonify({
#             "success": True,
#             "file": "final_ca_addition.csv",
#             "count": len(final_df)
#         })
#     except Exception as e:
#         import traceback
#         print("ERROR in ca_addition_save:", e)
#         print(traceback.format_exc())
#         return jsonify({"error": str(e), "success": False}), 500



# @app.route('/status/<card_id>/<year>', methods=['GET'])
# def get_status(card_id, year):
#     card_folder = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(card_id), str(year))
#     status = {
#         "1": os.path.exists(os.path.join(card_folder, "pdf_table.xlsx")),
#         "2": os.path.exists(os.path.join(card_folder, "GL_2.xlsx")),
#         "3": os.path.exists(os.path.join(card_folder, "TB_3.xlsx")),
#         "4": os.path.exists(os.path.join(card_folder, "variance.xlsx")),
#     }
#     return jsonify(status)

 
# @app.route("/preview/gl/<card_id>/<year>")
# def preview_gl(card_id, year):
#     import pandas as pd
#     import numpy as np
#     import os

#     file_path = f"uploaded_data/{card_id}/{year}/GL_2.xlsx"
#     if not os.path.exists(file_path):
#         return jsonify({"error": "File not found"}), 404

#     df = pd.read_excel(file_path)

#     # Replace NaN/NaT with None so JSON is valid
#     df = df.replace({np.nan: None})

#     preview = df.head(50).to_dict(orient="records")
#     columns = list(df.columns)

#     return jsonify({"columns": columns, "data": preview})


# @app.route("/preview/<step>/<card_id>/<year>")
# def preview_file(step, card_id, year):
#     import pandas as pd
#     import numpy as np
#     import os

#     step_map = {
#         "pdf": "pdf_table.xlsx",
#         "gl": "GL_2.xlsx",
#         "tb": "TB_3.xlsx",
#         "caadd": "CA_Addition_4.xlsx",
#         "cadel": "CA_Deletion_4.xlsx",
#     }

#     if step not in step_map:
#         return jsonify({"error": "Invalid step"}), 400

#     file_path = f"uploaded_data/{card_id}/{year}/{step_map[step]}"
#     if not os.path.exists(file_path):
#         return jsonify({"error": "File not found"}), 404

#     print(file_path)
#     df = pd.read_excel(file_path)
#     df = df.fillna("")

#     preview = df.head(50).to_dict(orient="records")
#     columns = list(df.columns)

#     return jsonify({"columns": columns, "data": preview})


# @app.route("/download/<card_id>/<year>")
# def download(card_id, year):
#     import os
#     from flask import send_file, abort
    
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))

#     # --- 1. Get client info and determine final filename ---
#     meta_path = os.path.join(card_folder, 'meta.json')
#     if not os.path.exists(meta_path):
#         # The file cannot be downloaded if the metadata isn't present
#         return abort(404, description="Metadata file not found.")

#     try:
#         with open(meta_path, 'r', encoding='utf-8') as f:
#             meta_data = json.load(f)
#             client_value = meta_data.get('client_name', 'Client')
#             fiscal_date_str = meta_data.get('fiscal_end_date', 'YYYY-MM-DD')
#             print(f"Metadata loaded: client_name={client_value}, fiscal_end_date={fiscal_date_str}")
#     except Exception:
#         print(f"Error reading meta.json in {card_folder}")
#         client_value = "Client"
#         fiscal_date_str = "YYYY-MM-DD"
    
#     # The file path to the *already saved* final Excel file
#     # This file is created in the /upload/<card_id>/<year> route's final block
#     result_folder = os.path.join(card_folder, 'results')
#     print(f"Result folder: {result_folder}")
#     file_path = os.path.join(result_folder, f'{client_value}.xlsx')
#     print(f"Attempting to send file: {file_path}")

#     # --- 2. Check if the file exists and send it ---
#     if not os.path.exists(file_path):
#         # If the file hasn't been generated yet, return 404
#         return abort(404, description=f"Final Excel file '{client_value}.xlsx' not found in the processing folder. Please run the final upload step first.")
        
#     # Create the user-friendly download filename
#     filename = f"CapitalAssets_{client_value}_{fiscal_date_str}.xlsx"

#     # Send the pre-existing file directly
#     return send_file(
#         file_path,
#         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
#         as_attachment=True,
#         download_name=filename
#     )
# @app.route("/preview/meta/<card_id>/<year>")
# def preview_meta(card_id, year):
#     import os, json
 
#     file_path = f"uploaded_data/{card_id}/{year}/meta.json"
#     if not os.path.exists(file_path):
#         return jsonify({"exists": False}), 404
 
#     with open(file_path, "r") as f:
#         data = json.load(f)
 
#     return jsonify({
#         "exists": True,
#         "client_name": data.get("client_name"),
#         "fiscal_end_date": data.get("fiscal_end_date"),
#         "plan_type": data.get("plan_type"),
#         "gl_codes": data.get("gl_codes", []),
#     })
 

# # ---------------------------------------------
# # Capital Asset Listing Template Fixings
# # ---------------------------------------------





# # Required standardized column names used downstream
# STANDARD_FIELDS = {
#     "Item": "ITEM",
#     "Acquisition_Date": "ACQUISITION_DATE",
#     "Life": "LIFE",
#     "Cost": "COST",
#     "Asset_Tag_Number": "ASSET_TAG_NUMBER",
#     "Earlier_year": "BEGIN_ACCUMULATED",   # ← Match heuristic_cols
#     "Later_year": "DEPRECIATION_CY",       # ← Already correct
#     "ASSET_STATUS": "ASSET_STATUS"  # New field for asset status
# }
# # -------------------- UTIL: GEMINI CALL + SAFE JSON PARSE --------------------
# def _call_gemini(prompt_text):
#     """
#     Simple wrapper to call Gemini model and try to return a parsed JSON object
#     or a python object (dict/list) if possible. Returns the raw parsed object
#     or the raw string if parsing fails.
#     """
#     resp = model1.generate_content([prompt_text])
#     raw = getattr(resp, "text", "") or str(resp).strip()

#     # Remove fenced code blocks if present
#     if raw.startswith("```json"):
#         raw = raw[7:-3].strip()
#     # Replace Python None with JSON null, single quotes with double quotes for safer json.parse
#     normalized = raw.replace("None", "null").replace("'", '"')
    
#     # print(f"Gemini raw response: {raw}")
#     print(f"Gemini normalized response: {normalized}")
#     logger.info(f"Gemini normalized response: {normalized}")

#     # Try JSON parse
#     try:
#         return json.loads(normalized)
#     except Exception:
#         # Try literal_eval on original (not-normalized) text as fallback
#         try:
#             return ast.literal_eval(raw)
#         except Exception:
#             # Return raw for caller to handle
#             return raw

# # -------------------- HEADER DETECTION --------------------
# def detect_header_index_preview(rows_preview):
#     """
#     rows_preview: list of row arrays (strings/values)
#     Return 0-based index (relative to the provided preview) that likely contains header names.
#     If uncertain or parse fail - returns 0.
#     """
#     # Build readable preview string
#     preview_lines = []
#     for r in rows_preview:
#         # represent each cell as string and separate with " | "
#         preview_lines.append(" | ".join(["" if c is None else str(c) for c in r]))
#     preview_text = "\n".join(preview_lines)

#     prompt = f"""
#     You are given {len(rows_preview)} rows from a spreadsheet (rows shown in top-to-bottom order).
#     One of these rows is most likely the header row (column names). Here are the rows:

#     {preview_text}

#     Return ONLY a JSON object with the 0-based index of the header row in the provided list, like this:
#     {{"Index": 3}}

#     If you are not sure, return Index as 0. No other keys or text.
#     """
#     res = _call_gemini(prompt)
#     if isinstance(res, dict) and "Index" in res:
#         try:
#             logger.info(f"Res: {res}")
#             return int(res["Index"])
#         except Exception:
#             return 0
#     # If string or parse fail, try to find an integer inside
#     if isinstance(res, str):
#         # attempt to find digits
#         import re
#         m = re.search(r'\b(\d+)\b', res)
#         if m:
#             logger.info(f"m: {m}")
#             return int(m.group(1))
#     return 0

# def detect_column_mapping(headers):
#     """
#     Given a list of header strings, ask Gemini to return mapping for required fields.
#     Returns a dict like {'Item': <index or None>, 'Acquisition_Date': <index or None>, ...}
#     """
#     columns_preview = "\n".join([f"{i}: {h}" for i, h in enumerate(headers)])

#     # prompt = f"""
#     # You are an expert in interpreting financial fixed asset registers.

#     # Here is a list of column headers (0-based index):
#     # {columns_preview}

#     # Your job is to identify which columns correspond to each of the following standardized fields.
#     # Return ONLY a JSON object mapping each field name to its column index (integer) or null if not found.

#     # **CRITICAL**
#     # DO NOT get confused for the Item column.
#     # - Item may be called 'Description', 'Asset Description', 'Asset Name'
#     # - DO NOT treat Asset ID, Tag Number, or Code as Item

#     # 🔍 **Critical disambiguation rules:**
#     # - If both 'Accum Depr' columns exist:
#     #     - Earlier year = Beginning_Accumulated_Depreciation
#     #     - Later year = Current_Year_Accumulated_Depreciation
#     # - Example:
#     #     - 'Accum Depr 12/31/2023' → Earlier_year
#     #     - 'Accum Depr 12/31/2024' → Later_year
#     # - If only one 'Accum Depr' column exists → assume Earlier_year
#     # - If 'Beg Dep' or similar name is present, then this will be treated for → assume Earlier_year

#     # 🔍 **Asset_Status rules (IMPORTANT):**
#     # - Asset_Status may be named:
#     #     - 'Status'
#     #     - 'Asset Status'
#     #     - 'Disposed'
#     #     - 'Active / Inactive'
#     #     - 'Retired'
#     #     - 'Sold'
    
#     # - Asset_Tag_Number can be defined as-> Asset Tag, Asset Number, or similar words
#     # - If a column represents the operational or disposal status of the asset,
#     #   map it to Asset_Status.

#     # {{
#     #   "Item": <index|null>,
#     #   "Acquisition_Date": <index|null>,
#     #   "Life": <index|null>,
#     #   "Cost": <index|null>,
#     #   "Asset_Tag_Number": <index|null>,
#     #   "Asset_Status": <index|null>,
#     #   "Earlier_year": <index|null>,
#     #   "Later_year": <index|null>
#     # }}

#     # ---
#     # Respond strictly with a valid JSON object and no other text.
#     # """

#     prompt = f"""
#     You are an expert in interpreting financial fixed asset registers.
    
#     Headers list:
#     {columns_preview}

#     Map headers to these fields. Return ONLY a JSON object.

#     ### 1. Item Disambiguation
#     - Item = 'Description', 'Asset Name', 'Asset Description'.
#     - NEVER use 'Asset ID', 'Tag #', 'Serial', or 'Code'.

#     ### 2. Depreciation Logic (CRITICAL)
#     We need to distinguish between 'Beginning Accum Depr' (Earlier_year) and 'Ending Accum Depr' (Later_year).
    
#     - **Earlier_year (Beginning Balance):**
#         - Priority 1: Any column with 'Beg', 'Beginning', 'Opening', 'Prior Year', 'Beg.', or similar words.
#         - Priority 2: If two 'Accum Depr' columns exist, the one with the EARLIER date.
#         - Priority 3: If only one 'Accum Depr' exists, map it here.
    
#     - **Later_year (Ending Balance):**
#         - Priority 1: Any column with 'End', 'Closing', 'Current Year Accum', 'CURR YTD', or similar words.
#         - Priority 2: If two 'Accum Depr' columns exist, the one with the LATER date.
#         - NOTE: Do NOT map 'Current Depreciation' or 'Depr Expense' or 'Acuumulated Depreciation' or 'Depreciation' here. That is an annual expense, not an accumulated balance.

#     ### 3. Asset Identification
#     - Asset_Tag_Number: 'Asset Tag', 'Tag #', 'Asset Number', 'Inventory ID'.
#     - Asset_Status: 'Status', 'Disposed', 'Retired', 'Active/Inactive', 'Assets Status'.

#     {{
#       "Item": <int|null>,
#       "Acquisition_Date": <int|null>,
#       "Life": <int|null>,
#       "Cost": <int|null>,
#       "Asset_Tag_Number": <int|null>,
#       "Asset_Status": <int|null>,
#       "Earlier_year": <int|null>,
#       "Later_year": <int|null>
#     }}
    
#     Respond strictly with a valid JSON object and no other text.
#     """
    
#     res = _call_gemini(prompt)

#     expected_keys = [
#         "Item",
#         "Acquisition_Date",
#         "Life",
#         "Cost",
#         "Asset_Tag_Number",
#         "Asset_Status",
#         "Earlier_year",
#         "Later_year"
#     ]

#     if isinstance(res, dict):
#         out = {}
#         for k in expected_keys:
#             v = res.get(k)
#             if isinstance(v, str) and v.lower() == "null":
#                 v = None
#             out[k] = v
#         return out

#     # Fallback parsing if Gemini returns raw JSON text
#     try:
#         parsed = json.loads(str(res))
#         return {k: parsed.get(k) for k in expected_keys}
#     except Exception:
#         return {k: None for k in expected_keys}


# # -------------------- ITEM TO CATEGORY (YOUR ORIGINAL LLM FUNCTION PRESERVED) --------------------

# def item_to_category(df, batch_size=40):
#     """
#     Assigns categories to asset items using Gemini API in batches with JSON-cleaning and retry.
#     """
#     if 'Item' not in df.columns:
#         logger.error("Error: 'Item' column not found in DataFrame.")
#         return ['Uncategorized'] * len(df)

#     items = df['Item'].tolist()
#     total = len(items)
#     logger.info(f"Total items: {total}")
#     all_categories = []

#     def _safe_json_parse(raw_text):
#         """Remove bad control chars and try to parse JSON safely."""
#         import re, ast
#         text = re.sub(r'[\x00-\x1F\x7F]', '', raw_text)  # remove control chars
#         text = text.replace("None", "null").replace("'", '"').strip()
#         if text.startswith("```json"):
#             text = text[7:-3].strip()
#         try:
#             return json.loads(text)
#         except Exception:
#             try:
#                 return ast.literal_eval(text)
#             except Exception:
#                 return {}

#     for i in range(0, total, batch_size):
#         batch = items[i:i + batch_size]
#         logger.info(f"Processing batch {i // batch_size + 1} with {len(batch)} items")

#         prompt = f"""
#         You are an expert Fixed Asset Accountant. Your task is to classify each asset item into one of the fixed categories below.

#         ### Fixed Asset Categories
#         - Computer and IT Equipment
#         - Office Equipment
#         - Furniture and Fixtures
#         - Leasehold Improvements
#         - Intangible Assets
#         - Vehicles
#         - Machinery
#         - Building and Improvement
#         - Mutual Help dwellings
#         - Rental dwellings and other structures
#         - Mutual Funds
#         - Other

#         ### Rules
#             1. Use only one of the above categories. Do NOT invent new categories.
#             2. Vehicles includes any transport (cars, trucks, vans, RVs, trailers, forklifts).
#             3. Abbreviations like 'ST' means Street.
#             4. The rental items will also come under the Building category.
#             5. Output must be a single JSON object exactly like:

#         ### Rules
#             1. Use only one of the above categories. Do NOT invent new categories.
#             2. Vehicles includes any transport (cars, trucks, vans, RVs, trailers, forklifts).
#             3. Abbreviations like 'ST' means Street.
#             4. **Mutual Help dwellings** includes: mutual help dwellings, low-rent housing units, residential homes,
#                apartments, townhomes, duplexes, scattered site homes, single-family units, and any
#                item that is a residential living structure or unit. This is its own category — do NOT
#                place these in "Building and Improvement".
#             5. **Building and Improvement** includes: office buildings, community centers, admin
#                buildings, warehouses, maintenance facilities, non-residential commercial structures,
#                and leasehold/building improvements that are NOT residential dwellings.
#             6. Rental items that are residential in nature go under **Rental dwellings and other structures**. Non-residential
#                rental properties go under **Building and Improvement**.
#             7. Output must be a single JSON object exactly like:

#             Respond ONLY with JSON:
#         ```json{{"Category": ["category1", "category2", ...]}}```
#             where the list length equals the number of input items.

#         ### Asset List
#         {json.dumps(batch)}
#         """

#         try:
#             response = model.generate_content([prompt])
#             raw_text = getattr(response, "text", "") or str(response)
#             logger.info(f"Raw Text: {raw_text}")
#             data = _safe_json_parse(raw_text)
#             cats = data.get("Category", [])

#             if len(cats) != len(batch):
#                 logger.info(f"Mismatch in batch {i // batch_size + 1}, retrying once...")
#                 response = model.generate_content([prompt])
#                 raw_text = getattr(response, "text", "") or str(response)
#                 data = _safe_json_parse(raw_text)
#                 cats = data.get("Category", [])

#             if len(cats) != len(batch):
#                 logger.info(f"Batch {i // batch_size + 1} failed — using fallback.")
#                 cats = ['Uncategorized'] * len(batch)

#             all_categories.extend(cats)

#         except Exception as e:
#             logger.error(f"Error in batch {i // batch_size + 1}: {e}")
#             all_categories.extend(['Uncategorized'] * len(batch))

#     if len(all_categories) != total:
#         logger.info(f"Final mismatch: {len(all_categories)} vs {total}. Padding fallback.")
#         all_categories.extend(['Uncategorized'] * (total - len(all_categories)))
#     logger.info(f"All categories: \n{all_categories}")
#     return all_categories

# # ----------------------------------------------------------------------
# # Upload Started
# # ----------------------------------------------------------------------

# # === Utility ===
# def ensure_dir(path):
#     os.makedirs(path, exist_ok=True)

# # === Route: Upload Asset File ===
# @app.route('/upload_asset/<client_id>', methods=['POST'])
# def upload_asset(client_id):
#     if 'file' not in request.files:
#         return jsonify({'error': 'No file provided'}), 400


#     file = request.files['file']
#     print(f" The file name is: \n{file.filename}")
#     if file.filename == '':
#         return jsonify({'error': 'No file selected'}), 400

#     client_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id)
#     assets_path = os.path.join(client_path, 'assets')
#     ensure_dir(assets_path)

#     file_path = os.path.join(assets_path, file.filename)
#     file.save(file_path)

#     return jsonify({'message': 'File uploaded successfully', 'path': file_path})

# # === Route: Upload Asset File for year ===
# @app.route('/upload_asset_year/<client_id>/<year>', methods=['POST'])
# def upload_asset_year(client_id, year):
#     if 'file' not in request.files:
#         return jsonify({'error': 'No file provided'}), 400


#     file = request.files['file']
#     print(f" The file name is: \n{file.filename}")
#     if file.filename == '':
#         return jsonify({'error': 'No file selected'}), 400

#     client_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, year)
#     assets_path = os.path.join(client_path, 'assets')
#     ensure_dir(assets_path)

#     file_path = os.path.join(assets_path, file.filename)
#     file.save(file_path)

#     return jsonify({'message': 'File uploaded successfully', 'path': file_path})
# # ----------------------------------------------------------------------
# # Upload Finished
# # ----------------------------------------------------------------------



# # ----------------------------------------------------------------------
# # Process Started
# # ----------------------------------------------------------------------

# # ========================= DIRECTORY SETUP =========================
# os.makedirs("./excel", exist_ok=True)   # for output Excel
# os.makedirs("./images", exist_ok=True)  # for masked/debug images

# EXCEL_OUTPUT = "./excel/Fixed_Assets_Master_Cleaned.xlsx"
# SAVE_MASKED = True

# cpu_count = os.cpu_count()
# MAX_WORKERS = max(1, cpu_count - 2) 
# print(f"Using {MAX_WORKERS} threads (detected {cpu_count} CPU cores)")

# # ========================= HELPERS =========================
# def correct_orientation(img):
#     try:
#         exif = img._getexif()
#         if exif:
#             ori = exif.get(0x0112)
#             if ori == 3: img = img.rotate(180, expand=True)
#             if ori == 6: img = img.rotate(270, expand=True)
#             if ori == 8: img = img.rotate(90, expand=True)
#     except: pass
#     return img

# def page_to_b64(page, page_num, save_path=None):
#     pix = page.get_pixmap(matrix=fitz.Matrix(200/72, 200/72))
#     img = Image.open(io.BytesIO(pix.tobytes("png")))
#     img = correct_orientation(img)
#     arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
#     gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
#     _, mask = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
#     inverted = cv2.bitwise_not(mask)
#     result = Image.fromarray(inverted)
#     # img_dir = "./images"
#     if SAVE_MASKED:
#         os.makedirs(save_path, exist_ok=True)
#         result.save(os.path.join(save_path, f"masked_{page_num+1:03d}.png"))
#         # result.save(f"{img_dir}/masked_{page_num+1:03d}.png")
#     buf = io.BytesIO()
#     result.save(buf, format="PNG")
#     return base64.b64encode(buf.getvalue()).decode()

# # ========================= PROMPT (CRITICAL) =========================
# JSON_PROMPT = """You are extracting tabular data from a Fixed Asset Register PDF page.
# Return ONLY a valid JSON array. No markdown, no code blocks, no explanations.

# Rules:
# - **CRITICAL AND STRICT** Do not create any special symbol in the text while extraction.
# - Include total rows
# - Multiple tables on page → multiple objects
# - No table → return exactly: []
# - Output must be valid JSON parseable by json.loads()
# - Never wrap in ```json```

# Required format As In Example:
# [
#   {
#     "table": {
#       "columns": ['<col1_name>', '<col2_name>',],
#       "rows": [
#         ["EQUIP CORP", "REFRIGERATOR- TRUE MODEL T-23", "", "96-H-003", "02101", "21001", "1/18/1996", "0.00", "0.00", "0", "119", "D", "EQUIP CORP", "SL", "DEPRCOR"],
#         ...
#       ]
#     }
#   }
# ]

# Extract now from the image."""

# # ========================= PROCESS PAGE =========================
# def process_page(args) -> List[pd.DataFrame]:
#     page_num, page, image_save_dir = args
#     try:
#         b64 = page_to_b64(page, page_num, save_path=image_save_dir)

#         response = model1.generate_content([
#             JSON_PROMPT,
#             {"inline_data": {"mime_type": "image/png", "data": b64}},
#         ], request_options={"timeout": 120})

#         raw = response.text.strip()

#         # Clean stray markdown if Gemini disobeys
#         if raw.startswith("```"):
#             raw = raw.split("```", 1)[-1].rsplit("```", 1)[0].strip()

#         print(f"\n--- Page {page_num+1} JSON Response ---\n{raw[:500]}{'...' if len(raw)>500 else ''}\n")

#         if not raw or raw == "[]" or "NO_TABLE" in raw.upper():
#             print(f"   Page {page_num+1} → No table found")
#             return []

#         try:
#             data = json.loads(raw)
#         except json.JSONDecodeError as e:
#             print(f"   Page {page_num+1} → JSON ERROR: {e}")
#             print(f"   Raw: {raw}")
#             return []

#         tables = []
#         for item in data:
#             if "table" not in item:
#                 continue
#             tbl = item["table"]
#             if "columns" not in tbl or "rows" not in tbl:
#                 continue

#             df = pd.DataFrame(tbl["rows"], columns=tbl["columns"])
#             df = df.fillna("")
#             tables.append(df)
#             print(f"   Page {page_num+1} → Table extracted: {len(df)} rows × {len(df.columns)} cols")

#         print(f"   Page {page_num+1} → {len(tables)} table(s) total")
#         return tables

#     except Exception as e:
#         print(f"   Page {page_num+1} → EXCEPTION: {e}")
#         return []

# @app.route('/process_pdfs/<client_id>', methods=['POST'])
# def process_pdfs(client_id):
#     client_dir = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'assets')
#     pdf_files = [f for f in os.listdir(client_dir) if f.lower().endswith('.pdf')]
#     output_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, "asset_listing.xlsx")
#     # Create a subfolder for images inside the client's directory
#     image_save_dir = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'processed_images')
#     if not pdf_files:
#         return jsonify({"error": "No PDF files found"}), 400
#     all_dfs: List[pd.DataFrame] = []
#     for f in pdf_files:
#         start = time.time()
#         doc = fitz.open(os.path.join(client_dir, f))
#         print(f"Processing {len(doc)} pages from:\n{os.path.join(client_dir, f)}\n")

#         with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
#             futures = [executor.submit(process_page, (i, doc.load_page(i), image_save_dir)) for i in range(len(doc))]
#             for f in as_completed(futures):
#                 tables = f.result()
#                 all_dfs.extend(tables)

#         doc.close()
#     final_df = pd.concat(all_dfs, ignore_index=True)
#     final_df = final_df.fillna("")

#     columns = detect_column_mapping(final_df.columns.tolist())

#     # Rename columns to standardized names
#     rename_map = {}
#     for std_name, col_name in STANDARD_FIELDS.items():
#         idx = columns.get(std_name)
#         if idx is not None and 0 <= idx < len(final_df.columns):
#             actual_col = final_df.columns[idx]
#             rename_map[actual_col] = col_name

#     final_df = final_df.rename(columns=rename_map)
#     print(f"Renamed columns: {rename_map}")

#     # Prepare for categorization: item_to_category expects column named 'Item'
#     to_cat = final_df.copy()
#     if 'ITEM' in to_cat.columns:
#         to_cat = to_cat.rename(columns={'ITEM': 'Item'})
#     print(f"To cat: \n{to_cat.columns}")

#     # Call LLM to get categories (your original function)
#     try:
#         to_cat['Item'] = (
#             to_cat['Item']
#             .astype(str)
#             .fillna("")
#             .str.strip()
#         )

#         # Remove rows where Item is empty, None, nan, null, or looks like a total line
#         to_cat = to_cat[
#             ~to_cat['Item'].str.lower().isin(["none", "nan", "null", "na", "n/a", ""])
#         ]
#         to_cat = to_cat[
#             ~to_cat['Item'].str.contains(r'\btotal\b', case=False, na=False)
#         ]
#         logger.info(f"Len of To_cat: {len(to_cat)}")
#         logger.info(f"Len of to_cat[item]: {len(to_cat['Item'])}")
#         categories = item_to_category(to_cat)
#         # if categories and len(categories) == len(to_cat):
#         #     merged['Category'] = categories
#         if categories:
#             to_cat['Category'] = categories + [''] * (len(to_cat) - len(categories))

#         else:
#             to_cat['Category'] = [''] * len(to_cat)
#     except Exception as e:
#         app.logger.exception("Category assignment failed")
#         to_cat['Category'] = [''] * len(to_cat)

#     # Reorder final columns to have Category first then key fields
#     final_order = ['Category'] + [c for c in ['ITEM', 'ASSET_STATUS', 'ACQUISITION_DATE', 'COST', 'LIFE'] if c in to_cat.columns]
#     final_order += [c for c in to_cat.columns if c not in final_order]
#     to_cat = to_cat[final_order]

#     # Extract disposed from the listings.
#     disposed_df = pd.DataFrame()

#     if 'ASSET_STATUS' in to_cat.columns:
#         disposed_df = to_cat[
#             to_cat['ASSET_STATUS']
#             .astype(str)
#             .str.contains(r'\bdisposed\b', case=False, na=False)
#         ].copy()

#     # Save disposed assets if any found
#     if not disposed_df.empty:
#         disposed_path = os.path.join(
#             app.config['UPLOAD_FOLDER'],
#             client_id,
#             'disposed_assets.xlsx'
#         )
#         disposed_df.to_excel(disposed_path, index=False, engine="openpyxl")
#     else:
#         disposed_path = None


#     # Save as asset_listing.xlsx
#     # output_path = os.path.join(client_dir, "asset_listing.xlsx")
#     to_cat.to_excel(output_path, index=False)

#     return jsonify({"success": True, "rows": len(to_cat)})


# # In s.py, add the new function:

# def excel_to_raw_pickle(file_path: str, output_path: str) -> List[List[Any]] | None:
#     """
#     Reads an Excel file, converts all sheets into one raw list-of-lists (preserving headers),
#     saves the raw data list to a pickle file, and returns the raw data.
#     """
#     try:
#         # Use pandas to read the entire file, getting all sheets
#         xls = pd.ExcelFile(file_path)
        
#         all_raw_rows = []
#         for sheet_name in xls.sheet_names:
#             # Read all rows (header=None)
#             df = xls.parse(sheet_name, header=None)
            
#             # Convert to list of lists (raw rows)
#             raw_rows = df.astype(str).replace({'nan': ''}).values.tolist()
#             all_raw_rows.extend(raw_rows)
            
#         if not all_raw_rows:
#             return None
        
#         # Simple cleanup: remove all-empty columns and rows across the entire file
#         # non_empty_cols = [i for i, col in enumerate(zip(*all_raw_rows)) if any(str(c).strip() for c in col)]
#         # all_raw_rows = [[r[i] for i in non_empty_cols] for r in all_raw_rows]
#         all_raw_rows = [r for r in all_raw_rows if any(str(c).strip() for c in r)]

#         # Save the list-of-lists to a pickle file
#         pd.to_pickle(all_raw_rows, output_path)

#         return all_raw_rows
#     except Exception as e:
#         logger.error(f"Error converting Excel to Pickle: {e}")
#         return None
    

# # -------------------- GL HEADER DETECTION --------------------
# def detect_gl_header_index_preview(rows_preview: List[List[Any]]) -> int:
#     """
#     rows_preview: list of row arrays (strings/values)
#     Return 0-based index (relative to the provided preview) that likely contains header names.
#     If uncertain or parse fail - returns 0.
#     """
#     # Build readable preview string
#     preview_lines = []
#     for r in rows_preview:
#         # represent each cell as string and separate with " | "
#         preview_lines.append(" | ".join(["" if c is None else str(c) for c in r]))
#     preview_text = "\n".join(preview_lines)

#     print(f"Raw gl Rows are: \n{preview_text}")

#     prompt = f"""
#     You are given {len(rows_preview)} rows from a General Ledger (GL) spreadsheet.
#     One of these rows is most likely the header row (column names). Here are the rows:

#     {preview_text}

#     Return ONLY a JSON object with the 0-based index of the header row in the provided list, like this:
#     {{"Index": 3}}

#     If you are not sure, return Index as 0. No other keys or text.
#     """
#     res = _call_gemini(prompt)
#     if isinstance(res, dict) and "Index" in res:
#         try:
#             print(f"Res: \n{res}")
#             return int(res["Index"])
#         except Exception:
#             pass
#     return 0

# # -------------------- GL COLUMN MAPPING --------------------

# GL_STANDARD_FIELDS = {
#     "GL_CODE": ["GL_Code", "Account_Number"],
#     "ACCOUNT_TYPE": ["Account_Type", "Type/Class", "Type", "Class"],
#     "AMOUNTS": ["Amount", "Amounts", "Amount", "Net Amount", "Debit",],
#     "DATE": ["Date", "Transaction_Date", "Effective_Date", "Doc. Date", "Doc Date", "Posted Date", "Post Date"],
#     "ACCOUNT_DESCRIPTION": ["Account_Description", "GL_Title", "Description", "Title", "Description/Reference"]
# }


# def detect_gl_column_mapping(headers: List[str]) -> Dict[str, Any]:
#     """
#     Given a list of GL header strings, ask Gemini to return mapping for required fields.
#     Returns a dict like {'GL_CODE': <index or None>, 'ACCOUNT_TYPE': <index or None>, ...}
#     """
#     columns_preview = "\n".join([f"{i}: {h}" for i, h in enumerate(headers)])
#     required_fields_list = "\n".join([f'- "{k}" (e.g., {", ".join(v)})' for k, v in GL_STANDARD_FIELDS.items()])

#     prompt = f"""
#     You are an expert financial data processor. You need to identify which columns contain the required General Ledger (GL) fields.

#     Here is a list of column headers (0-based index):
#     {columns_preview}

#     Your job is to identify which columns correspond to each of the following standardized fields.
#     Return ONLY a JSON object mapping each standardized field name to its column index (integer) or null if not found.

#     ### Required Fields
#     {required_fields_list}

#     {{
#       "GL_CODE": <index|null>,
#       "ACCOUNT_TYPE": <index|null>,
#       "AMOUNTS": <index|null>,
#       "DATE": <index|null>,
#       "ACCOUNT_DESCRIPTION": <index|null>
#     }}

#     ---
#     Respond strictly with a valid JSON object and no other text.
#     """

#     res = _call_gemini(prompt)
#     if isinstance(res, dict):
#         # Ensure all required keys are present, even if null
#         return {k: res.get(k, None) for k in GL_STANDARD_FIELDS.keys()}
    
#     # Fallback to empty map
#     return {k: None for k in GL_STANDARD_FIELDS.keys()}

# # -------------------- GL UPLOAD ROUTE --------------------

# @app.route('/upload_gl_file/<card_id>/<year>', methods=['POST'])
# def upload_gl_file(card_id, year):
#     if 'file' not in request.files:
#         return jsonify({'error': 'No file provided'}), 400

#     file = request.files['file']
#     if file.filename == '':
#         return jsonify({'error': 'No file selected'}), 400
    
#     # --- 1. Save the file (temporarily) ---
#     card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#     if not os.path.exists(card_folder):
#         os.makedirs(card_folder)
        
#     # Save as temp file to read
#     gl_temp_xlsx_path = os.path.join(card_folder, "GL_raw_temp.xlsx")
#     file.save(gl_temp_xlsx_path)
    
#     # --- 2. Convert Excel to Pickle and read content ---
#     # NEW STEP: Convert XLSX to Pickle for all further steps
#     gl_pickle_path = os.path.join(card_folder, "GL_raw_data.pkl")
#     raw_rows = excel_to_raw_pickle(gl_temp_xlsx_path, gl_pickle_path) # <-- Use new utility
    
#     if not raw_rows:
#         return jsonify({'error': 'Failed to process Excel file into raw data.'}), 400
        
#     # Optional: Delete the temp XLSX file after conversion
#     # os.remove(gl_temp_xlsx_path)

#     # --- 3. Call LLM functions for header and column mapping ---
    
#     # Only use first 30 rows for header detection for speed/accuracy
#     preview_rows = raw_rows[:30] 
#     # ... (Rest of the LLM detection logic remains the same, using raw_rows/preview_rows) ...
    
#     header_abs_idx = detect_gl_header_index_preview(preview_rows)

#     print(f"Detected GL header row index: {header_abs_idx}")
    
#     # Determine which row is the header
#     if header_abs_idx >= len(raw_rows):
#         header_abs_idx = 0 
        
#     # Extract headers based on the detected index
#     headers = [str(c).strip() for c in raw_rows[header_abs_idx]]
    
#     # Get column mapping from the actual headers
#     column_mapping = detect_gl_column_mapping(headers)

#     # --- 4. Return results to frontend ---
#     return jsonify({
#         "success": True,
#         "raw_rows": raw_rows[:50], # Send only a preview to the frontend
#         "headers": headers,
#         "header_abs_index": header_abs_idx,
#         "column_mapping": column_mapping,
#         "standard_fields": list(GL_STANDARD_FIELDS.keys()), 
#         "temp_file_path": gl_pickle_path # Path now points to the new .pkl file
#     })


# @app.route("/process_gl_manual/<card_id>/<year>", methods=["POST"])
# def process_gl_manual(card_id, year):
#     try:
#         data = request.get_json()
#         # raw_rows = data.get("raw_rows") # <-- REMOVE THIS LINE
#         header_abs_idx = data.get("header_row_index")
#         column_indices = data.get("column_indices")

#         if header_abs_idx is None or not column_indices:
#             return jsonify({"success": False, "error": "Missing user selections."}), 400

#         # --- NEW STEP: LOAD RAW DATA FROM PICKLE ---
#         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#         gl_pickle_path = os.path.join(card_folder, "GL_raw_data.pkl")

#         logger.info(f"Loading raw GL data from pickle: {gl_pickle_path}")
        
#         if not os.path.exists(gl_pickle_path):
#              return jsonify({"success": False, "error": "Raw GL data pickle not found. Please re-upload."}), 400

#         try:
#             # Load the full list-of-lists from the pickle file
#             raw_rows = pd.read_pickle(gl_pickle_path) 
#             logger.info(f"Loaded {len(raw_rows)} raw rows from pickle.")
#         except Exception as e:
#             logger.error(f"Error loading GL pickle: {e}")
#             return jsonify({"success": False, "error": f"Failed to load raw GL data: {str(e)}."}), 400

#         # --- 1. Recover header and data rows based on user's selection ---
#         if header_abs_idx >= len(raw_rows):
#             return jsonify({"success": False, "error": "Invalid header row index."}), 400

#         header_row = raw_rows[header_abs_idx]
#         logger.info(f"Using header row: {header_row}")
#         data_rows = raw_rows[header_abs_idx + 1:]

#         # 2. Build Renaming Map and Headers
#         rename_map = {}
#         # We need the original header values to build the DataFrame correctly
        
#         # Ensure mapping only uses keys present in column_indices
#         mapped_std_cols = list(column_indices.keys())
        
#         # Create a list of all column names (Original + Renamed)
#         final_headers = []
        
#         # Determine the maximum width needed
#         max_width = max(len(header_row), max(len(r) for r in data_rows) if data_rows else 0)
        
#         # This map holds index -> standard name
#         index_to_std_name = {v: k for k, v in column_indices.items()}
        
#         # Normalize headers and create final column names
#         for i in range(max_width):
#             orig_header = str(header_row[i]).strip() if i < len(header_row) else f"Column {i}"
            
#             if i in index_to_std_name:
#                 # Use the standard name for mapped columns
#                 final_headers.append(index_to_std_name[i])
#             else:
#                 # Use the original header name for unmapped columns
#                 final_headers.append(orig_header)
        
#         # 3. Create DataFrame
#         normalized_data = []
#         for r in data_rows:
#             # Pad data rows to match max column count
#             row_norm = [r[i] if i < len(r) else "" for i in range(max_width)]
#             normalized_data.append(row_norm)
            
#         df = pd.DataFrame(normalized_data, columns=final_headers)
#         logger.info(f"Created DataFrame with columns: {df.columns.tolist()}")
        
#         # Filter to keep unique columns and ensure mapped columns are present
#         df = df.loc[:, ~df.columns.duplicated()]

#         required_cols = list(column_indices.keys())
        
#         if not all(col in df.columns for col in required_cols):
#              return jsonify({
#                 "success": False, 
#                 "error": "The resulting DataFrame is missing one or more required columns after mapping."
#             }), 400


#         df['AMOUNTS'] = df['AMOUNTS'].str.replace(r'^\s*\((.*)\)\s*$', r'-\1', regex=True)

#         # 3. Convert the cleaned column to numeric, coercing any remaining errors to NaN
#         df['AMOUNTS'] = pd.to_numeric(df['AMOUNTS'], errors='coerce')
#         logger.info(f"Converted 'AMOUNTS' column to numeric with coercion.")
#         logger.info(f"'AMOUNTS' column stats: {df['AMOUNTS'].describe()}")
#         logger.info(f"Sample 'AMOUNTS' values:\n{df['AMOUNTS'].head(10)}")

#         df = df.fillna("")
        
#         # 4. Save to Excel and Prepare Response
#         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#         excel_path = os.path.join(card_folder, "GL_2.xlsx")
#         df.to_excel(excel_path, index=False)
#         logger.info(f"Saved processed GL data to Excel: {excel_path}")
        
#         # Convert to a list of dicts for the frontend Tabulator (max 50 rows)
#         processed_data = df.head(50).to_dict(orient="records")

#         return jsonify({
#             "success": True,
#             "processed_data": processed_data,
#             "message": "GL Data processed and saved successfully."
#         }), 200

#     except Exception as e:
#         import traceback
#         logger.error(f"Error in GL manual processing: {e}")
#         print(traceback.format_exc())
#         return jsonify({"success": False, "error": str(e)}), 500


# # === Route: Process Asset File for year ===
# @app.route("/process_asset_year/<client_id>/<year>", methods=["POST"])
# def process_data_year(client_id, year):
#     """
#     Expects payload: { "SheetName1": [[row0col0, row0col1,...], [row1...], ...], "Sheet2": [...] }
#     Each sheet is a list-of-lists (XLSX sheet_to_json header=1 output).
#     Behavior:
#     - Treat checked sheets on frontend as 'ignore' (frontend filters send only sheets to process).
#     - For each sheet, detect header row (from preview), build DataFrame, detect required columns via Gemini mapping,
#       rename those columns to standard names, and keep sheets that include required columns.
#     - Consolidate processed sheets (merge/concat), categorize items, save final.xlsx and return data for preview.
#     """
#     try:
#         payload = request.get_json()
#         if not payload:
#             return jsonify({"error": "No data received."}), 400

#         per_sheet_reports = []
#         processed_dfs = []

#         print(f"The data received from frontend is: \n{payload}")
#         logger.info(f"The data received from frontend is: \n{payload}")

#         for sheet_name, rows in payload.items():
#             # Validate input format
#             if not isinstance(rows, list) or len(rows) == 0:
#                 per_sheet_reports.append({
#                     "sheet": sheet_name,
#                     "status": "skipped",
#                     "reason": "no rows"
#                 })
#                 continue

#             # Use up to first 50 rows as preview
#             preview_rows = rows[:50]
#             header_idx_in_preview = detect_header_index_preview(preview_rows)
#             # header absolute index in the full rows list (preview starts at 0)
#             header_abs_idx = header_idx_in_preview
#             if header_abs_idx >= len(rows):
#                 header_abs_idx = 0

#             # Recover header row and data rows
#             header_row = rows[header_abs_idx]
#             data_rows = rows[header_abs_idx + 1 :]

#             # Normalize rows to same length as header (pad missing)
#             max_len = max(len(header_row), *(len(r) for r in data_rows) if data_rows else [0])
#             normalized_header = [str(header_row[i]).strip() if i < len(header_row) else f"col_{i}" for i in range(max_len)]
#             normalized_data = []
#             for r in data_rows:
#                 row_norm = [r[i] if i < len(r) else "" for i in range(max_len)]
#                 normalized_data.append(row_norm)

#             # Build DataFrame
#             try:
#                 os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], client_id, "debugs"), exist_ok=True)
#                 df = pd.DataFrame(normalized_data, columns=normalized_header)
                
#             except Exception as e:
#                 per_sheet_reports.append({
#                     "sheet": sheet_name,
#                     "status": "skipped",
#                     "reason": f"dataframe construction failed: {e}"
#                 })
#                 continue

#             # Clean header names
#             df.columns = [str(c).strip() for c in df.columns]

#             # Detect column mapping using headers
#             mapping = detect_column_mapping(list(df.columns))

#             # Build rename_map from returned mapping (mapping values can be int index or header string)
#             rename_map = {}
#             for key, std in STANDARD_FIELDS.items():
#                 mapped_val = mapping.get(key)
#                 if mapped_val is None:
#                     continue
#                 # If an index (int-like)
#                 try:
#                     idx = int(mapped_val)
#                     if 0 <= idx < len(df.columns):
#                         orig = df.columns[idx]
#                         rename_map[orig] = std
#                         continue
#                 except Exception:
#                     pass
#                 # If a header string that matches existing header
#                 if isinstance(mapped_val, str):
#                     cleaned = mapped_val.strip()
#                     if cleaned in df.columns:
#                         rename_map[cleaned] = std

#             # Apply renaming
#             if rename_map:
#                 df.rename(columns=rename_map, inplace=True)

#             # Also attempt some heuristic matches if model failed for some fields:

#             heuristics = {
#                 "ITEM": ["item", "description", "model activity", "asset", "name"],
#                 "ACQUISITION_DATE": ["acquisition date", "acq", "acquired", "date"],
#                 "COST": ["cost", "amount", "cost basis", "price", "value"],
#                 "LIFE": ["life", "useful life", "yrs", "years"],
#                 "BEGIN_ACCUMULATED": ["begin", "opening accumulated", "beginning accumulate", "opening balance"],
#                 "DEPRECIATION_CY": ["depreciation (cy)", "dep cy", "depr exp", "current year depreciation"],
#                 "ASSET_STATUS": ["status",
#                     "asset status",
#                     "assets status",
#                     "active",
#                     "inactive",
#                     "disposed",
#                     "retired",
#                     "sold"
#                 ],
#             }

#             for std_name, patterns in heuristics.items():
#                 if std_name in df.columns:
#                     continue
#                 for col in df.columns:
#                     low = col.lower()
#                     if any(p in low for p in patterns):
#                         # don't overwrite if already mapped
#                         if col not in rename_map:
#                             df.rename(columns={col: std_name}, inplace=True)
#                             break

#             # Final normalization: uppercase our standard columns if present
#             # df.columns = [c if c in ['ITEM', 'ACQUISITION_DATE', 'LIFE', 'COST'] else c for c in df.columns]
#             standard_fields = [
#                 'ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE',
#                 'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS',
#             ]
#             df.columns = [c if c in standard_fields else c for c in df.columns]


#             # If required columns are not present, skip sheet
#             if not all(k in df.columns for k in ['ITEM', 'ACQUISITION_DATE', 'COST']):
#                 per_sheet_reports.append({
#                     "sheet": sheet_name,
#                     "status": "skipped",
#                     "reason": f"required columns missing after mapping. mapped: {rename_map}"
#                 })
#                 continue

#             # Convert some columns to consistent types and drop trailing empty rows where ITEM empty
#             df['ITEM'] = df['ITEM'].astype(str).fillna("").str.strip()
#             # drop rows where ITEM is empty or looks like a 'total' row
#             df = df[~df['ITEM'].str.match(r'^\s*$')]
#             df = df[~df['ITEM'].str.contains('total', case=False, na=False)]

#             # Add sheet_name column for traceability (optional)
#             df['_source_sheet'] = sheet_name

            

#             processed_dfs.append(df)
#             per_sheet_reports.append({
#                 "sheet": sheet_name,
#                 "status": "processed",
#                 "mapped_columns": rename_map,
#                 "rows": len(df)
#             })

#         # If no processed dfs found, return error with per-sheet info
#         if not processed_dfs:
#             return jsonify({"error": "No sheets with required columns found.", "sheets": per_sheet_reports}), 400

#         # Merge/concat logic: prefer merging on ITEM + ACQUISITION_DATE + COST if possible
#         merge_cols = ['ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE', 'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS']
#         # merge_cols = base_merge_cols + (['LIFE'] if any('LIFE' in df.columns for df in processed_dfs) else [])

#         def safe_merge(left, right):
#             common = [c for c in merge_cols if c in left.columns and c in right.columns]
#             if len(common) < 3:
#                 # insufficient keys in common -> concat
#                 return pd.concat([left, right], ignore_index=True, sort=False)
#             try:
#                 return pd.merge(left, right, on=common, how='outer', suffixes=('', '_dup'))
#             except Exception:
#                 return pd.concat([left, right], ignore_index=True, sort=False)

#         merged = reduce(safe_merge, processed_dfs)

#         output_debug_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, "debugs", f"debug.xlsx")
#         merged.to_excel(output_debug_path, index=False)


#         # Drop duplicated columns with suffix
#         dup_cols = [c for c in merged.columns if c.endswith('_dup')]
#         if dup_cols:
#             merged.drop(columns=dup_cols, inplace=True)
#         merged = merged.loc[:, ~merged.columns.duplicated()]

#         # Keep only the required standard columns plus maybe others (but reorder)

#         heuristic_cols = [
#             'ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE',
#             'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS'   # ← Both present
#         ]

#         cols_to_keep = [c for c in heuristic_cols if c in merged.columns]
#         merged = merged[cols_to_keep].copy()


#         # Prepare for categorization: item_to_category expects column named 'Item'
#         to_cat = merged.copy()
#         if 'ITEM' in to_cat.columns:
#             to_cat = to_cat.rename(columns={'ITEM': 'Item'})
#         print(f"To cat: \n{to_cat.columns}")

#         # Call LLM to get categories (your original function)
#         try:
#             to_cat['Item'] = (
#                 to_cat['Item']
#                 .astype(str)
#                 .fillna("")
#                 .str.strip()
#             )

#             # Remove rows where Item is empty, None, nan, null, or looks like a total line
#             to_cat = to_cat[
#                 ~to_cat['Item'].str.lower().isin(["none", "nan", "null", "na", "n/a", ""])
#             ]
#             to_cat = to_cat[
#                 ~to_cat['Item'].str.contains(r'\btotal\b', case=False, na=False)
#             ]
#             logger.info(f"Len of To_cat: {len(to_cat)}")
#             logger.info(f"Len of to_cat[item]: {len(to_cat['Item'])}")
#             categories = item_to_category(to_cat)
#             # if categories and len(categories) == len(to_cat):
#             #     merged['Category'] = categories
#             if categories:
#                 to_cat['Category'] = categories + [''] * (len(to_cat) - len(categories))

#             else:
#                 to_cat['Category'] = [''] * len(to_cat)
#         except Exception as e:
#             app.logger.exception("Category assignment failed")
#             to_cat['Category'] = [''] * len(to_cat)

#         # Reorder final columns to have Category first then key fields
#         final_order = ['Category'] + [c for c in ['ITEM', 'ASSET_STATUS', 'ACQUISITION_DATE', 'COST', 'LIFE'] if c in to_cat.columns]
#         final_order += [c for c in to_cat.columns if c not in final_order]
#         to_cat = to_cat[final_order]

#         # Extract disposed from the listings.
#         disposed_df = pd.DataFrame()

#         if 'ASSET_STATUS' in to_cat.columns:
#             disposed_df = to_cat[
#                 to_cat['ASSET_STATUS']
#                 .astype(str)
#                 .str.contains(r'\bdisposed\b', case=False, na=False)
#             ].copy()

#         # Save disposed assets if any found
#         if not disposed_df.empty:
#             disposed_path = os.path.join(
#                 app.config['UPLOAD_FOLDER'],
#                 client_id,
#                 'disposed_assets.xlsx'
#             )
#             disposed_df.to_excel(disposed_path, index=False, engine="openpyxl")
#         else:
#             disposed_path = None

#         # Save output file
#         out_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'asset_listing.xlsx')
#         to_cat.to_excel(out_path, index=False, engine="openpyxl")

#         # Build response: include consolidated data and per-sheet report
#         out_records = to_cat.fillna("").astype(str).to_dict(orient="records")
#         return jsonify({
#             "data": [
#                 {"sheet": "Consolidated Data", "data": out_records}
#             ],
#             "sheets": per_sheet_reports,
#             "output_file": out_path
#         })

#     except Exception as exc:
#         app.logger.exception("Processing error")
#         return jsonify({"error": str(exc)}), 500

# @app.route("/process_asset/<client_id>", methods=["POST"])
# def process_data(client_id):
#     """
#     Expects payload: { "SheetName1": [[row0col0, row0col1,...], [row1...], ...], "Sheet2": [...] }
#     Each sheet is a list-of-lists (XLSX sheet_to_json header=1 output).
#     Behavior:
#     - Treat checked sheets on frontend as 'ignore' (frontend filters send only sheets to process).
#     - For each sheet, detect header row (from preview), build DataFrame, detect required columns via Gemini mapping,
#       rename those columns to standard names, and keep sheets that include required columns.
#     - Consolidate processed sheets (merge/concat), categorize items, save final.xlsx and return data for preview.
#     """
#     try:
#         payload = request.get_json()
#         if not payload:
#             return jsonify({"error": "No data received."}), 400

#         per_sheet_reports = []
#         processed_dfs = []

#         print(f"The data received from frontend is: \n{payload}")

#         for sheet_name, rows in payload.items():
#             # Validate input format
#             if not isinstance(rows, list) or len(rows) == 0:
#                 per_sheet_reports.append({
#                     "sheet": sheet_name,
#                     "status": "skipped",
#                     "reason": "no rows"
#                 })
#                 continue

#             # Use up to first 50 rows as preview
#             preview_rows = rows[:50]
#             header_idx_in_preview = detect_header_index_preview(preview_rows)
#             # header absolute index in the full rows list (preview starts at 0)
#             header_abs_idx = header_idx_in_preview
#             if header_abs_idx >= len(rows):
#                 header_abs_idx = 0

#             # Recover header row and data rows
#             header_row = rows[header_abs_idx]
#             data_rows = rows[header_abs_idx + 1 :]

#             # Normalize rows to same length as header (pad missing)
#             max_len = max(len(header_row), *(len(r) for r in data_rows) if data_rows else [0])
#             normalized_header = [str(header_row[i]).strip() if i < len(header_row) else f"col_{i}" for i in range(max_len)]
#             normalized_data = []
#             for r in data_rows:
#                 row_norm = [r[i] if i < len(r) else "" for i in range(max_len)]
#                 normalized_data.append(row_norm)

#             # Build DataFrame
#             try:
#                 os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], client_id, "debugs"), exist_ok=True)
#                 df = pd.DataFrame(normalized_data, columns=normalized_header)
                
#             except Exception as e:
#                 per_sheet_reports.append({
#                     "sheet": sheet_name,
#                     "status": "skipped",
#                     "reason": f"dataframe construction failed: {e}"
#                 })
#                 continue

#             # Clean header names
#             df.columns = [str(c).strip() for c in df.columns]

#             # Detect column mapping using headers
#             mapping = detect_column_mapping(list(df.columns))

#             # Build rename_map from returned mapping (mapping values can be int index or header string)
#             rename_map = {}
#             for key, std in STANDARD_FIELDS.items():
#                 mapped_val = mapping.get(key)
#                 if mapped_val is None:
#                     continue
#                 # If an index (int-like)
#                 try:
#                     idx = int(mapped_val)
#                     if 0 <= idx < len(df.columns):
#                         orig = df.columns[idx]
#                         rename_map[orig] = std
#                         continue
#                 except Exception:
#                     pass
#                 # If a header string that matches existing header
#                 if isinstance(mapped_val, str):
#                     cleaned = mapped_val.strip()
#                     if cleaned in df.columns:
#                         rename_map[cleaned] = std

#             # Apply renaming
#             if rename_map:
#                 df.rename(columns=rename_map, inplace=True)

#             # Also attempt some heuristic matches if model failed for some fields:

#             heuristics = {
#                 "ITEM": ["item", "description", "model activity", "asset", "name"],
#                 "ACQUISITION_DATE": ["acquisition date", "acq", "acquired", "date"],
#                 "COST": ["cost", "amount", "cost basis", "price", "value"],
#                 "LIFE": ["life", "useful life", "yrs", "years"],
#                 "BEGIN_ACCUMULATED": ["begin", "opening accumulated", "beginning accumulate", "opening balance"],
#                 "DEPRECIATION_CY": ["depreciation (cy)", "dep cy", "depr exp", "current year depreciation"],
#                 "ASSET_STATUS": ["status",
#                     "asset status",
#                     "assets status",
#                     "active",
#                     "inactive",
#                     "disposed",
#                     "retired",
#                     "sold"
#                 ],
#             }

#             for std_name, patterns in heuristics.items():
#                 if std_name in df.columns:
#                     continue
#                 for col in df.columns:
#                     low = col.lower()
#                     if any(p in low for p in patterns):
#                         # don't overwrite if already mapped
#                         if col not in rename_map:
#                             df.rename(columns={col: std_name}, inplace=True)
#                             break

#             # Final normalization: uppercase our standard columns if present
#             # df.columns = [c if c in ['ITEM', 'ACQUISITION_DATE', 'LIFE', 'COST'] else c for c in df.columns]
#             standard_fields = [
#                 'ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE',
#                 'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', "ASSET_STATUS",
#             ]
#             df.columns = [c if c in standard_fields else c for c in df.columns]


#             # If required columns are not present, skip sheet
#             if not all(k in df.columns for k in ['ITEM', 'ACQUISITION_DATE', 'COST']):
#                 per_sheet_reports.append({
#                     "sheet": sheet_name,
#                     "status": "skipped",
#                     "reason": f"required columns missing after mapping. mapped: {rename_map}"
#                 })
#                 continue

#             # Convert some columns to consistent types and drop trailing empty rows where ITEM empty
#             df['ITEM'] = df['ITEM'].astype(str).fillna("").str.strip()
#             # drop rows where ITEM is empty or looks like a 'total' row
#             df = df[~df['ITEM'].str.match(r'^\s*$')]
#             df = df[~df['ITEM'].str.contains('total', case=False, na=False)]

#             # Add sheet_name column for traceability (optional)
#             df['_source_sheet'] = sheet_name

            

#             processed_dfs.append(df)
#             per_sheet_reports.append({
#                 "sheet": sheet_name,
#                 "status": "processed",
#                 "mapped_columns": rename_map,
#                 "rows": len(df)
#             })

#         # If no processed dfs found, return error with per-sheet info
#         if not processed_dfs:
#             return jsonify({"error": "No sheets with required columns found.", "sheets": per_sheet_reports}), 400

#         # Merge/concat logic: prefer merging on ITEM + ACQUISITION_DATE + COST if possible
#         merge_cols = ['ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE', 'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS']
#         # merge_cols = base_merge_cols + (['LIFE'] if any('LIFE' in df.columns for df in processed_dfs) else [])

#         def safe_merge(left, right):
#             common = [c for c in merge_cols if c in left.columns and c in right.columns]
#             if len(common) < 3:
#                 # insufficient keys in common -> concat
#                 return pd.concat([left, right], ignore_index=True, sort=False)
#             try:
#                 return pd.merge(left, right, on=common, how='outer', suffixes=('', '_dup'))
#             except Exception:
#                 return pd.concat([left, right], ignore_index=True, sort=False)

#         merged = reduce(safe_merge, processed_dfs)

#         output_debug_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, "debugs", f"debug.xlsx")
#         merged.to_excel(output_debug_path, index=False)


#         # Drop duplicated columns with suffix
#         dup_cols = [c for c in merged.columns if c.endswith('_dup')]
#         if dup_cols:
#             merged.drop(columns=dup_cols, inplace=True)
#         merged = merged.loc[:, ~merged.columns.duplicated()]

#         heuristic_cols = [
#             'ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE',
#             'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS'   # ← Both present
#         ]

#         cols_to_keep = [c for c in heuristic_cols if c in merged.columns]
#         merged = merged[cols_to_keep].copy()


#         # Prepare for categorization: item_to_category expects column named 'Item'
#         to_cat = merged.copy()
#         if 'ITEM' in to_cat.columns:
#             to_cat = to_cat.rename(columns={'ITEM': 'Item'})
#         print(f"To cat: \n{to_cat.columns}")

#         # Call LLM to get categories (your original function)
#         try:
#             to_cat['Item'] = (
#                 to_cat['Item']
#                 .astype(str)
#                 .fillna("")
#                 .str.strip()
#             )

#             # Remove rows where Item is empty, None, nan, null, or looks like a total line
#             to_cat = to_cat[
#                 ~to_cat['Item'].str.lower().isin(["none", "nan", "null", "na", "n/a", ""])
#             ]
#             to_cat = to_cat[
#                 ~to_cat['Item'].str.contains(r'\btotal\b', case=False, na=False)
#             ]
#             logger.info(f"Len of To_cat: {len(to_cat)}")
#             logger.info(f"Len of to_cat[item]: {len(to_cat['Item'])}")
#             categories = item_to_category(to_cat)
#             # if categories and len(categories) == len(to_cat):
#             #     merged['Category'] = categories
#             if categories:
#                 to_cat['Category'] = categories + [''] * (len(to_cat) - len(categories))

#             else:
#                 to_cat['Category'] = [''] * len(to_cat)
#         except Exception as e:
#             app.logger.exception("Category assignment failed")
#             to_cat['Category'] = [''] * len(to_cat)

#         # Reorder final columns to have Category first then key fields
#         final_order = ['Category'] + [c for c in ['ITEM', 'ASSET_STATUS', 'ACQUISITION_DATE', 'COST', 'LIFE'] if c in to_cat.columns]
#         final_order += [c for c in to_cat.columns if c not in final_order]
#         to_cat = to_cat[final_order]

#         # Extract disposed from the listings.
#         disposed_df = pd.DataFrame()

#         if 'ASSET_STATUS' in to_cat.columns:
#             disposed_df = to_cat[
#                 to_cat['ASSET_STATUS']
#                 .astype(str)
#                 .str.contains(r'\bdisposed\b', case=False, na=False)
#             ].copy()

#         # Save disposed assets if any found
#         if not disposed_df.empty:
#             # Prefer business keys if available
#             dedupe_keys = [
#                 col for col in ['ASSET_ID', 'ITEM', 'ASSET_CODE']
#                 if col in disposed_df.columns
#             ]

#             if dedupe_keys:
#                 disposed_df = disposed_df.drop_duplicates(subset=dedupe_keys, keep='first')
#             else:
#                 # Fallback: full-row deduplication
#                 disposed_df = disposed_df.drop_duplicates(keep='first')

#             disposed_path = os.path.join(
#                 app.config['UPLOAD_FOLDER'],
#                 client_id,
#                 'disposed_assets.xlsx'
#             )

#             disposed_df.to_excel(
#                 disposed_path,
#                 index=False,
#                 engine="openpyxl"
#             )
#         else:
#             disposed_path = None

#         # Save output file - only filter disposed if ASSET_STATUS column exists
#         if 'ASSET_STATUS' in to_cat.columns:
#             to_cat = to_cat[~to_cat['ASSET_STATUS']
#                             .astype(str)
#                             .str.contains(r'\bdisposed\b', case=False, na=False)
#                            ].copy()
#         else:
#             # No ASSET_STATUS column, so we can't filter disposed assets
#             # Just use all data as-is
#             to_cat = to_cat.copy()


#         out_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'asset_listing.xlsx')
#         to_cat.to_excel(out_path, index=False, engine="openpyxl")

#         # Build response: include consolidated data and per-sheet report
#         out_records = to_cat.fillna("").astype(str).to_dict(orient="records")
#         return jsonify({
#             "data": [
#                 {"sheet": "Consolidated Data", "data": out_records}
#             ],
#             "sheets": per_sheet_reports,
#             "output_file": out_path
#         })

#     except Exception as exc:
#         app.logger.exception("Processing error")
#         return jsonify({"error": str(exc)}), 500


# # === HELPER: Deep cleaning utility for dataframes ===
# # def _clean_dataframe_for_json(df: pd.DataFrame) -> List[Dict]:
# #     """
# #     Converts a pandas DataFrame into a list of dictionaries, ensuring all values
# #     are standard Python types (str, int, float, bool, None) for safe JSON serialization.
# #     Specifically handles numpy, pandas NaT, and datetime objects.
# #     """
# #     import numpy as np
# #     from datetime import datetime
    
# #     # 1. Replace all known non-serializable pandas/numpy types with None
# #     # This includes NaT, NaN, and positive/negative infinity.
# #     df = df.replace([np.nan, np.inf, -np.inf, pd.NaT], None)
    
# #     # 2. Convert to list of records
# #     records = df.to_dict(orient="records")
    
# #     # 3. Iterate through records and convert remaining types (like datetime.date/datetime.datetime)
# #     cleaned_records = []
# #     for record in records:
# #         cleaned_record = {}
# #         for key, value in record.items():
# #             if value is None:
# #                 cleaned_record[key] = None
# #             elif isinstance(value, (datetime, pd.Timestamp)):
# #                 # Convert datetime objects to ISO format string
# #                 cleaned_record[key] = value.isoformat()
# #             elif isinstance(value, (np.int64, np.int32)):
# #                 cleaned_record[key] = int(value)
# #             elif isinstance(value, (np.float64, np.float32)):
# #                 cleaned_record[key] = float(value)
# #             elif isinstance(value, (str, int, float, bool)):
# #                 cleaned_record[key] = value
# #             else:
# #                 # Catch any other unexpected objects and convert to string as a final fallback
# #                 cleaned_record[key] = str(value)

# #         cleaned_records.append(cleaned_record)
        
# #     return cleaned_records

# def _clean_dataframe_for_json(df: pd.DataFrame) -> List[Dict]:
#     import numpy as np
#     import math
#     from datetime import datetime

#     df = df.replace([np.nan, np.inf, -np.inf, pd.NaT], None)
#     records = df.to_dict(orient="records")

#     cleaned_records = []
#     for record in records:
#         cleaned_record = {}
#         for key, value in record.items():
#             if value is None:
#                 cleaned_record[key] = None
#             elif isinstance(value, (datetime, pd.Timestamp)):
#                 cleaned_record[key] = value.isoformat()
#             elif isinstance(value, (np.int64, np.int32)):
#                 cleaned_record[key] = int(value)
#             elif isinstance(value, (np.float64, np.float32)):
#                 # ✅ Guard numpy floats
#                 cleaned_record[key] = None if (np.isnan(value) or np.isinf(value)) else float(value)
#             elif isinstance(value, float):
#                 # ✅ Guard Python-native floats (these slip past df.replace)
#                 cleaned_record[key] = None if (math.isnan(value) or math.isinf(value)) else value
#             elif isinstance(value, (str, int, bool)):
#                 cleaned_record[key] = value
#             else:
#                 cleaned_record[key] = str(value)
#         cleaned_records.append(cleaned_record)

#     return cleaned_records


# # === Route: Load Existing Asset Listing for year===
# @app.route('/load_asset_listing_year/<client_id>/<year>', methods=['GET'])
# def load_asset_listing_year(client_id, year):
#     import pandas as pd
#     import numpy as np
    
#     card_base = os.path.join(UPLOAD_FOLDER, secure_filename(client_id))
#     year_folder = os.path.join(card_base, str(year))

#     try:
#         # 1️⃣ FIRST PRIORITY — Check YEAR folder
#         year_file = os.path.join(year_folder, "asset_addition.xlsx")
#         if os.path.exists(year_file):
#             df = pd.read_excel(year_file, engine="openpyxl")
            
#             # --- CRITICAL FIX 2: Deep clean before sending to jsonify ---
#             # NOTE: We keep the debug save here to prove the file is loaded
#             df.to_excel(os.path.join(year_folder, 'debug_load_asset_listing_year.xlsx'), index=False, engine="openpyxl")
            
#             # Use the deep cleaner to ensure JSON safety
#             cleaned_data = _clean_dataframe_for_json(df)
#             # ------------------------------------------------------------------

#             return jsonify({
#                 "exists": True,
#                 "columns": df.columns.tolist(),
#                 "data": cleaned_data,  # Use the cleaned data
#                 "source": "year"
#             })

#         # 2️⃣ SECOND PRIORITY — Check CARD (global) folder
#         card_file = os.path.join(card_base, "asset_listing.xlsx")
#         if os.path.exists(card_file):
#             df = pd.read_excel(card_file, engine="openpyxl")
            
#             # --- CRITICAL FIX 3: Apply fix to the card file before saving/sending ---
#             # NOTE: The saving to the year folder already happened via calculation, 
#             # but this block handles the 'copy from card' scenario.
#             df = df.replace([np.nan, np.inf, -np.inf, pd.NaT], "")
#             df = df.fillna("")
#             df.to_excel(os.path.join(year_folder, "asset_listing.xlsx"), index=False, engine="openpyxl")
            
#             cleaned_data = _clean_dataframe_for_json(df)
#             # ------------------------------------------------------------------

#             print(f"Copied asset_listing.xlsx to year folder: {year_folder}")
#             return jsonify({
#                 "exists": True,
#                 "columns": df.columns.tolist(),
#                 "data": cleaned_data, # Use the cleaned data
#                 "source": "card"
#             })

#         # Neither exists
#         return jsonify({"exists": False})
    
#     except Exception as e:
#         # Catch any remaining serialization or file reading errors and return clean JSON error
#         import traceback
#         logger.error(f"FATAL ERROR in load_asset_listing_year: {str(e)}\n{traceback.format_exc()}")
#         return jsonify({"error": f"Failed to load listing: {str(e)}"}), 500


# # === Route: Load Existing Asset Listing ===
# @app.route('/load_asset_listing/<client_id>', methods=['GET'])
# def load_asset_listing(client_id):
#     print(f"client_id: \n{client_id}")
#     file_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'asset_listing.xlsx')
#     print(f"File path : \n {file_path}")
#     if not os.path.exists(file_path):
#         return jsonify({'exists': False})

#     try:
#         df = pd.read_excel(file_path)
#         # print(df.info())
#         # Replace NaN / NaT / inf with empty strings
#         df = df.replace([np.nan, np.inf, -np.inf], "")
#         print(df.head())
#         # data = df.to_dict(orient='records')
#         data = df.fillna("").to_dict(orient="records")

#         # print(data.head())
#         return jsonify({'exists': True,"data": data, "columns": list(df.columns)})
#             # return jsonify({'exists': True, 'data': data})
#     except Exception as e:
#         return jsonify({'error': str(e)}), 500

# @app.route("/check_final_exists/<client_id>", methods=['GET'])
# def check_final_exists():
#     """Check if final.xlsx exists and can be loaded."""
#     import os
#     if os.path.exists("asset_listing.xlsx"):
#         return jsonify({"exists": True})
#     else:
#         return jsonify({"exists": False})


# def process_asset_listing(
#     listing_path: str,
#     fiscal_end_date: pd.Timestamp,
#     is_disposed: bool = False
# ):
#     import pandas as pd
#     import numpy as np

#     if not os.path.exists(listing_path):
#         return None, {
#             "success": False,
#             "error": f"{os.path.basename(listing_path)} not found"
#         }

#     df = pd.read_excel(listing_path)
#     original_rows = len(df)

#     if 'ACQUISITION_DATE' not in df.columns:
#         return None, {
#             "success": False,
#             "error": "Column 'ACQUISITION_DATE' not found"
#         }

#     # ---- Validate acquisition dates ----
#     invalid_texts = {
#         "ongoing", "on going", "n/a", "na", "tbd",
#         "in progress", "", "none", "unknown",
#         "in-progress", "continuous", "tba"
#     }

#     def is_valid_date(val):
#         if pd.isna(val):
#             return False
#         s = str(val).strip().lower()
#         if s in invalid_texts:
#             return False
#         try:
#             pd.to_datetime(s, errors='raise')
#             return True
#         except:
#             return False

#     valid_mask = df['ACQUISITION_DATE'].apply(is_valid_date)
#     skipped_rows = original_rows - valid_mask.sum()
#     df = df[valid_mask].copy()

#     if df.empty:
#         return None, {
#             "success": False,
#             "error": "No rows with valid acquisition dates"
#         }

#     df['ACQUISITION_DATE'] = pd.to_datetime(df['ACQUISITION_DATE'], format='mixed', dayfirst=False)


#     df['LIFE(Months)'] = pd.to_numeric(df['LIFE'], errors='coerce') * 12

#     # ---- Life till fiscal end ----
#     U7 = fiscal_end_date
#     df['LIFE_TILL_DATE'] = (
#         (U7.year - df['ACQUISITION_DATE'].dt.year) * 12 +
#         (U7.month - df['ACQUISITION_DATE'].dt.month)
#     ).clip(lower=0)

#     # ---- Cost cleanup ----
#     df['COST'] = (
#         df['COST']
#         .astype(str)
#         .str.replace(r'[,$₹]', '', regex=True)
#         .str.strip()
#     )
#     df['COST'] = pd.to_numeric(df['COST'], errors='coerce').fillna(0)

#     # ---- Calculated depreciation ----
#     df['Cal_Acc_Beg'] = np.where(
#         df['LIFE_TILL_DATE'] >= df['LIFE(Months)'],
#         df['COST'],
#         df['COST'] / df['LIFE(Months)'] * df['LIFE_TILL_DATE']
#     )

#     df['Cal_Acc_CY'] = np.where(
#         df['LIFE_TILL_DATE'] >= df['LIFE(Months)'],
#         0,
#         df['COST'] / df['LIFE']
#     )
#     df['Cal_Acc_CY'] = df['Cal_Acc_CY'].replace([np.inf, -np.inf], 0)

#     # ---- Optional variance logic ----
#     has_begin = 'BEGIN_ACCUMULATED' in df.columns
#     has_cy    = 'DEPRECIATION_CY' in df.columns
#     warnings = []

#     if has_begin and has_cy:
#         for col in ['BEGIN_ACCUMULATED', 'DEPRECIATION_CY']:
#             df[col] = (
#                 df[col]
#                 .astype(str)
#                 .str.replace(r'[,$₹]', '', regex=True)
#                 .str.strip()
#             )
#             df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

#         df['Variance_Beg_Acc'] = df['BEGIN_ACCUMULATED'] - df['Cal_Acc_Beg']
#         df['Variance_CY_Dep']  = df['DEPRECIATION_CY'] - df['Cal_Acc_CY']
#         df['Net_Book_Value']   = df['COST'] - (
#             df['BEGIN_ACCUMULATED'] + df['DEPRECIATION_CY']
#         )
#     else:
#         if not has_begin:
#             warnings.append("BEGIN_ACCUMULATED column missing")
#         if not has_cy:
#             warnings.append("DEPRECIATION_CY column missing")

#         df['Net_Book_Value'] = (
#             df['COST'] - df['Cal_Acc_Beg'] - df['Cal_Acc_CY']
#         )

#     df = df.replace([np.nan, np.inf, -np.inf, pd.NaT], "").fillna("")
#     df.to_excel(listing_path, index=False, engine="openpyxl")

#     return df, {
#         "success": True,
#         "original_rows": original_rows,
#         "valid_rows_processed": len(df),
#         "rows_skipped_invalid_date": int(skipped_rows),
#         "warnings": warnings
#     }

# def remove_disposed_rows(asset_df: pd.DataFrame, disposed_df: pd.DataFrame) -> pd.DataFrame:
#     """
#     Removes rows from asset_df that exist in disposed_df
#     Matching priority:
#     1. ASSET_ID (exact match)
#     2. Composite key: DESCRIPTION + ACQUISITION_DATE + COST
#     """

#     # ---- Case 1: ASSET_ID exists ----
#     if 'ASSET_ID' in asset_df.columns and 'ASSET_ID' in disposed_df.columns:
#         disposed_ids = set(disposed_df['ASSET_ID'].astype(str))
#         return asset_df[~asset_df['ASSET_ID'].astype(str).isin(disposed_ids)].copy()

#     # ---- Case 2: Composite match fallback ----
#     required_cols = {'DESCRIPTION', 'ACQUISITION_DATE', 'COST'}
#     if required_cols.issubset(asset_df.columns) and required_cols.issubset(disposed_df.columns):

#         def build_key(df):
#             return (
#                 df['DESCRIPTION'].astype(str).str.strip().str.lower() + '|' +
#                 pd.to_datetime(df['ACQUISITION_DATE'], errors='coerce').astype(str) + '|' +
#                 df['COST'].astype(str)
#             )

#         asset_df['_match_key'] = build_key(asset_df)
#         disposed_keys = set(build_key(disposed_df))

#         filtered = asset_df[~asset_df['_match_key'].isin(disposed_keys)].copy()
#         filtered.drop(columns=['_match_key'], inplace=True)
#         return filtered

#     # ---- Safety fallback ----
#     # If no reliable match is possible, DO NOT DROP ANYTHING
#     return asset_df.copy()

# @app.route("/calculate_year_listing/<client_id>/<year>", methods=["POST"])
# def calculate_year_listing(client_id, year):
#     import json
#     import pandas as pd
#     from werkzeug.utils import secure_filename

#     year_folder = os.path.join(
#         app.config['UPLOAD_FOLDER'],
#         secure_filename(client_id),
#         str(year)
#     )

#     meta_path = os.path.join(year_folder, 'meta.json')
#     if not os.path.exists(meta_path):
#         return jsonify({"error": "meta.json not found"}), 404

#     with open(meta_path, 'r', encoding='utf-8') as f:
#         meta = json.load(f)

#     fiscal_end_date = pd.to_datetime(meta.get('fiscal_end_date'), errors='raise')

#     results = {}

#     # # ---- Process asset_listing.xlsx ----
#     # asset_path = os.path.join(year_folder, 'asset_listing.xlsx')
#     # _, asset_result = process_asset_listing(
#     #     asset_path,
#     #     fiscal_end_date,
#     #     is_disposed=False
#     # )
#     # results["asset_listing"] = asset_result

#     # ---- Process asset_listing.xlsx ----
#     asset_path = os.path.join(year_folder, 'asset_listing.xlsx')
#     asset_df, asset_result = process_asset_listing(
#         asset_path,
#         fiscal_end_date,
#         is_disposed=False
#     )

#     results["asset_listing"] = asset_result

    
#     # ---- Process disposed_assets.xlsx (if exists) ----
#     disposed_path = os.path.join(year_folder, 'disposed_assets.xlsx')
#     if os.path.exists(disposed_path):
#         _, disposed_result = process_asset_listing(
#             disposed_path,
#             fiscal_end_date,
#             is_disposed=True
#         )
#         results["disposed_assets"] = disposed_result
#     else:
#         results["disposed_assets"] = {
#             "success": False,
#             "message": "disposed_assets.xlsx not found — skipped"
#         }

#     # ---- Remove disposed assets and save as asset_addition.xlsx ----
#     disposed_path = os.path.join(year_folder, 'disposed_assets.xlsx')
#     addition_path = os.path.join(year_folder, 'asset_addition.xlsx')

#     if asset_df is not None and os.path.exists(disposed_path):
#         disposed_df = pd.read_excel(disposed_path)

#         filtered_asset_df = remove_disposed_rows(asset_df, disposed_df)
#         filtered_asset_df.to_excel(addition_path, index=False, engine="openpyxl")

#         results["asset_addition"] = {
#             "success": True,
#             "original_rows": len(asset_df),
#             "rows_after_disposed_removal": len(filtered_asset_df),
#             "rows_removed_as_disposed": len(asset_df) - len(filtered_asset_df),
#             "file_saved_as": "asset_addition.xlsx"
#         }
#     else:
#         if asset_df is not None:
#             asset_df.to_excel(addition_path, index=False, engine="openpyxl")

#             results["asset_addition"] = {
#                 "success": True,
#                 "message": "No disposed_assets.xlsx found — full asset listing saved",
#                 "file_saved_as": "asset_addition.xlsx"
#             }


#     return jsonify({
#         "success": True,
#         "fiscal_end_date_used": fiscal_end_date.strftime("%Y-%m-%d"),
#         "results": results
#     }), 200


# # === Route: Save Final Asset Listing for year===
# @app.route("/save_disposed_assets/<client_id>/<year>", methods=["POST"])
# def save_disposed_assets(client_id, year):
#     import pandas as pd
#     try:
#         file_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, year, 'disposed_assets.xlsx')
#         payload = request.get_json()
#         if not payload or "data" not in payload:
#             return jsonify({"error": "No data provided"}), 400

#         df = pd.DataFrame(payload["data"])
#         df.to_excel(file_path, index=False, engine="openpyxl")
#         return jsonify({"success": True})
#     except Exception as e:
#         return jsonify({"error": str(e)}), 500

# # === Route: Save Final Asset Listing for year===
# @app.route("/save_final_year/<client_id>/<year>", methods=["POST"])
# def save_final_year(client_id, year):
#     import pandas as pd
#     try:
#         file_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, year, 'asset_addition.xlsx')
#         payload = request.get_json()
#         if not payload or "data" not in payload:
#             return jsonify({"error": "No data provided"}), 400

#         df = pd.DataFrame(payload["data"])
#         df.to_excel(file_path, index=False, engine="openpyxl")
#         return jsonify({"success": True})
#     except Exception as e:
#         return jsonify({"error": str(e)}), 500

# # === NEW ROUTE FOR DISPOSING ASSETS ===
# @app.route('/dispose_assets/<client_id>/<year>', methods=['POST'])
# def dispose_assets(client_id, year):
#     try:
#         data = request.get_json()
#         new_assets_data = data.get("assets")

#         if not new_assets_data:
#             return jsonify({"error": "No asset data provided"}), 400

#         # Define file path
#         year_folder = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(client_id), str(year))
#         if not os.path.exists(year_folder):
#              os.makedirs(year_folder) # Should exist, but good to check
        
#         disposed_file_path = os.path.join(year_folder, 'disposed_assets.xlsx')

#         existing_df = pd.DataFrame()
#         if os.path.exists(disposed_file_path):
#             try:
#                 existing_df = pd.read_excel(disposed_file_path)
#             except Exception as e:
#                 logger.error(f"Could not read existing disposed file: {e}")
#                 # If file is corrupt, allow overwrite by continuing with empty df

#         new_df = pd.DataFrame(new_assets_data)

#         # Combine old and new disposed assets
#         combined_df = pd.concat([existing_df, new_df], ignore_index=True)

#         # Save the combined list
#         combined_df.to_excel(disposed_file_path, index=False, engine="openpyxl")

#         return jsonify({"success": True, "message": f"Added {len(new_df)} assets to disposed file."})

#     except Exception as e:
#         logger.error(f"Failed to dispose assets: {str(e)}")
#         import traceback
#         traceback.print_exc()
#         return jsonify({"error": str(e)}), 500
# # === END NEW ROUTE ===

# import shutil
# @app.route('/load_disposed_assets/<client_id>/<year>', methods=['GET'])
# def load_disposed_assets(client_id, year):
#     client_id_safe = secure_filename(client_id)

#     client_folder = os.path.join(UPLOAD_FOLDER, client_id_safe)
#     year_folder = os.path.join(client_folder, str(year))

#     year_file = os.path.join(year_folder, "disposed_assets.xlsx")
#     client_file = os.path.join(client_folder, "disposed_assets.xlsx")

#     source_file = None

#     # Case 1: Prefer year-specific file
#     if os.path.exists(year_file):
#         source_file = year_file

#     # Case 2: Fallback to client-level file
#     elif os.path.exists(client_file):
#         source_file = client_file

#         # OPTIONAL (recommended): copy to year folder for persistence
#         os.makedirs(year_folder, exist_ok=True)
#         try:
#             shutil.copy(client_file, year_file)
#             source_file = year_file
#         except Exception as e:
#             logger.warning(f"Could not copy disposed assets to year folder: {e}")

#     else:
#         return jsonify({"exists": False})

#     try:
#         df = pd.read_excel(source_file)
#         df = df.fillna("")
#         response = jsonify({
#             "exists": True,
#             "source": "year" if source_file == year_file else "client",
#             "columns": df.columns.tolist(),
#             "data": df.to_dict(orient="records"),
#         })

#         response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
#         response.headers["Pragma"] = "no-cache"
#         response.headers["Expires"] = "0"

#         return response
#     except Exception as e:
#         logger.error(f"Failed to load disposed_assets.xlsx: {str(e)}")
#         return jsonify({"error": str(e)}), 500


# @app.route("/save_final/<client_id>", methods=["POST"])
# def save_final(client_id):
#     import pandas as pd
#     try:
#         file_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'asset_listing.xlsx')
#         payload = request.get_json()
#         if not payload or "data" not in payload:
#             return jsonify({"error": "No data provided"}), 400

#         df = pd.DataFrame(payload["data"])
#         df.to_excel(file_path, index=False, engine="openpyxl")
#         return jsonify({"success": True})
#     except Exception as e:
#         return jsonify({"error": str(e)}), 500

# # if __name__ == '__main__':
# #     app.run(debug=True, host="0.0.0.0", port=5001)
 


from pathlib import Path
from flask import Flask, request, send_from_directory, jsonify, send_file, abort
from werkzeug.utils import secure_filename
import os
import pandas as pd
import fitz
import cv2
import numpy as np
import base64
from PIL import Image
from typing import List, Dict, Any
import json
import io
import logging
import PyPDF2
from datetime import datetime
from utils.pdf_utils import extract_table_from_pdf, convert_pdf_to_markdown, markdown_to_excel
from utils.excel_utils import process_gl_file, get_ca_add_del_columns
from utils.variance_utils import preprocess_excel_data, calculate_variance, generate_pdf_to_gl_mapping_with_gemini, generate_pdf_to_listing_mapping_with_gemini
from concurrent.futures import ThreadPoolExecutor, as_completed
import time
import re
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from io import BytesIO
import ast
from functools import reduce
import google.generativeai as genai
from dotenv import load_dotenv
from rag_system import CategoryRAG

load_dotenv()

app = Flask(__name__)
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploaded_data')
INDEX_HTML = os.path.join(os.path.dirname(__file__), 'i.html')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB

CARDS_FILE = os.path.join(os.path.dirname(__file__), 'cards.json')

GEMINI_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("GOOGLE_API_KEY not found in environment variables or .env file.")

# configure Gemini
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel("gemini-2.5-flash")
model1 = genai.GenerativeModel("gemini-3-flash-preview")

# Configure logging
logging.basicConfig(level=logging.DEBUG)
log_dir = "./logs"
log_file = os.path.join(log_dir, "cap_logs.log")
if not os.path.exists(log_dir):
    os.makedirs(log_dir)
logger = logging.getLogger("Capital_Asset")
logger.setLevel(logging.INFO)
logger.handlers.clear()
fh = logging.FileHandler(log_file, mode='a')
fh.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
logger.addHandler(fh)
logger.propagate = False
logger.info("Logging initialized. Starting Flask server.")

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)


def load_cards():
    if not os.path.exists(CARDS_FILE):
        return []
    with open(CARDS_FILE, 'r', encoding='utf-8') as f:
        try:
            return json.load(f)
        except Exception:
            return []

def save_cards(cards):
    with open(CARDS_FILE, 'w', encoding='utf-8') as f:
        json.dump(cards, f)


def detect_amount_columns(headers: list[str]) -> list[int]:
    columns_preview = "\n".join([f"{i}: {h}" for i, h in enumerate(headers)])

    prompt = f"""
    You are an expert accountant. Identify the columns that represent a monetary or amount field such as:
    Amount, Ending Balance, Beginning Balance, Cost, Deletions, Additions, Value, Balance, Amortization, Depreciation.

    The data columns list (0-based index):
    {columns_preview}

    Return ONLY JSON:
    {{
        "amount_columns": [indexes...]
    }}

    Respond with JSON only.
    """

    res = model.generate_content([prompt])
    raw = res.text.strip()
    if raw.startswith("```json"):
        raw = raw[7:-3].strip()
    try:
        return json.loads(raw).get("amount_columns", [])
    except:
        return []


from openpyxl.styles import numbers

def apply_amount_format(sheet, amount_col_indices):
    for idx in amount_col_indices:
        col_letter = get_column_letter(idx + 2)  # +2 because your data starts at column B
        for cell in sheet[col_letter]:
            if isinstance(cell.value, (int, float)) or (isinstance(cell.value, str) and cell.value.replace(',', '').replace('.', '').isdigit()):
                cell.number_format = "#,##0.00"

# --------------------------- MATERIALITY LOGIC ---------------------------
MATERIALITY_BRACKETS = [
    {"lower": 0, "upper": 100000.0, "base": 2500, "pct": 0.02},
    {"lower": 100000, "upper": 500000.0, "base": 5000, "pct": 0.02},
    {"lower": 500000, "upper": 1000000.0, "base": 10000, "pct": 0.01},
    {"lower": 1000000, "upper": 5000000.0, "base": 16000, "pct": 0.009},
    {"lower": 5000000, "upper": 50000000.0, "base": 28000, "pct": 0.007},
    {"lower": 50000000, "upper": 500000000.0, "base": 88000, "pct": 0.006},
    {"lower": 500000000, "upper": np.inf, "base": 185000, "pct": 0.005},
]

def calculate_materiality(benchmark: float) -> float:
    if benchmark <= 0:
        return 0.0
    for row in MATERIALITY_BRACKETS:
        if row["lower"] < benchmark <= row["upper"]:
            materiality = row["base"] + (row["pct"] * benchmark)
            return float((materiality // 1000) * 1000)  # Round down to nearest 1,000
    return 0.0

def perform_materiality_calculation(tb_df: pd.DataFrame) -> dict:
    """
    Calculates materiality based on Revenue and Total Assets (excluding Land & CIP etc.)
    Same logic as in investment_tool.py
    """
    df = tb_df.copy()
    df.columns = df.columns.str.strip()

    # Ensure AMOUNTS is numeric
    if 'AMOUNTS' not in df.columns:
        return {"error": "AMOUNTS column missing in TB"}

    # df['AMOUNTS'] = pd.to_numeric(df['AMOUNTS'], errors='coerce').fillna(0)
    df['AMOUNTS'] = (
        df['AMOUNTS']
        .astype(str)
        .str.replace(',', '', regex=False)   # remove commas
        .str.replace(r'\((.*?)\)', r'-\1', regex=True)  # (100) → -100
        .str.strip()
    )

    df['AMOUNTS'] = pd.to_numeric(df['AMOUNTS'], errors='coerce')
    df['Type_lower'] = df.get('Type', '').astype(str).str.lower()
    df['GL_Title_lower'] = df.get('ACCOUNT_DESCRIPTION', '').astype(str).str.lower()

    amt = df['AMOUNTS'].abs()  # Use absolute values for benchmark

    # Revenue
    revenue_mask = df['Type_lower'].str.contains('revenue|grant', na=False)
    total_revenue = amt[revenue_mask].sum()
    logger.info(f"The Toatal revenue: {total_revenue}")

    # Total Assets
    asset_mask = df['Type_lower'].str.contains('asset', na=False)
    total_assets = amt[asset_mask].sum()
    logger.info(f"The total asset: {total_assets}")

    # Exclude Land, CIP, etc.
    exclude_keywords = ['land', 'cip', 'construction in progress', 'construction in process', 'inter fund receivable']
    exclude_mask = asset_mask & df['GL_Title_lower'].str.contains('|'.join(exclude_keywords), case=False, na=False)
    land_cip_amount = amt[exclude_mask].sum()
    logger.info(f"The total land anoumr: {land_cip_amount}")

    total_assets_adjusted = total_assets - land_cip_amount
    benchmark = max(total_revenue, total_assets_adjusted)
    logger.info(f"The benchmark is: {benchmark}")

    planning_materiality = calculate_materiality(benchmark)
    logger.info(f"The PM values calculated is: {planning_materiality}")
    tolerable_misstatement = 0.75 * planning_materiality
    individual_significance = tolerable_misstatement / 3
    trivial_level = 0.05 * planning_materiality

    return {
        "total_revenue": float(total_revenue),
        "total_assets": float(total_assets),
        "land_cip_amount": float(land_cip_amount),
        "total_assets_adjusted": float(total_assets_adjusted),
        "benchmark": float(benchmark),
        "planning_materiality": float(planning_materiality),
        "tolerable_misstatement": float(tolerable_misstatement),
        "individual_significance": float(individual_significance),
        "trivial_level": float(trivial_level),
    }


# ---------------------------
# Styling variables
# ---------------------------
header_font = Font(bold=True)
header_fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
client_fill = PatternFill(start_color="C0C0C0", end_color="C0C0C0", fill_type="solid")
row_fill_even = PatternFill(start_color="F8F9F9", end_color="F8F9F9", fill_type="solid")
row_fill_odd = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
center_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
left_wrap = Alignment(horizontal='left', vertical='center', wrap_text=True, shrink_to_fit=True)
right_wrap = Alignment(horizontal='right', vertical='center', wrap_text=True)
top_alignment = Alignment(vertical='top', wrap_text=True)
thin_border = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))
blue_font = Font(color="0000FF")
blue_bold_font = Font(bold=True, color="0000FF")
gray_accent3_fill = PatternFill(start_color="A6A6A6", end_color="A6A6A6", fill_type="solid")
thick_border = Border(left=Side(style='thick'), right=Side(style='thick'), top=Side(style='thick'), bottom=Side(style='thick'))

# header row constant (start header block at row 2)
HEADER_ROW = 2

# ---------------------------
# Helpers
# ---------------------------
def format_fiscal_year(date_str: str) -> str:
    if not date_str:
        return ""
    month_names = ["January","February","March","April","May","June","July","August","September","October","November","December"]
    try:
        parts = [p.strip() for p in str(date_str).split("/")]
        if len(parts) != 3:
            try:
                dt = pd.to_datetime(date_str)
                day = dt.day
                return dt.strftime(f"%B {day}, %Y")
            except Exception:
                return str(date_str)
        month_num = int(parts[0])
        day = int(parts[1])
        year = parts[2]
        if not (1 <= month_num <= 12):
            return date_str
        month_name = month_names[month_num - 1]
        day_str = str(day).lstrip("0") if day else "0"
        return f"{month_name} {day_str}, {year}"
    except Exception:
        return str(date_str)

def apply_thin_border(cell):
    cell.border = thin_border

def apply_thick_border(cell):
    cell.border = thick_border


def add_header_to_sheet(sheet, start_row, client_name=None, work=None, fiscal_end_year=None):
        r = start_row
        sheet.cell(row=r, column=2, value="Client Name:").font = header_font
        sheet.cell(row=r, column=3, value=client_name).font = header_font
        r += 1
        sheet.cell(row=r, column=2, value="Work Paper:").font = header_font
        sheet.cell(row=r, column=3, value=work).font = header_font
        r += 1
        
        if fiscal_end_year:
            formatted_fiscal_year = format_fiscal_year(fiscal_end_year)
            sheet.cell(row=r, column=2, value="Fiscal End Year:").font = header_font
            sheet.cell(row=r, column=3, value=formatted_fiscal_year).font = header_font
            r += 1
        r += 1
        return r

def _apply_common_column_widths(ws):
    widths = {
        1: 4,
        2: 36,
        3: 28,  # make column C wider (client value)
        4: 16,
        5: 14,
        6: 16,
        7: 2,
        8: 16,
        9: 14,
        10: 14,
    }
    for idx, w in widths.items():
        ws.column_dimensions[get_column_letter(idx)].width = w

# ---------------------------
# Excel writing - bracket table
# ---------------------------
def write_bracket_table_in_place(ws, start_row: int, start_col: int, benchmark: float) -> int:
    headers = ["Lower Bound","Upper Bound","Base","Percentage","Materiality (if benchmark)"]
    for i,h in enumerate(headers):
        c = start_col + i
        cell = ws.cell(row=start_row, column=c, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_alignment
        apply_thin_border(cell)
    r = start_row + 1
    odd = True
    for br in MATERIALITY_BRACKETS:
        fill = row_fill_odd if odd else row_fill_even
        odd = not odd
        low = br["lower"]; high = br["upper"]; base = br["base"]; pct = br["pct"]
        # lower
        cell = ws.cell(row=r, column=start_col, value=float(low)); cell.fill = fill
        cell.number_format = '#,##0.00'; cell.alignment = right_wrap; apply_thin_border(cell)
        # upper
        val = "INF" if np.isinf(high) else float(high)
        cell = ws.cell(row=r, column=start_col+1, value=val); cell.fill = fill
        if not np.isinf(high):
            cell.number_format = '#,##0.00'; cell.alignment = right_wrap
        else:
            cell.alignment = center_alignment
        apply_thin_border(cell)
        # base
        cell = ws.cell(row=r, column=start_col+2, value=float(base)); cell.fill = fill
        cell.number_format = '#,##0.00'; cell.alignment = right_wrap; apply_thin_border(cell)
        # pct
        cell = ws.cell(row=r, column=start_col+3, value=float(pct)); cell.fill = fill
        cell.number_format = '0.00%'; cell.alignment = center_alignment; apply_thin_border(cell)
        # materiality if benchmark
        if (low < benchmark) and (benchmark <= high):
            matval = base + pct * benchmark
            cell = ws.cell(row=r, column=start_col+4, value=float(matval))
            cell.number_format = '#,##0.00'; cell.alignment = right_wrap
        else:
            cell = ws.cell(row=r, column=start_col+4, value=""); cell.alignment = center_alignment
        cell.fill = fill; apply_thin_border(cell)
        r += 1
    return 1 + len(MATERIALITY_BRACKETS)

# ---------------------------
# Write TB Formatted sheet: copy TB data and summary table (summary placed with 2-column gap)
# ---------------------------
def write_tb_formatted_sheet(wb: Workbook, tb_df: pd.DataFrame, results: dict, sheet_name: str = "TB Formatted"):
    ws = wb.create_sheet(sheet_name)
    rupee_fmt = '#,##0.00_);(#,##0.00)'
    # 1) Write TB dataframe starting at row 1, column A
    headers = tb_df.columns.tolist()
    for c_idx, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=c_idx, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_alignment
        apply_thin_border(cell)

    # Write data rows
    for r_idx, row in enumerate(tb_df.itertuples(index=False), start=2):
        for c_idx, value in enumerate(row, 1):
            cell = ws.cell(row=r_idx, column=c_idx, value=value)

            if isinstance(value, (int, float, np.floating, np.integer)):
                cell.number_format = rupee_fmt
                cell.alignment = right_wrap
            else:
                cell.alignment = left_wrap
            apply_thin_border(cell)

    # Auto-adjust the TB data columns widths
    max_tb_cols = len(headers)
    for col in ws.columns:
        max_length = 0
        col_letter = col[0].column_letter
        for cell in col:
            try:
                v = str(cell.value) if cell.value is not None else ""
            except Exception:
                v = ""
            if len(v) > max_length:
                max_length = len(v)
        ws.column_dimensions[col_letter].width = min(max(10, max_length + 2), 60)

    # 2) Build the summary table placed two blank columns to the right of the TB table
    # Determine start column: TB uses columns 1..max_tb_cols -> leave 2 blank columns -> start at max_tb_cols + 3
    summary_start_row = 2
    summary_start_col = max_tb_cols + 3  # this leaves exactly two blank columns between TB table and summary

    # Summary table header
    table_headers = ["Row Labels", "Sum of Net Amount", "Less_Land", "AMOUNT"]
    for i, h in enumerate(table_headers):
        cell = ws.cell(row=summary_start_row, column=summary_start_col + i, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_alignment
        apply_thin_border(cell)

    # Aggregate sums by Type (case-insensitive normalized)
    # NOTE: we now use 'Type' and 'Amount' column names after renaming
    logger.info(f"The columns in the tb df are: {tb_df.columns.tolist()}")
    tb_df['Type_norm'] = tb_df['Type'].astype(str).str.strip().str.title()
    group = tb_df.groupby('Type_norm', dropna=False)['AMOUNT'].apply(lambda s: pd.to_numeric(s, errors='coerce').fillna(0).sum())

    # Diagnostic prints
    print("=== DIAGNOSTIC: TB Group index (unique Type_norm values) ===")
    try:
        print(list(group.index))
    except Exception:
        print("Could not enumerate group.index")
    print("=== DIAGNOSTIC: group (label -> sum) head ===")
    try:
        print(group.head(50).to_dict())
    except Exception:
        print("Could not show group values")
    print("=== DIAGNOSTIC: materiality results values ===")
    print(" total_assets:", results.get("total_assets"))
    print(" land_amount:", results.get("land_amount"))
    print(" total_assets_adjusted:", results.get("total_assets_adjusted"))
    print(" summary_start_col (numeric):", summary_start_col)
    print(" summary_start_col (letter):", get_column_letter(summary_start_col))
    print(" max_tb_cols:", max_tb_cols)
    print("=== END DIAGNOSTIC ===")

    # Preferred display order (if present)
    preferred_order = ["Assets", "Equity", "Expenses", "Liability", "Revenue"]
    present_labels = [lbl for lbl in preferred_order if lbl in group.index]
    other_labels = [lbl for lbl in group.index if lbl not in present_labels]
    labels = present_labels + sorted(other_labels)

    # Use the computed amounts to override for Assets per your instruction
    total_assets = float(results.get("total_assets", 0.0))
    land_amount = float(results.get("land_amount", 0.0))
    total_assets_adjusted = float(results.get("total_assets_adjusted", 0.0))

    r = summary_start_row + 1
    for lbl in labels:
        # Sum of Net Amount normally comes from group
        sum_net = float(group.get(lbl, 0.0))

        # For Assets row, override to show total_assets (from calculation),
        # Less_Land = land_amount, Amount = total_assets_adjusted
        lbl_lower = str(lbl).strip().lower()
        # Use tolerant check - if any 'asset' substring present use override
        if "asset" in lbl_lower:
            sum_val = total_assets
            less_land = land_amount
            amount_val = total_assets_adjusted
        else:
            sum_val = sum_net
            less_land = 0.0
            amount_val = sum_net

        # write cells
        lab_cell = ws.cell(row=r, column=summary_start_col, value=lbl)
        lab_cell.font = Font(size=11)
        lab_cell.alignment = left_wrap
        apply_thin_border(lab_cell)

        sum_cell = ws.cell(row=r, column=summary_start_col + 1, value=sum_val)
        sum_cell.number_format = '#,##0.00'
        sum_cell.alignment = right_wrap
        apply_thin_border(sum_cell)

        # Less_Land column - only show for Assets
        less_cell = ws.cell(row=r, column=summary_start_col + 2, value=(less_land if less_land else None))
        if less_land:
            less_cell.number_format = '#,##0.00'
            less_cell.alignment = right_wrap
        else:
            less_cell.value = ""
            less_cell.alignment = center_alignment
        apply_thin_border(less_cell)

        amt_cell = ws.cell(row=r, column=summary_start_col + 3, value=amount_val)
        amt_cell.number_format = '#,##0.00'
        amt_cell.alignment = right_wrap
        apply_thin_border(amt_cell)

        # alternating row fill
        if (r - summary_start_row) % 2 == 0:
            for c in range(summary_start_col, summary_start_col + 4):
                ws.cell(row=r, column=c).fill = row_fill_even
        else:
            for c in range(summary_start_col, summary_start_col + 4):
                ws.cell(row=r, column=c).fill = row_fill_odd

        r += 1

    last_row = r - 1
    # Thick box border around summary table
    for rr in range(summary_start_row, last_row + 1):
        for cc in range(summary_start_col, summary_start_col + 4):
            apply_thick_border(ws.cell(row=rr, column=cc))

    # Adjust widths for summary columns
    ws.column_dimensions[get_column_letter(summary_start_col)].width = 18   # Row Labels
    ws.column_dimensions[get_column_letter(summary_start_col + 1)].width = 18  # Sum
    ws.column_dimensions[get_column_letter(summary_start_col + 2)].width = 14  # Less_Land
    ws.column_dimensions[get_column_letter(summary_start_col + 3)].width = 18  # Amount

    return ws

# ---------------------------
# Main workbook writer
# ---------------------------
def write_materiality_sheets_to_workbook(wb: Workbook, results: dict,
                              client_name: str="Client Name", workpaper: str="Preliminary Materiality Worksheet",
                              fiscal_end_year: str=None, fund_name: str="ENTITY"):
    """
    Writes the 'Materiality' and 'TB Formatted' sheets to the provided Workbook (wb).
    It DOES NOT save the workbook.
    """
    # Create the Materiality sheet
    mat = wb.create_sheet("Materiality")

    # Put header block starting at HEADER_ROW (row 2)
    next_row = add_header_to_sheet(mat, HEADER_ROW, client_name=client_name, work=workpaper, fiscal_end_year=fiscal_end_year)

    # Place fund header AFTER header block (no overlap)
    start_row = next_row
    headers = {2:"Fund", 3:"Revenue", 4:"Assets", 5:"Base Amount", 6:"Materiality"}
    for col_idx, txt in headers.items():
        cell = mat.cell(row=start_row, column=col_idx, value=txt)
        cell.font = header_font; cell.fill = header_fill; cell.alignment = center_alignment; apply_thin_border(cell)

    # Fund row
    fr = start_row + 1
    mat.cell(row=fr, column=2, value=fund_name)
    mat.cell(row=fr, column=3, value=results.get("total_revenue",0.0)).number_format = '#,##0.00'
    mat.cell(row=fr, column=4, value=results.get("total_assets_adjusted",0.0)).number_format = '#,##0.00'
    mat.cell(row=fr, column=5, value=results.get("benchmark",0.0)).number_format = '#,##0.00'
    mat.cell(row=fr, column=6, value=results.get("planning_materiality",0.0)).number_format = '#,##0.00'
    for c in range(2,7):
        apply_thin_border(mat.cell(row=fr, column=c))
        if c in (3,4,5,6):
            mat.cell(row=fr, column=c).alignment = right_wrap

    # Note
    note_row = fr + 1
    note_cell = mat.cell(row=note_row, column=2, value="The following information details how the above chart was calculated.")
    note_cell.font = Font(italic=True, size=10)
    note_cell.alignment = left_wrap
    apply_thin_border(note_cell)

    # Planning Materiality heading
    pm_row = note_row + 1
    mat.cell(row=pm_row, column=1, value=1).font = Font(bold=True)
    mat.cell(row=pm_row, column=2, value="Planning Materiality").font = Font(bold=True)
    mat.cell(row=pm_row, column=2).alignment = left_wrap

    # Bracket table under planning materiality (columns B..F)
    bracket_start_row = pm_row + 1; bracket_start_col = 2
    rows_written = write_bracket_table_in_place(mat, bracket_start_row, bracket_start_col, results.get("benchmark",0.0))
    after_bracket = bracket_start_row + rows_written

    # A. Base Amount section after bracket
    a_row = after_bracket + 1
    a_cell = mat.cell(row=a_row, column=2, value="A. BASE AMOUNT (larger of total revenues or total assets)")
    a_cell.font = Font(bold=True); a_cell.alignment = left_wrap

    tr_row = a_row + 2
    lab = mat.cell(row=tr_row, column=2, value="Total Revenue"); lab.font = Font(size=11); lab.alignment = left_wrap
    v = mat.cell(row=tr_row, column=3, value=results.get("total_revenue",0.0)); v.number_format = '#,##0.00'; v.alignment = right_wrap

    ta_row = tr_row + 1
    lab = mat.cell(row=ta_row, column=2, value="Total Assets"); lab.font = Font(size=11); lab.alignment = left_wrap
    v = mat.cell(row=ta_row, column=3, value=results.get("total_assets_adjusted",0.0)); v.number_format = '#,##0.00'; v.alignment = right_wrap

    base_row = ta_row + 1
    base_lab = mat.cell(row=base_row, column=2, value="Base Amount"); base_lab.font = Font(bold=True); base_lab.alignment = left_wrap
    base_val = mat.cell(row=base_row, column=3, value=results.get("benchmark",0.0)); base_val.number_format = '#,##0.00'; base_val.font = Font(bold=True); base_val.alignment = right_wrap

    # Provide one blank column gap, then place Land label/value beside Base Amount
    land_label_cell = mat.cell(row=base_row, column=5, value="Land / Special GLs excluded from assets")
    land_label_cell.font = Font(size=11)
    land_label_cell.alignment = left_wrap
    apply_thin_border(land_label_cell)
    land_val_cell = mat.cell(row=base_row, column=6, value=results.get("land_amount", 0.0))
    land_val_cell.number_format = '#,##0.00'
    land_val_cell.font = Font(bold=True)
    land_val_cell.alignment = right_wrap
    apply_thin_border(land_val_cell)

    # Calculations block (kept simple, wrapped labels)
    calc_row = base_row + 3
    mat.cell(row=calc_row, column=1, value=2).font = Font(bold=True)
    calc_lab = mat.cell(row=calc_row, column=2, value="Calculations"); calc_lab.font = Font(bold=True); calc_lab.alignment = left_wrap

    pm_val_row = calc_row + 2
    lab = mat.cell(row=pm_val_row, column=2, value="Planning Materiality"); lab.font = Font(size=11); lab.alignment = left_wrap
    val = mat.cell(row=pm_val_row, column=3, value=results.get("planning_materiality",0.0)); val.number_format = '#,##0.00'; val.font = Font(bold=True); val.alignment = right_wrap

    tm_row = pm_val_row + 1
    lab = mat.cell(row=tm_row, column=2, value="Tolerable Misstatement"); lab.font = Font(size=11); lab.alignment = left_wrap
    val = mat.cell(row=tm_row, column=3, value=results.get("tolerable_misstatement",0.0)); val.number_format = '#,##0.00'; val.alignment = right_wrap
    fx = mat.cell(row=tm_row, column=4, value="X"); fx.alignment = center_alignment; fx.font = Font(size=11)
    fv = mat.cell(row=tm_row, column=5, value=0.75); fv.number_format = '0.00'; fv.alignment = center_alignment

    # Individually Significant block
    indi_header_row = tm_row + 3
    mat.cell(row=indi_header_row, column=1, value=3).font = Font(bold=True)
    h = mat.cell(row=indi_header_row, column=2, value="Individually Significant Items"); h.font = Font(bold=True); h.alignment = left_wrap

    indi_row = indi_header_row + 2
    lab = mat.cell(row=indi_row, column=2, value="Individually Significant"); lab.font = Font(size=11); lab.alignment = left_wrap
    val = mat.cell(row=indi_row, column=3, value=results.get("individual_significance",0.0)); val.number_format = '#,##0.00'; val.alignment = right_wrap
    fcell = mat.cell(row=indi_row, column=4, value="Factor"); fcell.font = Font(size=11); fcell.alignment = center_alignment
    desc = mat.cell(row=indi_row, column=5, value="= Tolerable * 0.33"); desc.font = Font(italic=True, size=10); desc.alignment = left_wrap

    # Trivial Level block
    trivial_header_row = indi_row + 3
    mat.cell(row=trivial_header_row, column=1, value=4).font = Font(bold=True)
    t = mat.cell(row=trivial_header_row, column=2, value="Trivial Level"); t.font = Font(bold=True); t.alignment = left_wrap

    trivial_row = trivial_header_row + 2
    lab = mat.cell(row=trivial_row, column=2, value="Trivial Level"); lab.font = Font(size=11); lab.alignment = left_wrap
    val = mat.cell(row=trivial_row, column=3, value=results.get("trivial_level",0.0)); val.number_format = '#,##0.00'; val.alignment = right_wrap
    fac = mat.cell(row=trivial_row, column=4, value="Factor"); fac.alignment = center_alignment
    desc = mat.cell(row=trivial_row, column=5, value="= Planning * 0.05"); desc.font = Font(italic=True, size=10); desc.alignment = left_wrap

    # Column widths & freeze
    _apply_common_column_widths(mat)
    mat.freeze_panes = mat['B{}'.format(HEADER_ROW)]

    # # Add TB Formatted sheet (copy TB and add summary with 2-column gap)
    # tb_df = results.get("tb_df", pd.DataFrame())
    # write_tb_formatted_sheet(wb, tb_df, results, sheet_name="TB Formatted")
    
    # We do not save, we just write to the workbook.
    return wb

def generate_excel_output_capital_assets(
        variance_df, gl_data, tb_data, card_id, year, ca_addition_df=None, ca_deletion_df=None, pdf_table_df=None,
        client_name=None, fiscal_end_date=None, 
        addition_analysis=None, matched_gl_lines=None,   # ← ADD THIS
        materiality=None # ← ADD THIS PARAMETER
    ):
    """
    Generate an Excel file with borders on tables and Column A fixed to width 20.
    """
    wb = Workbook()
    
    # --- Styles ---
    header_font = Font(bold=True)
    header_fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
    row_fill_even = PatternFill(start_color="F8F9F9", end_color="F8F9F9", fill_type="solid")
    row_fill_odd = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
    rupee_fmt = '#,##0.00_);(#,##0.00)'
    
    # Define the border style
    thin_border = Border(
        left=Side(style='thin'), 
        right=Side(style='thin'), 
        top=Side(style='thin'), 
        bottom=Side(style='thin')
    )

    # --- Helper Functions ---
    # def format_fiscal_year(date_str: str) -> str:
    #     if not date_str:
    #         return ""
    #     month_names = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    #     try:
    #         parts = [p.strip() for p in date_str.split("/")]
    #         if len(parts) != 3:
    #             return date_str
    #         month_num = int(parts[0])
    #         day = int(parts[1])
    #         year = parts[2]
    #         if not (1 <= month_num <= 12):
    #             return date_str
    #         month_name = month_names[month_num - 1]
    #         day_str = str(day).lstrip("0") if day else "0"
    #         return f"{month_name} {day_str}, {year}"
    #     except Exception:
    #         return date_str

    def add_header(sheet, start_row, work=None):
        r = start_row
        sheet.cell(row=r, column=2, value="Client Name:").font = header_font
        sheet.cell(row=r, column=3, value=client_name).font = header_font
        r += 1
        sheet.cell(row=r, column=2, value="Work Paper:").font = header_font
        sheet.cell(row=r, column=3, value=work).font = header_font
        r += 1
        
        if fiscal_end_date:
            formatted_fiscal_year = format_fiscal_year(fiscal_end_date)
            sheet.cell(row=r, column=2, value="Fiscal End Year:").font = header_font
            sheet.cell(row=r, column=3, value=formatted_fiscal_year).font = header_font
            r += 1
        r += 1
        return r

    def format_sheet_layout(sheet):
        """Sets Column A width to 20 and auto-sizes the rest."""
        # 1. Set Column A fixed width
        sheet.column_dimensions['A'].width = 10
        
        # 2. Auto-size other columns (starting from B)
        for col in sheet.columns:
            col_letter = col[0].column_letter
            if col_letter == 'A': 
                continue # Skip A, we set it manually
            
            max_length = 0
            for cell in col:
                try:
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                except:
                    pass
            sheet.column_dimensions[col_letter].width = (max_length + 6)


    # --- Sheet Processing Logic ---

    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    meta_path = os.path.join(card_folder, "meta.json")

    with open(meta_path, "r") as f:
        meta_data = json.load(f)

        pm = meta_data.get("PM")
        tm = meta_data.get("TM")
        isi = meta_data.get("ISI")
        tl = meta_data.get("TL")

    # 1. Testwork Sheet
    tw_sheet = wb.create_sheet("Capital Asset Rollforward")
    row = 2
    row = add_header(tw_sheet, row, work="Capital Test Work")
    # --- ADD MATERIALITY SUMMARY TO TESTWORK ---
    thresholds = [("Materiality", pm), ("TM", tm), ("ISI", isi), ("TL", tl)]
    for idx, (label, value) in enumerate(thresholds, start=2):
        if value is not None:
            label_cell = tw_sheet.cell(row=idx, column=5, value=label)
            value_cell = tw_sheet.cell(row=idx, column=6, value=value)
            if isinstance(value_cell.value, (int, float)):
                value_cell.number_format = rupee_fmt
            label_cell.font = blue_font
            label_cell.border = thin_border
            value_cell.font = blue_font
            value_cell.border = thin_border
            value_cell.number_format = '#,##0.00'

    tw_sheet.append([])
    tw_sheet.append([])

    formatted_fiscal_year = format_fiscal_year(fiscal_end_date) if fiscal_end_date else "N/A"

    # --- Audit Text Block (with placeholder for Result & Conclusion) ---
    audit_text_block = [
        ("Source:", ["We obtained the Asset listings from the client and checked with the GL and TB balances."]),
        ("Purpose:", ["To test whether capital assets are stated fairly."]),
        ("Scope:", ["We obtained the fixed assets listing from the client. Then we confirmed beginning balances of listing from PY Audited Report, We also, checked/verified calculation of depreciation, additions/deletions (if, any) with the supporting documentation and cross checked fixed assets balance with the current year trial balance to verify whether listing is in compliance. Depreciation is determined by SL method on the basis of cost and economic life."]),
        ("Procedure:", [
            f"For Fiscal year end date: {formatted_fiscal_year}.",
            "1) Utilizing the GL and evidence provided by the client, we compiled the rollforward of capital assets and associated accumulated depreciation. We then compared the rollforward to the TB and the client's detailed capital asset listing at year-end.",
            "2) Inquired about the governmental unit's capitalization policy.",
            "Response from Client: PDW Name, Title, and per review of the client's capitalization policy at PF-B-5, the client capitalizes expenditures with a cost of $5,000.",
            "3) Inquired whether there have been any changes in depreciation lives or methods.",
            "Response from Client: PDW Name, Title, and per review of the client's capitalization policy at PF-B-5, there have been no changes in depreciation lives or methods.",
            "4) Scanned the client's detailed listing of capital assets and depreciation for any material fully depreciated assets. Inquired if any material fully depreciated assets are still in use. See w/p F-1-4.",
            "Response from Client: PDW Name, Title, all fully depreciated assets are still in use.",
            "5) Inquired and reviewed available information for possible impairment or declines in the useful lives or service utility of capital assets.",
            "Results: PDW Name, Title, review of board minutes, and review of all available information, there have been no impairments or declines in useful lives or service utility of capital assets.",
            "6) Cross-referenced depreciation charged to the various functions. See w/p F-1-4.",
            "7) We tested capital asset additions of scope at w/p F-2."
        ]),
        ("Result & Conclusion :", ["Ending balance as per listing are tie with trial balance, so we consider it for preparation of report and note to FS."])
    ]

    # Define fonts once
    blue_bold_font = Font(color="0000FF", bold=True)   # Blue bold for section headers
    red_bold_font  = Font(color="FF0000", bold=True)   # Red bold for responses/results

    for idx, (label, lines) in enumerate(audit_text_block):
        # Write label + first line
        tw_sheet.append([None, label, lines[0]])
        
        # Apply blue bold to the label (Column B)
        label_cell = tw_sheet.cell(row=row, column=2)
        label_cell.font = blue_bold_font
        label_cell.alignment = Alignment(vertical="top")
        
        # Format text in Column C-J
        text_cell = tw_sheet.cell(row=row, column=3)
        text_cell.alignment = Alignment(wrap_text=True, vertical="top")
        tw_sheet.merge_cells(start_row=row, start_column=3, end_row=row, end_column=10)
        row += 1

        # Write remaining lines
        for line in lines[1:]:
            line_text = line.strip()
            is_response = line_text.startswith(("Response from Client:", "Results:"))
            
            if is_response:
                # Split to preserve bold red only on keyword part if desired (optional)
                parts = line_text.split(":", 1)
                full_text = line_text
                tw_sheet.append([None, None, full_text])
                cell = tw_sheet.cell(row=row, column=3)
                cell.font = red_bold_font
            else:
                tw_sheet.append([None, None, line_text])
                cell = tw_sheet.cell(row=row, column=3)
            
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            tw_sheet.merge_cells(start_row=row, start_column=3, end_row=row, end_column=10)
            row += 1

        # === SPACING RULES ===
        # Always 1 blank row after each section
        tw_sheet.append([])
        row += 1

        # After "Result & Conclusion :", add ONE MORE blank row → total 2 before table
        if label.strip() == "Result & Conclusion :":
            tw_sheet.append([])
            row += 1

    # → Now row points exactly where the variance table header should start
    # (2 full blank rows after conclusion)

    # Capture result cell for future updates if needed
    result_text_cell = tw_sheet.cell(row=row - 3, column=3)  # first line of conclusion

    tw_sheet.append([])
    row += 1
    tw_sheet.append([])
    row += 1

    # ==============================================================================
    # LOGIC TO ADD SUBTOTALS AND NET TOTALS (SLICE & CONCAT METHOD)
    # ==============================================================================

    if not variance_df.empty:
        # Identify key separator rows
        # dep_start = variance_df[variance_df['Description'] == "── Capital assets, being depreciated ──"].index[0]
        # accdep_start = variance_df[variance_df['Description'] == "── Less: accumulated depreciation ──"].index[0]

        # Safe lookup for section headers
        dep_rows = variance_df[variance_df['Description'].str.contains("Capital assets.*being depreciated", na=False, regex=True)]
        accdep_rows = variance_df[variance_df['Description'].str.contains("accumulated depreciation", na=False, regex=True)]

        if not dep_rows.empty and not accdep_rows.empty:
            dep_start = dep_rows.index[0]
            accdep_start = accdep_rows.index[0]

        # Helper: subtotal row constructor
        def subtotal_row(desc, bold=True):
            row = {col: "" for col in variance_df.columns}
            row['Description'] = desc
            return row

        # Determine row groups BEFORE inserting any rows
        dep_mask = (variance_df.index > dep_start) & (variance_df.index < accdep_start)
        accdep_mask = (variance_df.index > accdep_start)

        # Compute totals
        dep_sum = variance_df.loc[dep_mask].select_dtypes(include='number').sum()
        accdep_sum = variance_df.loc[accdep_mask].select_dtypes(include='number').sum()

        total_dep_row = subtotal_row("Total assets being depreciated")
        total_accdep_row = subtotal_row("Total accumulated depreciation")
        net_dep_row = subtotal_row("Total capital assets, being depreciated, net")
        final_net_row = subtotal_row("Capital assets, net")

        for col in dep_sum.index:
            total_dep_row[col] = dep_sum[col]
            net_dep_row[col] = dep_sum[col] + accdep_sum[col]   # net = cost + (neg acc dep)
            final_net_row[col] = net_dep_row[col]

        for col in accdep_sum.index:
            total_accdep_row[col] = accdep_sum[col]

        # Define insert positions BEFORE changing dataframe
        pos_total_dep = accdep_start           # directly before Less: acc dep block
        pos_total_accdep = len(variance_df)    # end of acc dep section
        pos_net_dep = pos_total_accdep + 1
        pos_final_net = pos_net_dep + 1

        # Insert bottom-to-top so indices stay valid
        insertions = [
            (pos_final_net, final_net_row),
            (pos_net_dep, net_dep_row),
            (pos_total_accdep, total_accdep_row),
            (pos_total_dep, total_dep_row),
        ]

        for pos, row_data in insertions:
            variance_df = pd.concat([
                variance_df.iloc[:pos],
                pd.DataFrame([row_data]),
                variance_df.iloc[pos:]
            ]).reset_index(drop=True)

        row += 1  # move down to put blank row AFTER totals

        
    # ==============================================================================
    # END LOGIC - PROCEED TO WRITE EXCEL
    # ==============================================================================

    red_font = Font(color="FF0000")

    # Define fonts once (outside loop)
    bold_font       = Font(bold=True)
    red_font        = Font(color="FF0000")
    red_bold_font   = Font(color="FF0000", bold=True)
    normal_font      = Font()  # default

    # List of keywords that trigger bold in Description column only
    bold_triggers = [
        "── Capital assets, being depreciated ──",
        "── Less: accumulated depreciation ──",
        "Total assets being depreciated",
        "Total accumulated depreciation",
        "Total capital assets, being depreciated, net",
        "Capital assets, net",
        "Buildings and improvements",
        "Vehicles",
        "Office equipment",
        "Furniture, machinery and other equipment"
    ]

    if not variance_df.empty:
        headers = list(variance_df.columns)
        
        # Write empty row + header row (your existing code)
        for col_idx in range(2, 2 + len(headers)):
            cell = tw_sheet.cell(row=row, column=col_idx, value="")
            cell.border = thin_border
        row += 1

        for col_idx, header in enumerate(headers, 2):
            cell = tw_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = thin_border
            cell.alignment = Alignment(horizontal='center', vertical='center')
        row += 1

        # === MAIN DATA ROW LOOP ===
        for data_row in variance_df.itertuples(index=False):
            description_text = str(getattr(data_row, 'Description', data_row[0])).strip()

            # Determine if THIS row's Description should be bold
            is_description_bold = any(trigger in description_text for trigger in bold_triggers)

            for col_idx, value in enumerate(data_row, start=2):  # start at column 2 (B = index, C = first data)
                cell = tw_sheet.cell(row=row, column=col_idx, value=value)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = rupee_fmt
                cell.border = thin_border
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd

                # Default font
                cell.font = normal_font

                # 1. Only bold the Description column (column C = col_idx 3) if condition met
                if col_idx == 3:  # Column C = Description
                    if is_description_bold:
                        cell.font = bold_font

                # 2. Special: Red (or red+bold) for "PY FS" in TM column
                col_name = variance_df.columns[col_idx - 2]
                if col_name == "TM" and str(value).strip() == "PY FS":
                    cell.font = red_bold_font if is_description_bold else red_font

                # Optional: center-align amount columns, etc. (your existing logic)
            
            row += 1

        # Detect and apply international format AFTER writing values
        amount_cols = detect_amount_columns(headers)
        apply_amount_format(tw_sheet, amount_cols)

    # Add Tickmarks block below table correctly
    bold_font = Font(bold=True)
    red_bold_font = Font(color="FF0000", bold=True)
    tw_sheet.append([])
    tw_sheet.append([])

    tickmarks_row = tw_sheet.max_row + 1
    tw_sheet.append([None, "Tickmarks:", None])
    # Make "Tickmarks:" bold
    tickmarks_cell = tw_sheet.cell(row=tickmarks_row, column=2)
    tickmarks_cell.font = bold_font

    pyfs_row = tw_sheet.max_row + 1
    tw_sheet.append([None, "PY FS", "Materially agrees to prior year audited financial statements."])

    # Apply red to "PY FS" cell
    tm_tickmark_cell = tw_sheet.cell(row=pyfs_row, column=2)
    tm_tickmark_cell.font = red_font
    tm_tickmark_cell.font = red_bold_font

    # Adjust column widths
    format_sheet_layout(tw_sheet)
    tw_sheet.column_dimensions['C'].width = 50 

    # --- WRITE MATERIALITY SHEETS TO THE MAIN WORKBOOK ---
    # Note: 'materiality' from generate_excel_output arguments is the results dict
    # We assume a default fund_name of 'ENTITY' as it's not passed in
    write_materiality_sheets_to_workbook(
        wb, # Pass the existing Workbook
        results=materiality,
        client_name=client_name,
        workpaper="Preliminary Materiality Worksheet", # hardcoded in original `write_materiality_workbook`
        fiscal_end_year=format_fiscal_year(fiscal_end_date),
        fund_name="ENTITY" # default as it's not passed to `generate_excel_output`
    )


    # 2. GL_Extract Sheet
    gl_sheet = wb.create_sheet("GL Extract")
    row = 2
    row = add_header(gl_sheet, row, work="GL Extract")
    if gl_data is not None and not gl_data.empty:
        headers = list(gl_data.columns)
        for col_idx, header in enumerate(headers, 2):
            cell = gl_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = thin_border  # Add Border
        row += 1
        for i, data_row in enumerate(gl_data.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 2):
                cell = gl_sheet.cell(row=row, column=col_idx, value=value)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = rupee_fmt
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
                cell.border = thin_border  # Add Border
            row += 1
        # Detect and apply international format AFTER writing values
        amount_cols = detect_amount_columns(headers)
        apply_amount_format(gl_sheet, amount_cols)
    format_sheet_layout(gl_sheet)

    # 3. TB_Extract Sheet
    tb_sheet = wb.create_sheet("TB Extract")
    row = 2
    row = add_header(tb_sheet, row, work="TB Extract")
    if tb_data is not None and not tb_data.empty:
        headers = list(tb_data.columns)
        for col_idx, header in enumerate(headers, 2):
            cell = tb_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = thin_border  # Add Border
        row += 1
        for i, data_row in enumerate(tb_data.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 2):
                cell = tb_sheet.cell(row=row, column=col_idx, value=value)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = rupee_fmt
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
                cell.border = thin_border  # Add Border
            row += 1
        # Detect and apply international format AFTER writing values
        amount_cols = detect_amount_columns(headers)
        apply_amount_format(tb_sheet, amount_cols)
    format_sheet_layout(tb_sheet)

    # 4. CA_Addition Sheet
    ca_add_sheet = wb.create_sheet("CA Addition")
    row = 2
    row = add_header(ca_add_sheet, row, work="CA Addition")
    if ca_addition_df is not None and not ca_addition_df.empty:
        headers = list(ca_addition_df.columns)
        for col_idx, header in enumerate(headers, 2):
            cell = ca_add_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = thin_border  # Add Border
        row += 1
        for i, data_row in enumerate(ca_addition_df.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 2):
                cell = ca_add_sheet.cell(row=row, column=col_idx, value=value)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = rupee_fmt
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
                cell.border = thin_border  # Add Border
            row += 1
        # Detect and apply international format AFTER writing values
        amount_cols = detect_amount_columns(headers)
        apply_amount_format(ca_add_sheet, amount_cols)
    format_sheet_layout(ca_add_sheet)

    # 5. CA_Deletion Sheet
    ca_del_sheet = wb.create_sheet("CA Deletion")
    row = 2
    row = add_header(ca_del_sheet, row, work="CA Deletion")
    if ca_deletion_df is not None and not ca_deletion_df.empty:
        headers = list(ca_deletion_df.columns)
        for col_idx, header in enumerate(headers, 2):
            cell = ca_del_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = thin_border  # Add Border
        row += 1
        for i, data_row in enumerate(ca_deletion_df.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 2):
                cell = ca_del_sheet.cell(row=row, column=col_idx, value=value)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = rupee_fmt
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
                cell.border = thin_border  # Add Border
            row += 1
        # Detect and apply international format AFTER writing values
        amount_cols = detect_amount_columns(headers)
        apply_amount_format(ca_del_sheet, amount_cols)
    format_sheet_layout(ca_del_sheet)

    # 6. CA Addition Analysis Sheet (WITH SUPPORTING GL LINES BELOW EACH ASSET)
    analysis_sheet = wb.create_sheet("CA Addition Analysis")
    row = 2
    row = add_header(analysis_sheet, row, work="CA Addition Analysis")

    if addition_analysis is not None and not addition_analysis.empty:
        # Write main analysis headers
        headers = list(addition_analysis.columns)
        for col_idx, header in enumerate(headers, 2):
            cell = analysis_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = thin_border
        row += 1

        # Write main analysis rows
        for i, data_row in enumerate(addition_analysis.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 2):
                cell = analysis_sheet.cell(row=row, column=col_idx, value=value)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = rupee_fmt
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
                cell.border = thin_border
            row += 1

        row+=2

        # ===============================================
        # WRITE MATCHED GL LINES GROUPED BY IDENTIFIER
        # ===============================================
        if matched_gl_lines is not None and not matched_gl_lines.empty:
            logger.info("Appending grouped GL lines below analysis table...")

            grouped = matched_gl_lines.groupby("Matched_Asset_Identifier")

            for asset_name, group_df in grouped:
                # Title Row: Asset Identifier
                label_cell = analysis_sheet.cell(row=row, column=2, value=f"Matched_Asset_Identifier: {asset_name}")
                label_cell.font = Font(bold=True, color="000080")
                # label_cell.fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
                analysis_sheet.merge_cells(start_row=row, start_column=2, end_row=row, end_column=10)
                row += 1

                # Headers for GL rows
                gl_headers = group_df.columns.tolist()
                for col_idx, h in enumerate(gl_headers, 2):
                    cell = analysis_sheet.cell(row=row, column=col_idx, value=h)
                    cell.font = header_font
                    cell.fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
                    cell.border = thin_border
                row += 1

                # Data rows
                for _, gl_row in group_df.iterrows():
                    for col_idx, h in enumerate(gl_headers, 2):
                        val = gl_row[h]
                        if h == "AMOUNTS" and isinstance(val, (int, float)):
                            val = f"{val:,.2f}"
                        cell = analysis_sheet.cell(row=row, column=col_idx, value=val)
                        if isinstance(cell.value, (int, float)):
                            cell.number_format = rupee_fmt
                        cell.border = thin_border
                    row += 1

                row += 1  # separator blank line

        # Format amount columns in the main analysis
        amount_cols = detect_amount_columns(headers)
        apply_amount_format(analysis_sheet, amount_cols)

    format_sheet_layout(analysis_sheet)


    # 7. Audit_Table Sheet
    audit_sheet = wb.create_sheet("PY Report Extract")
    row = 2
    row = add_header(audit_sheet, row, work="PY Report Extract")
    pdf_table_df = pdf_table_df.rename(columns={'pdf_amount': 'Balance'})
    if pdf_table_df is not None and not pdf_table_df.empty:
        headers = list(pdf_table_df.columns)
        for col_idx, header in enumerate(headers, 2):
            cell = audit_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.border = thin_border  # Add Border
        row += 1
        for i, data_row in enumerate(pdf_table_df.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 2):
                cell = audit_sheet.cell(row=row, column=col_idx, value=value)
                if isinstance(cell.value, (int, float)):
                    cell.number_format = rupee_fmt
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
                cell.border = thin_border  # Add Border
            row += 1
        # Detect and apply international format AFTER writing values
        amount_cols = detect_amount_columns(headers)
        apply_amount_format(audit_sheet, amount_cols)
    format_sheet_layout(audit_sheet)

    # Remove default sheet if present
    if 'Sheet' in wb.sheetnames:
        wb.remove(wb['Sheet'])
        
    # Finalize
    excel_buffer = BytesIO()
    wb.save(excel_buffer)
    excel_buffer.seek(0)
    return excel_buffer

def fmt_date(col):
    parsed = pd.to_datetime(col, errors="coerce")
    formatted = parsed.dt.strftime("%m/%d/%Y")
    return col.where(parsed.isna(), formatted)

def subset_sum(nums: list[float], target: float, tol: float = 0.01):
    # Round to 2 decimals to avoid floating point errors
    target = round(target, 2)
    # Only consider positive numbers and those not larger than target + tolerance
    indexed_nums = [(round(n, 2), i) for i, n in enumerate(nums) if n > 0 and n <= target + tol]
    
    results = []
    def backtrack(start, cur_sum, path_indices):
        if abs(cur_sum - target) <= tol:
            results.append([nums[i] for i in path_indices])
            return True # Found one, exit early
        
        if cur_sum > target + tol or len(results) > 0:
            return False
            
        for i in range(start, len(indexed_nums)):
            val, original_idx = indexed_nums[i]
            if backtrack(i + 1, cur_sum + val, path_indices + [original_idx]):
                return True
        return False

    backtrack(0, 0.0, [])
    return results

# --- New LLM Function for Document Number Detection ---

def detect_document_number_column(headers: List[str]) -> int | None:
    """
    Given a list of header strings, asks Gemini to return the 0-based index 
    of the column that represents the 'Document Number' or 'Reference Number'.
    Returns the index (int) or None if uncertain.
    """
    columns_preview = "\n".join([f"{i}: {h}" for i, h in enumerate(headers)])
    
    prompt = f"""
    You are an expert financial data processor. You need to identify the column that contains the transaction's unique **Document Number**, **Reference**, **Journal**, or **Check Number** from the list of column headers below. This column typically links a GL entry back to a source document.

    Here is a list of column headers (0-based index):
    {columns_preview}

    Return ONLY a JSON object mapping the standardized field name to its column index (integer) or null if not found.

    {{
      "Document_Number": <index|null>
    }}

    ---
    Respond strictly with a valid JSON object and no other text.
    """

    res = _call_gemini(prompt)
    
    if isinstance(res, dict) and "Document_Number" in res:
        v = res.get("Document_Number")
        if isinstance(v, (int, float)):
            try:
                # Ensure the index is a valid integer
                index = int(v)
                if 0 <= index < len(headers):
                    return index
            except Exception:
                pass
    
    return None

# --- End New LLM Function ---

def get_capital_asset_descriptions_via_llm(map_descriptions: list[str]) -> list[str]:
    """
    Uses Gemini to classify which Map_Description values relate to capital/fixed assets.
    Falls back to keyword matching if the LLM call fails.
    """
    FALLBACK_KEYWORDS = [
        "property and equipment", "fixed assets", "capital assets",
        "machinery", "vehicles", "building", "land"
    ]

    if not map_descriptions:
        return []

    descriptions_text = "\n".join(f"- {d}" for d in map_descriptions)

    prompt = f"""You are an expert accountant specializing in capital asset identification.

    Below is a list of account Map_Description values from a Trial Balance (TB).
    Your task: identify which of these descriptions relate to capital assets / fixed assets
    (e.g. property, plant & equipment, machinery, vehicles, buildings, land, leasehold improvements,
    construction in progress, intangible assets, etc.)

    IMPORTANT EXCLUSIONS - Do NOT include descriptions related to:
    - Investments (stocks, bonds, securities, mutual funds, portfolios, investment pools) or any financial assets that are not capital assets and contain investment-related keywords
    - Financial instruments or derivatives
    - Receivables or payables
    - Cash or cash equivalents

    Map_Descriptions:
    {descriptions_text}

    Return ONLY a JSON object with this exact structure:
    {{
        "capital_asset_descriptions": ["description1", "description2", ...]
    }}

    Include only descriptions from the list above that are capital asset related.
    Respond with JSON only, no explanation, no markdown.
    """

    try:
        res = model.generate_content([prompt])
        raw = res.text.strip()
        # Strip markdown fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        parsed = json.loads(raw.strip())
        matched = parsed.get("capital_asset_descriptions", [])
        logger.info(f"LLM identified {len(matched)} capital asset Map_Descriptions: {matched}")
        return matched
    except Exception as e:
        logger.warning(f"LLM keyword extraction failed: {e}. Falling back to hardcoded keywords.")
        # Fallback: filter using hardcoded keywords
        pattern = '|'.join(FALLBACK_KEYWORDS)
        return [d for d in map_descriptions if re.search(pattern, d, re.IGNORECASE)]


def ca_addition_analysis(listing_df, tb_df, gl_df, fiscal_end_date):
    """
    Analyzes capital asset additions by matching asset listings to GL entries.
    Returns:
        analysis_df   → Summary per asset (for CA_Addition_Analysis sheet)
        matched_gl_df → All GL lines used in matches (for Matched GL Lines sheet)
    """
    import pandas as pd
    import numpy as np
    from pathlib import Path

    # ------------------------------------------------------------------
    # Initial setup and Date preparation
    # ------------------------------------------------------------------
    list_df = listing_df.copy()
    list_df['ACQUISITION_DATE'] = pd.to_datetime(list_df['ACQUISITION_DATE'], errors='coerce')
    fiscal_end_date_dt = pd.to_datetime(fiscal_end_date, format="%m-%d-%Y")
    one_year_ago = fiscal_end_date_dt - pd.Timedelta(days=365)

    # ------------------------------------------------------------------
    # 1. CAPITAL-ASSET GL CODES (from trial-balance)
    # ------------------------------------------------------------------

    # # Ensure we match keywords in Map_Description
    # map_keywords = ["property and equipment", "fixed assets", "capital assets", "machinery", "vehicles", "building", "land"]
    # keyword_pattern = '|'.join(map_keywords)
    
    # # Ensure Map_Description is string and handle NaN
    # if 'Map_Description' not in tb_df.columns:
    #     logger.warning("CRITICAL: 'Map_Description' column missing in TB. No GL codes will be selected.")
    #     cap_gl_codes = set()
    # else:
    #     tb_filtered = tb_df[tb_df['Map_Description'].astype(str).str.contains(keyword_pattern, case=False, na=False)]
        
    #     cap_gl_codes = (
    #         tb_filtered["GL_CODE"]
    #         .fillna("")
    #         .astype(str)
    #         .str.replace('nan', '', regex=False)
    #         .str.strip()
    #         .str.extract(r'(\d+)')[0]
    #         .astype(str)
    #         .str.zfill(6)
    #         .fillna("")
    #     )
    #     cap_gl_codes = set(cap_gl_codes)

    # logger.info(f"Found {len(cap_gl_codes)} Capital Asset GL Codes from TB.")

    # Ensure Map_Description is string and handle NaN
    if 'Map_Description' not in tb_df.columns:
        logger.warning("CRITICAL: 'Map_Description' column missing in TB. No GL codes will be selected.")
        cap_gl_codes = set()
    else:
        # Get unique descriptions and let LLM classify which are capital asset related
        unique_descriptions = tb_df['Map_Description'].dropna().astype(str).unique().tolist()
        capital_descriptions = get_capital_asset_descriptions_via_llm(unique_descriptions)
        logger.info(f"Capital asset descriptions identified for TB filtering: {capital_descriptions}")
        print(f"Capital asset descriptions identified for TB filtering: {capital_descriptions}")

        if capital_descriptions:
            tb_filtered = tb_df[tb_df['Map_Description'].astype(str).isin(capital_descriptions)]
        else:
            logger.warning("LLM returned no capital asset descriptions. TB filter will be empty.")
            tb_filtered = tb_df.iloc[0:0]  # empty DataFrame

        cap_gl_codes = (
            tb_filtered["GL_CODE"]
            .fillna("")
            .astype(str)
            .str.replace('nan', '', regex=False)
            .str.strip()
            .str.extract(r'(\d+)')[0]
            .astype(str)
            .str.zfill(6)
            .fillna("")
        )
        cap_gl_codes = set(cap_gl_codes)

    logger.info(f"Found {len(cap_gl_codes)} Capital Asset GL Codes from TB.")
    

    

    print(f"{len(cap_gl_codes)} capital-asset GL codes found")

    # Filter GL
    gl_df["GL Code Clean"] = (
        gl_df["GL_CODE"]
        .fillna("")
        .astype(str)
        .str.replace('nan', '', regex=False)
        .str.strip()
        .str.extract(r'(\d+)')[0]
        .astype(str)
        .str.zfill(6)
        .fillna("")
    )
    gl_df = gl_df[gl_df["GL Code Clean"].isin(cap_gl_codes)].copy()
    print(f"GL rows after filtering -> {len(gl_df):,}")
    logger.info(f"GL rows after filtering -> {len(gl_df):,}")

    # ------------------------------------------------------------------
    # 2. CLEAN DATE COLUMNS
    # ------------------------------------------------------------------
    list_df["ACQUISITION_DATE"] = fmt_date(list_df["ACQUISITION_DATE"])
    gl_df["Date"] = fmt_date(gl_df["DATE"])

    list_df["Date_dt"] = pd.to_datetime(list_df["ACQUISITION_DATE"], errors="coerce")
    gl_df["EffDate_dt"] = pd.to_datetime(gl_df["Date"], errors="coerce")

    # ------------------------------------------------------------------
    # 3. FILTER LISTINGS TO CURRENT FISCAL YEAR
    # ------------------------------------------------------------------
    mask = (list_df["Date_dt"] >= one_year_ago) & (list_df["Date_dt"] <= fiscal_end_date_dt)
    list_df = list_df.loc[mask].copy()
    print(f"Assets acquired in FY -> {len(list_df):,}")
    logger.info(f"Assets acquired in FY -> {len(list_df):,}")

    # ------------------------------------------------------------------
    # 4. PREPARE NUMERIC COLUMNS
    # ------------------------------------------------------------------
    # list_df["COST"] = pd.to_numeric(list_df["COST"], errors="coerce").fillna(0)
    # gl_df["AMOUNTS"] = pd.to_numeric(gl_df["AMOUNTS"], errors="coerce").fillna(0)
    list_df["COST"]    = clean_amount(list_df["COST"])
    gl_df["AMOUNTS"]   = clean_amount(gl_df["AMOUNTS"])
    # Standardize all currency to 2 decimal places early
    list_df["COST"] = list_df["COST"].round(2)
    gl_df["AMOUNTS"] = gl_df["AMOUNTS"].round(2)

    # ------------------------------------------------------------------
    # 5. DYNAMICALLY DETECT DOCUMENT NUMBER COLUMN
    # ------------------------------------------------------------------
    gl_headers = list(gl_df.columns)
    doc_num_index = detect_document_number_column(gl_headers)
    logger.info(f"The doument_number index is: {doc_num_index}")
    DOC_NUM_COL = "DOC_NUM"
    if doc_num_index is not None:
        gl_df.rename(columns={gl_headers[doc_num_index]: DOC_NUM_COL}, inplace=True)
        logger.info(f"The renamed gl columns are: \n{gl_df.columns.tolist()}")
    else:
        DOC_NUM_COL = None
        gl_df[DOC_NUM_COL] = "N/A"

    # ------------------------------------------------------------------
    # 6. MATCH EACH ASSET + COLLECT SUPPORTING GL LINES
    # ------------------------------------------------------------------
    records = []
    gl_match_records = []

    logger.info("Starting asset-to-GL matching process...")

    for _, asset in list_df.iterrows():
        asset_item = asset.get("Item", "")
        desc = asset.get("Category", "")
        cost = asset["COST"]
        date_str = asset["ACQUISITION_DATE"]
        date_dt = asset["Date_dt"]

        gl_same_day = gl_df[gl_df["EffDate_dt"] == date_dt].copy()

        amounts_day = gl_same_day["AMOUNTS"].tolist()
        docs_day = gl_same_day[DOC_NUM_COL].astype(str).tolist()

        match_found = False

        def record_gl_lines(gl_subset, indices, match_type):
            for idx in indices:
                row = gl_subset.iloc[idx].copy()
                row_dict = row.to_dict()
                row_dict.update({
                    "Matched_Asset_Identifier": asset_item,
                    "Matched_Asset_Category": desc,
                    "Matched_Asset_Cost": cost,
                    "Matched_Asset_Date": date_str,
                    "Match_Type": match_type
                })
                gl_match_records.append(row_dict)
        # ——— Exact match on same day ———
        exact_day_idx = [i for i, a in enumerate(amounts_day) if abs(a - cost) < 1e-2]
        logger.info(f'Exact day indices for Asset {asset_item}: {exact_day_idx}')
        if exact_day_idx:
            logger.info(f"Processing Asset: {asset_item}, Cost: {cost}, Date: {date_str} with {len(gl_same_day)} GL lines on same day.")
            record_gl_lines(gl_same_day, exact_day_idx, "Exact Match (Same Day)")
            records.append({
                "Asset Identifier": asset_item,
                "Asset Category": desc,
                "Cost": cost,
                "Date": date_str,
                "Match Type": "Exact single (Same Day)",
                "GL Amounts": ", ".join(f"{amounts_day[i]:,.2f}" for i in exact_day_idx),
                "GL Docs": ", ".join(docs_day[i] for i in exact_day_idx)
            })
            continue
        
        # ——— Subset match on same day ———
        # combos = subset_sum(amounts_day, cost)
        # Inside the loop, before calling subset_sum:
        if 0 < len(amounts_day) <= 20:  # Threshold to prevent hanging
            combos = subset_sum(amounts_day, cost)
        else:
            logger.warning(f"Too many GL lines ({len(amounts_day)}) for subset sum on Asset {asset_item}. Skipping subset match.")
            combos = None
        if combos:
            logger.info(f"No exact single match found for Asset: {asset_item}. Trying subset sum on same day.")

            combo = combos[0]
            idxs = [i for i, a in enumerate(amounts_day) if a in combo]
            record_gl_lines(gl_same_day, idxs, f"Subset Match ({len(combo)} lines, Same Day)")
            records.append({
                "Asset Identifier": asset_item,
                "Asset Category": desc,
                "Cost": cost,
                "Date": date_str,
                "Match Type": f"Subset ({len(combo)} lines / Same Day)",
                "GL Amounts": ", ".join(f"{v:,.2f}" for v in combo),
                "GL Docs": ", ".join(docs_day[i] for i in idxs)
            })
            continue
        
        # ——— Fallback: Exact anywhere in filtered GL ———
        exact_any = gl_df[abs(gl_df["AMOUNTS"] - cost) < 1e-2]
        if not exact_any.empty:
            logger.info(f"No subset match found for Asset: {asset_item} on same day. Trying fallbacks.")

            indices = exact_any.index.tolist()
            subset_df = gl_df.loc[indices]
            record_gl_lines(subset_df, range(len(indices)), "Exact Match (Any Date)")
            records.append({
                "Asset Identifier": asset_item,
                "Asset Category": desc,
                "Cost": cost,
                "Date": date_str,
                "Match Type": "Exact single (Fallback)",
                "GL Amounts": ", ".join(f"{a:,.2f}" for a in exact_any["AMOUNTS"]),
                "GL Docs": ", ".join(exact_any[DOC_NUM_COL].astype(str))
            })
            continue
        # ——— Fallback: Subset anywhere ———
        # combos_all = subset_sum(gl_df["AMOUNTS"].tolist(), cost)
        # ADD THIS GUARD:
        if 0 < len(gl_df) <= 20: 
            combos_all = subset_sum(gl_df["AMOUNTS"].tolist(), cost)
        else:
            logger.warning(f"GL too large ({len(gl_df)} rows) for global subset sum. Skipping.")
            combos_all = None
        if combos_all:
            logger.info(f"No exact single match found for Asset: {asset_item} anywhere. Trying subset sum fallback.")

            combo = combos_all[0]
            idxs = [i for i, a in enumerate(gl_df["AMOUNTS"]) if a in combo]
            subset_df = gl_df.iloc[idxs]
            record_gl_lines(subset_df, range(len(idxs)), f"Subset Match ({len(combo)} lines, Any Date)")
            records.append({
                "Asset Identifier": asset_item,
                "Asset Category": desc,
                "Cost": cost,
                "Date": date_str,
                "Match Type": f"Subset ({len(combo)} lines / Fallback)",
                "GL Amounts": ", ".join(f"{v:,.2f}" for v in combo),
                "GL Docs": ", ".join(subset_df[DOC_NUM_COL].astype(str))
            })
            continue
        # ——— No match ———
        logger.info(f"No matches found for Asset: {asset_item}. Recording as No Match.")
        records.append({
            "Asset Identifier": asset_item,
            "Asset Category": desc,
            "Cost": cost,
            "Date": date_str,
            "Match Type": "No match",
            "GL Amounts": "",
            "GL Docs": ""
        })

    # ------------------------------------------------------------------
    # 7. BUILD FINAL DATAFRAMES
    # ------------------------------------------------------------------
    analysis_df = pd.DataFrame(records)

    matched_gl_df = pd.DataFrame(gl_match_records)

    # Reorder columns: Matched columns at front, rest of GL row unchanged
    if not matched_gl_df.empty:
        front_cols = [
            "Matched_Asset_Identifier"
        ]
        other_cols = [c for c in matched_gl_df.columns if c not in front_cols]
        matched_gl_df = matched_gl_df[front_cols + other_cols]

    matched_gl_df.to_excel("matched.xlsx", index=False, engine='openpyxl')
    return analysis_df, matched_gl_df


@app.route('/')
def serve_index():
    return send_from_directory(os.path.dirname(INDEX_HTML), 'i.html')


@app.route('/add_year/<card_id>', methods=['POST'])
def add_year(card_id):
    data = request.get_json()
    year = data.get('year')
    if not year:
        return jsonify({'error': 'Missing year'}), 400
    cards = load_cards()
    for card in cards:
        if card['id'] == card_id:
            if 'years' not in card:
                card['years'] = []
            if year not in card['years']:
                card['years'].append(year)
                save_cards(cards)
                card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
                if not os.path.exists(card_folder):
                    os.makedirs(card_folder)
                return jsonify({'success': True})
            else:
                return jsonify({'error': 'Year already exists'}), 400
    return jsonify({'error': 'Card not found'}), 404


@app.route('/upload/<card_id>/<year>', methods=['POST'])
def upload_files(card_id, year):
    files = request.files.getlist('files')
    print(files)
 
    # pdfs = request.files.getlist('pdfs')
    pdfs = request.files.getlist("pdfs")
    print(pdfs)
 
    slot = request.form.get('slot')
    pdf_slot = request.form.get('pdf_slot')
    excel_columns = request.form.get('excel_columns')
    excel_header_row = request.form.get('excel_header_row')
    tb_columns = request.form.get('tb_columns')
    tb_header_row = request.form.get('tb_header_row')
    ca_add_columns = request.form.get('ca_add_columns')
    ca_add_header_row = request.form.get('ca_add_header_row')
    ca_del_columns = request.form.get('ca_del_columns')
    ca_del_header_row = request.form.get('ca_del_header_row')
    meta_client_name = request.form.get('meta_client_name')
 
    meta_fiscal_end_date = request.form.get('meta_fiscal_end_date')
   
    # req_data = request.get_json()
 
    # slot = request.form.get("slot")
    if request.is_json:
        data = request.get_json()
        slot = data.get("slot")   # slot from JSON
        processed_data = data.get("data")
        print("JSON slot:", slot)
 
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    if not os.path.exists(card_folder):
        os.makedirs(card_folder)
 
    meta_path = os.path.join(card_folder, 'meta.json')
 
    saved_files = []
    print(slot)
    if slot:
        idx = int(slot)
        file = files[0] if files else None
        # if file and file.filename:
        if True:
            # filename = secure_filename(file.filename)
            # file_path = os.path.join(card_folder, filename)
            # file.save(file_path)
            try:
                if idx == 1:  # Client Info & Audit PDF
 
                   
                    # Save metadata
                    meta_path = os.path.join(card_folder, 'meta.json')
                        # collect values
                    meta_data = {
                        'client_name': meta_client_name,
                        'fiscal_end_date': meta_fiscal_end_date,
                        'plan_type': request.form.get('meta_plan_type'),
                    }
                    # meta_data = {'client_name': meta_client_name, 'fiscal_end_date': meta_fiscal_end_date}
                    with open(meta_path, 'w', encoding='utf-8') as f:
                        json.dump(meta_data, f)
 
                    saved_files = []
                    if pdfs:
                        pdf = pdfs[0]
                        if pdf and pdf.filename:
                            pdf_filename = 'audit.pdf'
                            pdf_path = os.path.join(card_folder, pdf_filename)
                            pdf.save(pdf_path)
                            search_terms = ["Capital Assets", "Net Assets", "Property and Equipment", "PROPERTY A ND EQUIPMENT", "PROPERTY, PLANT, AND EQUIPMENT"]
                            result = extract_table_from_pdf(pdf_path, search_terms)
                            # print(result)
                            if "dataframe" in result:
                                pdf_df = pd.DataFrame(result["dataframe"])
                                pdf_df = pdf_df.fillna("")
                                pdf_df.to_excel(os.path.join(card_folder, 'pdf_table.xlsx'), index=False)
                                print(f"pdf_df: {pdf_df}")
                            with open(os.path.join(card_folder, f'{pdf_filename}.meta.json'), 'w', encoding='utf-8') as meta_f:
                                json.dump({'original': pdf.filename}, meta_f)
 
                            saved_files.append({'slot': idx, 'original': pdf.filename, 'pdf': os.path.basename(pdf_path)})
                    else:
                        saved_files.append({'slot': idx, 'message': 'Metadata saved successfully'})
                
                
                elif idx == 2:  # GL File
                    print(idx)
                    df = pd.DataFrame(processed_data)
                    excel_path = os.path.join(card_folder, "GL_2.xlsx")
                    print(excel_path)
                    df.to_excel(excel_path, index=False)

                elif idx == 3:  # TB File

                    tb_df = pd.DataFrame(processed_data)
                    excel_path = os.path.join(card_folder, "TB_3.xlsx")
                    tb_df.to_excel(excel_path, index=False)

                else:
                    return jsonify({'error': 'Invalid slot'}), 400

            except Exception as e:
                # logger.error(f"Failed to process {filename}: {str(e)}")
                # return jsonify({'error': f'Failed to process {filename}: {str(e)}'}), 500
                logger.error(f"Failed to process : {str(e)}")
                return jsonify({'error': f'Failed to process : {str(e)}'}), 500
 

    return jsonify({'saved': saved_files}), 200


# ==============================================================================
# 2. ADD NEW ROUTE: generate_final_report (Add to s.py)
# ==============================================================================
# # @app.route('/generate_final_report/<card_id>/<year>', methods=['POST'])
# # def generate_final_report(card_id, year):
# #     try:
# #         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
        
# #         # 1. Load TB Data (which was saved in the previous step)
# #         tb_path = os.path.join(card_folder, "TB_3.xlsx")
# #         if not os.path.exists(tb_path):
# #             return jsonify({'error': 'TB file not found. Please upload TB first.'}), 400
        
# #         filtered_tb_data = pd.read_excel(tb_path) # In the original logic, this became filtered_tb_data later
# #         tb_df = filtered_tb_data.copy() # Keep a copy if needed
# #         logger.info(f"The tb data loaded is: \n{tb_df.head(5)}")


# #         #-------------------------------------------------
# #         # Create adition and deletion files
# #         # ------------------------------------------------
# #         client_id = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year))
# #         listing_path = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year), 'asset_addition.xlsx')
# #         print(f"File path : \n {listing_path}")
# #         if not os.path.exists(listing_path):
# #             return jsonify({'exists': False})

    
# #         listing_df = pd.read_excel(listing_path)
# #         # Replace NaN / NaT / inf with empty strings
# #         listing_df = listing_df.replace([np.nan, np.inf, -np.inf], "")
# #         print(listing_df.head())

# #         #----------------------
# #         # Ca Addition
# #         #----------------------

# #         for col in ['COST', 'LIFE']:
# #             if col in listing_df.columns:
# #                 # logger.debug(f"CA {file_type}: Raw '{col}' values before cleaning: {listing_df[col].tolist()}")

# #                 listing_df[col] = listing_df[col].astype(str).apply(
# #                     lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
# #                 )
# #                 # logger.debug(f"CA {file_type}: Cleaned '{col}' values: {listing_df[col].tolist()}")

# #                 listing_df[col] = pd.to_numeric(listing_df[col], errors='coerce').fillna(0)
# #                 # logger.debug(f"CA {file_type}: Numeric '{col}' values: {listing_df_data[col].tolist()}")

        
# #         # listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'], format="%m/%d/%Y", errors='coerce')
# #         listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'], errors='coerce')
# #         print(listing_df['ACQUISITION_DATE'].head(10))
# #         meta_path = os.path.join(card_folder, 'meta.json')
# #         with open(meta_path, 'r', encoding='utf-8') as f:
# #             meta = json.load(f)
# #             meta_fiscal_end_date = meta.get('fiscal_end_date', None)
# #         print(f"meta_fiscal_end_date : {meta_fiscal_end_date}")
# #         # dt = pd.to_datetime(meta_fiscal_end_date, format="%Y-%m-%d")
# #         # fiscal_end_date_dt = pd.to_datetime(meta_fiscal_end_date, format="%Y-%m-%d")
# #         # fiscal_end_date_dt = datetime.strptime(meta_fiscal_end_date, "%m-%d-%Y").strftime("%Y-%m-%d")
# #         fiscal_end_date_dt = pd.to_datetime(meta_fiscal_end_date, format="%m-%d-%Y")
# #         print("fiscal_end_date_dt:", fiscal_end_date_dt.date())   # prints YYYY-MM-DD
# #         print(f"fiscal_end_date_dt : {fiscal_end_date_dt}")
# #         fiscal_end_date_minus_12m = fiscal_end_date_dt - pd.DateOffset(months=12)
# #         print(f"fiscal_end_date_minus_12m : {fiscal_end_date_minus_12m}")
# #         listing_df_within_12m = listing_df[listing_df['ACQUISITION_DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt)]
# #         is_category_header = pd.Series([False] * len(listing_df), index=listing_df.index)
# #         # if 'Description' in listing_df.columns and 'DEP CALCULATION AS PER AUDITOR' in listing_df.columns:
# #         #     is_category_header = (listing_df['Description'].astype(str).str.strip() != '') & \
# #         #                             (listing_df['DEP CALCULATION AS PER AUDITOR'].abs() < 0.001)
        
# #         # Identify data rows that are "before 12 months" (must have a valid date not in the last 12 months)
# #         is_data_row_and_before_12m = pd.Series([False] * len(listing_df), index=listing_df.index)
# #         if 'ACQUISITION_DATE' in listing_df.columns:
# #             is_data_row_and_before_12m = listing_df['ACQUISITION_DATE'].notna() & \
# #                                             (~listing_df['ACQUISITION_DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt))

# #         # Include rows if they are category headers OR data rows before 12 months
# #         listing_df_before_12m = listing_df[is_category_header | is_data_row_and_before_12m]
# #         # -------------------------------------------------
# #         # NEW: add CATEGORY / Category columns exactly like the old CSV
# #         # -------------------------------------------------
# #         def add_category_header_rows(df: pd.DataFrame) -> pd.DataFrame:
# #             """
# #             Inserts a **new header row** above each category group.
# #             Keeps **all original rows**.
# #             Matches old CSV + screenshot format exactly.
# #             """
# #             if df.empty or 'Category' not in df.columns:
# #                 return df

# #             # Sort by Category
# #             df = df.sort_values('Category').reset_index(drop=True)

# #             # Identify group starts
# #             group_start = df['Category'] != df['Category'].shift(1)
# #             group_indices = df.index[group_start].tolist()

# #             # Prepare list to hold new rows
# #             new_rows = []

# #             for i, idx in enumerate(group_indices):
# #                 category = df.loc[idx, 'Category']

# #                 # 1. Add **header row**
# #                 header_row = {col: '' for col in df.columns}
# #                 header_row['CATEGORY'] = category
# #                 header_row['Category'] = ''
# #                 new_rows.append(header_row)

# #                 # 2. Add **all data rows** in this group
# #                 if i < len(group_indices) - 1:
# #                     end_idx = group_indices[i + 1]
# #                 else:
# #                     end_idx = len(df)
# #                 group_df = df.iloc[idx:end_idx].copy()
# #                 group_df['CATEGORY'] = ''
# #                 group_df['Category'] = category  # repeat on every row
# #                 new_rows.extend(group_df.to_dict('records'))

# #             # Create final DataFrame
# #             result_df = pd.DataFrame(new_rows)

# #             # Ensure column order
# #             other_cols = [c for c in df.columns if c not in ('CATEGORY', 'Category')]
# #             result_df = result_df[['CATEGORY', 'Category'] + other_cols]

# #             return result_df

# #         # Apply to both
# #         listing_df_within_12m  = add_category_header_rows(listing_df_within_12m)
# #         listing_df_before_12m  = add_category_header_rows(listing_df_before_12m)

# #         # Save CSVs
# #         listing_df_within_12m.to_csv(
# #             os.path.join(card_folder, 'ca_add_within_12m.csv'), index=False
# #         )
# #         print(f"Ca Addition within 12 months saved.")
# #         listing_df_before_12m.to_csv(
# #             os.path.join(card_folder, 'ca_add_before_12m.csv'), index=False
# #         )

# #         #-------------------------------------------------
# #         # End of CA Addition files creation
# #         # ------------------------------------------------

# #         audit_df_path = os.path.join(card_folder, "pdf_table.xlsx")

# #         audit_df = pd.read_excel(audit_df_path)
# #         audit_mask = audit_df['Description'].notna() & (audit_df['Description'].astype(str).str.strip() != '')

# #         # 2. Apply the mask to the 'Category' column and get unique values
# #         audit_unique_descriptions = audit_df.loc[audit_mask, 'Description'].unique()

# #         print(audit_df['Description'])

# #         # listing_df_categorized = listing_df['Category'].notna() & (listing_df['Category'].astype(str).str.strip() != '')
# #         # 1. Create the mask (True for valid rows, False for empty/NaN)
# #         mask = listing_df['Category'].notna() & (listing_df['Category'].astype(str).str.strip() != '')

# #         # 2. Apply the mask to the 'Category' column and get unique values
# #         unique_categories = listing_df.loc[mask, 'Category'].unique()

# #         # 3. Print the result
# #         print(unique_categories)

# #         prompt = f"""
# #         The following are the mixed categories found in the py report:
# #         {', '.join(audit_unique_descriptions)}
# #         Please provide the list of categories used together with the mapping to the categories used in the asset listing:
# #         {', '.join(unique_categories)}

# #         **CRITICAL** The mapping should be only in JSON format as follows:
# #         {{
# #             "Audit Category 1": ["Listing Category A", "Listing Category C"],
# #             "Audit Category 2": ["Listing Category B"],
# #             ...
# #         }}
# #         """

# #         resp = model.generate_content([prompt])
# #         raw = getattr(resp, "text", "") or str(resp).strip()
# #         print(f"Raw mapping response: \n{raw}")

# #         if raw.startswith("```json"):
# #             raw = raw[7:-3].strip()
# #         try:
# #             mapping = json.loads(raw)
# #             print(f"Parsed mapping: \n{mapping}")
# #         except Exception as e:
# #             print(f"Failed to parse mapping JSON: {str(e)}")
# #             mapping = {}    
        
# #         # ---------------------------------------------------------
# #         # 1. SETUP & DATA CLEANING
# #         # ---------------------------------------------------------

# #         if 'ACQUISITION_DATE' not in listing_df.columns:
# #             return jsonify({"error": "Column 'ACQUISITION_DATE' not found"}), 400

# #         # === 3. Clean and validate acquisition dates — SKIP invalid ones ===
# #         def is_valid_date(val):
# #             if pd.isna(val):
# #                 return False
# #             s = str(val).strip().lower()
# #             invalid_texts = {
# #                 "on going", "ongoing", "n/a", "na", "tbd", "in progress",
# #                 "", "none", "unknown", "in-progress", "continuous", "tba"
# #             }
# #             if s in invalid_texts:
# #                 print(f"Invalid date text found: {val}")
# #                 return False
# #             try:
# #                 # Try to parse it — if it fails, it's not a real date
# #                 print(f"Trying to parse date: {val}")
# #                 # pd.to_datetime(s, errors='raise', format='%m/%d/%Y')
# #                 pd.to_datetime(s, errors='raise')
# #                 return True
# #             except:
# #                 print(f"Date parsing failed for: {val}")
# #                 return False

# #         # Mark valid dates
# #         original_rows = len(listing_df)
# #         print(f"Type of ACQUISITION_DATE column before validation: {listing_df['ACQUISITION_DATE'].dtype}")
# #         valid_mask = listing_df['ACQUISITION_DATE'].apply(is_valid_date)
# #         skipped_rows = original_rows - valid_mask.sum()

# #         if skipped_rows > 0:
# #             print(f"Skipping {skipped_rows} rows with invalid acquisition dates (e.g., 'On going')")

# #         # Keep only rows with real dates
# #         listing_df = listing_df[valid_mask].copy()

# #         if listing_df.empty:
# #             return jsonify({
# #                 "success": False,
# #                 "error": "No rows with valid acquisition dates found. All dates were invalid (e.g., 'On going')."
# #             }), 400

# #         # Now safe to convert — all values are real dates
# #         listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'])

# #         # Ensure dates are datetime objects
# #         listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'], errors='coerce')

# #         listing_df['COST'] = (
# #             listing_df['COST']
# #             .astype(str)
# #             .str.replace(',', '', regex=False)      # remove thousand commas
# #             .str.replace('$', '', regex=False)      # remove currency symbol
# #             .str.replace('₹', '', regex=False)      # remove rupee symbol
# #             .str.strip()                             # trim spaces
# #         )

# #         # Ensure Cost is numeric
# #         listing_df['COST'] = pd.to_numeric(listing_df['COST'], errors='coerce').fillna(0)

# #         # Define the 12-month window
# #         if fiscal_end_date_dt:
# #             end_date = pd.to_datetime(fiscal_end_date_dt)
# #             print(f"Using fiscal end date from metadata: {end_date}")

# #         # CORRECTED: Subtract 1 year and add 1 day to get the true start (e.g., Jan 1)
# #         start_date = end_date - pd.DateOffset(years=1) + pd.Timedelta(days=1)

# #         print(f"Calculating additions between: {start_date.date()} and {end_date.date()}")

# #         # ---------------------------------------------------------
# #         # 2. CALCULATE AND STORE
# #         # ---------------------------------------------------------
# #         # This dictionary will hold { "Audit Category Name": Total_Amount }
# #         calculated_additions = {}

# #         for audit_cat, listing_cats_list in mapping.items():
# #             # A. Filter: Rows where 'Category' matches one of the mapped listing categories
# #             cat_mask = listing_df['Category'].astype(str).str.strip().isin(listing_cats_list)
            
# #             # B. Filter: Rows where 'ACQUISITION_DATE' is within the last 12 months
# #             date_mask = (listing_df['ACQUISITION_DATE'] >= start_date) & (listing_df['ACQUISITION_DATE'] <= end_date)
            
# #             # C. Apply filters
# #             relevant_assets = listing_df[cat_mask & date_mask]
            
# #             # D. Sum the 'COST'
# #             total_amount = relevant_assets['COST'].sum()
            
# #             # E. Store the result
# #             calculated_additions[audit_cat] = total_amount

# #         # ---------------------------------------------------------
# #         # 3. VIEW RESULTS
# #         # ---------------------------------------------------------
# #         print("\n--- Stored Calculations (Within 12 Months) ---")
# #         print(json.dumps(calculated_additions, indent=4, default=str))

# #         # Ensure Cal_Acc_CY is numeric (User confirmed column exists)
# #         if 'Cal_Acc_CY' in listing_df.columns:
# #             listing_df['Cal_Acc_CY'] = pd.to_numeric(listing_df['Cal_Acc_CY'], errors='coerce').fillna(0)
# #         else:
# #             print("Warning: 'Cal_Acc_CY' column not found. Depreciation calc will be 0.")
# #             listing_df['Cal_Acc_CY'] = 0

# #         calculated_depreciation = {}

# #         for audit_cat, listing_cats_list in mapping.items():
# #             # Filter: Category match
# #             cat_mask = listing_df['Category'].astype(str).str.strip().isin(listing_cats_list)
# #             print(f"Calculating deletions for Audit Category: {audit_cat}")
# #             print(f"Category mask:\n{cat_mask}")
# #             # Filter: Date BEFORE the start of current fiscal year (Older assets)
# #             date_mask_old = listing_df['ACQUISITION_DATE'] < start_date
            
# #             relevant_assets_old = listing_df[cat_mask & date_mask_old]
            
# #             # Sum the EXISTING Cal_Acc_CY column
# #             calculated_depreciation[audit_cat] = relevant_assets_old['Cal_Acc_CY'].sum()

# #         print("\n--- Stored Depreciation (Older Assets) ---")
# #         print(json.dumps(calculated_depreciation, indent=4, default=str))
        
        
# #         # Load GL file
# #         gl_path = os.path.join(card_folder, "GL_2.xlsx")
# #         if not os.path.exists(gl_path):
# #             return jsonify({"error": "GL_2.xlsx not found"}), 404
# #         gl_df = pd.read_excel(gl_path)
# #         gl_filtered = gl_df.copy()

# #         if 'DATE' in gl_filtered.columns:
# #             gl_filtered = gl_filtered[
# #                 gl_filtered['DATE'].astype(str).str.contains(
# #                     'Opening Balance|Current Balance|Opening Balance ', 
# #                     case=False, na=False
# #                 )
# #             ]

# #         if 'ACCOUNT_TYPE' in gl_filtered.columns:
# #             gl_filtered = gl_filtered[
# #                 gl_filtered['ACCOUNT_TYPE'].astype(str).str.contains(
# #                     'fixed assets|assets|asset|fixed asset',
# #                     case=False, na=False
# #                 )
# #             ]

# #         gl_filtered = gl_filtered.reset_index(drop=True)

# #         # Save first version
# #         gl_filtered_path = os.path.join(card_folder, "gl_filtered.xlsx")
# #         gl_filtered.to_excel(gl_filtered_path, index=False)
# #         print("Initial gl_filtered saved after DATE & ACCOUNT_TYPE filters.")
# #         # Filter by date and account type
# #         if 'DATE' in gl_df.columns:
# #             gl_df = gl_df[
# #                 gl_df['DATE'].astype(str).str.contains('Opening Balance|Current Balance|Opening Balance ', case=False, na=False)
# #             ]
# #         if 'ACCOUNT_TYPE' in gl_df.columns:
# #             gl_df = gl_df[
# #                 gl_df['ACCOUNT_TYPE'].astype(str).str.contains('fixed assets|assets|asset|fixed asset', case=False, na=False)
# #             ]
# #         gl_df = gl_df.reset_index(drop=True)

# #         # After loading pdf_table_df and gl_data
# #         pdf_descriptions = audit_df["Description"].dropna().unique().tolist()
# #         gl_descriptions = gl_df["ACCOUNT_DESCRIPTION"].dropna().unique().tolist()

# #         # Generate mapping with Gemini
# #         mapping = generate_pdf_to_gl_mapping_with_gemini(pdf_descriptions, gl_descriptions)

# #         # Optional: Save mapping for review
# #         client_folder = os.path.join(UPLOAD_FOLDER, client_id)
# #         os.makedirs(client_folder, exist_ok=True)
# #         with open(os.path.join(client_folder, "pdf_to_gl_mapping.json"), "w") as f:
# #             json.dump(mapping, f, indent=2)
# #         # Calculate variance
# #         try:
# #             # Now calculate variance with high accuracy
# #             variance_result = calculate_variance(
# #                 gl_df=gl_df,
# #                 pdf_df=audit_df,
# #                 mapping=mapping  # This is the key!
# #             )

# #             if "error" in variance_result:
# #                 return jsonify({"error": variance_result["error"]}), 500

# #             # Variance DataFrame
# #             variance_df = pd.DataFrame(variance_result.get("variances", []))
# #             variance_df.to_csv(os.path.join(card_folder, "variance_debug.csv"), index=False)

# #             # Ensure Additions column always exists
# #             if "Additions" not in variance_df.columns:
# #                 variance_df["Additions"] = 0

# #             # Replace NaN with ""
# #             variance_df = variance_df.fillna("")

# #             # Update Additions based on calculated_additions
# #             def update_additions(row):
# #                 section = str(row.get("Section", "")).strip().lower()
# #                 desc = str(row.get("Description", "")).strip()

# #                 # 1. Capital Assets Section -> Use Additions (New Assets Cost)
# #                 if section == "capital assets, being depreciated":
# #                     if desc in calculated_additions:
# #                         try:
# #                             return float(calculated_additions[desc])
# #                         except:
# #                             return row.get("Additions", 0)
                
# #                 # 2. Accumulated Depreciation Section -> Use Depreciation (Old Assets Cal_Acc_CY)
# #                 elif section == "less: accumulated depreciation":
# #                     if desc in calculated_depreciation:
# #                         try:
# #                             return float(calculated_depreciation[desc])
# #                         except:
# #                             return row.get("Additions", 0)

# #                 return row.get("Additions", 0)
            
# #             variance_df["Additions"] = variance_df.apply(update_additions, axis=1)
            

# #             # Function to split and clean a GL_CODE cell
# #             def split_gl_codes(cell):
# #                 if pd.isna(cell):
# #                     return []
# #                 s = str(cell).strip()
# #                 if s in ['', '—', 'nan']:
# #                     return []
# #                 # Split by comma (with possible spaces)
# #                 parts = [p.strip() for p in s.split(',') if p.strip()]
# #                 return parts
            
# #             # Collect all individual codes into a set (automatically unique)

# #             gl_filtered_path = os.path.join(card_folder, "gl_filtered.xlsx")
# #             gl_filtered = pd.read_excel(gl_filtered_path)

# #             all_codes = set()
# #             for cell in variance_df['GL_CODE']:
# #                 all_codes.update(split_gl_codes(cell))

# #             gl_codes_var = sorted(all_codes, key=lambda x: int(x) if x.isdigit() else x)

# #             existing_codes = set(gl_filtered['GL_CODE'].astype(str).unique())
# #             missing_codes = list(set(gl_codes_var) - existing_codes)

# #             print("Missing codes:", missing_codes)

# #             if missing_codes:
# #                 gl_original = pd.read_excel(os.path.join(card_folder, "GL_2.xlsx"))
# #                 gl_missing_rows = gl_original[gl_original['GL_CODE'].astype(str).isin(missing_codes)].copy()

# #                 gl_filtered_updated = pd.concat([gl_filtered, gl_missing_rows], ignore_index=True)
# #                 gl_filtered_updated = gl_filtered_updated.drop_duplicates(subset=['GL_CODE'], keep='first')

# #                 gl_filtered_updated.to_excel(gl_filtered_path, index=False)
# #                 print("Missing GL codes successfully appended to gl_filtered.xlsx")
# #             else:
# #                 print("No missing GL codes to append.")



# #             # Normalize column types for matching
# #             tb_df['GL_CODE'] = tb_df['GL_CODE'].astype(str).str.strip()
# #             variance_df['GL_CODE'] = variance_df['GL_CODE'].astype(str).str.strip()

# #             # Ensure AMOUNTS column exists in TB
# #             if 'AMOUNTS' not in tb_df.columns:
# #                 return jsonify({"error": "Column 'AMOUNTS' not found in TB file"}), 500

# #             # Convert AMOUNTS to numeric safely
# #             tb_df['AMOUNTS'] = (
# #                 tb_df['AMOUNTS']
# #                 .astype(str)
# #                 .str.replace(',', '', regex=False)
# #                 .str.replace('$', '', regex=False)
# #                 .str.replace('₹', '', regex=False)
# #                 .str.strip()
# #             )
# #             tb_df['AMOUNTS'] = pd.to_numeric(tb_df['AMOUNTS'], errors='coerce').fillna(0)

# #             filtered_tb_list = []

# #             # Function to compute TB balance for single or multiple GL codes

# #             def get_tb_balance(gl_code_cell):
# #                 if pd.isna(gl_code_cell):
# #                     return 0

# #                 codes = [c.strip() for c in str(gl_code_cell).split(',') if c.strip()]
# #                 filtered_tb = tb_df[tb_df['GL_CODE'].isin(codes)].copy()

# #                 # Save filtered rows (with GL_CODE context)
# #                 filtered_tb['Source_GL_CODE'] = str(gl_code_cell)  # Track which GL code triggered it
# #                 filtered_tb_list.append(filtered_tb)

# #                 total_balance = filtered_tb['AMOUNTS'].sum()
# #                 return float(total_balance)


# #             # ---------------------------------------------------------
# #             # CALCULATE BEGINNING AS PER LISTING (TOTAL COST PRIOR PERIOD)
# #             # ---------------------------------------------------------
# #             calculated_beginning_listing = {}
# #             asset_listing_path = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year), 'asset_listing.xlsx')
# #             asset_listing_df = pd.read_excel(asset_listing_path)

# #             asset_listing_df = pd.read_excel(listing_path)
# #             # Replace NaN / NaT / inf with empty strings
# #             asset_listing_df = asset_listing_df.replace([np.nan, np.inf, -np.inf], "")

# #             for col in ['COST', 'LIFE']:
# #                 if col in asset_listing_df.columns:
# #                     # logger.debug(f"CA {file_type}: Raw '{col}' values before cleaning: {asset_listing_df[col].tolist()}")

# #                     asset_listing_df[col] = asset_listing_df[col].astype(str).apply(
# #                         lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
# #                     )
# #                     # logger.debug(f"CA {file_type}: Cleaned '{col}' values: {asset_listing_df[col].tolist()}")

# #                     asset_listing_df[col] = pd.to_numeric(asset_listing_df[col], errors='coerce').fillna(0)
# #                     # logger.debug(f"CA {file_type}: Numeric '{col}' values: {listing_df_data[col].tolist()}")


# #             # asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(asset_listing_df['ACQUISITION_DATE'], format="%m/%d/%Y", errors='coerce')
# #             asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(asset_listing_df['ACQUISITION_DATE'], errors='coerce')

# #             if asset_listing_df.empty:
# #                 return jsonify({
# #                     "success": False,
# #                     "error": "No rows with valid acquisition dates found. All dates were invalid (e.g., 'On going')."
# #                 }), 400

# #             # Now safe to convert — all values are real dates
# #             asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(asset_listing_df['ACQUISITION_DATE'])

# #             # Ensure dates are datetime objects
# #             asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(asset_listing_df['ACQUISITION_DATE'], errors='coerce')

# #             asset_listing_df['COST'] = (
# #                 asset_listing_df['COST']
# #                 .astype(str)
# #                 .str.replace(',', '', regex=False)      # remove thousand commas
# #                 .str.replace('$', '', regex=False)      # remove currency symbol
# #                 .str.replace('₹', '', regex=False)      # remove rupee symbol
# #                 .str.strip()                             # trim spaces
# #             )

# #             # Ensure Cost is numeric
# #             asset_listing_df['COST'] = pd.to_numeric(asset_listing_df['COST'], errors='coerce').fillna(0)

# #             # Generate SEPARATE mapping for asset listing (not GL!)
# #             pdf_descriptions = audit_df["Description"].dropna().unique().tolist()
# #             listing_categories = asset_listing_df["Category"].dropna().unique().tolist()
            
# #             # Create asset listing mapping
# #             listing_mapping = generate_pdf_to_listing_mapping_with_gemini(pdf_descriptions, listing_categories)
            
# #             # Save listing mapping for review
# #             with open(os.path.join(client_folder, "pdf_to_listing_mapping.json"), "w") as f:
# #                 json.dump(listing_mapping, f, indent=2)

# #             # Check exactly what unique categories are in your Excel file
# #             print("Categories found in Excel:", asset_listing_df['Category'].unique().tolist())
# #             # logger.info("Categories found in Excel:", asset_listing_df['Category'].unique().tolist())

# #             # Check your mapping keys/values
# #             print("Categories searched in listing_mapping:", listing_mapping)
# #             # logger.info("Categories searched in mapping:", mapping)

# #             # # for audit_cat, listing_cats_list in mapping.items():
# #             # #     # This creates a regex pattern like "Building|Improvement" 
# #             # #     # to find if the Excel cell contains any of those words
# #             # #     pattern = '|'.join(listing_cats_list)

# #             # #     print(f"The pattern used for matching Excel categories for Audit Category '{audit_cat}' is: '{pattern}'")
                
# #             # #     # Filter: Check if the Excel category contains the mapping string (case-insensitive)
# #             # #     cat_mask = asset_listing_df['Category'].astype(str).str.contains(pattern, case=False, na=False)

# #             # #     date_mask_old = asset_listing_df['ACQUISITION_DATE'] < pd.to_datetime(start_date)
# #             # #     relevant_assets_beginning = asset_listing_df[cat_mask & date_mask_old]
                
# #             # #     beginning_total = relevant_assets_beginning['COST'].sum()
# #             # #     calculated_beginning_listing[audit_cat] = beginning_total

# #             # for audit_cat, listing_cats_list in mapping.items():
# #             #     # Build regex pattern
# #             #     pattern = '|'.join(listing_cats_list)

# #             #     print(f"\nAudit Category: {audit_cat}")
# #             #     print(f"Matching Pattern: {pattern}")

# #             #     # Category filter
# #             #     cat_mask = asset_listing_df['Category'].astype(str).str.contains(
# #             #         pattern, case=False, na=False
# #             #     )

# #             #     # Date filter
# #             #     date_mask_old = asset_listing_df['ACQUISITION_DATE'] < pd.to_datetime(start_date)

# #             #     # Filter relevant rows
# #             #     relevant_assets_beginning = asset_listing_df[cat_mask & date_mask_old]

# #             #     # Print rows contributing to total
# #             #     print("Rows used in beginning calculation:")
# #             #     print(relevant_assets_beginning[['Category', 'ACQUISITION_DATE', 'COST']])

# #             #     # Print only COST values
# #             #     print("COST values used:")
# #             #     print(relevant_assets_beginning['COST'].tolist())

# #             #     # Calculate total
# #             #     beginning_total = relevant_assets_beginning['COST'].sum()

# #             #     print(f"Beginning Total for {audit_cat}: {beginning_total}\n")

# #             #     calculated_beginning_listing[audit_cat] = beginning_total

# #             excel_categories = set(asset_listing_df['Category'].unique())

# #             # Use listing_mapping instead of mapping here!
# #             for audit_cat, listing_cats_list in listing_mapping.items():

# #                 # keep only categories that exist in Excel
# #                 valid_categories = [c for c in listing_cats_list if c in excel_categories]

# #                 print(f"\nAudit Category: {audit_cat}")
# #                 print("Valid categories used:", valid_categories)

# #                 cat_mask = asset_listing_df['Category'].isin(valid_categories)

# #                 date_mask_old = asset_listing_df['ACQUISITION_DATE'] < pd.to_datetime(start_date)

# #                 relevant_assets_beginning = asset_listing_df[cat_mask & date_mask_old]

# #                 print(relevant_assets_beginning[['Category','ACQUISITION_DATE','COST']])

# #                 beginning_total = relevant_assets_beginning['COST'].sum()

# #                 calculated_beginning_listing[audit_cat] = beginning_total

# #             print("\n--- Beginning As Per Listing (Old Assets Cost) ---")
# #             print(json.dumps(calculated_beginning_listing, indent=4, default=str))


# #             # ---------------------------------------------------------
# #             # UPDATE variance_df WITH Beginning as per Listing
# #             # ---------------------------------------------------------
# #             def update_beginning_as_per_listing(row):
# #                 desc = str(row.get("Description", "")).strip()
# #                 if desc in calculated_beginning_listing:
# #                     try:
# #                         return float(calculated_beginning_listing[desc])
# #                     except:
# #                         return 0.0
# #                 return 0.0

# #             # Add new column to variance_df
# #             variance_df["Beginning as per Listing"] = variance_df.apply(update_beginning_as_per_listing, axis=1)

# #             # Step 2: Clean and convert BOTH columns to float (remove commas, handle non-numeric safely)
# #             variance_df['PY_Report Beginning'] = pd.to_numeric(
# #                 variance_df['PY_Report Beginning'].astype(str).str.replace(',', ''), 
# #                 errors='coerce'
# #             )

# #             variance_df['Beginning as per Listing'] = pd.to_numeric(
# #                 variance_df['Beginning as per Listing'].astype(str).str.replace(',', ''), 
# #                 errors='coerce'
# #             )

# #             variance_df['Variance(PY v.s. Listing)'] = variance_df['PY_Report Beginning'] - variance_df['Beginning as per Listing']

# #             cols = variance_df.columns.tolist()

# #             cols.insert(cols.index('Beginning as per GL') + 1 , cols.pop(cols.index('Beginning as per Listing')))

# #             cols.insert(cols.index('Variance(PY v.s. GL)') + 1 , cols.pop(cols.index('Variance(PY v.s. Listing)')))

# #             variance_df = variance_df[cols]

# #             # Save updated variance
# #             variance_df.to_excel(os.path.join(card_folder, "variance.xlsx"), index=False)
            
# #         except Exception as e:
# #             logger.error(f"Error calculating variance: {str(e)}")
# #             return jsonify({"error": f"Error calculating variance: {str(e)}"}), 500

# #         # -------------------------------------------------
# #         # CAPITAL ASSET DELETIONS PROCESSING (SAFE MODE)
# #         # -------------------------------------------------

# #         disposed_path = os.path.join(card_folder, 'disposed_assets.xlsx')
# #         variance_path = os.path.join(card_folder, "variance.xlsx")

# #         # Load Variance file first
# #         if os.path.exists(variance_path):
# #             variance_df = pd.read_excel(variance_path)
# #         else:
# #             variance_df = pd.DataFrame()

# #         # Ensure Deletions column exists
# #         if "Deletions" not in variance_df.columns:
# #             variance_df["Deletions"] = 0
# #         else:
# #             variance_df["Deletions"] = variance_df["Deletions"].fillna(0)

# #         # Check if disposed file exists
# #         if not os.path.exists(disposed_path):
# #             print("disposed_assets.xlsx not found. Skipping CA Deletions calculation, setting all deletions to 0.")
# #             variance_df.loc[variance_df["Section"] == "Less: accumulated depreciation", "Additions"] = \
# #                     variance_df.loc[variance_df["Section"] == "Less: accumulated depreciation", "Additions"].abs() * -1
# #             variance_df["Ending_Balance"] = variance_df['PY_Report Beginning'] + variance_df['Additions'] + variance_df['Deletions']

# #             # Apply mapping to variance_df
# #             variance_df["Ending_Balance as per TB"] = variance_df["GL_CODE"].apply(get_tb_balance)
# #             variance_df['Ending_Variance'] =  variance_df["Ending_Balance"] - variance_df["Ending_Balance as per TB"]
# #             print(variance_df.columns.tolist())

# #             variance_df = variance_df.drop(["Section"], axis=1)
# #             print(f"TB Ending balance: \n{variance_df['Ending_Balance as per TB']}")
# #             print("EndingBalance as per TB merged successfully.")

# #             variance_df.to_excel(variance_path, index=False)
# #             print("Successfully saved variance.xlsx with deletions set to 0")
# #             # Combine all collected filtered TB rows
# #             if filtered_tb_list:
# #                 filtered_tb_combined = pd.concat(filtered_tb_list, ignore_index=True)
# #                 filtered_tb_combined.to_excel(os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False)
# #             else:
# #                 filtered_tb_combined = pd.DataFrame()

# #         else:
# #             print("Disposed assets file found. Processing deletions...")
            
# #             disposed_df = pd.read_excel(disposed_path)

# #             # Clean COST and LIFE columns
# #             for col in ['COST', 'LIFE']:
# #                 if col in disposed_df.columns:
# #                     disposed_df[col] = disposed_df[col].astype(str).apply(
# #                         lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
# #                     )
# #                     disposed_df[col] = pd.to_numeric(disposed_df[col], errors='coerce').fillna(0)

# #             # Determine Date Column
# #             date_col = 'DISPOSAL_DATE' if 'DISPOSAL_DATE' in disposed_df.columns else 'ACQUISITION_DATE'
# #             disposed_df[date_col] = pd.to_datetime(disposed_df[date_col], errors='coerce')

# #             # Validate dates
# #             def is_valid_date(val):
# #                 if pd.isna(val):
# #                     return False
# #                 s = str(val).strip().lower()
# #                 invalid_texts = {"on going", "ongoing", "n/a", "na", "tbd", "in progress",
# #                                 "", "none", "unknown", "in-progress", "continuous", "tba"}
# #                 if s in invalid_texts:
# #                     return False
# #                 try:
# #                     pd.to_datetime(s, errors='raise')
# #                     return True
# #                 except:
# #                     return False

# #             valid_mask_disp = disposed_df[date_col].apply(is_valid_date)
# #             disposed_calc_df = disposed_df[valid_mask_disp].copy()

# #             disposed_calc_df['COST'] = (
# #                 disposed_calc_df['COST'].astype(str)
# #                 .str.replace(',', '', regex=False)
# #                 .str.replace('$', '', regex=False)
# #                 .str.replace('₹', '', regex=False)
# #                 .str.strip()
# #             )
# #             disposed_calc_df['COST'] = pd.to_numeric(disposed_calc_df['COST'], errors='coerce').fillna(0)

# #             calculated_deletions = {}

# #             # Use mapping from addition logic
# #             mapping_del = mapping

# #             for audit_cat, listing_cats_list in mapping_del.items():
# #                 cat_mask = disposed_calc_df['Category'].astype(str).str.strip().isin(listing_cats_list)
# #                 relevant_assets = disposed_calc_df[cat_mask]
# #                 total_amount = relevant_assets['COST'].sum()
# #                 calculated_deletions[audit_cat] = total_amount

# #             # Update variance with deletion values
# #             def update_deletions(row):
# #                 section = str(row.get("Section", "")).strip().lower()
# #                 desc = str(row.get("Description", "")).strip()

# #                 if section == "capital assets, being depreciated":
# #                     if desc in calculated_deletions:
# #                         return float(calculated_deletions[desc])
# #                 return row.get("Deletions", 0)

# #             if not variance_df.empty:
# #                 variance_df["Deletions"] = variance_df.apply(update_deletions, axis=1)

# #                 # Adjust signs
# #                 variance_df.loc[variance_df["Section"] == "Capital assets, being depreciated", "Deletions"] = \
# #                     variance_df.loc[variance_df["Section"] == "Capital assets, being depreciated", "Deletions"].abs() * -1

# #                 variance_df.loc[variance_df["Section"] == "Less: accumulated depreciation", "Deletions"] = \
# #                     variance_df.loc[variance_df["Section"] == "Less: accumulated depreciation", "Deletions"].abs()
# #                 variance_df.loc[variance_df["Section"] == "Less: accumulated depreciation", "Additions"] = \
# #                     variance_df.loc[variance_df["Section"] == "Less: accumulated depreciation", "Additions"].abs() * -1

# #                 variance_df["Ending_Balance"] = variance_df['PY_Report Beginning'] + variance_df['Additions'] + variance_df['Deletions']
# #                 variance_df["Ending_Balance as per TB"] = variance_df["GL_CODE"].apply(get_tb_balance)
# #                 variance_df['Ending_Variance'] =  variance_df["Ending_Balance"] - variance_df["Ending_Balance as per TB"]
# #                 print("EndingBalance as per TB merged successfully")
# #                 print(variance_df.columns.tolist())

# #                 variance_df = variance_df.drop(["Section"], axis=1)
# #                 variance_df.to_excel(variance_path, index=False)
# #                 print("Successfully updated Deletions in variance.xlsx")
# #                 # Combine all collected filtered TB rows
# #                 if filtered_tb_list:
# #                     filtered_tb_combined = pd.concat(filtered_tb_list, ignore_index=True)
# #                     filtered_tb_combined.to_excel(os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False)
# #                 else:
# #                     filtered_tb_combined = pd.DataFrame()


# #         # -------------------------------------------------
# #         # LOAD ALL DATAFRAMES AND BUILD FINAL OUTPUT
# #         # -------------------------------------------------
# #         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
# #         print(f"Path for client card folder: {card_folder}")

# #         variance_df = pd.read_excel(os.path.join(card_folder, "variance.xlsx"))
# #         gl_data_1 = pd.read_excel(os.path.join(card_folder, "gl_filtered.xlsx"))
# #         gl_data_2 = pd.read_excel(os.path.join(card_folder, "GL_2.xlsx"))
# #         filtered_tb_data = pd.read_excel(os.path.join(card_folder, "filtered_tb_used.xlsx"))
# #         tb_data = pd.read_excel(os.path.join(card_folder, "TB_3.xlsx"))
        

# #         ca_addition_path = os.path.join(card_folder, "ca_add_within_12m.csv")
# #         pdf_table_path = os.path.join(card_folder, "pdf_table.xlsx")
# #         listing_path = os.path.join(card_folder, "asset_listing.xlsx")

# #         ca_addition_df = pd.read_csv(ca_addition_path) if os.path.exists(ca_addition_path) else None
# #         ca_deletion_df = pd.read_excel(disposed_path) if os.path.exists(disposed_path) else None
# #         pdf_table_df = pd.read_excel(pdf_table_path) if os.path.exists(pdf_table_path) else None
# #         listing_df = pd.read_excel(listing_path) if os.path.exists(listing_path) else None

# #         if pdf_table_df is not None:
# #             pdf_table_df = pdf_table_df.fillna("")

# #         client_name = "Client_" + card_id
# #         print(f"Client name: {client_name}")

# #         meta_path = os.path.join(card_folder, 'meta.json')
# #         with open(meta_path, 'r', encoding='utf-8') as f:
# #             meta_data = json.load(f)
# #             client_value = meta_data.get('client_name')
# #             fiscal_date = meta_data.get('fiscal_end_date')
# #             fiscal_date = pd.to_datetime(fiscal_date, format="%m-%d-%Y")

# #         # addition_analysis = ca_addition_analysis(listing_df, filtered_tb_data, gl_data_2, fiscal_date)

# #         # Drop rows containing —nan— or variations
# #         # variance_df = variance_df[~variance_df['Description'].str.replace(r'\s+', ' ', regex=True)
# #         #                         .str.contains(r'nan', flags=re.IGNORECASE, regex=True)]

# #         mask = (
# #             variance_df['Description']
# #                 .fillna('')  # eliminate NaN
# #                 .str.replace(r'\s+', ' ', regex=True)
# #                 .str.contains(r'nan', case=False, regex=True)
# #         )

# #         variance_df = variance_df[~mask]


# #         # Drop rows containing "Total capital assets, depreciated net"
# #         # variance_df = variance_df[~variance_df['Description'].str.contains(
# #         #     r'Total capital assets, depreciated net', flags=re.IGNORECASE, regex=True)]

# #         mask = (
# #             variance_df['Description']
# #                 .fillna('')
# #                 .str.replace(r'\s+', ' ', regex=True)
# #                 .str.contains(
# #                     r'Total capital assets, depreciated net',
# #                     case=False,
# #                     regex=True
# #                 )
# #         )

# #         variance_df = variance_df[~mask]


# #         # 2. Insert blank rows above specific section headers
# #         section_headers = [
# #             "── Capital assets, being depreciated ──",
# #             "── Less: accumulated depreciation ──"
# #         ]

# #         rows_to_insert = []
# #         # for header in section_headers:
# #         #     idx_list = variance_df.index[variance_df['Description'].str.contains(header, regex=False)].tolist()
# #         #     for idx in idx_list:
# #         #         rows_to_insert.append(idx)
# #         for header in section_headers:
# #             idx_list = variance_df.index[
# #                 variance_df['Description']
# #                     .fillna('')
# #                     .str.contains(header, regex=False)
# #             ].tolist()

# #             rows_to_insert.extend(idx_list)

# #         # Sort in reverse to avoid index shifting during insertion
# #         rows_to_insert = sorted(rows_to_insert, reverse=True)

# #         for idx in rows_to_insert:
# #             # Create an empty row with NaN values
# #             empty_row = pd.DataFrame({col: [None] for col in variance_df.columns})
# #             # Insert the empty row
# #             variance_df = pd.concat([variance_df.iloc[:idx], empty_row, variance_df.iloc[idx:]]).reset_index(drop=True)


# #         addition_analysis, matched_gl_lines = ca_addition_analysis(
# #             listing_df, tb_data, gl_data_2, fiscal_date
# #         )

# #         logger.info(f"The data for the addition_analysis is: \n{addition_analysis.head(5)}")
# #         logger.info(f"The data for the matched_gl_lines is: \n{matched_gl_lines.head(5)}")

# #         # Example inside your route (e.g., final generation route)
# #         logger.info("Calling the materiality calculation")
# #         materiality_result = perform_materiality_calculation(filtered_tb_data)  # tb_data is your TB DataFrame

# #         # After calculation

# #         meta_path = os.path.join(card_folder, "meta.json")

# #         # Load existing meta.json
# #         if os.path.exists(meta_path):
# #             with open(meta_path, "r") as f:
# #                 existing_meta = json.load(f)
# #         else:
# #             existing_meta = {}

# #         # Add new calculated values
# #         existing_meta.update({
# #             "PM": materiality_result["planning_materiality"],
# #             "TM": materiality_result["tolerable_misstatement"],
# #             "ISI": materiality_result["individual_significance"],
# #             "TL": materiality_result["trivial_level"]
# #         })

# #         # Save back to file (rewrite with updated content)
# #         with open(meta_path, "w") as f:
# #             json.dump(existing_meta, f, indent=4)

# #         # Then pass it:
# #         excel_buffer = generate_excel_output_capital_assets(
# #             variance_df,
# #             gl_data_1,
# #             filtered_tb_data,
# #             card_id, year,
# #             ca_addition_df=ca_addition_df,
# #             ca_deletion_df=ca_deletion_df,
# #             pdf_table_df=pdf_table_df,
# #             client_name=client_name,
# #             addition_analysis=addition_analysis,
# #             matched_gl_lines=matched_gl_lines,   # ← ADD THIS
# #             fiscal_end_date=fiscal_date,
# #             materiality=materiality_result,  # ← ADD THIS
# #         )


# #         excel_buffer.seek(0)
# #         result_path = os.path.join(card_folder, 'results')
# #         os.makedirs(result_path, exist_ok=True)
# #         with open(os.path.join(result_path, f'{client_value}.xlsx'), 'wb') as debug_f:
# #             debug_f.write(excel_buffer.read())

# #         excel_buffer.seek(0)

# #         # Return success
# #         return jsonify({'success': True, 'message': 'Final report generated successfully'})

# #     except Exception as e:
# #         logger.error(f"Failed to generate final report: {str(e)}")
# #         import traceback
# #         traceback.print_exc()
# #         return jsonify({'error': f'Failed to generate final report: {str(e)}'}), 500

# @app.route('/generate_final_report/<card_id>/<year>', methods=['POST'])
# def generate_final_report(card_id, year):
#     try:
#         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))

#         # 1. Load TB Data
#         tb_path = os.path.join(card_folder, "TB_3.xlsx")
#         if not os.path.exists(tb_path):
#             return jsonify({'error': 'TB file not found. Please upload TB first.'}), 400

#         filtered_tb_data = pd.read_excel(tb_path)
#         tb_df = filtered_tb_data.copy()
#         logger.info(f"The tb data loaded is: \n{tb_df.head(5)}")

#         # -------------------------------------------------
#         # Create addition and deletion files
#         # -------------------------------------------------
#         client_id = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year))
#         listing_path = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year), 'asset_addition.xlsx')
#         print(f"File path : \n {listing_path}")
#         if not os.path.exists(listing_path):
#             return jsonify({'exists': False})

#         listing_df = pd.read_excel(listing_path)
#         listing_df = listing_df.replace([np.nan, np.inf, -np.inf], "")
#         print(listing_df.head())

#         # ----------------------
#         # CA Addition
#         # ----------------------
#         for col in ['COST', 'LIFE']:
#             if col in listing_df.columns:
#                 listing_df[col] = listing_df[col].astype(str).apply(
#                     lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
#                 )
#                 listing_df[col] = pd.to_numeric(listing_df[col], errors='coerce').fillna(0)

#         listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'], errors='coerce')
#         print(listing_df['ACQUISITION_DATE'].head(10))

#         meta_path = os.path.join(card_folder, 'meta.json')
#         with open(meta_path, 'r', encoding='utf-8') as f:
#             meta = json.load(f)
#             meta_fiscal_end_date = meta.get('fiscal_end_date', None)

#         print(f"meta_fiscal_end_date : {meta_fiscal_end_date}")
#         fiscal_end_date_dt = pd.to_datetime(meta_fiscal_end_date, format="%m-%d-%Y")
#         print("fiscal_end_date_dt:", fiscal_end_date_dt.date())
#         print(f"fiscal_end_date_dt : {fiscal_end_date_dt}")

#         fiscal_end_date_minus_12m = fiscal_end_date_dt - pd.DateOffset(months=12)
#         print(f"fiscal_end_date_minus_12m : {fiscal_end_date_minus_12m}")

#         listing_df_within_12m = listing_df[
#             listing_df['ACQUISITION_DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt)
#         ]

#         is_category_header = pd.Series([False] * len(listing_df), index=listing_df.index)

#         is_data_row_and_before_12m = pd.Series([False] * len(listing_df), index=listing_df.index)
#         if 'ACQUISITION_DATE' in listing_df.columns:
#             is_data_row_and_before_12m = (
#                 listing_df['ACQUISITION_DATE'].notna() &
#                 (~listing_df['ACQUISITION_DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt))
#             )

#         listing_df_before_12m = listing_df[is_category_header | is_data_row_and_before_12m]

#         # -------------------------------------------------
#         # Add CATEGORY header rows
#         # -------------------------------------------------
#         def add_category_header_rows(df: pd.DataFrame) -> pd.DataFrame:
#             if df.empty or 'Category' not in df.columns:
#                 return df

#             df = df.sort_values('Category').reset_index(drop=True)
#             group_start = df['Category'] != df['Category'].shift(1)
#             group_indices = df.index[group_start].tolist()

#             new_rows = []
#             for i, idx in enumerate(group_indices):
#                 category = df.loc[idx, 'Category']

#                 header_row = {col: '' for col in df.columns}
#                 header_row['CATEGORY'] = category
#                 header_row['Category'] = ''
#                 new_rows.append(header_row)

#                 end_idx = group_indices[i + 1] if i < len(group_indices) - 1 else len(df)
#                 group_df = df.iloc[idx:end_idx].copy()
#                 group_df['CATEGORY'] = ''
#                 group_df['Category'] = category
#                 new_rows.extend(group_df.to_dict('records'))

#             result_df = pd.DataFrame(new_rows)
#             other_cols = [c for c in df.columns if c not in ('CATEGORY', 'Category')]
#             result_df = result_df[['CATEGORY', 'Category'] + other_cols]
#             return result_df

#         listing_df_within_12m = add_category_header_rows(listing_df_within_12m)
#         listing_df_before_12m = add_category_header_rows(listing_df_before_12m)

#         listing_df_within_12m.to_csv(os.path.join(card_folder, 'ca_add_within_12m.csv'), index=False)
#         print("Ca Addition within 12 months saved.")
#         listing_df_before_12m.to_csv(os.path.join(card_folder, 'ca_add_before_12m.csv'), index=False)

#         # -------------------------------------------------
#         # End of CA Addition files creation
#         # -------------------------------------------------

#         audit_df_path = os.path.join(card_folder, "pdf_table.xlsx")
#         audit_df = pd.read_excel(audit_df_path)
#         audit_mask = audit_df['Description'].notna() & (audit_df['Description'].astype(str).str.strip() != '')
#         audit_unique_descriptions = audit_df.loc[audit_mask, 'Description'].unique()
#         print(audit_df['Description'])

#         mask = listing_df['Category'].notna() & (listing_df['Category'].astype(str).str.strip() != '')
#         unique_categories = listing_df.loc[mask, 'Category'].unique()
#         print(unique_categories)

#         prompt = f"""
#         The following are the mixed categories found in the py report:
#         {', '.join(audit_unique_descriptions)}
#         Please provide the list of categories used together with the mapping to the categories used in the asset listing:
#         {', '.join(unique_categories)}

#         **CRITICAL** The mapping should be only in JSON format as follows:
#         {{
#             "Audit Category 1": ["Listing Category A", "Listing Category C"],
#             "Audit Category 2": ["Listing Category B"],
#             ...
#         }}
#         """

#         resp = model.generate_content([prompt])
#         raw = getattr(resp, "text", "") or str(resp).strip()
#         print(f"Raw mapping response: \n{raw}")

#         if raw.startswith("```json"):
#             raw = raw[7:-3].strip()
#         try:
#             mapping = json.loads(raw)
#             print(f"Parsed mapping: \n{mapping}")
#         except Exception as e:
#             print(f"Failed to parse mapping JSON: {str(e)}")
#             mapping = {}

#         # ---------------------------------------------------------
#         # 1. SETUP & DATA CLEANING
#         # ---------------------------------------------------------
#         if 'ACQUISITION_DATE' not in listing_df.columns:
#             return jsonify({"error": "Column 'ACQUISITION_DATE' not found"}), 400

#         def is_valid_date(val):
#             if pd.isna(val):
#                 return False
#             s = str(val).strip().lower()
#             invalid_texts = {
#                 "on going", "ongoing", "n/a", "na", "tbd", "in progress",
#                 "", "none", "unknown", "in-progress", "continuous", "tba"
#             }
#             if s in invalid_texts:
#                 print(f"Invalid date text found: {val}")
#                 return False
#             try:
#                 print(f"Trying to parse date: {val}")
#                 pd.to_datetime(s, errors='raise')
#                 return True
#             except:
#                 print(f"Date parsing failed for: {val}")
#                 return False

#         original_rows = len(listing_df)
#         print(f"Type of ACQUISITION_DATE column before validation: {listing_df['ACQUISITION_DATE'].dtype}")
#         valid_mask = listing_df['ACQUISITION_DATE'].apply(is_valid_date)
#         skipped_rows = original_rows - valid_mask.sum()

#         if skipped_rows > 0:
#             print(f"Skipping {skipped_rows} rows with invalid acquisition dates")

#         listing_df = listing_df[valid_mask].copy()

#         if listing_df.empty:
#             return jsonify({
#                 "success": False,
#                 "error": "No rows with valid acquisition dates found."
#             }), 400

#         listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'], errors='coerce')

#         listing_df['COST'] = (
#             listing_df['COST']
#             .astype(str)
#             .str.replace(',', '', regex=False)
#             .str.replace('$', '', regex=False)
#             .str.replace('₹', '', regex=False)
#             .str.strip()
#         )
#         listing_df['COST'] = pd.to_numeric(listing_df['COST'], errors='coerce').fillna(0)

#         if fiscal_end_date_dt:
#             end_date = pd.to_datetime(fiscal_end_date_dt)
#             print(f"Using fiscal end date from metadata: {end_date}")

#         start_date = end_date - pd.DateOffset(years=1) + pd.Timedelta(days=1)
#         print(f"Calculating additions between: {start_date.date()} and {end_date.date()}")

#         # ---------------------------------------------------------
#         # 2. CALCULATE ADDITIONS
#         # ---------------------------------------------------------
#         calculated_additions = {}
#         for audit_cat, listing_cats_list in mapping.items():
#             cat_mask = listing_df['Category'].astype(str).str.strip().isin(listing_cats_list)
#             date_mask = (listing_df['ACQUISITION_DATE'] >= start_date) & (listing_df['ACQUISITION_DATE'] <= end_date)
#             relevant_assets = listing_df[cat_mask & date_mask]
#             calculated_additions[audit_cat] = relevant_assets['COST'].sum()

#         print("\n--- Stored Calculations (Within 12 Months) ---")
#         print(json.dumps(calculated_additions, indent=4, default=str))

#         # ---------------------------------------------------------
#         # 3. CALCULATE DEPRECIATION
#         # ---------------------------------------------------------
#         if 'Cal_Acc_CY' in listing_df.columns:
#             listing_df['Cal_Acc_CY'] = pd.to_numeric(listing_df['Cal_Acc_CY'], errors='coerce').fillna(0)
#         else:
#             print("Warning: 'Cal_Acc_CY' column not found. Depreciation calc will be 0.")
#             listing_df['Cal_Acc_CY'] = 0

#         calculated_depreciation = {}
#         for audit_cat, listing_cats_list in mapping.items():
#             cat_mask = listing_df['Category'].astype(str).str.strip().isin(listing_cats_list)
#             date_mask_old = listing_df['ACQUISITION_DATE'] < start_date
#             relevant_assets_old = listing_df[cat_mask & date_mask_old]
#             calculated_depreciation[audit_cat] = relevant_assets_old['Cal_Acc_CY'].sum()

#         print("\n--- Stored Depreciation (Older Assets) ---")
#         print(json.dumps(calculated_depreciation, indent=4, default=str))

#         # ---------------------------------------------------------
#         # 4. LOAD AND FILTER GL
#         # ---------------------------------------------------------
#         gl_path = os.path.join(card_folder, "GL_2.xlsx")
#         if not os.path.exists(gl_path):
#             return jsonify({"error": "GL_2.xlsx not found"}), 404
#         gl_df = pd.read_excel(gl_path)
#         gl_filtered = gl_df.copy()

#         if 'DATE' in gl_filtered.columns:
#             gl_filtered = gl_filtered[
#                 gl_filtered['DATE'].astype(str).str.contains(
#                     'Opening Balance|Current Balance|Opening Balance ',
#                     case=False, na=False
#                 )
#             ]

#         if 'ACCOUNT_TYPE' in gl_filtered.columns:
#             gl_filtered = gl_filtered[
#                 gl_filtered['ACCOUNT_TYPE'].astype(str).str.contains(
#                     'fixed assets|assets|asset|fixed asset',
#                     case=False, na=False
#                 )
#             ]

#         gl_filtered = gl_filtered.reset_index(drop=True)
#         gl_filtered_path = os.path.join(card_folder, "gl_filtered.xlsx")
#         gl_filtered.to_excel(gl_filtered_path, index=False)
#         print("Initial gl_filtered saved after DATE & ACCOUNT_TYPE filters.")

#         if 'DATE' in gl_df.columns:
#             gl_df = gl_df[
#                 gl_df['DATE'].astype(str).str.contains(
#                     'Opening Balance|Current Balance|Opening Balance ',
#                     case=False, na=False
#                 )
#             ]
#         if 'ACCOUNT_TYPE' in gl_df.columns:
#             gl_df = gl_df[
#                 gl_df['ACCOUNT_TYPE'].astype(str).str.contains(
#                     'fixed assets|assets|asset|fixed asset',
#                     case=False, na=False
#                 )
#             ]
#         gl_df = gl_df.reset_index(drop=True)

#         # ---------------------------------------------------------
#         # 5. GENERATE GL MAPPING & CALCULATE VARIANCE
#         # ---------------------------------------------------------
#         pdf_descriptions = audit_df["Description"].dropna().unique().tolist()
#         gl_descriptions = gl_df["ACCOUNT_DESCRIPTION"].dropna().unique().tolist()
#         mapping = generate_pdf_to_gl_mapping_with_gemini(pdf_descriptions, gl_descriptions)

#         client_folder = os.path.join(UPLOAD_FOLDER, client_id)
#         os.makedirs(client_folder, exist_ok=True)
#         with open(os.path.join(client_folder, "pdf_to_gl_mapping.json"), "w") as f:
#             json.dump(mapping, f, indent=2)

#         try:
#             variance_result = calculate_variance(gl_df=gl_df, pdf_df=audit_df, mapping=mapping)

#             if "error" in variance_result:
#                 return jsonify({"error": variance_result["error"]}), 500

#             variance_df = pd.DataFrame(variance_result.get("variances", []))
#             variance_df.to_csv(os.path.join(card_folder, "variance_debug.csv"), index=False)

#             if "Additions" not in variance_df.columns:
#                 variance_df["Additions"] = 0

#             variance_df = variance_df.fillna("")

#             def update_additions(row):
#                 section = str(row.get("Section", "")).strip().lower()
#                 desc = str(row.get("Description", "")).strip()
#                 if section == "capital assets, being depreciated":
#                     if desc in calculated_additions:
#                         try:
#                             return float(calculated_additions[desc])
#                         except:
#                             return row.get("Additions", 0)
#                 elif section == "less: accumulated depreciation":
#                     if desc in calculated_depreciation:
#                         try:
#                             return float(calculated_depreciation[desc])
#                         except:
#                             return row.get("Additions", 0)
#                 return row.get("Additions", 0)

#             variance_df["Additions"] = variance_df.apply(update_additions, axis=1)

#             def split_gl_codes(cell):
#                 if pd.isna(cell):
#                     return []
#                 s = str(cell).strip()
#                 if s in ['', '—', 'nan']:
#                     return []
#                 return [p.strip() for p in s.split(',') if p.strip()]

#             gl_filtered_path = os.path.join(card_folder, "gl_filtered.xlsx")
#             gl_filtered = pd.read_excel(gl_filtered_path)

#             all_codes = set()
#             for cell in variance_df['GL_CODE']:
#                 all_codes.update(split_gl_codes(cell))

#             gl_codes_var = sorted(all_codes, key=lambda x: int(x) if x.isdigit() else x)
#             existing_codes = set(gl_filtered['GL_CODE'].astype(str).unique())
#             missing_codes = list(set(gl_codes_var) - existing_codes)
#             print("Missing codes:", missing_codes)

#             if missing_codes:
#                 gl_original = pd.read_excel(os.path.join(card_folder, "GL_2.xlsx"))
#                 gl_missing_rows = gl_original[gl_original['GL_CODE'].astype(str).isin(missing_codes)].copy()
#                 gl_filtered_updated = pd.concat([gl_filtered, gl_missing_rows], ignore_index=True)
#                 gl_filtered_updated = gl_filtered_updated.drop_duplicates(subset=['GL_CODE'], keep='first')
#                 gl_filtered_updated.to_excel(gl_filtered_path, index=False)
#                 print("Missing GL codes successfully appended to gl_filtered.xlsx")
#             else:
#                 print("No missing GL codes to append.")

#             tb_df['GL_CODE'] = tb_df['GL_CODE'].astype(str).str.strip()
#             variance_df['GL_CODE'] = variance_df['GL_CODE'].astype(str).str.strip()

#             if 'AMOUNTS' not in tb_df.columns:
#                 return jsonify({"error": "Column 'AMOUNTS' not found in TB file"}), 500

#             tb_df['AMOUNTS'] = (
#                 tb_df['AMOUNTS']
#                 .astype(str)
#                 .str.replace(',', '', regex=False)
#                 .str.replace('$', '', regex=False)
#                 .str.replace('₹', '', regex=False)
#                 .str.strip()
#             )
#             tb_df['AMOUNTS'] = pd.to_numeric(tb_df['AMOUNTS'], errors='coerce').fillna(0)

#             filtered_tb_list = []

#             def get_tb_balance(gl_code_cell):
#                 if pd.isna(gl_code_cell):
#                     return 0
#                 codes = [c.strip() for c in str(gl_code_cell).split(',') if c.strip()]
#                 filtered_tb = tb_df[tb_df['GL_CODE'].isin(codes)].copy()
#                 filtered_tb['Source_GL_CODE'] = str(gl_code_cell)
#                 filtered_tb_list.append(filtered_tb)
#                 return float(filtered_tb['AMOUNTS'].sum())

#             # ---------------------------------------------------------
#             # 6. CALCULATE BEGINNING AS PER LISTING
#             # ---------------------------------------------------------
#             calculated_beginning_listing = {}
#             asset_listing_path = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year), 'asset_listing.xlsx')
#             asset_listing_df = pd.read_excel(asset_listing_path)

#             asset_listing_df = pd.read_excel(listing_path)
#             asset_listing_df = asset_listing_df.replace([np.nan, np.inf, -np.inf], "")

#             for col in ['COST', 'LIFE']:
#                 if col in asset_listing_df.columns:
#                     asset_listing_df[col] = asset_listing_df[col].astype(str).apply(
#                         lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
#                     )
#                     asset_listing_df[col] = pd.to_numeric(asset_listing_df[col], errors='coerce').fillna(0)

#             asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(
#                 asset_listing_df['ACQUISITION_DATE'], errors='coerce'
#             )

#             if asset_listing_df.empty:
#                 return jsonify({
#                     "success": False,
#                     "error": "No rows with valid acquisition dates found."
#                 }), 400

#             asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(asset_listing_df['ACQUISITION_DATE'])
#             asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(
#                 asset_listing_df['ACQUISITION_DATE'], errors='coerce'
#             )

#             asset_listing_df['COST'] = (
#                 asset_listing_df['COST']
#                 .astype(str)
#                 .str.replace(',', '', regex=False)
#                 .str.replace('$', '', regex=False)
#                 .str.replace('₹', '', regex=False)
#                 .str.strip()
#             )
#             asset_listing_df['COST'] = pd.to_numeric(asset_listing_df['COST'], errors='coerce').fillna(0)

#             pdf_descriptions = audit_df["Description"].dropna().unique().tolist()
#             listing_categories = asset_listing_df["Category"].dropna().unique().tolist()
#             listing_mapping = generate_pdf_to_listing_mapping_with_gemini(pdf_descriptions, listing_categories)

#             with open(os.path.join(client_folder, "pdf_to_listing_mapping.json"), "w") as f:
#                 json.dump(listing_mapping, f, indent=2)

#             print("Categories found in Excel:", asset_listing_df['Category'].unique().tolist())
#             print("Categories searched in listing_mapping:", listing_mapping)

#             excel_categories = set(asset_listing_df['Category'].unique())

#             for audit_cat, listing_cats_list in listing_mapping.items():
#                 valid_categories = [c for c in listing_cats_list if c in excel_categories]
#                 print(f"\nAudit Category: {audit_cat}")
#                 print("Valid categories used:", valid_categories)

#                 cat_mask = asset_listing_df['Category'].isin(valid_categories)
#                 date_mask_old = asset_listing_df['ACQUISITION_DATE'] < pd.to_datetime(start_date)
#                 relevant_assets_beginning = asset_listing_df[cat_mask & date_mask_old]
#                 print(relevant_assets_beginning[['Category', 'ACQUISITION_DATE', 'COST']])

#                 calculated_beginning_listing[audit_cat] = relevant_assets_beginning['COST'].sum()

#             print("\n--- Beginning As Per Listing (Old Assets Cost) ---")
#             print(json.dumps(calculated_beginning_listing, indent=4, default=str))

#             def update_beginning_as_per_listing(row):
#                 desc = str(row.get("Description", "")).strip()
#                 if desc in calculated_beginning_listing:
#                     try:
#                         return float(calculated_beginning_listing[desc])
#                     except:
#                         return 0.0
#                 return 0.0

#             variance_df["Beginning as per Listing"] = variance_df.apply(
#                 update_beginning_as_per_listing, axis=1
#             )

#             variance_df['PY_Report Beginning'] = pd.to_numeric(
#                 variance_df['PY_Report Beginning'].astype(str).str.replace(',', ''),
#                 errors='coerce'
#             )
#             variance_df['Beginning as per Listing'] = pd.to_numeric(
#                 variance_df['Beginning as per Listing'].astype(str).str.replace(',', ''),
#                 errors='coerce'
#             )

#             variance_df['Variance(PY v.s. Listing)'] = (
#                 variance_df['PY_Report Beginning'] - variance_df['Beginning as per Listing']
#             )

#             cols = variance_df.columns.tolist()
#             cols.insert(cols.index('Beginning as per GL') + 1, cols.pop(cols.index('Beginning as per Listing')))
#             cols.insert(cols.index('Variance(PY v.s. GL)') + 1, cols.pop(cols.index('Variance(PY v.s. Listing)')))
#             variance_df = variance_df[cols]

#             variance_df.to_excel(os.path.join(card_folder, "variance.xlsx"), index=False)

#         except Exception as e:
#             logger.error(f"Error calculating variance: {str(e)}")
#             return jsonify({"error": f"Error calculating variance: {str(e)}"}), 500

#         # -------------------------------------------------
#         # 7. CAPITAL ASSET DELETIONS — handles missing OR empty disposed file
#         # -------------------------------------------------
#         disposed_path = os.path.join(card_folder, 'disposed_assets.xlsx')
#         variance_path = os.path.join(card_folder, "variance.xlsx")

#         if os.path.exists(variance_path):
#             variance_df = pd.read_excel(variance_path)
#         else:
#             variance_df = pd.DataFrame()

#         if "Deletions" not in variance_df.columns:
#             variance_df["Deletions"] = 0
#         else:
#             variance_df["Deletions"] = variance_df["Deletions"].fillna(0)

#         # ---- Load disposed_df safely — treat missing OR empty file the same way ----
#         disposed_df = pd.DataFrame()
#         if os.path.exists(disposed_path):
#             try:
#                 disposed_df = pd.read_excel(disposed_path)
#             except Exception as e:
#                 print(f"Could not read disposed_assets.xlsx: {e}. Treating as empty.")
#                 disposed_df = pd.DataFrame()

#         if disposed_df.empty:
#             # ---- No disposed assets: set deletions to 0 ----
#             print("disposed_assets.xlsx not found or empty. Skipping CA Deletions, setting all deletions to 0.")

#             variance_df.loc[
#                 variance_df["Section"] == "Less: accumulated depreciation", "Additions"
#             ] = variance_df.loc[
#                 variance_df["Section"] == "Less: accumulated depreciation", "Additions"
#             ].abs() * -1

#             variance_df["Ending_Balance"] = (
#                 variance_df['PY_Report Beginning'] +
#                 variance_df['Additions'] +
#                 variance_df['Deletions']
#             )
#             variance_df["Ending_Balance as per TB"] = variance_df["GL_CODE"].apply(get_tb_balance)
#             variance_df['Ending_Variance'] = (
#                 variance_df["Ending_Balance"] - variance_df["Ending_Balance as per TB"]
#             )
#             variance_df = variance_df.drop(["Section"], axis=1)
#             variance_df.to_excel(variance_path, index=False)
#             print("Successfully saved variance.xlsx with deletions set to 0")

#             if filtered_tb_list:
#                 pd.concat(filtered_tb_list, ignore_index=True).to_excel(
#                     os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
#                 )
#             else:
#                 pd.DataFrame().to_excel(
#                     os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
#                 )

#         else:
#             # ---- Disposed assets exist: process deletions ----
#             print("Disposed assets found. Processing deletions...")

#             for col in ['COST', 'LIFE']:
#                 if col in disposed_df.columns:
#                     disposed_df[col] = disposed_df[col].astype(str).apply(
#                         lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
#                     )
#                     disposed_df[col] = pd.to_numeric(disposed_df[col], errors='coerce').fillna(0)

#             date_col = 'DISPOSAL_DATE' if 'DISPOSAL_DATE' in disposed_df.columns else 'ACQUISITION_DATE'
#             disposed_df[date_col] = pd.to_datetime(disposed_df[date_col], errors='coerce')

#             def is_valid_date_disp(val):
#                 if pd.isna(val):
#                     return False
#                 s = str(val).strip().lower()
#                 invalid_texts = {
#                     "on going", "ongoing", "n/a", "na", "tbd", "in progress",
#                     "", "none", "unknown", "in-progress", "continuous", "tba"
#                 }
#                 if s in invalid_texts:
#                     return False
#                 try:
#                     pd.to_datetime(s, errors='raise')
#                     return True
#                 except:
#                     return False

#             valid_mask_disp = disposed_df[date_col].apply(is_valid_date_disp)
#             disposed_calc_df = disposed_df[valid_mask_disp].copy()

#             disposed_calc_df['COST'] = (
#                 disposed_calc_df['COST'].astype(str)
#                 .str.replace(',', '', regex=False)
#                 .str.replace('$', '', regex=False)
#                 .str.replace('₹', '', regex=False)
#                 .str.strip()
#             )
#             disposed_calc_df['COST'] = pd.to_numeric(disposed_calc_df['COST'], errors='coerce').fillna(0)

#             calculated_deletions = {}
#             mapping_del = mapping

#             for audit_cat, listing_cats_list in mapping_del.items():
#                 cat_mask = disposed_calc_df['Category'].astype(str).str.strip().isin(listing_cats_list)
#                 relevant_assets = disposed_calc_df[cat_mask]
#                 calculated_deletions[audit_cat] = relevant_assets['COST'].sum()

#             def update_deletions(row):
#                 section = str(row.get("Section", "")).strip().lower()
#                 desc = str(row.get("Description", "")).strip()
#                 if section == "capital assets, being depreciated":
#                     if desc in calculated_deletions:
#                         return float(calculated_deletions[desc])
#                 return row.get("Deletions", 0)

#             if not variance_df.empty:
#                 variance_df["Deletions"] = variance_df.apply(update_deletions, axis=1)

#                 variance_df.loc[
#                     variance_df["Section"] == "Capital assets, being depreciated", "Deletions"
#                 ] = variance_df.loc[
#                     variance_df["Section"] == "Capital assets, being depreciated", "Deletions"
#                 ].abs() * -1

#                 variance_df.loc[
#                     variance_df["Section"] == "Less: accumulated depreciation", "Deletions"
#                 ] = variance_df.loc[
#                     variance_df["Section"] == "Less: accumulated depreciation", "Deletions"
#                 ].abs()

#                 variance_df.loc[
#                     variance_df["Section"] == "Less: accumulated depreciation", "Additions"
#                 ] = variance_df.loc[
#                     variance_df["Section"] == "Less: accumulated depreciation", "Additions"
#                 ].abs() * -1

#                 variance_df["Ending_Balance"] = (
#                     variance_df['PY_Report Beginning'] +
#                     variance_df['Additions'] +
#                     variance_df['Deletions']
#                 )
#                 variance_df["Ending_Balance as per TB"] = variance_df["GL_CODE"].apply(get_tb_balance)
#                 variance_df['Ending_Variance'] = (
#                     variance_df["Ending_Balance"] - variance_df["Ending_Balance as per TB"]
#                 )
#                 variance_df = variance_df.drop(["Section"], axis=1)
#                 variance_df.to_excel(variance_path, index=False)
#                 print("Successfully updated Deletions in variance.xlsx")

#                 if filtered_tb_list:
#                     pd.concat(filtered_tb_list, ignore_index=True).to_excel(
#                         os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
#                     )
#                 else:
#                     pd.DataFrame().to_excel(
#                         os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
#                     )

#         # -------------------------------------------------
#         # 8. LOAD ALL DATAFRAMES AND BUILD FINAL OUTPUT
#         # -------------------------------------------------
#         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#         print(f"Path for client card folder: {card_folder}")

#         variance_df      = pd.read_excel(os.path.join(card_folder, "variance.xlsx"))
#         gl_data_1        = pd.read_excel(os.path.join(card_folder, "gl_filtered.xlsx"))
#         gl_data_2        = pd.read_excel(os.path.join(card_folder, "GL_2.xlsx"))
#         filtered_tb_data = pd.read_excel(os.path.join(card_folder, "filtered_tb_used.xlsx"))
#         tb_data          = pd.read_excel(os.path.join(card_folder, "TB_3.xlsx"))

#         ca_addition_path = os.path.join(card_folder, "ca_add_within_12m.csv")
#         pdf_table_path   = os.path.join(card_folder, "pdf_table.xlsx")
#         listing_path     = os.path.join(card_folder, "asset_listing.xlsx")

#         ca_addition_df = pd.read_csv(ca_addition_path) if os.path.exists(ca_addition_path) else None
#         ca_deletion_df = pd.read_excel(disposed_path)  if os.path.exists(disposed_path)   else None
#         pdf_table_df   = pd.read_excel(pdf_table_path) if os.path.exists(pdf_table_path)  else None
#         listing_df     = pd.read_excel(listing_path)   if os.path.exists(listing_path)    else None

#         if pdf_table_df is not None:
#             pdf_table_df = pdf_table_df.fillna("")

#         client_name = "Client_" + card_id
#         print(f"Client name: {client_name}")

#         meta_path = os.path.join(card_folder, 'meta.json')
#         with open(meta_path, 'r', encoding='utf-8') as f:
#             meta_data = json.load(f)
#             client_value = meta_data.get('client_name')
#             fiscal_date  = meta_data.get('fiscal_end_date')
#             fiscal_date  = pd.to_datetime(fiscal_date, format="%m-%d-%Y")

#         mask = (
#             variance_df['Description']
#             .fillna('')
#             .str.replace(r'\s+', ' ', regex=True)
#             .str.contains(r'nan', case=False, regex=True)
#         )
#         variance_df = variance_df[~mask]

#         mask = (
#             variance_df['Description']
#             .fillna('')
#             .str.replace(r'\s+', ' ', regex=True)
#             .str.contains(r'Total capital assets, depreciated net', case=False, regex=True)
#         )
#         variance_df = variance_df[~mask]

#         section_headers = [
#             "── Capital assets, being depreciated ──",
#             "── Less: accumulated depreciation ──"
#         ]

#         rows_to_insert = []
#         for header in section_headers:
#             idx_list = variance_df.index[
#                 variance_df['Description'].fillna('').str.contains(header, regex=False)
#             ].tolist()
#             rows_to_insert.extend(idx_list)

#         rows_to_insert = sorted(rows_to_insert, reverse=True)
#         for idx in rows_to_insert:
#             empty_row = pd.DataFrame({col: [None] for col in variance_df.columns})
#             variance_df = pd.concat(
#                 [variance_df.iloc[:idx], empty_row, variance_df.iloc[idx:]]
#             ).reset_index(drop=True)

#         addition_analysis, matched_gl_lines = ca_addition_analysis(
#             listing_df, tb_data, gl_data_2, fiscal_date
#         )

#         logger.info(f"The data for the addition_analysis is: \n{addition_analysis.head(5)}")
#         logger.info(f"The data for the matched_gl_lines is: \n{matched_gl_lines.head(5)}")

#         logger.info("Calling the materiality calculation")
#         materiality_result = perform_materiality_calculation(filtered_tb_data)

#         meta_path = os.path.join(card_folder, "meta.json")
#         if os.path.exists(meta_path):
#             with open(meta_path, "r") as f:
#                 existing_meta = json.load(f)
#         else:
#             existing_meta = {}

#         existing_meta.update({
#             "PM":  materiality_result["planning_materiality"],
#             "TM":  materiality_result["tolerable_misstatement"],
#             "ISI": materiality_result["individual_significance"],
#             "TL":  materiality_result["trivial_level"]
#         })

#         with open(meta_path, "w") as f:
#             json.dump(existing_meta, f, indent=4)

#         excel_buffer = generate_excel_output_capital_assets(
#             variance_df,
#             gl_data_1,
#             filtered_tb_data,
#             card_id, year,
#             ca_addition_df=ca_addition_df,
#             ca_deletion_df=ca_deletion_df,
#             pdf_table_df=pdf_table_df,
#             client_name=client_name,
#             addition_analysis=addition_analysis,
#             matched_gl_lines=matched_gl_lines,
#             fiscal_end_date=fiscal_date,
#             materiality=materiality_result,
#         )

#         excel_buffer.seek(0)
#         result_path = os.path.join(card_folder, 'results')
#         os.makedirs(result_path, exist_ok=True)
#         with open(os.path.join(result_path, f'{client_value}.xlsx'), 'wb') as debug_f:
#             debug_f.write(excel_buffer.read())

#         excel_buffer.seek(0)
#         return jsonify({'success': True, 'message': 'Final report generated successfully'})

#     except Exception as e:
#         logger.error(f"Failed to generate final report: {str(e)}")
#         import traceback
#         traceback.print_exc()
#         return jsonify({'error': f'Failed to generate final report: {str(e)}'}), 500

# ---------------------------------------------------------------------------
# RAG-based category mapping helper
# ---------------------------------------------------------------------------
def _build_rag_mapping(
    audit_descriptions: list[str],
    listing_categories: list[str],
    chroma_path: str,
) -> dict[str, list[str]]:
    """
    Use the CategoryRAG pipeline to map audit report descriptions to
    asset-listing categories.

    Returns a dict of the form:
        { "Audit Description": ["Listing Category A", ...], ... }

    The ChromaDB index is rebuilt on every call (force_rebuild=True) so the
    mapping always reflects the categories supplied, even if they change
    between runs.
    """
    rag = CategoryRAG(
        embed_model="BAAI/bge-small-en-v1.5",
        chroma_path=chroma_path,
        gemini_model="gemini-2.5-flash",
        top_k=5,
    )
    rag.load_from_lists(
        report_categories=audit_descriptions,
        listing_categories=listing_categories,
    )
    rag.build_index(force_rebuild=True)

    results = rag.map_all()

    mapping = {
        r["report_category"]: r["matched_listing_categories"]
        for r in results
    }
    logger.info("RAG mapping built: %d audit categories mapped.", len(mapping))
    return mapping

def clean_amount(series: pd.Series) -> pd.Series:
    """
    Cleans a monetary amount column:
      - Strips currency symbols ($, ₹)
      - Strips commas used as thousand separators
      - Replaces standalone dash '-' (meaning zero/null) with '0'
      - Handles parentheses notation e.g. (1,234.56) → -1234.56
      - Converts to float
    Returns a numeric Series (NaN → 0.0).
    """
    return (
        series
        .astype(str)
        .str.strip()
        .str.replace(r'^\s*\(\s*(.*?)\s*\)\s*$', r'-\1', regex=True)  # (1,234.56) → -1234.56
        .str.replace(r'[\$₹,]', '', regex=True)                         # strip $ ₹ ,
        .str.replace(r'^\s*-\s*$', '0', regex=True)                     # bare dash → 0
        .pipe(pd.to_numeric, errors='coerce')
        .fillna(0.0)
    )

@app.route('/generate_final_report/<card_id>/<year>', methods=['POST'])
def generate_final_report(card_id, year):
    try:
        card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))

        # 1. Load TB Data
        tb_path = os.path.join(card_folder, "TB_3.xlsx")
        if not os.path.exists(tb_path):
            return jsonify({'error': 'TB file not found. Please upload TB first.'}), 400

        filtered_tb_data = pd.read_excel(tb_path)
        tb_df = filtered_tb_data.copy()
        logger.info(f"The tb data loaded is: \n{tb_df.head(5)}")

        # -------------------------------------------------
        # Create addition and deletion files
        # -------------------------------------------------
        client_id = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year))
        listing_path = os.path.join(app.config['UPLOAD_FOLDER'], card_id, str(year), 'asset_addition.xlsx')
        print(f"File path : \n {listing_path}")
        if not os.path.exists(listing_path):
            return jsonify({'exists': False})

        listing_df = pd.read_excel(listing_path)
        listing_df = listing_df.replace([np.nan, np.inf, -np.inf], "")
        print(listing_df.head())

        # ----------------------
        # CA Addition
        # ----------------------
        for col in ['COST', 'LIFE']:
            if col in listing_df.columns:
                listing_df[col] = listing_df[col].astype(str).apply(
                    lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
                )
                listing_df[col] = pd.to_numeric(listing_df[col], errors='coerce').fillna(0)

        listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'], errors='coerce')
        print(listing_df['ACQUISITION_DATE'].head(10))

        meta_path = os.path.join(card_folder, 'meta.json')
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = json.load(f)
            meta_fiscal_end_date = meta.get('fiscal_end_date', None)

        print(f"meta_fiscal_end_date : {meta_fiscal_end_date}")
        fiscal_end_date_dt = pd.to_datetime(meta_fiscal_end_date, format="%m-%d-%Y")
        print("fiscal_end_date_dt:", fiscal_end_date_dt.date())
        print(f"fiscal_end_date_dt : {fiscal_end_date_dt}")

        fiscal_end_date_minus_12m = fiscal_end_date_dt - pd.DateOffset(months=12)
        print(f"fiscal_end_date_minus_12m : {fiscal_end_date_minus_12m}")

        listing_df_within_12m = listing_df[
            listing_df['ACQUISITION_DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt)
        ]

        is_category_header = pd.Series([False] * len(listing_df), index=listing_df.index)

        is_data_row_and_before_12m = pd.Series([False] * len(listing_df), index=listing_df.index)
        if 'ACQUISITION_DATE' in listing_df.columns:
            is_data_row_and_before_12m = (
                listing_df['ACQUISITION_DATE'].notna() &
                (~listing_df['ACQUISITION_DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt))
            )

        listing_df_before_12m = listing_df[is_category_header | is_data_row_and_before_12m]

        # -------------------------------------------------
        # Add CATEGORY header rows
        # -------------------------------------------------
        def add_category_header_rows(df: pd.DataFrame) -> pd.DataFrame:
            if df.empty or 'Category' not in df.columns:
                return df

            df = df.sort_values('Category').reset_index(drop=True)
            group_start = df['Category'] != df['Category'].shift(1)
            group_indices = df.index[group_start].tolist()

            new_rows = []
            for i, idx in enumerate(group_indices):
                category = df.loc[idx, 'Category']

                header_row = {col: '' for col in df.columns}
                header_row['CATEGORY'] = category
                header_row['Category'] = ''
                new_rows.append(header_row)

                end_idx = group_indices[i + 1] if i < len(group_indices) - 1 else len(df)
                group_df = df.iloc[idx:end_idx].copy()
                group_df['CATEGORY'] = ''
                group_df['Category'] = category
                new_rows.extend(group_df.to_dict('records'))

            result_df = pd.DataFrame(new_rows)
            other_cols = [c for c in df.columns if c not in ('CATEGORY', 'Category')]
            result_df = result_df[['CATEGORY', 'Category'] + other_cols]
            return result_df

        listing_df_within_12m = add_category_header_rows(listing_df_within_12m)
        listing_df_before_12m = add_category_header_rows(listing_df_before_12m)

        listing_df_within_12m.to_csv(os.path.join(card_folder, 'ca_add_within_12m.csv'), index=False)
        print("Ca Addition within 12 months saved.")
        listing_df_before_12m.to_csv(os.path.join(card_folder, 'ca_add_before_12m.csv'), index=False)

        # -------------------------------------------------
        # End of CA Addition files creation
        # -------------------------------------------------

        audit_df_path = os.path.join(card_folder, "pdf_table.xlsx")
        audit_df = pd.read_excel(audit_df_path)
        audit_mask = audit_df['Description'].notna() & (audit_df['Description'].astype(str).str.strip() != '')
        audit_unique_descriptions = audit_df.loc[audit_mask, 'Description'].unique()
        print(audit_df['Description'])

        mask = listing_df['Category'].notna() & (listing_df['Category'].astype(str).str.strip() != '')
        unique_categories = listing_df.loc[mask, 'Category'].unique()
        print(unique_categories)

        # -------------------------------------------------
        # MAPPING 1: Audit descriptions → listing categories via RAG
        # Replaces the old raw Gemini prompt.
        # ChromaDB is stored per-card/year so clients never share indices.
        # force_rebuild=True ensures the index always reflects the current categories.
        # -------------------------------------------------
        chroma_path = os.path.join(card_folder, "chroma_db")
        logger.info("Building RAG mapping (additions / depreciation / deletions)...")
        logger.info(f"audit_unique_descriptions: {audit_unique_descriptions.tolist()}")
        logger.info(f"unique_categories: {unique_categories.tolist()}")
        mapping = _build_rag_mapping(
            audit_descriptions=audit_unique_descriptions.tolist(),
            listing_categories=unique_categories.tolist(),
            chroma_path=chroma_path,
        )
        print(f"RAG mapping: {json.dumps(mapping, indent=2)}")
        with open(os.path.join(card_folder, "rag_mapping.json"), "w") as f:
            json.dump(mapping, f, indent=2)

        # ---------------------------------------------------------
        # 1. SETUP & DATA CLEANING
        # ---------------------------------------------------------
        if 'ACQUISITION_DATE' not in listing_df.columns:
            return jsonify({"error": "Column 'ACQUISITION_DATE' not found"}), 400

        def is_valid_date(val):
            if pd.isna(val):
                return False
            s = str(val).strip().lower()
            invalid_texts = {
                "on going", "ongoing", "n/a", "na", "tbd", "in progress",
                "", "none", "unknown", "in-progress", "continuous", "tba"
            }
            if s in invalid_texts:
                print(f"Invalid date text found: {val}")
                return False
            try:
                print(f"Trying to parse date: {val}")
                pd.to_datetime(s, errors='raise')
                return True
            except:
                print(f"Date parsing failed for: {val}")
                return False

        original_rows = len(listing_df)
        print(f"Type of ACQUISITION_DATE column before validation: {listing_df['ACQUISITION_DATE'].dtype}")
        valid_mask = listing_df['ACQUISITION_DATE'].apply(is_valid_date)
        skipped_rows = original_rows - valid_mask.sum()

        if skipped_rows > 0:
            print(f"Skipping {skipped_rows} rows with invalid acquisition dates")

        listing_df = listing_df[valid_mask].copy()

        if listing_df.empty:
            return jsonify({
                "success": False,
                "error": "No rows with valid acquisition dates found."
            }), 400

        listing_df['ACQUISITION_DATE'] = pd.to_datetime(listing_df['ACQUISITION_DATE'], errors='coerce')

        # listing_df['COST'] = (
        #     listing_df['COST']
        #     .astype(str)
        #     .str.replace(',', '', regex=False)
        #     .str.replace('$', '', regex=False)
        #     .str.replace('₹', '', regex=False)
        #     .str.strip()
        # )
        # listing_df['COST'] = pd.to_numeric(listing_df['COST'], errors='coerce').fillna(0)
        listing_df['COST'] = clean_amount(listing_df['COST'])

        if fiscal_end_date_dt:
            end_date = pd.to_datetime(fiscal_end_date_dt)
            print(f"Using fiscal end date from metadata: {end_date}")

        start_date = end_date - pd.DateOffset(years=1) + pd.Timedelta(days=1)
        print(f"Calculating additions between: {start_date.date()} and {end_date.date()}")

        # ---------------------------------------------------------
        # 2. CALCULATE ADDITIONS
        # ---------------------------------------------------------
        calculated_additions = {}
        for audit_cat, listing_cats_list in mapping.items():
            cat_mask = listing_df['Category'].astype(str).str.strip().isin(listing_cats_list)
            date_mask = (
                (listing_df['ACQUISITION_DATE'] >= start_date) &
                (listing_df['ACQUISITION_DATE'] <= end_date)
            )
            relevant_assets = listing_df[cat_mask & date_mask]
            calculated_additions[audit_cat] = relevant_assets['COST'].sum()

        print("\n--- Stored Calculations (Within 12 Months) ---")
        print(json.dumps(calculated_additions, indent=4, default=str))

        # ---------------------------------------------------------
        # 3. CALCULATE DEPRECIATION
        # ---------------------------------------------------------
        if 'Cal_Acc_CY' in listing_df.columns:
            listing_df['Cal_Acc_CY'] = pd.to_numeric(listing_df['Cal_Acc_CY'], errors='coerce').fillna(0)
        else:
            print("Warning: 'Cal_Acc_CY' column not found. Depreciation calc will be 0.")
            listing_df['Cal_Acc_CY'] = 0

        calculated_depreciation = {}
        for audit_cat, listing_cats_list in mapping.items():
            cat_mask = listing_df['Category'].astype(str).str.strip().isin(listing_cats_list)
            print(f"Calculating depreciation for Audit Category: {audit_cat}")
            date_mask_old = listing_df['ACQUISITION_DATE'] < start_date
            relevant_assets_old = listing_df[cat_mask & date_mask_old]
            calculated_depreciation[audit_cat] = relevant_assets_old['Cal_Acc_CY'].sum()

        print("\n--- Stored Depreciation (Older Assets) ---")
        print(json.dumps(calculated_depreciation, indent=4, default=str))

        # ---------------------------------------------------------
        # 4. LOAD AND FILTER GL
        # ---------------------------------------------------------
        gl_path = os.path.join(card_folder, "GL_2.xlsx")
        if not os.path.exists(gl_path):
            return jsonify({"error": "GL_2.xlsx not found"}), 404
        gl_df = pd.read_excel(gl_path)
        def _prepare_gl(df: pd.DataFrame) -> pd.DataFrame:
            """
            Normalise a GL DataFrame into one row per GL_CODE with a net AMOUNTS balance.

            Two supported formats:
              • Label-based  – some rows have DATE == 'Opening Balance' / 'Current Balance'.
                               Keep only those rows (already pre-summarised by the client).
              • Timestamp-based – every row is a transaction (real date).
                               Aggregate AMOUNTS by GL_CODE to get the net balance.

            In both cases we then keep only rows whose ACCOUNT_TYPE contains 'asset'.
            """
            result = df.copy()

            # --- clean AMOUNTS to numeric first (handles commas, $, parentheses) ---
            # result['AMOUNTS'] = (
            #     result['AMOUNTS']
            #     .astype(str)
            #     .str.strip()
            #     .str.replace(r'^\s*\(\s*(.*?)\s*\)\s*$', r'-\1', regex=True)
            #     .str.replace(',', '', regex=False)
            #     .str.replace('$', '', regex=False)
            #     .str.replace('₹', '', regex=False)
            # )
            # result['AMOUNTS'] = pd.to_numeric(result['AMOUNTS'], errors='coerce').fillna(0)
            result['AMOUNTS'] = clean_amount(result['AMOUNTS'])

            # --- DATE format detection ---
            if 'DATE' in result.columns:
                label_mask = result['DATE'].astype(str).str.contains(
                    'Opening Balance|Current Balance|Beginning Balance', case=False, na=False
                )
                if label_mask.any():
                    # Label-based GL — use labelled rows directly
                    result = result[label_mask]
                    print(f"GL DATE filter (label mode): {len(result)} rows retained.")
                else:
                    # Timestamp-based GL — aggregate to net balance per GL_CODE
                    print("GL: timestamp dates detected — aggregating to net balance per GL_CODE.")
                    agg_cols = {c: 'first' for c in result.columns if c not in ('GL_CODE', 'AMOUNTS')}
                    agg_cols['AMOUNTS'] = 'sum'
                    result = result.groupby('GL_CODE', as_index=False).agg(agg_cols)
                    result['DATE'] = 'Current Balance'   # synthetic label for downstream compat
                    print(f"GL aggregated: {len(result)} unique GL_CODE rows.")

            # --- ACCOUNT_TYPE filter (keep asset accounts; fall back to all if nothing matches) ---
            if 'ACCOUNT_TYPE' in result.columns:
                asset_rows = result[
                    result['ACCOUNT_TYPE'].astype(str).str.contains(
                        'fixed assets|assets|asset|fixed asset', case=False, na=False
                    )
                ]
                if not asset_rows.empty:
                    result = asset_rows
                    print(f"GL ACCOUNT_TYPE filter: {len(result)} asset rows retained.")
                else:
                    print("Warning: ACCOUNT_TYPE asset filter returned 0 rows — keeping all.")

            return result.reset_index(drop=True)

        gl_filtered = _prepare_gl(gl_df)
        gl_filtered_path = os.path.join(card_folder, "gl_filtered.xlsx")
        gl_filtered.to_excel(gl_filtered_path, index=False)
        print("Initial gl_filtered saved.")

        gl_df = _prepare_gl(gl_df)

        # ---------------------------------------------------------
        # 5. GENERATE PDF→GL MAPPING & CALCULATE VARIANCE
        # Note: GL mapping keeps using generate_pdf_to_gl_mapping_with_gemini
        # because it maps to GL account descriptions, not listing categories.
        # ---------------------------------------------------------
        pdf_descriptions = audit_df["Description"].dropna().unique().tolist()
        gl_descriptions = gl_df["ACCOUNT_DESCRIPTION"].dropna().unique().tolist()
        mapping = generate_pdf_to_gl_mapping_with_gemini(pdf_descriptions, gl_descriptions)

        client_folder = os.path.join(UPLOAD_FOLDER, client_id)
        os.makedirs(client_folder, exist_ok=True)
        with open(os.path.join(client_folder, "pdf_to_gl_mapping.json"), "w") as f:
            json.dump(mapping, f, indent=2)

        try:
            variance_result = calculate_variance(gl_df=gl_df, pdf_df=audit_df, mapping=mapping)

            if "error" in variance_result:
                return jsonify({"error": variance_result["error"]}), 500

            variance_df = pd.DataFrame(variance_result.get("variances", []))
            variance_df.to_csv(os.path.join(card_folder, "variance_debug.csv"), index=False)

            if "Additions" not in variance_df.columns:
                variance_df["Additions"] = 0

            variance_df = variance_df.fillna("")

            def update_additions(row):
                desc = str(row.get("Description", "")).strip()
                py_begin = row.get("PY_Report Beginning", None)

                # Derive section from sign of PY_Report Beginning:
                # positive (or zero) → capital assets; negative → accumulated depreciation
                try:
                    py_val = float(py_begin) if py_begin not in (None, "", "nan") else None
                except (ValueError, TypeError):
                    py_val = None

                is_accum_dep = (py_val is not None and py_val < 0)

                if not is_accum_dep:
                    # Capital assets section — apply new-asset cost additions
                    if desc in calculated_additions:
                        try:
                            return float(calculated_additions[desc])
                        except:
                            return row.get("Additions", 0)
                else:
                    # Accumulated depreciation section — apply depreciation expense
                    if desc in calculated_depreciation:
                        try:
                            return float(calculated_depreciation[desc])
                        except:
                            return row.get("Additions", 0)
                return row.get("Additions", 0)

            variance_df["Additions"] = variance_df.apply(update_additions, axis=1)

            def split_gl_codes(cell):
                if pd.isna(cell):
                    return []
                s = str(cell).strip()
                if s in ['', '—', 'nan']:
                    return []
                return [p.strip() for p in s.split(',') if p.strip()]

            gl_filtered_path = os.path.join(card_folder, "gl_filtered.xlsx")
            gl_filtered = pd.read_excel(gl_filtered_path)

            all_codes = set()
            for cell in variance_df['GL_CODE']:
                all_codes.update(split_gl_codes(cell))

            gl_codes_var = sorted(all_codes, key=lambda x: int(x) if x.isdigit() else x)
            existing_codes = set(gl_filtered['GL_CODE'].astype(str).unique())
            missing_codes = list(set(gl_codes_var) - existing_codes)
            print("Missing codes:", missing_codes)

            if missing_codes:
                gl_original = pd.read_excel(os.path.join(card_folder, "GL_2.xlsx"))
                gl_missing_rows = gl_original[
                    gl_original['GL_CODE'].astype(str).isin(missing_codes)
                ].copy()
                gl_filtered_updated = pd.concat([gl_filtered, gl_missing_rows], ignore_index=True)
                gl_filtered_updated = gl_filtered_updated.drop_duplicates(subset=['GL_CODE'], keep='first')
                gl_filtered_updated.to_excel(gl_filtered_path, index=False)
                print("Missing GL codes successfully appended to gl_filtered.xlsx")
            else:
                print("No missing GL codes to append.")

            tb_df['GL_CODE'] = tb_df['GL_CODE'].astype(str).str.strip()
            variance_df['GL_CODE'] = variance_df['GL_CODE'].astype(str).str.strip()

            if 'AMOUNTS' not in tb_df.columns:
                return jsonify({"error": "Column 'AMOUNTS' not found in TB file"}), 500

            # tb_df['AMOUNTS'] = (
            #     tb_df['AMOUNTS']
            #     .astype(str)
            #     .str.strip()
            #     .str.replace(r'^\s*\(\s*(.*?)\s*\)\s*$', r'-\1', regex=True)  # (1,234.56) → -1234.56
            #     .str.replace(',', '', regex=False)
            #     .str.replace('$', '', regex=False)
            #     .str.replace('₹', '', regex=False)
            #     .str.strip()
            # )
            # tb_df['AMOUNTS'] = pd.to_numeric(tb_df['AMOUNTS'], errors='coerce').fillna(0)
            tb_df['AMOUNTS'] = clean_amount(tb_df['AMOUNTS'])

            filtered_tb_list = []

            def get_tb_balance(gl_code_cell):
                if pd.isna(gl_code_cell):
                    return 0
                codes = [c.strip() for c in str(gl_code_cell).split(',') if c.strip()]
                filtered_tb = tb_df[tb_df['GL_CODE'].isin(codes)].copy()
                filtered_tb['Source_GL_CODE'] = str(gl_code_cell)
                filtered_tb_list.append(filtered_tb)
                return float(filtered_tb['AMOUNTS'].sum())

            # ---------------------------------------------------------
            # 6. CALCULATE BEGINNING AS PER LISTING
            # ---------------------------------------------------------
            calculated_beginning_listing = {}
            asset_listing_path = os.path.join(
                app.config['UPLOAD_FOLDER'], card_id, str(year), 'asset_listing.xlsx'
            )
            asset_listing_df = pd.read_excel(asset_listing_path)
            asset_listing_df = pd.read_excel(listing_path)
            asset_listing_df = asset_listing_df.replace([np.nan, np.inf, -np.inf], "")

            for col in ['COST', 'LIFE']:
                if col in asset_listing_df.columns:
                    asset_listing_df[col] = asset_listing_df[col].astype(str).apply(
                        lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
                    )
                    asset_listing_df[col] = pd.to_numeric(
                        asset_listing_df[col], errors='coerce'
                    ).fillna(0)

            asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(
                asset_listing_df['ACQUISITION_DATE'], errors='coerce'
            )

            if asset_listing_df.empty:
                return jsonify({
                    "success": False,
                    "error": "No rows with valid acquisition dates found."
                }), 400

            asset_listing_df['ACQUISITION_DATE'] = pd.to_datetime(
                asset_listing_df['ACQUISITION_DATE'], errors='coerce'
            )

            # asset_listing_df['COST'] = (
            #     asset_listing_df['COST']
            #     .astype(str)
            #     .str.replace(',', '', regex=False)
            #     .str.replace('$', '', regex=False)
            #     .str.replace('₹', '', regex=False)
            #     .str.strip()
            # )
            # asset_listing_df['COST'] = pd.to_numeric(
            #     asset_listing_df['COST'], errors='coerce'
            # ).fillna(0)
            asset_listing_df['COST'] = clean_amount(asset_listing_df['COST'])

            # -------------------------------------------------
            # MAPPING 2: Audit descriptions → listing categories for Beginning balance
            # Replaces generate_pdf_to_listing_mapping_with_gemini().
            # Uses the same per-card ChromaDB path; force_rebuild=True inside
            # _build_rag_mapping ensures it reflects the current category set.
            # -------------------------------------------------
            listing_categories_for_beginning = (
                asset_listing_df["Category"].dropna().unique().tolist()
            )
            logger.info("Building RAG mapping (beginning balance)...")
            listing_mapping = _build_rag_mapping(
                audit_descriptions=pdf_descriptions,
                listing_categories=listing_categories_for_beginning,
                chroma_path=chroma_path,
            )
            print(f"RAG listing_mapping (beginning): {json.dumps(listing_mapping, indent=2)}")
            with open(os.path.join(client_folder, "pdf_to_listing_mapping.json"), "w") as f:
                json.dump(listing_mapping, f, indent=2)

            print("Categories found in Excel:", asset_listing_df['Category'].unique().tolist())
            print("Categories searched in listing_mapping:", listing_mapping)

            excel_categories = set(asset_listing_df['Category'].unique())

            for audit_cat, listing_cats_list in listing_mapping.items():
                valid_categories = [c for c in listing_cats_list if c in excel_categories]
                print(f"\nAudit Category: {audit_cat}")
                print("Valid categories used:", valid_categories)

                cat_mask = asset_listing_df['Category'].isin(valid_categories)
                date_mask_old = asset_listing_df['ACQUISITION_DATE'] < pd.to_datetime(start_date)
                relevant_assets_beginning = asset_listing_df[cat_mask & date_mask_old]
                print(relevant_assets_beginning[['Category', 'ACQUISITION_DATE', 'COST']])

                calculated_beginning_listing[audit_cat] = relevant_assets_beginning['COST'].sum()

            print("\n--- Beginning As Per Listing (Old Assets Cost) ---")
            print(json.dumps(calculated_beginning_listing, indent=4, default=str))

            def update_beginning_as_per_listing(row):
                desc = str(row.get("Description", "")).strip()
                if desc in calculated_beginning_listing:
                    try:
                        return float(calculated_beginning_listing[desc])
                    except:
                        return 0.0
                return 0.0

            variance_df["Beginning as per Listing"] = variance_df.apply(
                update_beginning_as_per_listing, axis=1
            )

            variance_df['PY_Report Beginning'] = pd.to_numeric(
                variance_df['PY_Report Beginning'].astype(str).str.replace(',', ''),
                errors='coerce'
            )
            variance_df['Beginning as per Listing'] = pd.to_numeric(
                variance_df['Beginning as per Listing'].astype(str).str.replace(',', ''),
                errors='coerce'
            )

            variance_df['Variance(PY v.s. Listing)'] = (
                variance_df['PY_Report Beginning'] - variance_df['Beginning as per Listing']
            )

            cols = variance_df.columns.tolist()
            cols.insert(
                cols.index('Beginning as per GL') + 1,
                cols.pop(cols.index('Beginning as per Listing'))
            )
            cols.insert(
                cols.index('Variance(PY v.s. GL)') + 1,
                cols.pop(cols.index('Variance(PY v.s. Listing)'))
            )
            variance_df = variance_df[cols]

            variance_df.to_excel(os.path.join(card_folder, "variance.xlsx"), index=False)

        except Exception as e:
            logger.error(f"Error calculating variance: {str(e)}")
            return jsonify({"error": f"Error calculating variance: {str(e)}"}), 500

        # -------------------------------------------------
        # 7. CAPITAL ASSET DELETIONS — handles missing OR empty disposed file
        # -------------------------------------------------
        disposed_path = os.path.join(card_folder, 'disposed_assets.xlsx')
        variance_path = os.path.join(card_folder, "variance.xlsx")

        if os.path.exists(variance_path):
            variance_df = pd.read_excel(variance_path)
        else:
            variance_df = pd.DataFrame()

        if "Deletions" not in variance_df.columns:
            variance_df["Deletions"] = 0
        else:
            variance_df["Deletions"] = variance_df["Deletions"].fillna(0)

        # Load disposed_df safely — treat missing OR empty file the same way
        disposed_df = pd.DataFrame()
        if os.path.exists(disposed_path):
            try:
                disposed_df = pd.read_excel(disposed_path)
            except Exception as e:
                print(f"Could not read disposed_assets.xlsx: {e}. Treating as empty.")
                disposed_df = pd.DataFrame()

        if disposed_df.empty:
            print("disposed_assets.xlsx not found or empty. Setting all deletions to 0.")

            # Accumulated depreciation rows have negative PY_Report Beginning
            dep_mask = pd.to_numeric(variance_df["PY_Report Beginning"], errors="coerce").fillna(0) < 0
            variance_df.loc[dep_mask, "Additions"] = variance_df.loc[dep_mask, "Additions"].abs() * -1

            variance_df["Ending_Balance"] = (
                variance_df['PY_Report Beginning'] +
                variance_df['Additions'] +
                variance_df['Deletions']
            )
            variance_df["Ending_Balance as per TB"] = variance_df["GL_CODE"].apply(get_tb_balance)
            variance_df['Ending_Variance'] = (
                variance_df["Ending_Balance"] - variance_df["Ending_Balance as per TB"]
            )
            if "Section" in variance_df.columns:
                variance_df = variance_df.drop(["Section"], axis=1)
            variance_df.to_excel(variance_path, index=False)
            print("Successfully saved variance.xlsx with deletions set to 0")

            # if filtered_tb_list:
            #     pd.concat(filtered_tb_list, ignore_index=True).to_excel(
            #         os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
            #     )
            # else:
            #     pd.DataFrame().to_excel(
            #         os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
            #     )

            if filtered_tb_list:
                filtered_tb_combined = pd.concat(filtered_tb_list, ignore_index=True)
                filtered_tb_combined = filtered_tb_combined.drop_duplicates(subset=['GL_CODE'], keep='first')
                filtered_tb_combined.to_excel(
                    os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
                )
            else:
                pd.DataFrame().to_excel(
                    os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
                )

        else:
            print("Disposed assets found. Processing deletions...")

            for col in ['COST', 'LIFE']:
                if col in disposed_df.columns:
                    disposed_df[col] = disposed_df[col].astype(str).apply(
                        lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
                    )
                    disposed_df[col] = pd.to_numeric(disposed_df[col], errors='coerce').fillna(0)

            date_col = 'DISPOSAL_DATE' if 'DISPOSAL_DATE' in disposed_df.columns else 'ACQUISITION_DATE'
            disposed_df[date_col] = pd.to_datetime(disposed_df[date_col], errors='coerce')

            def is_valid_date_disp(val):
                if pd.isna(val):
                    return False
                s = str(val).strip().lower()
                invalid_texts = {
                    "on going", "ongoing", "n/a", "na", "tbd", "in progress",
                    "", "none", "unknown", "in-progress", "continuous", "tba"
                }
                if s in invalid_texts:
                    return False
                try:
                    pd.to_datetime(s, errors='raise')
                    return True
                except:
                    return False

            valid_mask_disp = disposed_df[date_col].apply(is_valid_date_disp)
            disposed_calc_df = disposed_df[valid_mask_disp].copy()

            disposed_calc_df['COST'] = (
                disposed_calc_df['COST'].astype(str)
                .str.replace(',', '', regex=False)
                .str.replace('$', '', regex=False)
                .str.replace('₹', '', regex=False)
                .str.strip()
            )
            disposed_calc_df['COST'] = pd.to_numeric(
                disposed_calc_df['COST'], errors='coerce'
            ).fillna(0)

            # Deletions reuse the RAG mapping built in step 1 (audit → listing categories)
            # calculated_deletions = {}
            # for audit_cat, listing_cats_list in mapping.items():
            #     cat_mask = disposed_calc_df['Category'].astype(str).str.strip().isin(listing_cats_list)
            #     relevant_assets = disposed_calc_df[cat_mask]
            #     calculated_deletions[audit_cat] = relevant_assets['COST'].sum()
            calculated_deletions = {}
            for audit_cat, listing_cats_list in listing_mapping.items():  # ← use listing_mapping
                cat_mask = disposed_calc_df['Category'].astype(str).str.strip().isin(listing_cats_list)
                relevant_assets = disposed_calc_df[cat_mask]
                calculated_deletions[audit_cat] = relevant_assets['COST'].sum()

            def update_deletions(row):
                desc = str(row.get("Description", "")).strip()
                py_begin = row.get("PY_Report Beginning", None)

                # Positive PY_Report Beginning → capital assets section
                try:
                    py_val = float(py_begin) if py_begin not in (None, "", "nan") else None
                except (ValueError, TypeError):
                    py_val = None

                is_capital_asset = (py_val is not None and py_val >= 0)

                if is_capital_asset and desc in calculated_deletions:
                    return float(calculated_deletions[desc])
                return row.get("Deletions", 0)

            if not variance_df.empty:
                variance_df["Deletions"] = variance_df.apply(update_deletions, axis=1)

                # Capital assets deletions are negative (cost removed)
                cap_mask = pd.to_numeric(variance_df["PY_Report Beginning"], errors="coerce").fillna(0) >= 0
                variance_df.loc[cap_mask, "Deletions"] = variance_df.loc[cap_mask, "Deletions"].abs() * -1

                # Accumulated depreciation deletions are positive (dep removed), additions are negative
                dep_mask = pd.to_numeric(variance_df["PY_Report Beginning"], errors="coerce").fillna(0) < 0
                variance_df.loc[dep_mask, "Deletions"] = variance_df.loc[dep_mask, "Deletions"].abs()
                variance_df.loc[dep_mask, "Additions"] = variance_df.loc[dep_mask, "Additions"].abs() * -1

                variance_df["Ending_Balance"] = (
                    variance_df['PY_Report Beginning'] +
                    variance_df['Additions'] +
                    variance_df['Deletions']
                )
                variance_df["Ending_Balance as per TB"] = variance_df["GL_CODE"].apply(get_tb_balance)
                variance_df['Ending_Variance'] = (
                    variance_df["Ending_Balance"] - variance_df["Ending_Balance as per TB"]
                )
                if "Section" in variance_df.columns:
                    variance_df = variance_df.drop(["Section"], axis=1)
                variance_df.to_excel(variance_path, index=False)
                print("Successfully updated Deletions in variance.xlsx")

                # if filtered_tb_list:
                #     pd.concat(filtered_tb_list, ignore_index=True).to_excel(
                #         os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
                #     )
                # else:
                #     pd.DataFrame().to_excel(
                #         os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
                #     )

                if filtered_tb_list:
                    filtered_tb_combined = pd.concat(filtered_tb_list, ignore_index=True)
                    filtered_tb_combined = filtered_tb_combined.drop_duplicates(subset=['GL_CODE'], keep='first')
                    filtered_tb_combined.to_excel(
                        os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
                    )
                else:
                    pd.DataFrame().to_excel(
                        os.path.join(card_folder, "filtered_tb_used.xlsx"), index=False
                    )

        # -------------------------------------------------
        # 8. LOAD ALL DATAFRAMES AND BUILD FINAL OUTPUT
        # -------------------------------------------------
        card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
        print(f"Path for client card folder: {card_folder}")

        variance_df      = pd.read_excel(os.path.join(card_folder, "variance.xlsx"))
        gl_data_1        = pd.read_excel(os.path.join(card_folder, "gl_filtered.xlsx"))
        gl_data_2        = pd.read_excel(os.path.join(card_folder, "GL_2.xlsx"))
        filtered_tb_data = pd.read_excel(os.path.join(card_folder, "filtered_tb_used.xlsx"))
        tb_data          = pd.read_excel(os.path.join(card_folder, "TB_3.xlsx"))

        ca_addition_path = os.path.join(card_folder, "ca_add_within_12m.csv")
        pdf_table_path   = os.path.join(card_folder, "pdf_table.xlsx")
        listing_path     = os.path.join(card_folder, "asset_listing.xlsx")

        ca_addition_df = pd.read_csv(ca_addition_path) if os.path.exists(ca_addition_path) else None
        ca_deletion_df = pd.read_excel(disposed_path)  if os.path.exists(disposed_path)   else None
        pdf_table_df   = pd.read_excel(pdf_table_path) if os.path.exists(pdf_table_path)  else None
        listing_df     = pd.read_excel(listing_path)   if os.path.exists(listing_path)    else None

        if pdf_table_df is not None:
            pdf_table_df = pdf_table_df.fillna("")

        client_name = "Client_" + card_id
        print(f"Client name: {client_name}")

        meta_path = os.path.join(card_folder, 'meta.json')
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta_data = json.load(f)
            client_value = meta_data.get('client_name')
            fiscal_date  = meta_data.get('fiscal_end_date')
            fiscal_date  = pd.to_datetime(fiscal_date, format="%m-%d-%Y")

        mask = (
            variance_df['Description']
            .fillna('')
            .str.replace(r'\s+', ' ', regex=True)
            .str.contains(r'nan', case=False, regex=True)
        )
        variance_df = variance_df[~mask]

        mask = (
            variance_df['Description']
            .fillna('')
            .str.replace(r'\s+', ' ', regex=True)
            .str.contains(r'Total capital assets, depreciated net', case=False, regex=True)
        )
        variance_df = variance_df[~mask]

        section_headers = [
            "── Capital assets, being depreciated ──",
            "── Less: accumulated depreciation ──"
        ]

        rows_to_insert = []
        for header in section_headers:
            idx_list = variance_df.index[
                variance_df['Description'].fillna('').str.contains(header, regex=False)
            ].tolist()
            rows_to_insert.extend(idx_list)

        rows_to_insert = sorted(rows_to_insert, reverse=True)
        for idx in rows_to_insert:
            empty_row = pd.DataFrame({col: [None] for col in variance_df.columns})
            variance_df = pd.concat(
                [variance_df.iloc[:idx], empty_row, variance_df.iloc[idx:]]
            ).reset_index(drop=True)

        addition_analysis, matched_gl_lines = ca_addition_analysis(
            listing_df, tb_data, gl_data_2, fiscal_date
        )

        logger.info(f"The data for the addition_analysis is: \n{addition_analysis.head(5)}")
        logger.info(f"The data for the matched_gl_lines is: \n{matched_gl_lines.head(5)}")

        logger.info("Calling the materiality calculation")
        materiality_result = perform_materiality_calculation(filtered_tb_data)

        meta_path = os.path.join(card_folder, "meta.json")
        if os.path.exists(meta_path):
            with open(meta_path, "r") as f:
                existing_meta = json.load(f)
        else:
            existing_meta = {}

        existing_meta.update({
            "PM":  materiality_result["planning_materiality"],
            "TM":  materiality_result["tolerable_misstatement"],
            "ISI": materiality_result["individual_significance"],
            "TL":  materiality_result["trivial_level"]
        })

        with open(meta_path, "w") as f:
            json.dump(existing_meta, f, indent=4)

        excel_buffer = generate_excel_output_capital_assets(
            variance_df,
            gl_data_1,
            filtered_tb_data,
            card_id, year,
            ca_addition_df=ca_addition_df,
            ca_deletion_df=ca_deletion_df,
            pdf_table_df=pdf_table_df,
            client_name=client_name,
            addition_analysis=addition_analysis,
            matched_gl_lines=matched_gl_lines,
            fiscal_end_date=fiscal_date,
            materiality=materiality_result,
        )

        excel_buffer.seek(0)
        result_path = os.path.join(card_folder, 'results')
        os.makedirs(result_path, exist_ok=True)
        with open(os.path.join(result_path, f'{client_value}.xlsx'), 'wb') as debug_f:
            debug_f.write(excel_buffer.read())

        excel_buffer.seek(0)
        return jsonify({'success': True, 'message': 'Final report generated successfully'})

    except Exception as e:
        logger.error(f"Failed to generate final report: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Failed to generate final report: {str(e)}'}), 500

# @app.route('/save_gl_data/<card_id>/<year>', methods=['POST'])
# def save_gl_data_route(card_id, year):
#     try:
#         card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
#         data = request.get_json()

#         # Tabulator sends data wrapped in a dict, usually { "data": [...] }
#         rows = data.get('data', [])

#         if not rows:
#             return jsonify({"error": "No data received"}), 400

#         output_path = os.path.join(card_folder, "GL_2.xlsx")

#         # If process_gl_manual already saved the full GL file, don't overwrite it
#         # with the truncated Tabulator preview (which only shows 50 rows).
#         # Only write when the incoming data is larger than what's on disk.
#         if os.path.exists(output_path):
#             existing_rows = len(pd.read_excel(output_path))
#             if existing_rows > len(rows):
#                 logger.info(
#                     f"save_gl_data: existing GL_2.xlsx has {existing_rows} rows, "
#                     f"incoming has {len(rows)} — keeping full file on disk."
#                 )
#                 return jsonify({"success": True, "message": "GL data already saved (full dataset preserved)"})

#         df = pd.DataFrame(rows)
#         df.to_excel(output_path, index=False)

#         return jsonify({"success": True, "message": "GL Data saved successfully"})
#     except Exception as e:
#         logger.error(f"Error saving GL data: {e}")
#         return jsonify({"error": str(e)}), 500

def clean_amount(col: pd.Series) -> pd.Series:
    col = col.astype(str).str.strip()

    # Detect CR → negative
    is_cr = col.str.contains(r'\bCR\b', case=False, na=False)

    # Remove unwanted characters
    col = (
        col
        .str.replace(r'\((.*?)\)', r'-\1', regex=True)   # (100) → -100
        .str.replace(',', '', regex=False)
        .str.replace(r'[^\d\.\-]', '', regex=True)       # remove $, ₹, CR, DR
        .str.strip()
        .replace('', None)
    )

    col = pd.to_numeric(col, errors='coerce')

    # Apply CR sign
    col.loc[is_cr] = -col.loc[is_cr].abs()

    return col

@app.route('/save_tb_data/<card_id>/<year>', methods=['POST'])
def save_tb_data_route(card_id, year):
    try:
        card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
        data = request.get_json()

        rows = data.get('data', [])

        if not rows:
            return jsonify({"error": "No data received"}), 400

        df = pd.DataFrame(rows)

        # Clean AMOUNTS: handle parentheses notation (1,234.56) → -1234.56
        if 'AMOUNTS' in df.columns:
            # df['AMOUNTS'] = (
            #     df['AMOUNTS']
            #     .astype(str)
            #     .str.strip()
            #     .str.replace(r'^\s*\(\s*(.*?)\s*\)\s*$', r'-\1', regex=True)  # (1,234.56) → -1234.56
            #     .str.replace(',', '', regex=False)
            #     .str.replace('$', '', regex=False)
            #     .str.replace('₹', '', regex=False)
            # )
            # df['AMOUNTS'] = pd.to_numeric(df['AMOUNTS'], errors='coerce').fillna(0)
            df['AMOUNTS'] = clean_amount(df['AMOUNTS'])

        output_path = os.path.join(card_folder, "TB_3.xlsx")
        df.to_excel(output_path, index=False)

        return jsonify({"success": True, "message": "TB Data saved successfully"})
    except Exception as e:
        logger.error(f"Error saving TB data: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/pdf_table/<card_id>/<year>', methods=['GET'])
def get_pdf_table(card_id, year):
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    csv_path = os.path.join(card_folder, "pdf_table.xlsx")
    if not os.path.exists(csv_path):
        return jsonify({"error": "Capital Asset Note not found in the Audit Report."}), 404
        # return jsonify({"error": "pdf_table.xlsx not found"}), 404

    try:
        df = pd.read_excel(csv_path)
        df = df.fillna("")
        # Send back first 50 rows (adjust as needed)
        print(f"df columns: {df.columns.tolist()}")
        print(f"df head: {df.head()}")
        print({"columns": df.columns.tolist(), "rows": df.head(5).to_dict(orient="records")})
        return jsonify({
            "columns": df.columns.tolist(),
            "rows": df.head(5).to_dict(orient="records")
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/files/<card_id>/<year>', methods=['GET'])
def list_files(card_id, year):
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    if not os.path.exists(card_folder):
        return jsonify({'files': []})
    files = [f for f in os.listdir(card_folder) if f.endswith('.pkl') or f.endswith('.pdf')]
    return jsonify({'files': files})


@app.route('/uploaded_data/<card_id>/<filename>')
def get_uploaded_file(card_id, filename):
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id))
    return send_from_directory(card_folder, filename)


@app.route('/preview/<card_id>/<year>', methods=['GET'])
def preview_dataframes(card_id, year):
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    previews = []
    slot_names = [
        (1, 'Audit_PDF_1.pdf', 'pdf'),
        (2, 'GL_2.pkl', 'dataframe'),
        (3, 'TB_3.pkl', 'dataframe'),
        (4, 'CA_Addition_4.pkl', 'dataframe'),
        (5, 'CA_Deletion_5.pkl', 'dataframe')
    ]
    for idx, fname, ftype in slot_names:
        file_path = os.path.join(card_folder, fname)
        if os.path.exists(file_path):
            if ftype == 'pdf':
                meta_path = os.path.join(card_folder, f'{fname}.meta.json')
                original_name = ''
                if os.path.exists(meta_path):
                    with open(meta_path, 'r', encoding='utf-8') as meta_f:
                        meta = json.load(meta_f)
                        original_name = meta.get('original', '')
                previews.append({'name': fname, 'text': f'Successfully uploaded: {original_name}'})
            else:
                try:
                    df = pd.read_pickle(file_path)
                    html = df.head(5).to_html(index=False)
                    previews.append({'name': fname, 'html': html})
                except Exception as e:
                    previews.append({'name': fname, 'html': f'<div style="color:red">Error loading {fname}: {str(e)}</div>'})
        else:
            previews.append({'name': fname, 'html': '' if ftype == 'dataframe' else '', 'text': '' if ftype == 'pdf' else ''})
    return jsonify({'previews': previews})


@app.route('/meta/<card_id>/<year>', methods=['GET'])
def get_meta(card_id, year):
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    meta_path = os.path.join(card_folder, 'meta.json')
    if not os.path.exists(meta_path):
        return jsonify({}), 404
    try:
        with open(meta_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return jsonify(data)
    except Exception as e:
        logger.error(f"Failed to read metadata: {str(e)}")
        return jsonify({'error': str(e)}), 500


@app.route('/meta/<card_id>/<year>', methods=['POST'])
def save_meta(card_id, year):
    meta_client_name = request.form.get('meta_client_name')
    meta_fiscal_end_date = request.form.get('meta_fiscal_end_date')
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    if not os.path.exists(card_folder):
        os.makedirs(card_folder)
    meta_path = os.path.join(card_folder, 'meta.json')
    meta_data = {'client_name': meta_client_name, 'fiscal_end_date': meta_fiscal_end_date}
    try:
        with open(meta_path, 'w', encoding='utf-8') as f:
            json.dump(meta_data, f)
        return jsonify({'success': True})
    except Exception as e:
        logger.error(f"Failed to save metadata: {str(e)}")
        return jsonify({'error': f'Failed to save metadata: {str(e)}'}), 500


@app.route('/result_files/<card_id>/<year>', methods=['GET'])
def list_result_files(card_id, year):
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year), 'result')
    if not os.path.exists(card_folder):
        return jsonify({'files': []})
    files = [f for f in os.listdir(card_folder) if f.endswith('.xlsx')]
    return jsonify({'files': files})


@app.route('/result_excel/<card_id>/<year>/<name>')
def get_result_excel(card_id, year, name):
    result_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year), 'result')
    xlsx_path = os.path.join(result_folder, name)
    if not os.path.exists(xlsx_path):
        return abort(404)
    return send_file(
        xlsx_path,
        as_attachment=True,
        download_name=name,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


@app.route('/cards', methods=['GET'])
def get_cards():
    return jsonify({'cards': load_cards()})


@app.route('/cards', methods=['POST'])
def add_card():
    data = request.get_json()
    if not data or 'id' not in data or 'name' not in data or 'date' not in data:
        return jsonify({'error': 'Missing card data'}), 400
    cards = load_cards()
    new_card = {'id': data['id'], 'name': data['name'], 'date': data['date']}
    if 'tenant' in data and data['tenant']:
        new_card['tenant'] = data['tenant']
    cards.append(new_card)
    save_cards(cards)
    return jsonify({'success': True})


@app.route('/delete_card/<card_id>', methods=['DELETE'])
def delete_card(card_id):
    cards = load_cards()
    cards = [card for card in cards if card['id'] != card_id]
    save_cards(cards)
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id))
    if os.path.exists(card_folder):
        import shutil
        shutil.rmtree(card_folder)
    return jsonify({'success': True})


@app.route('/delete_year/<card_id>/<year>', methods=['DELETE'])
def delete_year(card_id, year):
    cards = load_cards()
    updated = False
    for card in cards:
        if card['id'] == card_id and 'years' in card:
            if year in card['years']:
                card['years'].remove(year)
                updated = True
                break
    if updated:
        save_cards(cards)
        year_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
        import shutil
        if os.path.exists(year_folder):
            shutil.rmtree(year_folder)
        return jsonify({'success': True})
    return jsonify({'error': 'Card or year not found'}), 404

@app.route('/case6_ca_addition/<card_id>/<year>', methods=['GET'])
def case6_ca_addition(card_id, year):
    card_folder = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(card_id), str(year))
    file_path = os.path.join(card_folder, "CA_Addition_4.pkl")
    if not os.path.exists(file_path):
        return jsonify({'error': 'CA Addition file not found'}), 404

    try:
        df = pd.read_pickle(file_path)
        # Replace NaN with empty string for frontend
        df = df.fillna("")
        data = df.to_dict(orient="records")
        return jsonify({"rows": data})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/case_uploaded_data/<card_id>/<year>/<filename>')
def case_get_uploaded_file(card_id, year, filename):
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    print(f"from case_get_uploaded_file card_folder: {card_folder}, filename: {filename}")
    return send_from_directory(card_folder, filename)

def clean_record(record):
    import numpy as np
    """Convert numpy types to Python native types for JSON serialization"""
    clean = {}
    for k, v in record.items():
        if isinstance(v, (np.int64, np.int32)):
            clean[k] = int(v)
        elif isinstance(v, (np.float64, np.float32)):
            clean[k] = float(v)
        elif pd.isna(v):
            clean[k] = None
        else:
            clean[k] = v
    return clean

@app.route('/ca_addition_match/<card_id>/<year>', methods=['POST'])
def ca_addition_match(card_id, year):
    data = request.get_json()
    divisions = data.get("divisions", [])
    print(f"division: {divisions}")

    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    gl_file = os.path.join(card_folder, "GL_2.xlsx")

    if not os.path.exists(gl_file):
        return jsonify({"error": "GL_2.xlsx not found"}), 404

    AMOUNT_MATCH_TOLERANCE = 1.00

    try:
        df_gl = pd.read_excel(gl_file)

        if "AMOUNTS" not in df_gl.columns:
            return jsonify({"error": "GL file missing AMOUNTS column"}), 400

        # ?? Clean AMOUNTS
        df_gl["AMOUNTS"] = (
            df_gl["AMOUNTS"]
            .astype(str)
            .str.replace(r"[,$]", "", regex=True)
            .str.replace(r"\((.*)\)", r"-\1", regex=True)
        )
        df_gl["AMOUNTS"] = pd.to_numeric(df_gl["AMOUNTS"], errors="coerce")
        df_gl = df_gl.dropna(subset=["AMOUNTS"])

        results = []
        for div in divisions:  # ?? multiple divisions supported
            total = pd.to_numeric(div.get("total", 0), errors="coerce")
            if pd.isna(total):
                total = 0

            print(f"Processing division: {div.get('division')} with total: {total}")

            # ? Match rows
            matched_rows = df_gl.loc[
                (df_gl["AMOUNTS"].sub(total).abs() < AMOUNT_MATCH_TOLERANCE) |
                (df_gl["AMOUNTS"].sub(-total).abs() < AMOUNT_MATCH_TOLERANCE)
            ]

            # ? Keep required cols
            cols_to_keep = ["GL_CODE", "ACCOUNT_DESCRIPTION", "AMOUNTS"]
            available_cols = [c for c in cols_to_keep if c in matched_rows.columns]
            matched_rows = matched_rows[available_cols].reset_index(drop=True)

            matches = matched_rows.to_dict(orient="records")

            results.append({
                "section": div.get("section"),
                "division": div.get("division"),
                "total": total,
                "category": div.get("category"),
                "period": div.get("period"),
                "matches": matches
            })

        return jsonify({"results": results})

    except Exception as e:
        import traceback
        print("ERROR:", e)
        print(traceback.format_exc())
        return jsonify({"error": str(e), "results": []}), 500



@app.route('/ca_addition_save/<card_id>/<year>', methods=['POST'])
def ca_addition_save(card_id, year):
    data = request.get_json()
    selections = data.get("selections", [])

    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    gl_file = os.path.join(card_folder, "GL_2.xlsx")
    output_file = os.path.join(card_folder, "final_ca_addition.csv")

    if not os.path.exists(gl_file):
        return jsonify({"error": "GL_2.xlsx not found"}), 404

    try:
        df_gl = pd.read_excel(gl_file)

        # Normalize AMOUNTS column
        df_gl["AMOUNTS"] = (
            df_gl["AMOUNTS"].astype(str)
            .str.replace(r"[,$]", "", regex=True)
            .str.replace(r"\((.*)\)", r"-\1", regex=True)
        )
        df_gl["AMOUNTS"] = pd.to_numeric(df_gl["AMOUNTS"], errors="coerce")

        final_rows = []

        for sel in selections:
            gl_code = sel.get("GL_CODE")
            desc = sel.get("ACCOUNT_DESCRIPTION", "").strip()
            amt = pd.to_numeric(sel.get("AMOUNTS"), errors="coerce")

            # strict match on all 3
            matched = df_gl.loc[
                (df_gl["GL_CODE"] == gl_code) &
                (df_gl["ACCOUNT_DESCRIPTION"].astype(str).str.strip() == desc) &
                (df_gl["AMOUNTS"] == amt)
            ]

            if matched.empty:
                continue

            matched = matched.copy()
            matched["Division"] = sel.get("division")
            final_rows.append(matched)

        if not final_rows:
            return jsonify({"error": "No matching rows found in GL"}), 400

        final_df = pd.concat(final_rows, ignore_index=True)
        final_df.to_csv(output_file, index=False)

        return jsonify({
            "success": True,
            "file": "final_ca_addition.csv",
            "count": len(final_df)
        })
    except Exception as e:
        import traceback
        print("ERROR in ca_addition_save:", e)
        print(traceback.format_exc())
        return jsonify({"error": str(e), "success": False}), 500



@app.route('/status/<card_id>/<year>', methods=['GET'])
def get_status(card_id, year):
    card_folder = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(card_id), str(year))
    status = {
        "1": os.path.exists(os.path.join(card_folder, "pdf_table.xlsx")),
        "2": os.path.exists(os.path.join(card_folder, "GL_2.xlsx")),
        "3": os.path.exists(os.path.join(card_folder, "TB_3.xlsx")),
        "4": os.path.exists(os.path.join(card_folder, "variance.xlsx")),
    }
    return jsonify(status)

 
@app.route("/preview/gl/<card_id>/<year>")
def preview_gl(card_id, year):
    import pandas as pd
    import numpy as np
    import os

    file_path = f"uploaded_data/{card_id}/{year}/GL_2.xlsx"
    if not os.path.exists(file_path):
        return jsonify({"error": "File not found"}), 404

    df = pd.read_excel(file_path)

    # Replace NaN/NaT with None so JSON is valid
    df = df.replace({np.nan: None})

    preview = df.head(50).to_dict(orient="records")
    columns = list(df.columns)

    return jsonify({"columns": columns, "data": preview})


@app.route("/preview/<step>/<card_id>/<year>")
def preview_file(step, card_id, year):
    import pandas as pd
    import numpy as np
    import os

    step_map = {
        "pdf": "pdf_table.xlsx",
        "gl": "GL_2.xlsx",
        "tb": "TB_3.xlsx",
        "caadd": "CA_Addition_4.xlsx",
        "cadel": "CA_Deletion_4.xlsx",
    }

    if step not in step_map:
        return jsonify({"error": "Invalid step"}), 400

    file_path = f"uploaded_data/{card_id}/{year}/{step_map[step]}"
    if not os.path.exists(file_path):
        return jsonify({"error": "File not found"}), 404

    print(file_path)
    df = pd.read_excel(file_path)
    df = df.fillna("")

    preview = df.head(50).to_dict(orient="records")
    columns = list(df.columns)

    return jsonify({"columns": columns, "data": preview})


@app.route("/download/<card_id>/<year>")
def download(card_id, year):
    import os
    from flask import send_file, abort
    
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))

    # --- 1. Get client info and determine final filename ---
    meta_path = os.path.join(card_folder, 'meta.json')
    if not os.path.exists(meta_path):
        # The file cannot be downloaded if the metadata isn't present
        return abort(404, description="Metadata file not found.")

    try:
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta_data = json.load(f)
            client_value = meta_data.get('client_name', 'Client')
            fiscal_date_str = meta_data.get('fiscal_end_date', 'YYYY-MM-DD')
            print(f"Metadata loaded: client_name={client_value}, fiscal_end_date={fiscal_date_str}")
    except Exception:
        print(f"Error reading meta.json in {card_folder}")
        client_value = "Client"
        fiscal_date_str = "YYYY-MM-DD"
    
    # The file path to the *already saved* final Excel file
    # This file is created in the /upload/<card_id>/<year> route's final block
    result_folder = os.path.join(card_folder, 'results')
    print(f"Result folder: {result_folder}")
    file_path = os.path.join(result_folder, f'{client_value}.xlsx')
    print(f"Attempting to send file: {file_path}")

    # --- 2. Check if the file exists and send it ---
    if not os.path.exists(file_path):
        # If the file hasn't been generated yet, return 404
        return abort(404, description=f"Final Excel file '{client_value}.xlsx' not found in the processing folder. Please run the final upload step first.")
        
    # Create the user-friendly download filename
    filename = f"CapitalAssets_{client_value}_{fiscal_date_str}.xlsx"

    # Send the pre-existing file directly
    return send_file(
        file_path,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=filename
    )
@app.route("/preview/meta/<card_id>/<year>")
def preview_meta(card_id, year):
    import os, json
 
    file_path = f"uploaded_data/{card_id}/{year}/meta.json"
    if not os.path.exists(file_path):
        return jsonify({"exists": False}), 404
 
    with open(file_path, "r") as f:
        data = json.load(f)
 
    return jsonify({
        "exists": True,
        "client_name": data.get("client_name"),
        "fiscal_end_date": data.get("fiscal_end_date"),
        "plan_type": data.get("plan_type"),
        "gl_codes": data.get("gl_codes", []),
    })
 

# ---------------------------------------------
# Capital Asset Listing Template Fixings
# ---------------------------------------------





# Required standardized column names used downstream
STANDARD_FIELDS = {
    "Item": "ITEM",
    "Acquisition_Date": "ACQUISITION_DATE",
    "Life": "LIFE",
    "Cost": "COST",
    "Asset_Tag_Number": "ASSET_TAG_NUMBER",
    "Earlier_year": "BEGIN_ACCUMULATED",   # ← Match heuristic_cols
    "Later_year": "DEPRECIATION_CY",       # ← Already correct
    "ASSET_STATUS": "ASSET_STATUS"  # New field for asset status
}
# -------------------- UTIL: GEMINI CALL + SAFE JSON PARSE --------------------
def _call_gemini(prompt_text):
    """
    Simple wrapper to call Gemini model and try to return a parsed JSON object
    or a python object (dict/list) if possible. Returns the raw parsed object
    or the raw string if parsing fails.
    """
    resp = model1.generate_content([prompt_text])
    raw = getattr(resp, "text", "") or str(resp).strip()

    # Remove fenced code blocks if present
    if raw.startswith("```json"):
        raw = raw[7:-3].strip()
    # Replace Python None with JSON null, single quotes with double quotes for safer json.parse
    normalized = raw.replace("None", "null").replace("'", '"')
    
    # print(f"Gemini raw response: {raw}")
    print(f"Gemini normalized response: {normalized}")
    logger.info(f"Gemini normalized response: {normalized}")

    # Try JSON parse
    try:
        return json.loads(normalized)
    except Exception:
        # Try literal_eval on original (not-normalized) text as fallback
        try:
            return ast.literal_eval(raw)
        except Exception:
            # Return raw for caller to handle
            return raw

# -------------------- HEADER DETECTION --------------------
def detect_header_index_preview(rows_preview):
    """
    rows_preview: list of row arrays (strings/values)
    Return 0-based index (relative to the provided preview) that likely contains header names.
    If uncertain or parse fail - returns 0.
    """
    # Build readable preview string
    preview_lines = []
    for r in rows_preview:
        # represent each cell as string and separate with " | "
        preview_lines.append(" | ".join(["" if c is None else str(c) for c in r]))
    preview_text = "\n".join(preview_lines)

    prompt = f"""
    You are given {len(rows_preview)} rows from a spreadsheet (rows shown in top-to-bottom order).
    One of these rows is most likely the header row (column names). Here are the rows:

    {preview_text}

    Return ONLY a JSON object with the 0-based index of the header row in the provided list, like this:
    {{"Index": 3}}

    If you are not sure, return Index as 0. No other keys or text.
    """
    res = _call_gemini(prompt)
    if isinstance(res, dict) and "Index" in res:
        try:
            logger.info(f"Res: {res}")
            return int(res["Index"])
        except Exception:
            return 0
    # If string or parse fail, try to find an integer inside
    if isinstance(res, str):
        # attempt to find digits
        import re
        m = re.search(r'\b(\d+)\b', res)
        if m:
            logger.info(f"m: {m}")
            return int(m.group(1))
    return 0

def detect_column_mapping(headers):
    """
    Given a list of header strings, ask Gemini to return mapping for required fields.
    Returns a dict like {'Item': <index or None>, 'Acquisition_Date': <index or None>, ...}
    """
    columns_preview = "\n".join([f"{i}: {h}" for i, h in enumerate(headers)])

    # prompt = f"""
    # You are an expert in interpreting financial fixed asset registers.

    # Here is a list of column headers (0-based index):
    # {columns_preview}

    # Your job is to identify which columns correspond to each of the following standardized fields.
    # Return ONLY a JSON object mapping each field name to its column index (integer) or null if not found.

    # **CRITICAL**
    # DO NOT get confused for the Item column.
    # - Item may be called 'Description', 'Asset Description', 'Asset Name'
    # - DO NOT treat Asset ID, Tag Number, or Code as Item

    # 🔍 **Critical disambiguation rules:**
    # - If both 'Accum Depr' columns exist:
    #     - Earlier year = Beginning_Accumulated_Depreciation
    #     - Later year = Current_Year_Accumulated_Depreciation
    # - Example:
    #     - 'Accum Depr 12/31/2023' → Earlier_year
    #     - 'Accum Depr 12/31/2024' → Later_year
    # - If only one 'Accum Depr' column exists → assume Earlier_year
    # - If 'Beg Dep' or similar name is present, then this will be treated for → assume Earlier_year

    # 🔍 **Asset_Status rules (IMPORTANT):**
    # - Asset_Status may be named:
    #     - 'Status'
    #     - 'Asset Status'
    #     - 'Disposed'
    #     - 'Active / Inactive'
    #     - 'Retired'
    #     - 'Sold'
    
    # - Asset_Tag_Number can be defined as-> Asset Tag, Asset Number, or similar words
    # - If a column represents the operational or disposal status of the asset,
    #   map it to Asset_Status.

    # {{
    #   "Item": <index|null>,
    #   "Acquisition_Date": <index|null>,
    #   "Life": <index|null>,
    #   "Cost": <index|null>,
    #   "Asset_Tag_Number": <index|null>,
    #   "Asset_Status": <index|null>,
    #   "Earlier_year": <index|null>,
    #   "Later_year": <index|null>
    # }}

    # ---
    # Respond strictly with a valid JSON object and no other text.
    # """

    prompt = f"""
    You are an expert in interpreting financial fixed asset registers.
    
    Headers list:
    {columns_preview}

    Map headers to these fields. Return ONLY a JSON object.

    ### 1. Item Disambiguation
    - Item = 'Description', 'Asset Name', 'Asset Description'.
    - NEVER use 'Asset ID', 'Tag #', 'Serial', or 'Code'.

    ### 2. Depreciation Logic (CRITICAL)
    We need to distinguish between 'Beginning Accum Depr' (Earlier_year) and 'Ending Accum Depr' (Later_year).
    
    - **Earlier_year (Beginning Balance):**
        - Priority 1: Any column with 'Beg', 'Beginning', 'Opening', 'Prior Year', 'Beg.', or similar words.
        - Priority 2: If two 'Accum Depr' columns exist, the one with the EARLIER date.
        - Priority 3: If only one 'Accum Depr' exists, map it here.
    
    - **Later_year (Ending Balance):**
        - Priority 1: Any column with 'End', 'Closing', 'Current Year Accum', 'CURR YTD', or similar words.
        - Priority 2: If two 'Accum Depr' columns exist, the one with the LATER date.
        - NOTE: Do NOT map 'Current Depreciation' or 'Depr Expense' or 'Acuumulated Depreciation' or 'Depreciation' here. That is an annual expense, not an accumulated balance.

    ### 3. Asset Identification
    - Asset_Tag_Number: 'Asset Tag', 'Tag #', 'Asset Number', 'Inventory ID'.
    - Asset_Status: 'Status', 'Disposed', 'Retired', 'Active/Inactive', 'Assets Status'.

    {{
      "Item": <int|null>,
      "Acquisition_Date": <int|null>,
      "Life": <int|null>,
      "Cost": <int|null>,
      "Asset_Tag_Number": <int|null>,
      "Asset_Status": <int|null>,
      "Earlier_year": <int|null>,
      "Later_year": <int|null>
    }}
    
    Respond strictly with a valid JSON object and no other text.
    """
    
    res = _call_gemini(prompt)

    expected_keys = [
        "Item",
        "Acquisition_Date",
        "Life",
        "Cost",
        "Asset_Tag_Number",
        "Asset_Status",
        "Earlier_year",
        "Later_year"
    ]

    if isinstance(res, dict):
        out = {}
        for k in expected_keys:
            v = res.get(k)
            if isinstance(v, str) and v.lower() == "null":
                v = None
            out[k] = v
        return out

    # Fallback parsing if Gemini returns raw JSON text
    try:
        parsed = json.loads(str(res))
        return {k: parsed.get(k) for k in expected_keys}
    except Exception:
        return {k: None for k in expected_keys}


# -------------------- ITEM TO CATEGORY (YOUR ORIGINAL LLM FUNCTION PRESERVED) --------------------

def item_to_category(df, batch_size=40):
    """
    Assigns categories to asset items using Gemini API in batches with JSON-cleaning and retry.
    """
    if 'Item' not in df.columns:
        logger.error("Error: 'Item' column not found in DataFrame.")
        return ['Uncategorized'] * len(df)

    items = df['Item'].tolist()
    total = len(items)
    logger.info(f"Total items: {total}")
    all_categories = []

    def _safe_json_parse(raw_text):
        """Remove bad control chars and try to parse JSON safely."""
        import re, ast
        text = re.sub(r'[\x00-\x1F\x7F]', '', raw_text)  # remove control chars
        text = text.replace("None", "null").replace("'", '"').strip()
        if text.startswith("```json"):
            text = text[7:-3].strip()
        try:
            return json.loads(text)
        except Exception:
            try:
                return ast.literal_eval(text)
            except Exception:
                return {}

    for i in range(0, total, batch_size):
        batch = items[i:i + batch_size]
        logger.info(f"Processing batch {i // batch_size + 1} with {len(batch)} items")

        prompt = f"""
        You are an expert Fixed Asset Accountant. Your task is to classify each asset item into one of the fixed categories below.

        ### Fixed Asset Categories
        - Computer and IT Equipment
        - Office Equipment
        - Furniture and Fixtures
        - Leasehold Improvements
        - Intangible Assets
        - Vehicles
        - Machinery
        - Building and Improvement
        - Mutual Help dwellings
        - Rental dwellings and other structures
        - Mutual Funds
        - Other

        ### Rules
            1. Use only one of the above categories. Do NOT invent new categories.
            2. Vehicles includes any transport (cars, trucks, vans, RVs, trailers, forklifts).
            3. Abbreviations like 'ST' means Street.
            4. The rental items will also come under the Building category.
            5. Output must be a single JSON object exactly like:

        ### Rules
            1. Use only one of the above categories. Do NOT invent new categories.
            2. Vehicles includes any transport (cars, trucks, vans, RVs, trailers, forklifts).
            3. Abbreviations like 'ST' means Street.
            4. **Mutual Help dwellings** includes: mutual help dwellings, low-rent housing units, residential homes,
               apartments, townhomes, duplexes, scattered site homes, single-family units, and any
               item that is a residential living structure or unit. This is its own category — do NOT
               place these in "Building and Improvement".
            5. **Building and Improvement** includes: office buildings, community centers, admin
               buildings, warehouses, maintenance facilities, non-residential commercial structures,
               and leasehold/building improvements that are NOT residential dwellings.
            6. Rental items that are residential in nature go under **Rental dwellings and other structures**. Non-residential
               rental properties go under **Building and Improvement**.
            7. Output must be a single JSON object exactly like:

            Respond ONLY with JSON:
        ```json{{"Category": ["category1", "category2", ...]}}```
            where the list length equals the number of input items.

        ### Asset List
        {json.dumps(batch)}
        """

        try:
            response = model.generate_content([prompt])
            raw_text = getattr(response, "text", "") or str(response)
            logger.info(f"Raw Text: {raw_text}")
            data = _safe_json_parse(raw_text)
            cats = data.get("Category", [])

            if len(cats) != len(batch):
                logger.info(f"Mismatch in batch {i // batch_size + 1}, retrying once...")
                response = model.generate_content([prompt])
                raw_text = getattr(response, "text", "") or str(response)
                data = _safe_json_parse(raw_text)
                cats = data.get("Category", [])

            if len(cats) != len(batch):
                logger.info(f"Batch {i // batch_size + 1} failed — using fallback.")
                cats = ['Uncategorized'] * len(batch)

            all_categories.extend(cats)

        except Exception as e:
            logger.error(f"Error in batch {i // batch_size + 1}: {e}")
            all_categories.extend(['Uncategorized'] * len(batch))

    if len(all_categories) != total:
        logger.info(f"Final mismatch: {len(all_categories)} vs {total}. Padding fallback.")
        all_categories.extend(['Uncategorized'] * (total - len(all_categories)))
    logger.info(f"All categories: \n{all_categories}")
    return all_categories

# ----------------------------------------------------------------------
# Upload Started
# ----------------------------------------------------------------------

# === Utility ===
def ensure_dir(path):
    os.makedirs(path, exist_ok=True)

# === Route: Upload Asset File ===
@app.route('/upload_asset/<client_id>', methods=['POST'])
def upload_asset(client_id):
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400


    file = request.files['file']
    print(f" The file name is: \n{file.filename}")
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    client_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id)
    assets_path = os.path.join(client_path, 'assets')
    ensure_dir(assets_path)

    file_path = os.path.join(assets_path, file.filename)
    file.save(file_path)

    return jsonify({'message': 'File uploaded successfully', 'path': file_path})

# === Route: Upload Asset File for year ===
@app.route('/upload_asset_year/<client_id>/<year>', methods=['POST'])
def upload_asset_year(client_id, year):
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400


    file = request.files['file']
    print(f" The file name is: \n{file.filename}")
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    client_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, year)
    assets_path = os.path.join(client_path, 'assets')
    ensure_dir(assets_path)

    file_path = os.path.join(assets_path, file.filename)
    file.save(file_path)

    return jsonify({'message': 'File uploaded successfully', 'path': file_path})
# ----------------------------------------------------------------------
# Upload Finished
# ----------------------------------------------------------------------



# ----------------------------------------------------------------------
# Process Started
# ----------------------------------------------------------------------

# ========================= DIRECTORY SETUP =========================
os.makedirs("./excel", exist_ok=True)   # for output Excel
os.makedirs("./images", exist_ok=True)  # for masked/debug images

EXCEL_OUTPUT = "./excel/Fixed_Assets_Master_Cleaned.xlsx"
SAVE_MASKED = True

cpu_count = os.cpu_count()
MAX_WORKERS = max(1, cpu_count - 2) 
print(f"Using {MAX_WORKERS} threads (detected {cpu_count} CPU cores)")

# ========================= HELPERS =========================
def correct_orientation(img):
    try:
        exif = img._getexif()
        if exif:
            ori = exif.get(0x0112)
            if ori == 3: img = img.rotate(180, expand=True)
            if ori == 6: img = img.rotate(270, expand=True)
            if ori == 8: img = img.rotate(90, expand=True)
    except: pass
    return img

def page_to_b64(page, page_num, save_path=None):
    pix = page.get_pixmap(matrix=fitz.Matrix(200/72, 200/72))
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    img = correct_orientation(img)
    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
    _, mask = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)
    inverted = cv2.bitwise_not(mask)
    result = Image.fromarray(inverted)
    # img_dir = "./images"
    if SAVE_MASKED:
        os.makedirs(save_path, exist_ok=True)
        result.save(os.path.join(save_path, f"masked_{page_num+1:03d}.png"))
        # result.save(f"{img_dir}/masked_{page_num+1:03d}.png")
    buf = io.BytesIO()
    result.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()

# ========================= PROMPT (CRITICAL) =========================
JSON_PROMPT = """You are extracting tabular data from a Fixed Asset Register PDF page.
Return ONLY a valid JSON array. No markdown, no code blocks, no explanations.

Rules:
- **CRITICAL AND STRICT** Do not create any special symbol in the text while extraction.
- Include total rows
- Multiple tables on page → multiple objects
- No table → return exactly: []
- Output must be valid JSON parseable by json.loads()
- Never wrap in ```json```

Required format As In Example:
[
  {
    "table": {
      "columns": ['<col1_name>', '<col2_name>',],
      "rows": [
        ["EQUIP CORP", "REFRIGERATOR- TRUE MODEL T-23", "", "96-H-003", "02101", "21001", "1/18/1996", "0.00", "0.00", "0", "119", "D", "EQUIP CORP", "SL", "DEPRCOR"],
        ...
      ]
    }
  }
]

Extract now from the image."""

# ========================= PROCESS PAGE =========================
def process_page(args) -> List[pd.DataFrame]:
    page_num, page, image_save_dir = args
    try:
        b64 = page_to_b64(page, page_num, save_path=image_save_dir)

        response = model1.generate_content([
            JSON_PROMPT,
            {"inline_data": {"mime_type": "image/png", "data": b64}},
        ], request_options={"timeout": 120})

        raw = response.text.strip()

        # Clean stray markdown if Gemini disobeys
        if raw.startswith("```"):
            raw = raw.split("```", 1)[-1].rsplit("```", 1)[0].strip()

        print(f"\n--- Page {page_num+1} JSON Response ---\n{raw[:500]}{'...' if len(raw)>500 else ''}\n")

        if not raw or raw == "[]" or "NO_TABLE" in raw.upper():
            print(f"   Page {page_num+1} → No table found")
            return []

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            print(f"   Page {page_num+1} → JSON ERROR: {e}")
            print(f"   Raw: {raw}")
            return []

        tables = []
        for item in data:
            if "table" not in item:
                continue
            tbl = item["table"]
            if "columns" not in tbl or "rows" not in tbl:
                continue

            df = pd.DataFrame(tbl["rows"], columns=tbl["columns"])
            df = df.fillna("")
            tables.append(df)
            print(f"   Page {page_num+1} → Table extracted: {len(df)} rows × {len(df.columns)} cols")

        print(f"   Page {page_num+1} → {len(tables)} table(s) total")
        return tables

    except Exception as e:
        print(f"   Page {page_num+1} → EXCEPTION: {e}")
        return []

@app.route('/process_pdfs/<client_id>', methods=['POST'])
def process_pdfs(client_id):
    client_dir = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'assets')
    pdf_files = [f for f in os.listdir(client_dir) if f.lower().endswith('.pdf')]
    output_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, "asset_listing.xlsx")
    # Create a subfolder for images inside the client's directory
    image_save_dir = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'processed_images')
    if not pdf_files:
        return jsonify({"error": "No PDF files found"}), 400
    all_dfs: List[pd.DataFrame] = []
    for f in pdf_files:
        start = time.time()
        doc = fitz.open(os.path.join(client_dir, f))
        print(f"Processing {len(doc)} pages from:\n{os.path.join(client_dir, f)}\n")

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = [executor.submit(process_page, (i, doc.load_page(i), image_save_dir)) for i in range(len(doc))]
            for f in as_completed(futures):
                tables = f.result()
                all_dfs.extend(tables)

        doc.close()
    final_df = pd.concat(all_dfs, ignore_index=True)
    final_df = final_df.fillna("")

    columns = detect_column_mapping(final_df.columns.tolist())

    # Rename columns to standardized names
    rename_map = {}
    for std_name, col_name in STANDARD_FIELDS.items():
        idx = columns.get(std_name)
        if idx is not None and 0 <= idx < len(final_df.columns):
            actual_col = final_df.columns[idx]
            rename_map[actual_col] = col_name

    final_df = final_df.rename(columns=rename_map)
    print(f"Renamed columns: {rename_map}")

    # Prepare for categorization: item_to_category expects column named 'Item'
    to_cat = final_df.copy()
    if 'ITEM' in to_cat.columns:
        to_cat = to_cat.rename(columns={'ITEM': 'Item'})
    print(f"To cat: \n{to_cat.columns}")

    # Call LLM to get categories (your original function)
    try:
        to_cat['Item'] = (
            to_cat['Item']
            .astype(str)
            .fillna("")
            .str.strip()
        )

        # Remove rows where Item is empty, None, nan, null, or looks like a total line
        to_cat = to_cat[
            ~to_cat['Item'].str.lower().isin(["none", "nan", "null", "na", "n/a", ""])
        ]
        to_cat = to_cat[
            ~to_cat['Item'].str.contains(r'\btotal\b', case=False, na=False)
        ]
        logger.info(f"Len of To_cat: {len(to_cat)}")
        logger.info(f"Len of to_cat[item]: {len(to_cat['Item'])}")
        categories = item_to_category(to_cat)
        # if categories and len(categories) == len(to_cat):
        #     merged['Category'] = categories
        if categories:
            to_cat['Category'] = categories + [''] * (len(to_cat) - len(categories))

        else:
            to_cat['Category'] = [''] * len(to_cat)
    except Exception as e:
        app.logger.exception("Category assignment failed")
        to_cat['Category'] = [''] * len(to_cat)

    # Reorder final columns to have Category first then key fields
    final_order = ['Category'] + [c for c in ['ITEM', 'ASSET_STATUS', 'ACQUISITION_DATE', 'COST', 'LIFE'] if c in to_cat.columns]
    final_order += [c for c in to_cat.columns if c not in final_order]
    to_cat = to_cat[final_order]

    # Extract disposed from the listings.
    disposed_df = pd.DataFrame()

    if 'ASSET_STATUS' in to_cat.columns:
        disposed_df = to_cat[
            to_cat['ASSET_STATUS']
            .astype(str)
            .str.contains('disposed', case=False, na=False)
        ].copy()

    # Save disposed assets if any found
    if not disposed_df.empty:
        disposed_path = os.path.join(
            app.config['UPLOAD_FOLDER'],
            client_id,
            'disposed_assets.xlsx'
        )
        disposed_df.to_excel(disposed_path, index=False, engine="openpyxl")
    else:
        disposed_path = None


    # Save as asset_listing.xlsx
    # output_path = os.path.join(client_dir, "asset_listing.xlsx")
    to_cat.to_excel(output_path, index=False)

    return jsonify({"success": True, "rows": len(to_cat)})


# In s.py, add the new function:

def excel_to_raw_pickle(file_path: str, output_path: str) -> List[List[Any]] | None:
    """
    Reads an Excel file, converts all sheets into one raw list-of-lists (preserving headers),
    saves the raw data list to a pickle file, and returns the raw data.
    """
    try:
        # Use pandas to read the entire file, getting all sheets
        xls = pd.ExcelFile(file_path)
        
        all_raw_rows = []
        for sheet_name in xls.sheet_names:
            # Read all rows (header=None)
            df = xls.parse(sheet_name, header=None)
            
            # Convert to list of lists (raw rows)
            raw_rows = df.astype(str).replace({'nan': ''}).values.tolist()
            all_raw_rows.extend(raw_rows)
            
        if not all_raw_rows:
            return None
        
        # Simple cleanup: remove all-empty columns and rows across the entire file
        # non_empty_cols = [i for i, col in enumerate(zip(*all_raw_rows)) if any(str(c).strip() for c in col)]
        # all_raw_rows = [[r[i] for i in non_empty_cols] for r in all_raw_rows]
        all_raw_rows = [r for r in all_raw_rows if any(str(c).strip() for c in r)]

        # Save the list-of-lists to a pickle file
        pd.to_pickle(all_raw_rows, output_path)

        return all_raw_rows
    except Exception as e:
        logger.error(f"Error converting Excel to Pickle: {e}")
        return None
    

# -------------------- GL HEADER DETECTION --------------------
def detect_gl_header_index_preview(rows_preview: List[List[Any]]) -> int:
    """
    rows_preview: list of row arrays (strings/values)
    Return 0-based index (relative to the provided preview) that likely contains header names.
    If uncertain or parse fail - returns 0.
    """
    # Build readable preview string
    preview_lines = []
    for r in rows_preview:
        # represent each cell as string and separate with " | "
        preview_lines.append(" | ".join(["" if c is None else str(c) for c in r]))
    preview_text = "\n".join(preview_lines)

    print(f"Raw gl Rows are: \n{preview_text}")

    prompt = f"""
    You are given {len(rows_preview)} rows from a General Ledger (GL) spreadsheet.
    One of these rows is most likely the header row (column names). Here are the rows:

    {preview_text}

    Return ONLY a JSON object with the 0-based index of the header row in the provided list, like this:
    {{"Index": 3}}

    If you are not sure, return Index as 0. No other keys or text.
    """
    res = _call_gemini(prompt)
    if isinstance(res, dict) and "Index" in res:
        try:
            print(f"Res: \n{res}")
            return int(res["Index"])
        except Exception:
            pass
    return 0

# -------------------- GL COLUMN MAPPING --------------------

GL_STANDARD_FIELDS = {
    "GL_CODE": ["GL_Code", "Account_Number"],
    "ACCOUNT_TYPE": ["Account_Type", "Type/Class", "Type", "Class"],
    "AMOUNTS": ["Amount", "Amounts", "Amount", "Net Amount", "Debit",],
    "DATE": ["Date", "Transaction_Date", "Effective_Date", "Doc. Date", "Doc Date", "Posted Date", "Post Date"],
    "ACCOUNT_DESCRIPTION": ["Account_Description", "GL_Title", "Description", "Title", "Description/Reference"]
}


def detect_gl_column_mapping(headers: List[str]) -> Dict[str, Any]:
    """
    Given a list of GL header strings, ask Gemini to return mapping for required fields.
    Returns a dict like {'GL_CODE': <index or None>, 'ACCOUNT_TYPE': <index or None>, ...}
    """
    columns_preview = "\n".join([f"{i}: {h}" for i, h in enumerate(headers)])
    required_fields_list = "\n".join([f'- "{k}" (e.g., {", ".join(v)})' for k, v in GL_STANDARD_FIELDS.items()])

    prompt = f"""
    You are an expert financial data processor. You need to identify which columns contain the required General Ledger (GL) fields.

    Here is a list of column headers (0-based index):
    {columns_preview}

    Your job is to identify which columns correspond to each of the following standardized fields.
    Return ONLY a JSON object mapping each standardized field name to its column index (integer) or null if not found.

    ### Required Fields
    {required_fields_list}

    {{
      "GL_CODE": <index|null>,
      "ACCOUNT_TYPE": <index|null>,
      "AMOUNTS": <index|null>,
      "DATE": <index|null>,
      "ACCOUNT_DESCRIPTION": <index|null>
    }}

    ---
    Respond strictly with a valid JSON object and no other text.
    """

    res = _call_gemini(prompt)
    if isinstance(res, dict):
        # Ensure all required keys are present, even if null
        return {k: res.get(k, None) for k in GL_STANDARD_FIELDS.keys()}
    
    # Fallback to empty map
    return {k: None for k in GL_STANDARD_FIELDS.keys()}

# -------------------- GL UPLOAD ROUTE --------------------

@app.route('/upload_gl_file/<card_id>/<year>', methods=['POST'])
def upload_gl_file(card_id, year):
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    # --- 1. Save the file (temporarily) ---
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    if not os.path.exists(card_folder):
        os.makedirs(card_folder)
        
    # Save as temp file to read
    gl_temp_xlsx_path = os.path.join(card_folder, "GL_raw_temp.xlsx")
    file.save(gl_temp_xlsx_path)
    
    # --- 2. Convert Excel to Pickle and read content ---
    # NEW STEP: Convert XLSX to Pickle for all further steps
    gl_pickle_path = os.path.join(card_folder, "GL_raw_data.pkl")
    raw_rows = excel_to_raw_pickle(gl_temp_xlsx_path, gl_pickle_path) # <-- Use new utility
    
    if not raw_rows:
        return jsonify({'error': 'Failed to process Excel file into raw data.'}), 400
        
    # Optional: Delete the temp XLSX file after conversion
    # os.remove(gl_temp_xlsx_path)

    # --- 3. Call LLM functions for header and column mapping ---
    
    # Only use first 30 rows for header detection for speed/accuracy
    preview_rows = raw_rows[:30] 
    # ... (Rest of the LLM detection logic remains the same, using raw_rows/preview_rows) ...
    
    header_abs_idx = detect_gl_header_index_preview(preview_rows)

    print(f"Detected GL header row index: {header_abs_idx}")
    
    # Determine which row is the header
    if header_abs_idx >= len(raw_rows):
        header_abs_idx = 0 
        
    # Extract headers based on the detected index
    headers = [str(c).strip() for c in raw_rows[header_abs_idx]]
    
    # Get column mapping from the actual headers
    column_mapping = detect_gl_column_mapping(headers)

    # --- 4. Return results to frontend ---
    return jsonify({
        "success": True,
        "raw_rows": raw_rows[:50], # Send only a preview to the frontend
        "headers": headers,
        "header_abs_index": header_abs_idx,
        "column_mapping": column_mapping,
        "standard_fields": list(GL_STANDARD_FIELDS.keys()), 
        "temp_file_path": gl_pickle_path # Path now points to the new .pkl file
    })


@app.route("/process_gl_manual/<card_id>/<year>", methods=["POST"])
def process_gl_manual(card_id, year):
    try:
        data = request.get_json()
        # raw_rows = data.get("raw_rows") # <-- REMOVE THIS LINE
        header_abs_idx = data.get("header_row_index")
        column_indices = data.get("column_indices")

        if header_abs_idx is None or not column_indices:
            return jsonify({"success": False, "error": "Missing user selections."}), 400

        # --- NEW STEP: LOAD RAW DATA FROM PICKLE ---
        card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
        gl_pickle_path = os.path.join(card_folder, "GL_raw_data.pkl")

        logger.info(f"Loading raw GL data from pickle: {gl_pickle_path}")
        
        if not os.path.exists(gl_pickle_path):
             return jsonify({"success": False, "error": "Raw GL data pickle not found. Please re-upload."}), 400

        try:
            # Load the full list-of-lists from the pickle file
            raw_rows = pd.read_pickle(gl_pickle_path) 
            logger.info(f"Loaded {len(raw_rows)} raw rows from pickle.")
        except Exception as e:
            logger.error(f"Error loading GL pickle: {e}")
            return jsonify({"success": False, "error": f"Failed to load raw GL data: {str(e)}."}), 400

        # --- 1. Recover header and data rows based on user's selection ---
        if header_abs_idx >= len(raw_rows):
            return jsonify({"success": False, "error": "Invalid header row index."}), 400

        header_row = raw_rows[header_abs_idx]
        logger.info(f"Using header row: {header_row}")
        data_rows = raw_rows[header_abs_idx + 1:]

        # 2. Build Renaming Map and Headers
        rename_map = {}
        # We need the original header values to build the DataFrame correctly
        
        # Ensure mapping only uses keys present in column_indices
        mapped_std_cols = list(column_indices.keys())
        
        # Create a list of all column names (Original + Renamed)
        final_headers = []
        
        # Determine the maximum width needed
        max_width = max(len(header_row), max(len(r) for r in data_rows) if data_rows else 0)
        
        # This map holds index -> standard name
        index_to_std_name = {v: k for k, v in column_indices.items()}
        
        # Normalize headers and create final column names
        for i in range(max_width):
            orig_header = str(header_row[i]).strip() if i < len(header_row) else f"Column {i}"
            
            if i in index_to_std_name:
                # Use the standard name for mapped columns
                final_headers.append(index_to_std_name[i])
            else:
                # Use the original header name for unmapped columns
                final_headers.append(orig_header)
        
        # 3. Create DataFrame
        normalized_data = []
        for r in data_rows:
            # Pad data rows to match max column count
            row_norm = [r[i] if i < len(r) else "" for i in range(max_width)]
            normalized_data.append(row_norm)
            
        df = pd.DataFrame(normalized_data, columns=final_headers)
        logger.info(f"Created DataFrame with columns: {df.columns.tolist()}")
        
        # Filter to keep unique columns and ensure mapped columns are present
        df = df.loc[:, ~df.columns.duplicated()]

        required_cols = list(column_indices.keys())
        
        if not all(col in df.columns for col in required_cols):
             return jsonify({
                "success": False, 
                "error": "The resulting DataFrame is missing one or more required columns after mapping."
            }), 400


        df['AMOUNTS'] = df['AMOUNTS'].str.replace(r'^\s*\((.*)\)\s*$', r'-\1', regex=True)

        # 3. Convert the cleaned column to numeric, coercing any remaining errors to NaN
        df['AMOUNTS'] = pd.to_numeric(df['AMOUNTS'], errors='coerce')
        logger.info(f"Converted 'AMOUNTS' column to numeric with coercion.")
        logger.info(f"'AMOUNTS' column stats: {df['AMOUNTS'].describe()}")
        logger.info(f"Sample 'AMOUNTS' values:\n{df['AMOUNTS'].head(10)}")

        df = df.fillna("")
        
        # 4. Save to Excel and Prepare Response
        card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
        excel_path = os.path.join(card_folder, "GL_2.xlsx")
        df.to_excel(excel_path, index=False)
        logger.info(f"Saved processed GL data to Excel: {excel_path}")
        
        # Convert to a list of dicts for the frontend Tabulator (max 50 rows)
        processed_data = df.head(50).to_dict(orient="records")

        return jsonify({
            "success": True,
            "processed_data": processed_data,
            "message": "GL Data processed and saved successfully."
        }), 200

    except Exception as e:
        import traceback
        logger.error(f"Error in GL manual processing: {e}")
        print(traceback.format_exc())
        return jsonify({"success": False, "error": str(e)}), 500


# === Route: Process Asset File for year ===
@app.route("/process_asset_year/<client_id>/<year>", methods=["POST"])
def process_data_year(client_id, year):
    """
    Expects payload: { "SheetName1": [[row0col0, row0col1,...], [row1...], ...], "Sheet2": [...] }
    Each sheet is a list-of-lists (XLSX sheet_to_json header=1 output).
    Behavior:
    - Treat checked sheets on frontend as 'ignore' (frontend filters send only sheets to process).
    - For each sheet, detect header row (from preview), build DataFrame, detect required columns via Gemini mapping,
      rename those columns to standard names, and keep sheets that include required columns.
    - Consolidate processed sheets (merge/concat), categorize items, save final.xlsx and return data for preview.
    """
    try:
        payload = request.get_json()
        if not payload:
            return jsonify({"error": "No data received."}), 400

        per_sheet_reports = []
        processed_dfs = []

        print(f"The data received from frontend is: \n{payload}")
        logger.info(f"The data received from frontend is: \n{payload}")

        for sheet_name, rows in payload.items():
            # Validate input format
            if not isinstance(rows, list) or len(rows) == 0:
                per_sheet_reports.append({
                    "sheet": sheet_name,
                    "status": "skipped",
                    "reason": "no rows"
                })
                continue

            # Use up to first 50 rows as preview
            preview_rows = rows[:50]
            header_idx_in_preview = detect_header_index_preview(preview_rows)
            # header absolute index in the full rows list (preview starts at 0)
            header_abs_idx = header_idx_in_preview
            if header_abs_idx >= len(rows):
                header_abs_idx = 0

            # Recover header row and data rows
            header_row = rows[header_abs_idx]
            data_rows = rows[header_abs_idx + 1 :]

            # Normalize rows to same length as header (pad missing)
            max_len = max(len(header_row), *(len(r) for r in data_rows) if data_rows else [0])
            normalized_header = [str(header_row[i]).strip() if i < len(header_row) else f"col_{i}" for i in range(max_len)]
            normalized_data = []
            for r in data_rows:
                row_norm = [r[i] if i < len(r) else "" for i in range(max_len)]
                normalized_data.append(row_norm)

            # Build DataFrame
            try:
                os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], client_id, "debugs"), exist_ok=True)
                df = pd.DataFrame(normalized_data, columns=normalized_header)
                
            except Exception as e:
                per_sheet_reports.append({
                    "sheet": sheet_name,
                    "status": "skipped",
                    "reason": f"dataframe construction failed: {e}"
                })
                continue

            # Clean header names
            df.columns = [str(c).strip() for c in df.columns]

            # Detect column mapping using headers
            mapping = detect_column_mapping(list(df.columns))

            # Build rename_map from returned mapping (mapping values can be int index or header string)
            rename_map = {}
            for key, std in STANDARD_FIELDS.items():
                mapped_val = mapping.get(key)
                if mapped_val is None:
                    continue
                # If an index (int-like)
                try:
                    idx = int(mapped_val)
                    if 0 <= idx < len(df.columns):
                        orig = df.columns[idx]
                        rename_map[orig] = std
                        continue
                except Exception:
                    pass
                # If a header string that matches existing header
                if isinstance(mapped_val, str):
                    cleaned = mapped_val.strip()
                    if cleaned in df.columns:
                        rename_map[cleaned] = std

            # Apply renaming
            if rename_map:
                df.rename(columns=rename_map, inplace=True)

            # Also attempt some heuristic matches if model failed for some fields:

            heuristics = {
                "ITEM": ["item", "description", "model activity", "asset", "name"],
                "ACQUISITION_DATE": ["acquisition date", "acq", "acquired", "date"],
                "COST": ["cost", "amount", "cost basis", "price", "value"],
                "LIFE": ["life", "useful life", "yrs", "years"],
                "BEGIN_ACCUMULATED": ["begin", "opening accumulated", "beginning accumulate", "opening balance"],
                "DEPRECIATION_CY": ["depreciation (cy)", "dep cy", "depr exp", "current year depreciation"],
                "ASSET_STATUS": ["status",
                    "asset status",
                    "assets status",
                    "active",
                    "inactive",
                    "disposed",
                    "retired",
                    "sold"
                ],
            }

            for std_name, patterns in heuristics.items():
                if std_name in df.columns:
                    continue
                for col in df.columns:
                    low = col.lower()
                    if any(p in low for p in patterns):
                        # don't overwrite if already mapped
                        if col not in rename_map:
                            df.rename(columns={col: std_name}, inplace=True)
                            break

            # Final normalization: uppercase our standard columns if present
            # df.columns = [c if c in ['ITEM', 'ACQUISITION_DATE', 'LIFE', 'COST'] else c for c in df.columns]
            standard_fields = [
                'ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE',
                'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS',
            ]
            df.columns = [c if c in standard_fields else c for c in df.columns]


            # If required columns are not present, skip sheet
            if not all(k in df.columns for k in ['ITEM', 'ACQUISITION_DATE', 'COST']):
                per_sheet_reports.append({
                    "sheet": sheet_name,
                    "status": "skipped",
                    "reason": f"required columns missing after mapping. mapped: {rename_map}"
                })
                continue

            # Convert some columns to consistent types and drop trailing empty rows where ITEM empty
            df['ITEM'] = df['ITEM'].astype(str).fillna("").str.strip()
            # drop rows where ITEM is empty or looks like a 'total' row
            df = df[~df['ITEM'].str.match(r'^\s*$')]
            df = df[~df['ITEM'].str.contains('total', case=False, na=False)]

            # Add sheet_name column for traceability (optional)
            df['_source_sheet'] = sheet_name

            

            processed_dfs.append(df)
            per_sheet_reports.append({
                "sheet": sheet_name,
                "status": "processed",
                "mapped_columns": rename_map,
                "rows": len(df)
            })

        # If no processed dfs found, return error with per-sheet info
        if not processed_dfs:
            return jsonify({"error": "No sheets with required columns found.", "sheets": per_sheet_reports}), 400

        # Merge/concat logic: prefer merging on ITEM + ACQUISITION_DATE + COST if possible
        merge_cols = ['ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE', 'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS']
        # merge_cols = base_merge_cols + (['LIFE'] if any('LIFE' in df.columns for df in processed_dfs) else [])

        def safe_merge(left, right):
            common = [c for c in merge_cols if c in left.columns and c in right.columns]
            if len(common) < 3:
                # insufficient keys in common -> concat
                return pd.concat([left, right], ignore_index=True, sort=False)
            try:
                return pd.merge(left, right, on=common, how='outer', suffixes=('', '_dup'))
            except Exception:
                return pd.concat([left, right], ignore_index=True, sort=False)

        merged = reduce(safe_merge, processed_dfs)

        output_debug_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, "debugs", f"debug.xlsx")
        merged.to_excel(output_debug_path, index=False)


        # Drop duplicated columns with suffix
        dup_cols = [c for c in merged.columns if c.endswith('_dup')]
        if dup_cols:
            merged.drop(columns=dup_cols, inplace=True)
        merged = merged.loc[:, ~merged.columns.duplicated()]

        # Keep only the required standard columns plus maybe others (but reorder)

        heuristic_cols = [
            'ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE',
            'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS'   # ← Both present
        ]

        cols_to_keep = [c for c in heuristic_cols if c in merged.columns]
        merged = merged[cols_to_keep].copy()


        # Prepare for categorization: item_to_category expects column named 'Item'
        to_cat = merged.copy()
        if 'ITEM' in to_cat.columns:
            to_cat = to_cat.rename(columns={'ITEM': 'Item'})
        print(f"To cat: \n{to_cat.columns}")

        # Call LLM to get categories (your original function)
        try:
            to_cat['Item'] = (
                to_cat['Item']
                .astype(str)
                .fillna("")
                .str.strip()
            )

            # Remove rows where Item is empty, None, nan, null, or looks like a total line
            to_cat = to_cat[
                ~to_cat['Item'].str.lower().isin(["none", "nan", "null", "na", "n/a", ""])
            ]
            to_cat = to_cat[
                ~to_cat['Item'].str.contains(r'\btotal\b', case=False, na=False)
            ]
            logger.info(f"Len of To_cat: {len(to_cat)}")
            logger.info(f"Len of to_cat[item]: {len(to_cat['Item'])}")
            categories = item_to_category(to_cat)
            # if categories and len(categories) == len(to_cat):
            #     merged['Category'] = categories
            if categories:
                to_cat['Category'] = categories + [''] * (len(to_cat) - len(categories))

            else:
                to_cat['Category'] = [''] * len(to_cat)
        except Exception as e:
            app.logger.exception("Category assignment failed")
            to_cat['Category'] = [''] * len(to_cat)

        # Reorder final columns to have Category first then key fields
        final_order = ['Category'] + [c for c in ['ITEM', 'ASSET_STATUS', 'ACQUISITION_DATE', 'COST', 'LIFE'] if c in to_cat.columns]
        final_order += [c for c in to_cat.columns if c not in final_order]
        to_cat = to_cat[final_order]

        # Extract disposed from the listings.
        disposed_df = pd.DataFrame()

        if 'ASSET_STATUS' in to_cat.columns:
            disposed_df = to_cat[
                to_cat['ASSET_STATUS']
                .astype(str)
                .str.contains('disposed', case=False, na=False)
            ].copy()

        # Save disposed assets if any found
        if not disposed_df.empty:
            disposed_path = os.path.join(
                app.config['UPLOAD_FOLDER'],
                client_id,
                'disposed_assets.xlsx'
            )
            disposed_df.to_excel(disposed_path, index=False, engine="openpyxl")
        else:
            disposed_path = None

        # Save output file
        out_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'asset_listing.xlsx')
        to_cat.to_excel(out_path, index=False, engine="openpyxl")

        # Build response: include consolidated data and per-sheet report
        out_records = to_cat.fillna("").astype(str).to_dict(orient="records")
        return jsonify({
            "data": [
                {"sheet": "Consolidated Data", "data": out_records}
            ],
            "sheets": per_sheet_reports,
            "output_file": out_path
        })

    except Exception as exc:
        app.logger.exception("Processing error")
        return jsonify({"error": str(exc)}), 500

@app.route("/process_asset/<client_id>", methods=["POST"])
def process_data(client_id):
    """
    Expects payload: { "SheetName1": [[row0col0, row0col1,...], [row1...], ...], "Sheet2": [...] }
    Each sheet is a list-of-lists (XLSX sheet_to_json header=1 output).
    Behavior:
    - Treat checked sheets on frontend as 'ignore' (frontend filters send only sheets to process).
    - For each sheet, detect header row (from preview), build DataFrame, detect required columns via Gemini mapping,
      rename those columns to standard names, and keep sheets that include required columns.
    - Consolidate processed sheets (merge/concat), categorize items, save final.xlsx and return data for preview.
    """
    try:
        payload = request.get_json()
        if not payload:
            return jsonify({"error": "No data received."}), 400

        per_sheet_reports = []
        processed_dfs = []

        print(f"The data received from frontend is: \n{payload}")

        for sheet_name, rows in payload.items():
            # Validate input format
            if not isinstance(rows, list) or len(rows) == 0:
                per_sheet_reports.append({
                    "sheet": sheet_name,
                    "status": "skipped",
                    "reason": "no rows"
                })
                continue

            # Use up to first 50 rows as preview
            preview_rows = rows[:50]
            header_idx_in_preview = detect_header_index_preview(preview_rows)
            # header absolute index in the full rows list (preview starts at 0)
            header_abs_idx = header_idx_in_preview
            if header_abs_idx >= len(rows):
                header_abs_idx = 0

            # Recover header row and data rows
            header_row = rows[header_abs_idx]
            data_rows = rows[header_abs_idx + 1 :]

            # Normalize rows to same length as header (pad missing)
            max_len = max(len(header_row), *(len(r) for r in data_rows) if data_rows else [0])
            normalized_header = [str(header_row[i]).strip() if i < len(header_row) else f"col_{i}" for i in range(max_len)]
            normalized_data = []
            for r in data_rows:
                row_norm = [r[i] if i < len(r) else "" for i in range(max_len)]
                normalized_data.append(row_norm)

            # Build DataFrame
            try:
                os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], client_id, "debugs"), exist_ok=True)
                df = pd.DataFrame(normalized_data, columns=normalized_header)
                
            except Exception as e:
                per_sheet_reports.append({
                    "sheet": sheet_name,
                    "status": "skipped",
                    "reason": f"dataframe construction failed: {e}"
                })
                continue

            # Clean header names
            df.columns = [str(c).strip() for c in df.columns]

            # Detect column mapping using headers
            mapping = detect_column_mapping(list(df.columns))

            # Build rename_map from returned mapping (mapping values can be int index or header string)
            rename_map = {}
            for key, std in STANDARD_FIELDS.items():
                mapped_val = mapping.get(key)
                if mapped_val is None:
                    continue
                # If an index (int-like)
                try:
                    idx = int(mapped_val)
                    if 0 <= idx < len(df.columns):
                        orig = df.columns[idx]
                        rename_map[orig] = std
                        continue
                except Exception:
                    pass
                # If a header string that matches existing header
                if isinstance(mapped_val, str):
                    cleaned = mapped_val.strip()
                    if cleaned in df.columns:
                        rename_map[cleaned] = std

            # Apply renaming
            if rename_map:
                df.rename(columns=rename_map, inplace=True)

            # Also attempt some heuristic matches if model failed for some fields:

            heuristics = {
                "ITEM": ["item", "description", "model activity", "asset", "name"],
                "ACQUISITION_DATE": ["acquisition date", "acq", "acquired", "date"],
                "COST": ["cost", "amount", "cost basis", "price", "value"],
                "LIFE": ["life", "useful life", "yrs", "years"],
                "BEGIN_ACCUMULATED": ["begin", "opening accumulated", "beginning accumulate", "opening balance"],
                "DEPRECIATION_CY": ["depreciation (cy)", "dep cy", "depr exp", "current year depreciation"],
                "ASSET_STATUS": ["status",
                    "asset status",
                    "assets status",
                    "active",
                    "inactive",
                    "disposed",
                    "retired",
                    "sold"
                ],
            }

            for std_name, patterns in heuristics.items():
                if std_name in df.columns:
                    continue
                for col in df.columns:
                    low = col.lower()
                    if any(p in low for p in patterns):
                        # don't overwrite if already mapped
                        if col not in rename_map:
                            df.rename(columns={col: std_name}, inplace=True)
                            break

            # Final normalization: uppercase our standard columns if present
            # df.columns = [c if c in ['ITEM', 'ACQUISITION_DATE', 'LIFE', 'COST'] else c for c in df.columns]
            standard_fields = [
                'ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE',
                'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', "ASSET_STATUS",
            ]
            df.columns = [c if c in standard_fields else c for c in df.columns]


            # If required columns are not present, skip sheet
            if not all(k in df.columns for k in ['ITEM', 'ACQUISITION_DATE', 'COST']):
                per_sheet_reports.append({
                    "sheet": sheet_name,
                    "status": "skipped",
                    "reason": f"required columns missing after mapping. mapped: {rename_map}"
                })
                continue

            # Convert some columns to consistent types and drop trailing empty rows where ITEM empty
            df['ITEM'] = df['ITEM'].astype(str).fillna("").str.strip()
            # drop rows where ITEM is empty or looks like a 'total' row
            df = df[~df['ITEM'].str.match(r'^\s*$')]
            df = df[~df['ITEM'].str.contains('total', case=False, na=False)]

            # Add sheet_name column for traceability (optional)
            df['_source_sheet'] = sheet_name

            

            processed_dfs.append(df)
            per_sheet_reports.append({
                "sheet": sheet_name,
                "status": "processed",
                "mapped_columns": rename_map,
                "rows": len(df)
            })

        # If no processed dfs found, return error with per-sheet info
        if not processed_dfs:
            return jsonify({"error": "No sheets with required columns found.", "sheets": per_sheet_reports}), 400

        # Merge/concat logic: prefer merging on ITEM + ACQUISITION_DATE + COST if possible
        merge_cols = ['ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE', 'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS']
        # merge_cols = base_merge_cols + (['LIFE'] if any('LIFE' in df.columns for df in processed_dfs) else [])

        def safe_merge(left, right):
            common = [c for c in merge_cols if c in left.columns and c in right.columns]
            if len(common) < 3:
                # insufficient keys in common -> concat
                return pd.concat([left, right], ignore_index=True, sort=False)
            try:
                return pd.merge(left, right, on=common, how='outer', suffixes=('', '_dup'))
            except Exception:
                return pd.concat([left, right], ignore_index=True, sort=False)

        merged = reduce(safe_merge, processed_dfs)

        output_debug_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, "debugs", f"debug.xlsx")
        merged.to_excel(output_debug_path, index=False)


        # Drop duplicated columns with suffix
        dup_cols = [c for c in merged.columns if c.endswith('_dup')]
        if dup_cols:
            merged.drop(columns=dup_cols, inplace=True)
        merged = merged.loc[:, ~merged.columns.duplicated()]

        heuristic_cols = [
            'ITEM', 'ACQUISITION_DATE', 'COST', 'LIFE',
            'BEGIN_ACCUMULATED', 'DEPRECIATION_CY', 'ASSET_STATUS'   # ← Both present
        ]

        cols_to_keep = [c for c in heuristic_cols if c in merged.columns]
        merged = merged[cols_to_keep].copy()


        # Prepare for categorization: item_to_category expects column named 'Item'
        to_cat = merged.copy()
        if 'ITEM' in to_cat.columns:
            to_cat = to_cat.rename(columns={'ITEM': 'Item'})
        print(f"To cat: \n{to_cat.columns}")

        # Call LLM to get categories (your original function)
        try:
            to_cat['Item'] = (
                to_cat['Item']
                .astype(str)
                .fillna("")
                .str.strip()
            )

            # Remove rows where Item is empty, None, nan, null, or looks like a total line
            to_cat = to_cat[
                ~to_cat['Item'].str.lower().isin(["none", "nan", "null", "na", "n/a", ""])
            ]
            to_cat = to_cat[
                ~to_cat['Item'].str.contains(r'\btotal\b', case=False, na=False)
            ]
            logger.info(f"Len of To_cat: {len(to_cat)}")
            logger.info(f"Len of to_cat[item]: {len(to_cat['Item'])}")
            categories = item_to_category(to_cat)
            # if categories and len(categories) == len(to_cat):
            #     merged['Category'] = categories
            if categories:
                to_cat['Category'] = categories + [''] * (len(to_cat) - len(categories))

            else:
                to_cat['Category'] = [''] * len(to_cat)
        except Exception as e:
            app.logger.exception("Category assignment failed")
            to_cat['Category'] = [''] * len(to_cat)

        # Reorder final columns to have Category first then key fields
        final_order = ['Category'] + [c for c in ['ITEM', 'ASSET_STATUS', 'ACQUISITION_DATE', 'COST', 'LIFE'] if c in to_cat.columns]
        final_order += [c for c in to_cat.columns if c not in final_order]
        to_cat = to_cat[final_order]

        # Extract disposed from the listings.
        disposed_df = pd.DataFrame()

        # if 'ASSET_STATUS' in to_cat.columns:
        #     disposed_df = to_cat[
        #         to_cat['ASSET_STATUS']
        #         .astype(str)
        #         .str.contains(r'\bdisposed\b', case=False, na=False)
        #     ].copy()
        if 'ASSET_STATUS' in to_cat.columns:
            # We remove \b to ensure we catch 'Disposed', 'Disposed Assets', or 'Fully Disposed'
            disposed_mask = (
                to_cat['ASSET_STATUS']
                .astype(str)
                .str.contains('disposed', case=False, na=False)
            )
            disposed_df = to_cat[disposed_mask].copy()

        # Save disposed assets if any found
        if not disposed_df.empty:
            # Prefer business keys if available
            dedupe_keys = [
                col for col in ['ASSET_ID', 'ITEM', 'ASSET_CODE']
                if col in disposed_df.columns
            ]

            if dedupe_keys:
                disposed_df = disposed_df.drop_duplicates(subset=dedupe_keys, keep='first')
            else:
                # Fallback: full-row deduplication
                disposed_df = disposed_df.drop_duplicates(keep='first')

            disposed_path = os.path.join(
                app.config['UPLOAD_FOLDER'],
                client_id,
                'disposed_assets.xlsx'
            )

            disposed_df.to_excel(
                disposed_path,
                index=False,
                engine="openpyxl"
            )
        else:
            disposed_path = None

        # Save output file - only filter disposed if ASSET_STATUS column exists
        if 'ASSET_STATUS' in to_cat.columns:
            to_cat = to_cat[~to_cat['ASSET_STATUS']
                            .astype(str)
                            .str.contains('disposed', case=False, na=False)
                           ].copy()
        else:
            # No ASSET_STATUS column, so we can't filter disposed assets
            # Just use all data as-is
            to_cat = to_cat.copy()


        out_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'asset_listing.xlsx')
        to_cat.to_excel(out_path, index=False, engine="openpyxl")

        # Build response: include consolidated data and per-sheet report
        out_records = to_cat.fillna("").astype(str).to_dict(orient="records")
        return jsonify({
            "data": [
                {"sheet": "Consolidated Data", "data": out_records}
            ],
            "sheets": per_sheet_reports,
            "output_file": out_path
        })

    except Exception as exc:
        app.logger.exception("Processing error")
        return jsonify({"error": str(exc)}), 500


# === HELPER: Deep cleaning utility for dataframes ===
# def _clean_dataframe_for_json(df: pd.DataFrame) -> List[Dict]:
#     """
#     Converts a pandas DataFrame into a list of dictionaries, ensuring all values
#     are standard Python types (str, int, float, bool, None) for safe JSON serialization.
#     Specifically handles numpy, pandas NaT, and datetime objects.
#     """
#     import numpy as np
#     from datetime import datetime
    
#     # 1. Replace all known non-serializable pandas/numpy types with None
#     # This includes NaT, NaN, and positive/negative infinity.
#     df = df.replace([np.nan, np.inf, -np.inf, pd.NaT], None)
    
#     # 2. Convert to list of records
#     records = df.to_dict(orient="records")
    
#     # 3. Iterate through records and convert remaining types (like datetime.date/datetime.datetime)
#     cleaned_records = []
#     for record in records:
#         cleaned_record = {}
#         for key, value in record.items():
#             if value is None:
#                 cleaned_record[key] = None
#             elif isinstance(value, (datetime, pd.Timestamp)):
#                 # Convert datetime objects to ISO format string
#                 cleaned_record[key] = value.isoformat()
#             elif isinstance(value, (np.int64, np.int32)):
#                 cleaned_record[key] = int(value)
#             elif isinstance(value, (np.float64, np.float32)):
#                 cleaned_record[key] = float(value)
#             elif isinstance(value, (str, int, float, bool)):
#                 cleaned_record[key] = value
#             else:
#                 # Catch any other unexpected objects and convert to string as a final fallback
#                 cleaned_record[key] = str(value)

#         cleaned_records.append(cleaned_record)
        
#     return cleaned_records

def _clean_dataframe_for_json(df: pd.DataFrame) -> List[Dict]:
    import numpy as np
    import math
    from datetime import datetime

    df = df.replace([np.nan, np.inf, -np.inf, pd.NaT], None)
    records = df.to_dict(orient="records")

    cleaned_records = []
    for record in records:
        cleaned_record = {}
        for key, value in record.items():
            if value is None:
                cleaned_record[key] = None
            elif isinstance(value, (datetime, pd.Timestamp)):
                cleaned_record[key] = value.isoformat()
            elif isinstance(value, (np.int64, np.int32)):
                cleaned_record[key] = int(value)
            elif isinstance(value, (np.float64, np.float32)):
                # ✅ Guard numpy floats
                cleaned_record[key] = None if (np.isnan(value) or np.isinf(value)) else float(value)
            elif isinstance(value, float):
                # ✅ Guard Python-native floats (these slip past df.replace)
                cleaned_record[key] = None if (math.isnan(value) or math.isinf(value)) else value
            elif isinstance(value, (str, int, bool)):
                cleaned_record[key] = value
            else:
                cleaned_record[key] = str(value)
        cleaned_records.append(cleaned_record)

    return cleaned_records


# === Route: Load Existing Asset Listing for year===
@app.route('/load_asset_listing_year/<client_id>/<year>', methods=['GET'])
def load_asset_listing_year(client_id, year):
    import pandas as pd
    import numpy as np
    
    card_base = os.path.join(UPLOAD_FOLDER, secure_filename(client_id))
    year_folder = os.path.join(card_base, str(year))

    try:
        # 1️⃣ FIRST PRIORITY — Check YEAR folder
        year_file = os.path.join(year_folder, "asset_addition.xlsx")
        if os.path.exists(year_file):
            df = pd.read_excel(year_file, engine="openpyxl")
            
            # --- CRITICAL FIX 2: Deep clean before sending to jsonify ---
            # NOTE: We keep the debug save here to prove the file is loaded
            df.to_excel(os.path.join(year_folder, 'debug_load_asset_listing_year.xlsx'), index=False, engine="openpyxl")
            
            # Use the deep cleaner to ensure JSON safety
            cleaned_data = _clean_dataframe_for_json(df)
            # ------------------------------------------------------------------

            return jsonify({
                "exists": True,
                "columns": df.columns.tolist(),
                "data": cleaned_data,  # Use the cleaned data
                "source": "year"
            })

        # 2️⃣ SECOND PRIORITY — Check CARD (global) folder
        card_file = os.path.join(card_base, "asset_listing.xlsx")
        if os.path.exists(card_file):
            df = pd.read_excel(card_file, engine="openpyxl")
            
            # --- CRITICAL FIX 3: Apply fix to the card file before saving/sending ---
            # NOTE: The saving to the year folder already happened via calculation, 
            # but this block handles the 'copy from card' scenario.
            df = df.replace([np.nan, np.inf, -np.inf, pd.NaT], "")
            df = df.fillna("")
            df.to_excel(os.path.join(year_folder, "asset_listing.xlsx"), index=False, engine="openpyxl")
            
            cleaned_data = _clean_dataframe_for_json(df)
            # ------------------------------------------------------------------

            print(f"Copied asset_listing.xlsx to year folder: {year_folder}")
            return jsonify({
                "exists": True,
                "columns": df.columns.tolist(),
                "data": cleaned_data, # Use the cleaned data
                "source": "card"
            })

        # Neither exists
        return jsonify({"exists": False})
    
    except Exception as e:
        # Catch any remaining serialization or file reading errors and return clean JSON error
        import traceback
        logger.error(f"FATAL ERROR in load_asset_listing_year: {str(e)}\n{traceback.format_exc()}")
        return jsonify({"error": f"Failed to load listing: {str(e)}"}), 500


# === Route: Load Existing Asset Listing ===
@app.route('/load_asset_listing/<client_id>', methods=['GET'])
def load_asset_listing(client_id):
    print(f"client_id: \n{client_id}")
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'asset_listing.xlsx')
    print(f"File path : \n {file_path}")
    if not os.path.exists(file_path):
        return jsonify({'exists': False})

    try:
        df = pd.read_excel(file_path)
        # print(df.info())
        # Replace NaN / NaT / inf with empty strings
        df = df.replace([np.nan, np.inf, -np.inf], "")
        print(df.head())
        # data = df.to_dict(orient='records')
        data = df.fillna("").to_dict(orient="records")

        # print(data.head())
        return jsonify({'exists': True,"data": data, "columns": list(df.columns)})
            # return jsonify({'exists': True, 'data': data})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route("/check_final_exists/<client_id>", methods=['GET'])
def check_final_exists():
    """Check if final.xlsx exists and can be loaded."""
    import os
    if os.path.exists("asset_listing.xlsx"):
        return jsonify({"exists": True})
    else:
        return jsonify({"exists": False})


def process_asset_listing(
    listing_path: str,
    fiscal_end_date: pd.Timestamp,
    is_disposed: bool = False
):
    import pandas as pd
    import numpy as np

    if not os.path.exists(listing_path):
        return None, {
            "success": False,
            "error": f"{os.path.basename(listing_path)} not found"
        }

    df = pd.read_excel(listing_path)
    original_rows = len(df)

    if 'ACQUISITION_DATE' not in df.columns:
        return None, {
            "success": False,
            "error": "Column 'ACQUISITION_DATE' not found"
        }

    # ---- Validate acquisition dates ----
    invalid_texts = {
        "ongoing", "on going", "n/a", "na", "tbd",
        "in progress", "", "none", "unknown",
        "in-progress", "continuous", "tba"
    }

    def is_valid_date(val):
        if pd.isna(val):
            return False
        s = str(val).strip().lower()
        if s in invalid_texts:
            return False
        try:
            pd.to_datetime(s, errors='raise')
            return True
        except:
            return False

    valid_mask = df['ACQUISITION_DATE'].apply(is_valid_date)
    skipped_rows = original_rows - valid_mask.sum()
    df = df[valid_mask].copy()

    if df.empty:
        return None, {
            "success": False,
            "error": "No rows with valid acquisition dates"
        }

    df['ACQUISITION_DATE'] = pd.to_datetime(df['ACQUISITION_DATE'], format='mixed', dayfirst=False)


    df['LIFE(Months)'] = pd.to_numeric(df['LIFE'], errors='coerce') * 12

    # ---- Life till fiscal end ----
    U7 = fiscal_end_date
    df['LIFE_TILL_DATE'] = (
        (U7.year - df['ACQUISITION_DATE'].dt.year) * 12 +
        (U7.month - df['ACQUISITION_DATE'].dt.month)
    ).clip(lower=0)

    # ---- Cost cleanup ----
    df['COST'] = (
        df['COST']
        .astype(str)
        .str.replace(r'[,$₹]', '', regex=True)
        .str.strip()
    )
    df['COST'] = pd.to_numeric(df['COST'], errors='coerce').fillna(0)

    # ---- Calculated depreciation ----
    df['Cal_Acc_Beg'] = np.where(
        df['LIFE_TILL_DATE'] >= df['LIFE(Months)'],
        df['COST'],
        df['COST'] / df['LIFE(Months)'] * df['LIFE_TILL_DATE']
    )

    df['Cal_Acc_CY'] = np.where(
        df['LIFE_TILL_DATE'] >= df['LIFE(Months)'],
        0,
        df['COST'] / df['LIFE']
    )
    df['Cal_Acc_CY'] = df['Cal_Acc_CY'].replace([np.inf, -np.inf], 0)

    # ---- Optional variance logic ----
    has_begin = 'BEGIN_ACCUMULATED' in df.columns
    has_cy    = 'DEPRECIATION_CY' in df.columns
    warnings = []

    if has_begin and has_cy:
        for col in ['BEGIN_ACCUMULATED', 'DEPRECIATION_CY']:
            df[col] = (
                df[col]
                .astype(str)
                .str.replace(r'[,$₹]', '', regex=True)
                .str.strip()
            )
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)

        df['Variance_Beg_Acc'] = df['BEGIN_ACCUMULATED'] - df['Cal_Acc_Beg']
        df['Variance_CY_Dep']  = df['DEPRECIATION_CY'] - df['Cal_Acc_CY']
        df['Net_Book_Value']   = df['COST'] - (
            df['BEGIN_ACCUMULATED'] + df['DEPRECIATION_CY']
        )
    else:
        if not has_begin:
            warnings.append("BEGIN_ACCUMULATED column missing")
        if not has_cy:
            warnings.append("DEPRECIATION_CY column missing")

        df['Net_Book_Value'] = (
            df['COST'] - df['Cal_Acc_Beg'] - df['Cal_Acc_CY']
        )

    df = df.replace([np.nan, np.inf, -np.inf, pd.NaT], "").fillna("")
    df.to_excel(listing_path, index=False, engine="openpyxl")

    return df, {
        "success": True,
        "original_rows": original_rows,
        "valid_rows_processed": len(df),
        "rows_skipped_invalid_date": int(skipped_rows),
        "warnings": warnings
    }

def remove_disposed_rows(asset_df: pd.DataFrame, disposed_df: pd.DataFrame) -> pd.DataFrame:
    """
    Removes rows from asset_df that exist in disposed_df
    Matching priority:
    1. ASSET_ID (exact match)
    2. Composite key: DESCRIPTION + ACQUISITION_DATE + COST
    """

    # ---- Case 1: ASSET_ID exists ----
    if 'ASSET_ID' in asset_df.columns and 'ASSET_ID' in disposed_df.columns:
        disposed_ids = set(disposed_df['ASSET_ID'].astype(str))
        return asset_df[~asset_df['ASSET_ID'].astype(str).isin(disposed_ids)].copy()

    # ---- Case 2: Composite match fallback ----
    required_cols = {'DESCRIPTION', 'ACQUISITION_DATE', 'COST'}
    if required_cols.issubset(asset_df.columns) and required_cols.issubset(disposed_df.columns):

        def build_key(df):
            return (
                df['DESCRIPTION'].astype(str).str.strip().str.lower() + '|' +
                pd.to_datetime(df['ACQUISITION_DATE'], errors='coerce').astype(str) + '|' +
                df['COST'].astype(str)
            )

        asset_df['_match_key'] = build_key(asset_df)
        disposed_keys = set(build_key(disposed_df))

        filtered = asset_df[~asset_df['_match_key'].isin(disposed_keys)].copy()
        filtered.drop(columns=['_match_key'], inplace=True)
        return filtered

    # ---- Safety fallback ----
    # If no reliable match is possible, DO NOT DROP ANYTHING
    return asset_df.copy()

@app.route("/calculate_year_listing/<client_id>/<year>", methods=["POST"])
def calculate_year_listing(client_id, year):
    import json
    import pandas as pd
    from werkzeug.utils import secure_filename

    year_folder = os.path.join(
        app.config['UPLOAD_FOLDER'],
        secure_filename(client_id),
        str(year)
    )

    meta_path = os.path.join(year_folder, 'meta.json')
    if not os.path.exists(meta_path):
        return jsonify({"error": "meta.json not found"}), 404

    with open(meta_path, 'r', encoding='utf-8') as f:
        meta = json.load(f)

    fiscal_end_date = pd.to_datetime(meta.get('fiscal_end_date'), errors='raise')

    results = {}

    # # ---- Process asset_listing.xlsx ----
    # asset_path = os.path.join(year_folder, 'asset_listing.xlsx')
    # _, asset_result = process_asset_listing(
    #     asset_path,
    #     fiscal_end_date,
    #     is_disposed=False
    # )
    # results["asset_listing"] = asset_result

    # ---- Process asset_listing.xlsx ----
    asset_path = os.path.join(year_folder, 'asset_listing.xlsx')
    asset_df, asset_result = process_asset_listing(
        asset_path,
        fiscal_end_date,
        is_disposed=False
    )

    results["asset_listing"] = asset_result

    
    # ---- Process disposed_assets.xlsx (if exists) ----
    disposed_path = os.path.join(year_folder, 'disposed_assets.xlsx')
    if os.path.exists(disposed_path):
        _, disposed_result = process_asset_listing(
            disposed_path,
            fiscal_end_date,
            is_disposed=True
        )
        results["disposed_assets"] = disposed_result
    else:
        results["disposed_assets"] = {
            "success": False,
            "message": "disposed_assets.xlsx not found — skipped"
        }

    # ---- Remove disposed assets and save as asset_addition.xlsx ----
    disposed_path = os.path.join(year_folder, 'disposed_assets.xlsx')
    addition_path = os.path.join(year_folder, 'asset_addition.xlsx')

    if asset_df is not None and os.path.exists(disposed_path):
        disposed_df = pd.read_excel(disposed_path)

        filtered_asset_df = remove_disposed_rows(asset_df, disposed_df)
        filtered_asset_df.to_excel(addition_path, index=False, engine="openpyxl")

        results["asset_addition"] = {
            "success": True,
            "original_rows": len(asset_df),
            "rows_after_disposed_removal": len(filtered_asset_df),
            "rows_removed_as_disposed": len(asset_df) - len(filtered_asset_df),
            "file_saved_as": "asset_addition.xlsx"
        }
    else:
        if asset_df is not None:
            asset_df.to_excel(addition_path, index=False, engine="openpyxl")

            results["asset_addition"] = {
                "success": True,
                "message": "No disposed_assets.xlsx found — full asset listing saved",
                "file_saved_as": "asset_addition.xlsx"
            }


    return jsonify({
        "success": True,
        "fiscal_end_date_used": fiscal_end_date.strftime("%Y-%m-%d"),
        "results": results
    }), 200


# === Route: Save Final Asset Listing for year===
@app.route("/save_disposed_assets/<client_id>/<year>", methods=["POST"])
def save_disposed_assets(client_id, year):
    import pandas as pd
    try:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, year, 'disposed_assets.xlsx')
        payload = request.get_json()
        if not payload or "data" not in payload:
            return jsonify({"error": "No data provided"}), 400

        df = pd.DataFrame(payload["data"])
        df.to_excel(file_path, index=False, engine="openpyxl")
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# === Route: Save Final Asset Listing for year===
@app.route("/save_final_year/<client_id>/<year>", methods=["POST"])
def save_final_year(client_id, year):
    import pandas as pd
    try:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, year, 'asset_addition.xlsx')
        payload = request.get_json()
        if not payload or "data" not in payload:
            return jsonify({"error": "No data provided"}), 400

        df = pd.DataFrame(payload["data"])
        df.to_excel(file_path, index=False, engine="openpyxl")
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# === NEW ROUTE FOR DISPOSING ASSETS ===
@app.route('/dispose_assets/<client_id>/<year>', methods=['POST'])
def dispose_assets(client_id, year):
    try:
        data = request.get_json()
        new_assets_data = data.get("assets")

        if not new_assets_data:
            return jsonify({"error": "No asset data provided"}), 400

        # Define file path
        year_folder = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(client_id), str(year))
        if not os.path.exists(year_folder):
             os.makedirs(year_folder) # Should exist, but good to check
        
        disposed_file_path = os.path.join(year_folder, 'disposed_assets.xlsx')

        existing_df = pd.DataFrame()
        if os.path.exists(disposed_file_path):
            try:
                existing_df = pd.read_excel(disposed_file_path)
            except Exception as e:
                logger.error(f"Could not read existing disposed file: {e}")
                # If file is corrupt, allow overwrite by continuing with empty df

        new_df = pd.DataFrame(new_assets_data)

        # Combine old and new disposed assets
        combined_df = pd.concat([existing_df, new_df], ignore_index=True)

        # Save the combined list
        combined_df.to_excel(disposed_file_path, index=False, engine="openpyxl")

        return jsonify({"success": True, "message": f"Added {len(new_df)} assets to disposed file."})

    except Exception as e:
        logger.error(f"Failed to dispose assets: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
# === END NEW ROUTE ===

import shutil
@app.route('/load_disposed_assets/<client_id>/<year>', methods=['GET'])
def load_disposed_assets(client_id, year):
    client_id_safe = secure_filename(client_id)

    client_folder = os.path.join(UPLOAD_FOLDER, client_id_safe)
    year_folder = os.path.join(client_folder, str(year))

    year_file = os.path.join(year_folder, "disposed_assets.xlsx")
    client_file = os.path.join(client_folder, "disposed_assets.xlsx")

    source_file = None

    # Case 1: Prefer year-specific file
    if os.path.exists(year_file):
        source_file = year_file

    # Case 2: Fallback to client-level file
    elif os.path.exists(client_file):
        source_file = client_file

        # OPTIONAL (recommended): copy to year folder for persistence
        os.makedirs(year_folder, exist_ok=True)
        try:
            shutil.copy(client_file, year_file)
            source_file = year_file
        except Exception as e:
            logger.warning(f"Could not copy disposed assets to year folder: {e}")

    else:
        return jsonify({"exists": False})

    try:
        df = pd.read_excel(source_file)
        df = df.fillna("")
        response = jsonify({
            "exists": True,
            "source": "year" if source_file == year_file else "client",
            "columns": df.columns.tolist(),
            "data": df.to_dict(orient="records"),
        })

        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"

        return response
    except Exception as e:
        logger.error(f"Failed to load disposed_assets.xlsx: {str(e)}")
        return jsonify({"error": str(e)}), 500


@app.route("/save_final/<client_id>", methods=["POST"])
def save_final(client_id):
    import pandas as pd
    try:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], client_id, 'asset_listing.xlsx')
        payload = request.get_json()
        if not payload or "data" not in payload:
            return jsonify({"error": "No data provided"}), 400

        df = pd.DataFrame(payload["data"])
        df.to_excel(file_path, index=False, engine="openpyxl")
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# if __name__ == '__main__':
#     app.run(debug=True, host="0.0.0.0", port=5001)

import argparse

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='0.0.0.0', help='Host IP')
    parser.add_argument('--port', type=int, default=8502, help='Port number')
    args = parser.parse_args()

    app.run(host=args.host, port=args.port)