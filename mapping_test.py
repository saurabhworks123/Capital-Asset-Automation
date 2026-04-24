import re
import json
import pandas as pd
import logging
import os
from dotenv import load_dotenv
import google.generativeai as genai
from typing import List, Dict, Any

# Configure logging
logger = logging.getLogger(__name__)

# Load environment variables from .env file
load_dotenv()

# Configure Gemini
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

gemini_model = genai.GenerativeModel("gemini-2.5-flash")  # or gemini-1.5-flash for speed
model = genai.GenerativeModel("gemini-2.5-flash")

# def generate_pdf_to_gl_mapping_with_gemini(pdf_descriptions: list[str], gl_descriptions: list[str]) -> dict:
#     """
#     Uses Gemini to create a high-accuracy mapping from PDF capital asset categories
#     to GL ACCOUNT_DESCRIPTION(s).
#     Returns: {"Furniture and fixtures": ["Furniture & Fixtures", "Office Furniture - Admin"], ...}
#     """
#     pdf_unique = [d.strip() for d in pdf_descriptions if d.strip()]
#     gl_unique = [d.strip() for d in gl_descriptions if d.strip() and pd.notna(d)]

#     prompt = f"""
#     You are an expert forensic auditor specializing in fixed asset rollforwards and financial statement tie-outs.

#     Below are the **exact line item descriptions** from the audited financial statement note (PDF):

#     PDF_LINES:
#     {json.dumps(pdf_unique, indent=2)}

#     Below are **all unique GL account descriptions** from the client's general ledger / trial balance:

#     GL_ACCOUNTS:
#     {json.dumps(gl_unique, indent=2)}

#     Your task:
#     For **every** PDF line above, determine which GL account(s) it corresponds to.
#     - One PDF line can map to multiple GL accounts (common).
#     - Use exact or very close matches (ignore case, punctuation, minor word differences like "Equipment" vs "Equip").
#     - If no reasonable match exists, use "NO_MATCH".

#     Return ONLY a valid JSON object (no extra text, no markdown):

#     {{
#     "Land": ["Land", "Real Estate - Land"],
#     "Buildings": ["Building", "Building Improvements"],
#     "Furniture and fixtures": ["Furniture & Fixtures", "Office Furniture"],
#     "Computer equipment": ["Computer Hardware", "Laptops & Desktops"],
#     "Vehicles": ["Company Vehicles", "Automobiles"],
#     "Leasehold improvements": ["Leasehold Improvements - NYC Office"],
#     "Construction in progress": ["CIP - New Warehouse"],
#     "Less: accumulated depreciation": ["Accumulated Depreciation - Furniture", "Acc Dep - Equipment", "Accumulated Amortization"]
#     }}

#     PDF lines to map (do not skip any):
#     {json.dumps(pdf_unique, indent=2)}
#     """

#     try:
#         response = gemini_model.generate_content(
#             prompt
#         )
#         text = response.text.strip()

#         # Extract JSON block
#         json_match = re.search(r"\{.*\}", text, re.DOTALL)
#         if json_match:
#             mapping = json.loads(json_match.group(0))
#             # Filter out any NO_MATCH entries optionally
#             # cleaned_mapping = {k: [v for v in vals if v != "NO_MATCH"] for k, vals in mapping.items() if any(vv != "NO_MATCH" for vv in vals)}
            
#             cleaned_mapping = {
#                 k: [v for v in (vals if isinstance(vals, list) else [vals]) if v != "NO_MATCH"]
#                 for k, vals in mapping.items()
#                 if any(v != "NO_MATCH" for v in (vals if isinstance(vals, list) else [vals]))
#             }

#             print(f"Gemini PDF to GL mapping: \n{cleaned_mapping}")
#             print(f"Gemini PDF to GL mapping: \n{cleaned_mapping}")
#             return cleaned_mapping
#         else:
#             print("Gemini did not return valid JSON. Raw output:")
#             print(text)
#             return {}
#     except Exception as e:
#         print(f"Gemini mapping failed: {e}")
#         return {}


# audit = r"/home/moksha/Documents/Capital_asset/uploaded_data/atbc_20260307/2023/pdf_table.xlsx"
# gl = r"/home/moksha/Documents/Capital_asset/uploaded_data/atbc_20260307/2023/GL_2.xlsx"

# audit_df = pd.read_excel(audit)
# df = pd.read_excel(gl)

# pdf_descriptions = audit_df["Description"].dropna().unique().tolist()
# gl_descriptions = df["ACCOUNT_DESCRIPTION"].dropna().unique().tolist()
# mapping = generate_pdf_to_gl_mapping_with_gemini(pdf_descriptions, gl_descriptions)

# print(f"Gemini-generated PDF to GL mapping: \n{mapping}")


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
#         print(f"LLM identified {len(matched)} capital asset Map_Descriptions: {matched}")
#         print(f"LLM identified {len(matched)} capital asset Map_Descriptions: {matched}")
#         return matched
#     except Exception as e:
#         logger.warning(f"LLM keyword extraction failed: {e}. Falling back to hardcoded keywords.")
#         print(f"LLM keyword extraction failed: {e}. Falling back to hardcoded keywords.")
#         # Fallback: filter using hardcoded keywords
#         pattern = '|'.join(FALLBACK_KEYWORDS)
#         return [d for d in map_descriptions if re.search(pattern, d, re.IGNORECASE)]
# unique_descriptions = ['Cash and Cash Equivalent', 'Account Receivable', 'Building and improvement', 'Prepaid Expenses', 'Suspense Account', 'Loan and other', 'Accounts Payable', 'Credit Card Payable', 'Payroll Liabilities', 'Notes Payable', 'Fund Balance', 'Contract Income', 'Foundation Grants', 'Individual Donations', 'Interest Income', 'Miscellaneous Income', 'Non-Profit Grants', 'Other Income', 'Legal & Professional Services', 'Program Expenses', 'Consultants', 'Advertising & Marketing', 'Operating Expenses ']
# capital_descriptions = get_capital_asset_descriptions_via_llm(unique_descriptions)
# print(f"Capital asset descriptions identified: {capital_descriptions}")
import ast
def _call_gemini(prompt_text):
    """
    Simple wrapper to call Gemini model and try to return a parsed JSON object
    or a python object (dict/list) if possible. Returns the raw parsed object
    or the raw string if parsing fails.
    """
    resp = model.generate_content([prompt_text])
    raw = getattr(resp, "text", "") or str(resp).strip()

    # Remove fenced code blocks if present
    if raw.startswith("```json"):
        raw = raw[7:-3].strip()
    # Replace Python None with JSON null, single quotes with double quotes for safer json.parse
    normalized = raw.replace("None", "null").replace("'", '"')
    
    # print(f"Gemini raw response: {raw}")
    print(f"Gemini normalized response: {normalized}")
    print(f"Gemini normalized response: {normalized}")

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

data = r"/home/moksha/Documents/Capital_asset/uploaded_data/atbc1_20260307/2023/GL_2.xlsx"

df = pd.read_excel(data)
gl_headers = ['Unnamed: 0', 'GL_CODE', 'ACCOUNT_DESCRIPTION', 'DATE', 'Transaction Type', 'ACCOUNT_TYPE', 'Map No.', 'Map Description', 'Num', 'Adj', 'Name', 'Memo/Description', 'Split', 'AMOUNTS']
doc_num_index = detect_document_number_column(gl_headers)

print(f"Detected Document Number column index: {doc_num_index}")

DOC_NUM_COL = "DOC_NUM"
if doc_num_index is not None:
    print(f"Renaming column '{gl_headers[doc_num_index]}' to '{DOC_NUM_COL}'")
    df.rename(columns={gl_headers[doc_num_index]: DOC_NUM_COL}, inplace=True)
    print(f"The renamed gl columns are: \n{df.columns.tolist()}")
    print(f"The renamed gl columns are: \n{df.columns.tolist()}")
else:
    DOC_NUM_COL = None
    df[DOC_NUM_COL] = "N/A"

records = []
gl_match_records = []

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


print("Starting asset-to-GL matching process...")
list_df = pd.read_excel(r"/home/moksha/Documents/Capital_asset/uploaded_data/atbc1_20260307/2023/asset_addition.xlsx")

def fmt_date(col):
    parsed = pd.to_datetime(col, errors="coerce")
    formatted = parsed.dt.strftime("%m/%d/%Y")
    return col.where(parsed.isna(), formatted)

# ------------------------------------------------------------------
# 2. CLEAN DATE COLUMNS
# ------------------------------------------------------------------
list_df["ACQUISITION_DATE"] = fmt_date(list_df["ACQUISITION_DATE"])
df["Date"] = fmt_date(df["DATE"])
fiscal_end_date = "12-31-2023"
list_df["Date_dt"] = pd.to_datetime(list_df["ACQUISITION_DATE"], errors="coerce")
df["EffDate_dt"] = pd.to_datetime(df["Date"], errors="coerce")
fiscal_end_date_dt = pd.to_datetime(fiscal_end_date, format="%m-%d-%Y")
one_year_ago = fiscal_end_date_dt - pd.Timedelta(days=365)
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
list_df["COST"] = pd.to_numeric(list_df["COST"], errors="coerce").fillna(0)
df["AMOUNTS"] = pd.to_numeric(df["AMOUNTS"], errors="coerce").fillna(0)
# Standardize all currency to 2 decimal places early
list_df["COST"] = list_df["COST"].round(2)
df["AMOUNTS"] = df["AMOUNTS"].round(2)

for _, asset in list_df.iterrows():
    asset_item = asset.get("Item", "")
    desc = asset.get("Category", "")
    cost = asset["COST"]
    date_str = asset["ACQUISITION_DATE"]
    date_dt = asset["Date_dt"]

    gl_same_day = df[df["EffDate_dt"] == date_dt].copy()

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
    print(f'Exact day indices for Asset {asset_item}: {exact_day_idx}')
    if exact_day_idx:
        print(f"Processing Asset: {asset_item}, Cost: {cost}, Date: {date_str} with {len(gl_same_day)} GL lines on same day.")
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
        print(f"No exact single match found for Asset: {asset_item}. Trying subset sum on same day.")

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
    exact_any = df[abs(df["AMOUNTS"] - cost) < 1e-2]
    if not exact_any.empty:
        print(f"No subset match found for Asset: {asset_item} on same day. Trying fallbacks.")

        indices = exact_any.index.tolist()
        subset_df = df.loc[indices]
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
    # combos_all = subset_sum(df["AMOUNTS"].tolist(), cost)
    # ADD THIS GUARD:
    if 0 < len(df) <= 20: 
        combos_all = subset_sum(df["AMOUNTS"].tolist(), cost)
    else:
        logger.warning(f"GL too large ({len(df)} rows) for global subset sum. Skipping.")
        combos_all = None
    if combos_all:
        print(f"No exact single match found for Asset: {asset_item} anywhere. Trying subset sum fallback.")

        combo = combos_all[0]
        idxs = [i for i, a in enumerate(df["AMOUNTS"]) if a in combo]
        subset_df = df.iloc[idxs]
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
    print(f"No matches found for Asset: {asset_item}. Recording as No Match.")
    records.append({
        "Asset Identifier": asset_item,
        "Asset Category": desc,
        "Cost": cost,
        "Date": date_str,
        "Match Type": "No match",
        "GL Amounts": "",
        "GL Docs": ""
    })