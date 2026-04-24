# import re
# import json
# import pandas as pd
# import logging
# import os
# from dotenv import load_dotenv
# from mistralai.client import MistralClient
# from mistralai.models.chat_completion import ChatMessage
# import google.generativeai as genai


# # Configure logging
# logger = logging.getLogger(__name__)

# # MISTRAL_API_KEY = "9bpAjoDmxIZNUPe1c93n7XLr9A2opkWK"

# # Load environment variables from .env file
# load_dotenv()

# # Retrieve Gemini API key from environment variables
# MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")

# # MISTRAL_API_KEY = "9bpAjoDmxIZNUPe1c93n7XLr9A2opkWK"
# mistral_client = MistralClient(api_key=MISTRAL_API_KEY)


# genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

# gemini_model = genai.GenerativeModel("gemini-2.5-flash")  # or gemini-1.5-flash for speed


# # def extract_table_with_mistral(raw_text):
# #     try:
# #         # prompt = f"""
# #         # You are an expert in extracting table data from raw text. Given the following raw text extracted from a PDF, identify and extract the table data into a structured JSON format. Follow these steps:

# #         # 1. **Identify the Table Structure**:
# #         # - Locate the table within the text. The table may have any number of columns (e.g., 1, 2, 3, or more).
# #         # - Identify the column names from the table header line, which is typically the line immediately before the data rows.
# #         # - The header line may contain space-separated column names, such as years (e.g., "2022 2021") or descriptive labels (e.g., "Column1 Column2 Column3").
# #         # - If multiple columns appear to be years (e.g., "2023", "2022", "2021"), **retain only the most recent year column based on numerical order**, and **rename it to "pdf_amount"**.
# #         # - If the header is ambiguous, infer the column names based on the context of the data rows.
# #         # - Do not assume any fixed number of columns or specific column names; detect them entirely from the text.

# #         # 2. **Identify Rows and Sections**:
# #         # - Identify rows grouped under sections. Sections are indicated by lines matching the following patterns (case-insensitive, allowing for minor variations like extra spaces or punctuation):
# #         #     - "Capital assets, being depreciated" or "Property and equipment being depreciated" (e.g., matches "Capital assets, being depreciated:", "Property and equipment being depreciated").
# #         #     - "Less: accumulated depreciation" (e.g., matches "Less: accumulated depreciation:", "Less: accumulated depreciation for:", "Less: accumulated depreciation and amortization").
# #         # - Normalize section names to the following standard names:
# #         #     - For lines matching "Capital assets, being depreciated" or "Property and equipment being depreciated", use "Capital assets, being depreciated" as the section name.
# #         #     - For lines matching "Less: accumulated depreciation" (with any suffix like "for" or "and amortization"), use "Less: accumulated depreciation" as the section name.
# #         # - Each row should have a label (e.g., "Furniture, fixtures, & equipment", "Land") followed by values corresponding to each column.
# #         # - Rows without a label (e.g., total rows) should have an empty string as the label ("").
# #         # - If a line does not match any section pattern but contains data (e.g., a row with a label and values), assign it to the last detected section.
# #         # - For rows with labels containing "Total" and ending with "net" (e.g., "Total capital assets, net", "Total property and equipment, net"), assign an empty section name ("").

# #         # 3. **Skip Intermediate Totals**:
# #         # - If a row represents an intermediate total (e.g., "Total property and equipment", "Total capital assets, not being depreciated"), skip it.
# #         # - Intermediate totals can be identified by labels containing "Total" but not ending with "net".
# #         # - Keep the final net total row (e.g., "Total property and equipment, net", "Total capital assets, net") as it represents the final calculated value after adjustments, but assign it an empty section name ("").
# #         # - For example, in a section with rows like "Computer", "Website development", "Total property and equipment", "Less: accumulated depreciation", and "Total property and equipment, net", you should include only "Computer", "Website development", "Less: accumulated depreciation", and "Total property and equipment, net", skipping "Total property and equipment", and assign "Total property and equipment, net" to an empty section ("").

# #         # 4. **Clean the Data**:
# #         # - Clean up the numbers by removing dollar signs, commas, and converting parentheses to negative values (e.g., (16,974) to -16974).
# #         # - Treat '-' as 0.
# #         # - Ensure all values are returned as strings.

# #         # 5. **Return the Data in JSON Format**:
# #         # - Return a JSON object with two keys:
# #         #     - `"columns"`: a list with a single value: `"pdf_amount"`.
# #         #     - `"tables"`: a list of objects with keys "section", "label", and "values" (where "values" is a single-element list containing the amount for the "pdf_amount" column).
# #         # - Ensure the response is a valid JSON string, enclosed in triple backticks with the language identifier 'json' (e.g., ```json ... ```).
# #         # - Do not include any text outside the JSON structure. Ensure the JSON is properly formatted with correct syntax.

# #         # Example output:
# #         # ```json
# #         # {{
# #         #     "columns": ["pdf_amount"],
# #         #     "tables": [
# #         #         {{"section": "Capital assets, being depreciated", "label": "Furniture", "values": ["5000"]}},
# #         #         {{"section": "Capital assets, being depreciated", "label": "Equipment", "values": ["3000"]}},
# #         #         {{"section": "Less: accumulated depreciation", "label": "Depreciation", "values": ["-1000"]}},
# #         #         {{"section": "", "label": "Total capital assets, net", "values": ["7000"]}}
# #         #     ]
# #         # }}


# #         # ```

# #         # If no table is found, return an empty structure:
# #         # ```json
# #         # {{
# #         #     "columns": [],
# #         #     "tables": []
# #         # }}
# #         # ```

# #         # Raw text:
# #         # {raw_text}
# #         # """
        
# #         prompt = f"""
# #             You are an expert in extracting fixed asset / capital asset rollforward tables from messy PDF-extracted text.

# #             Given the following raw text from a financial statement note, extract **only the main capital assets table** into structured JSON.

# #             Raw text:
# #             {raw_text}

# #             Instructions — follow strictly in this order:

# #             1. Clean & normalize each line:
# #             - Strip excessive whitespace
# #             - Replace multiple spaces/tabs with single space
# #             - Convert smart quotes / special chars to plain ASCII
# #             - Treat lines that are only dashes, equals, or empty → ignore

# #             2. Identify section headers (case-insensitive, tolerant to minor wording):
# #             Recognized section start patterns (normalized):
# #             - "capital assets not being depreciated", "non-depreciable", "land", "construction in progress" → section: "Capital assets not being depreciated"
# #             - "capital assets being depreciated", "capital assets, being depreciated", "property and equipment being depreciated", "rental dwellings", "furniture and equipment", "buildings", "leasehold" → section: "Capital assets being depreciated"
# #             - "less: accumulated depreciation", "accumulated depreciation", "less: accumulated amortization", "less: accumulated depreciation and amortization" → section: "Less: accumulated depreciation"
# #             - totals like "total capital assets", "total capital assets, net", "component unit capital assets, net", "net capital assets" → section: "" (empty string)

# #             → When a line **starts with** or **strongly contains** one of the above → it is a section header → remember this section for following rows.

# #             3. Row classification rules:
# #             - If line looks like section header → do NOT create a data row from it
# #             - If line contains a description + number(s) → treat as data row
# #             - Skip lines that are:
# #                 - pure subtotals like "Total …" **unless** they end with ", net" or "net"
# #                 - grand totals without ", net" / "net"
# #                 - header repetition lines
# #                 - page numbers, dates alone, note titles
# #             - Final net total rows (containing "net", "component unit capital assets, net", etc.) → assign section: ""

# #             4. Column detection:
# #             - Look for 4-column structure: Beginning Balance, Additions, Decreases/Transfers/Disposals, Ending Balance
# #             - But **only extract the most recent / ending column** (usually rightmost) and name it **"pdf_amount"**
# #             - Ignore / do not create columns for prior year, current year additions, etc. → focus only on **ending balance** amount

# #             5. Number cleaning rules:
# #             - Remove "$", ",", thousands separators
# #             - Convert "(123,456)" → "-123456"
# #             - "-" or "—" or blank → "0"
# #             - Return all values as **strings** (not numbers)

# #             6. Output format — ONLY valid JSON inside ```json … ```
# #             {{
# #                 "columns": ["pdf_amount"],
# #                 "tables": [
# #                 {{"section": "Capital assets not being depreciated", "label": "Land", "values": ["98905"]}},
# #                 {{"section": "Capital assets not being depreciated", "label": "Total capital assets not being depreciated", "values": ["98905"]}},
# #                 {{"section": "Capital assets being depreciated", "label": "Rental dwellings and other structures", "values": ["12780786"]}},
# #                 ...
# #                 {{"section": "Less: accumulated depreciation", "label": "Rental dwellings and other structures", "values": ["-3101453"]}},
# #                 ...
# #                 {{"section": "", "label": "Component unit capital assets, net", "values": ["9986475"]}}
# #                 ]
# #             }}

# #             Rules for which rows to include:
# #             - Include **asset classes** (Land, Rental dwellings…, Furniture and equipment…)
# #             - Include **accumulated depreciation per class** if shown separately
# #             - Include **section subtotals** only if they say "Total … not being depreciated" or similar
# #             - Include **final net total(s)** (usually at bottom, contains "net")
# #             - Skip intermediate subtotals like "Total capital assets being depreciated" unless they are the only total present

# #             Return ONLY the JSON. No explanation, no extra text.
# #             """

# #         messages = [ChatMessage(role="user", content=prompt)]
# #         response = mistral_client.chat(
# #             model="mistral-large-2411",
# #             messages=messages
# #         )
# #         response_content = response.choices[0].message.content
# #         logger.debug(f"Mistral AI Response (Table Extraction): {response_content}")

# #         json_match = re.search(r'```json\s*(.*?)\s*```', response_content, re.DOTALL)
# #         if json_match:
# #             json_str = json_match.group(1)
# #         else:
# #             json_str = response_content

# #         table_data = json.loads(json_str)
# #         if not isinstance(table_data, dict) or "columns" not in table_data or "tables" not in table_data:
# #             raise ValueError("Mistral AI response does not contain the expected 'columns' and 'tables' keys")
# #         return table_data
# #     except json.JSONDecodeError as e:
# #         logger.error(f"JSONDecodeError in extract_table_with_mistral: {str(e)}")
# #         return {"error": f"Failed to parse Mistral AI response as JSON: {str(e)}", "raw_response": response_content}
# #     except Exception as e:
# #         logger.error(f"Exception in extract_table_with_mistral: {str(e)}")
# #         return {"error": f"Failed to extract table with Mistral AI: {str(e)}", "raw_response": response_content}

# def extract_table_with_gemini(raw_text):
#     try:
#         prompt = f"""
#         You are an expert in extracting table data from raw text. Given the following raw text extracted from a PDF, identify and extract the table data into a structured JSON format. Follow these steps:

#         1. **Identify the Table Structure**:
#         - Locate the table within the text. The table may have any number of columns (e.g., 1, 2, 3, or more).
#         - Identify the column names from the table header line, which is typically the line immediately before the data rows.
#         - The header line may contain space-separated column names, such as years (e.g., "2022 2021") or descriptive labels (e.g., "Column1 Column2 Column3").
#         - If multiple columns appear to be years (e.g., "2023", "2022", "2021"), **retain only the most recent year column based on numerical order**, and **rename it to "pdf_amount"**.
#         - If the header is ambiguous, infer the column names based on the context of the data rows.
#         - Do not assume any fixed number of columns or specific column names; detect them entirely from the text.

#         2. **Identify Rows and Sections**:
#         - Identify rows grouped under sections. Sections are indicated by lines matching the following patterns (case-insensitive, allowing for minor variations like extra spaces or punctuation):
#             - "Capital assets not being depreciated" or "Capital assets, not being depreciated" or "Property and equipment not being depreciated" (e.g., matches "Capital assets not being depreciated:", "Capital assets, not being depreciated").
#             - "Capital assets being depreciated" or "Capital assets, being depreciated" or "Property and equipment being depreciated" (e.g., matches "Capital assets, being depreciated:", "Property and equipment being depreciated", "Capital assets being depreciated:").
#             - "Less: accumulated depreciation" (e.g., matches "Less: accumulated depreciation:", "Less: accumulated depreciation for:", "Less: accumulated depreciation and amortization").
#         - Normalize section names to the following standard names:
#             - For lines matching "Capital assets not being depreciated" or "Capital assets, not being depreciated" or "Property and equipment not being depreciated", use "Capital assets not being depreciated" as the section name.
#             - For lines matching "Capital assets being depreciated" or "Capital assets, being depreciated" or "Property and equipment being depreciated", use "Capital assets being depreciated" as the section name.
#             - For lines matching "Less: accumulated depreciation" (with any suffix like "for" or "and amortization"), use "Less: accumulated depreciation" as the section name.
#         - Each row should have a label (e.g., "Furniture, fixtures, & equipment", "Land") followed by values corresponding to each column.
#         - Rows without a label (e.g., total rows) should have an empty string as the label ("").
#         - If a line does not match any section pattern but contains data (e.g., a row with a label and values), assign it to the last detected section.
#         - For rows with labels containing "Total" and ending with "net" (e.g., "Total capital assets, net", "Total property and equipment, net", "Component unit capital assets, net"), assign an empty section name ("").

#         3. **Skip Intermediate Totals**:
#         - If a row represents an intermediate total (e.g., "Total property and equipment", "Total capital assets, not being depreciated"), skip it.
#         - Intermediate totals can be identified by labels containing "Total" but not ending with "net".
#         - Keep the final net total row (e.g., "Total property and equipment, net", "Total capital assets, net") as it represents the final calculated value after adjustments, but assign it an empty section name ("").
#         - For example, in a section with rows like "Computer", "Website development", "Total property and equipment", "Less: accumulated depreciation", and "Total property and equipment, net", you should include only "Computer", "Website development", "Less: accumulated depreciation", and "Total property and equipment, net", skipping "Total property and equipment", and assign "Total property and equipment, net" to an empty section ("").

#         4. **Clean the Data**:
#         - Clean up the numbers by removing dollar signs, commas, and converting parentheses to negative values (e.g., (16,974) to -16974).
#         - Treat '-' as 0.
#         - Ensure all values are returned as strings.

#         5. **Return the Data in JSON Format**:
#         - Return a JSON object with two keys:
#             - `"columns"`: a list with a single value: `"pdf_amount"`.
#             - `"tables"`: a list of objects with keys "section", "label", and "values" (where "values" is a single-element list containing the amount for the "pdf_amount" column).
#         - Ensure the response is a valid JSON string, enclosed in triple backticks with the language identifier 'json' (e.g., ```json ... ```).
#         - Do not include any text outside the JSON structure. Ensure the JSON is properly formatted with correct syntax.

#         Example output:
#         ```json
#         {{
#             "columns": ["pdf_amount"],
#             "tables": [
#                 {{"section": "Capital assets not being depreciated", "label": "Land", "values": ["5000"]}},
#                 {{"section": "Capital assets being depreciated", "label": "Furniture", "values": ["5000"]}},
#                 {{"section": "Capital assets being depreciated", "label": "Equipment", "values": ["3000"]}},
#                 {{"section": "Less: accumulated depreciation", "label": "Rental dwellings and other structures", "values": ["-1000"]}},
#                 {{"section": "", "label": "Total capital assets, net", "values": ["7000"]}}
#             ]
#         }}


#         ```

#         If no table is found, return an empty structure:
#         ```json
#         {{
#             "columns": [],
#             "tables": []
#         }}
#         ```

#         Raw text:
#         {raw_text}
#         """
        
#         response = gemini_model.generate_content(prompt)
#         response_content = response.text.strip()
#         logger.debug(f"Gemini AI Response (Table Extraction): {response_content}")

#         json_match = re.search(r'```json\s*(.*?)\s*```', response_content, re.DOTALL)
#         if json_match:
#             json_str = json_match.group(1)
#         else:
#             json_str = response_content

#         table_data = json.loads(json_str)
#         if not isinstance(table_data, dict) or "columns" not in table_data or "tables" not in table_data:
#             raise ValueError("Gemini AI response does not contain the expected 'columns' and 'tables' keys")
#         return table_data
#     except json.JSONDecodeError as e:
#         logger.error(f"JSONDecodeError in extract_table_with_gemini: {str(e)}")
#         return {"error": f"Failed to parse Gemini AI response as JSON: {str(e)}", "raw_response": response_content}
#     except Exception as e:
#         logger.error(f"Exception in extract_table_with_gemini: {str(e)}")
#         return {"error": f"Failed to extract table with Gemini AI: {str(e)}", "raw_response": response_content}


# def preprocess_excel_data(excel_data):
#     try:
#         df = pd.DataFrame(excel_data)
#         df['AMOUNTS'] = pd.to_numeric(
#             df['AMOUNTS'].replace({',': '', r'\$': '', r'\(': '-', r'\)': '', ' ': ''}, regex=True),
#             errors='coerce'
#         ).fillna(0)

#         dep_amort_mask = df['GL_CODE'].str.contains('Accumulated Amortization|Accumulated Depreciation', case=False, na=False)
#         dep_amort_rows = df[dep_amort_mask]
#         other_rows = df[~dep_amort_mask]

#         processed_data = other_rows.to_dict(orient='records')
#         if not dep_amort_rows.empty:
#             combined_row = {
#                 'GL_CODE': 'Accumulated Depreciation and Amortization',
#                 'ACCOUNT_TYPE': dep_amort_rows['ACCOUNT_TYPE'].iloc[0] if not dep_amort_rows['ACCOUNT_TYPE'].empty else '',
#                 'AMOUNTS': dep_amort_rows['AMOUNTS'].sum(),
#                 'DATE': dep_amort_rows['DATE'].iloc[0] if not dep_amort_rows['DATE'].empty else ''
#             }
#             processed_data.append(combined_row)
#         return processed_data
#     except Exception as e:
#         logger.error(f"Exception in preprocess_excel_data: {str(e)}")
#         return excel_data

# # In variance_utils.py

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
#             cleaned_mapping = {k: [v for v in vals if v != "NO_MATCH"] for k, vals in mapping.items() if any(vv != "NO_MATCH" for vv in vals)}
            
#             print(f"Gemini PDF to GL mapping: \n{cleaned_mapping}")
#             logger.info(f"Gemini PDF to GL mapping: \n{cleaned_mapping}")
#             return cleaned_mapping
#         else:
#             print("Gemini did not return valid JSON. Raw output:")
#             print(text)
#             return {}
#     except Exception as e:
#         print(f"Gemini mapping failed: {e}")
#         return {}

# def calculate_variance(gl_df=None, pdf_df=None, mapping: dict = None):
#     """
#     Now uses a proper mapping (from Gemini) instead of fuzzy word matching.
#     Skips matching for known total/summary lines like 'Total capital assets, net'.
#     """
#     results = []
#     if isinstance(gl_df, list):
#         gl_df = pd.DataFrame(gl_df)
#     if isinstance(pdf_df, list):
#         pdf_df = pd.DataFrame(pdf_df)

#     # === BLOCKLIST: Descriptions that are totals/net lines → NO GL matching ===
#     SKIP_PHRASES = [
#         "total capital assets being depreciated, net",
#         "total capital assets, net",
#         "total capital assets being depreciated net",
#         "component unit capital assets, net",
#         "capital assets, net",
#         "total property, plant and equipment, net",
#         "total fixed assets, net",
#         "net capital assets",
#         "total depreciable assets, net",
#         "total capital assets, depreciated net",
#     ]

#     def is_skip_line(desc):
#         if not desc:
#             return False
#         desc_lower = desc.lower().strip()
#         return any(phrase in desc_lower for phrase in SKIP_PHRASES)

#     # Clean GL amounts
#     gl_df["AMOUNTS"] = pd.to_numeric(
#         gl_df["AMOUNTS"].astype(str).str.replace(r"[,$()]", "", regex=True),
#         errors="coerce"
#     ).fillna(0)

#     # Normalize text for comparison
#     def norm(text):
#         return re.sub(r"[^a-z0-9]", "", str(text).lower()) if pd.notna(text) else ""

#     gl_df["norm_desc"] = gl_df["ACCOUNT_DESCRIPTION"].apply(norm)

#     # Build lookup: normalized GL desc → list of rows
#     gl_lookup = {}
#     for _, row in gl_df.iterrows():
#         key = norm(row["ACCOUNT_DESCRIPTION"])
#         gl_lookup.setdefault(key, []).append(row)

#     last_section = None

#     for _, pdf_row in pdf_df.iterrows():
#         pdf_desc = str(pdf_row.get("Description") or pdf_row.get("description", "") or "").strip()
#         section = str(pdf_row.get("section") or pdf_row.get("Section", "") or "").strip()
#         pdf_amt = float(pdf_row.get("pdf_amount") or 0)

#         # Section header
#         if section and section != last_section:
#             results.append({
#                 "GL_CODE": None,
#                 "Section": section,
#                 "Description": f"── {section} ──",
#                 "PY_Report Beginning": None,
#                 "Beginning as per GL": None,
#                 "Variance(PY v.s. GL)": None,
#                 "Additions": None
#             })
#             last_section = section

#         # === SKIP MATCHING FOR TOTAL/NET LINES ===
#         if is_skip_line(pdf_desc):
#             results.append({
#                 "GL_CODE": "—",
#                 "Section": section,
#                 "Description": pdf_desc,
#                 "PY_Report Beginning": round(pdf_amt, 2),
#                 "Beginning as per GL": 0.0,
#                 "Variance(PY v.s. GL)": round(-pdf_amt, 2),  # or leave as None if preferred
#                 "Additions": 0
#             })
#             continue  # ← Important: skip all matching logic below

#         matched_codes = set()
#         total_excel = 0.0

#         # PRIMARY: Use Gemini-generated mapping
#         if mapping and pdf_desc in mapping:
#             target_gl_descs = mapping[pdf_desc]
#             for target in target_gl_descs:
#                 target_norm = norm(target)
#                 for gl_norm, rows in gl_lookup.items():
#                     if (target_norm in gl_norm or 
#                         gl_norm in target_norm or 
#                         any(word in gl_norm for word in target_norm.split())):
#                         for row in rows:
#                             desc_lower = str(row["ACCOUNT_DESCRIPTION"]).lower()

#                             # Section-based filtering for accum dep
#                             is_accum = any(k in desc_lower for k in ["accumulated", "depreciation", "amortization", "acc dep"])
#                             if "less: accumulated depreciation" in section.lower() and not is_accum:
#                                 continue
#                             if "being depreciated" in section.lower() and is_accum:
#                                 continue

#                             matched_codes.add(str(row["GL_CODE"]).strip())
#                             total_excel += float(row["AMOUNTS"])

#         # FALLBACK: Only if mapping gave nothing and not using mapping
#         elif not matched_codes and not mapping:
#             words = set(re.findall(r"\w+", pdf_desc.lower()))
#             for _, row in gl_df.iterrows():
#                 gl_words = set(re.findall(r"\w+", str(row["ACCOUNT_DESCRIPTION"]).lower()))
#                 if words & gl_words:
#                     desc_lower = str(row["ACCOUNT_DESCRIPTION"]).lower()
#                     is_accum = any(k in desc_lower for k in ["accumulated", "depreciation", "amortization"])
#                     if "less: accumulated depreciation" in section.lower() and not is_accum:
#                         continue
#                     if "being depreciated" in section.lower() and is_accum:
#                         continue
#                     matched_codes.add(str(row["GL_CODE"]).strip())
#                     total_excel += float(row["AMOUNTS"])

#         variance = total_excel - pdf_amt

#         results.append({
#             "GL_CODE": ", ".join(sorted(matched_codes)) if matched_codes else "—",
#             "Section": section,
#             "Description": pdf_desc,
#             "PY_Report Beginning": round(pdf_amt, 2),
#             "Beginning as per GL": round(total_excel, 2),
#             "Variance(PY v.s. GL)": round(variance, 2),
#             "Additions": 0
#         })

#     return {"variances": results}



import re
import json
import pandas as pd
import logging
import os
from dotenv import load_dotenv
import google.generativeai as genai


# Configure logging
logger = logging.getLogger(__name__)

# Load environment variables from .env file
load_dotenv()

# Configure Gemini
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

gemini_model = genai.GenerativeModel("gemini-2.5-flash")  # or gemini-1.5-flash for speed


def extract_table_with_gemini(raw_text):
    try:
        prompt = f"""
        You are an expert in extracting table data from raw text. Given the following raw text extracted from a PDF, identify and extract the table data into a structured JSON format. Follow these steps:

        1. **Identify the Table Structure**:
        - Locate the table within the text. The table may have any number of columns (e.g., 1, 2, 3, or more).
        - Identify the column names from the table header line, which is typically the line immediately before the data rows.
        - The header line may contain space-separated column names, such as years (e.g., "2022 2021") or descriptive labels (e.g., "Column1 Column2 Column3").
        - If multiple columns appear to be years (e.g., "2023", "2022", "2021"), **retain only the most recent year column based on numerical order**, and **rename it to "pdf_amount"**.
        - If the header is ambiguous, infer the column names based on the context of the data rows.
        - Do not assume any fixed number of columns or specific column names; detect them entirely from the text.

        2. **Identify Rows and Sections**:
        - Identify rows grouped under sections. Sections are indicated by lines matching the following patterns (case-insensitive, allowing for minor variations like extra spaces or punctuation):
            - "Capital assets not being depreciated" or "Capital assets, not being depreciated" or "Property and equipment not being depreciated" (e.g., matches "Capital assets not being depreciated:", "Capital assets, not being depreciated").
            - "Capital assets being depreciated" or "Capital assets, being depreciated" or "Property and equipment being depreciated" (e.g., matches "Capital assets, being depreciated:", "Property and equipment being depreciated", "Capital assets being depreciated:").
            - "Less: accumulated depreciation" (e.g., matches "Less: accumulated depreciation:", "Less: accumulated depreciation for:", "Less: accumulated depreciation and amortization").
        - Normalize section names to the following standard names:
            - For lines matching "Capital assets not being depreciated" or "Capital assets, not being depreciated" or "Property and equipment not being depreciated", use "Capital assets not being depreciated" as the section name.
            - For lines matching "Capital assets being depreciated" or "Capital assets, being depreciated" or "Property and equipment being depreciated", use "Capital assets being depreciated" as the section name.
            - For lines matching "Less: accumulated depreciation" (with any suffix like "for" or "and amortization"), use "Less: accumulated depreciation" as the section name.
        - Each row should have a label (e.g., "Furniture, fixtures, & equipment", "Land") followed by values corresponding to each column.
        - Rows without a label (e.g., total rows) should have an empty string as the label ("").
        - If a line does not match any section pattern but contains data (e.g., a row with a label and values), assign it to the last detected section.
        - For rows with labels containing "Total" and ending with "net" (e.g., "Total capital assets, net", "Total property and equipment, net", "Component unit capital assets, net"), assign an empty section name ("").

        3. **Skip Intermediate Totals**:
        - If a row represents an intermediate total (e.g., "Total property and equipment", "Total capital assets, not being depreciated"), skip it.
        - Intermediate totals can be identified by labels containing "Total" but not ending with "net".
        - Keep the final net total row (e.g., "Total property and equipment, net", "Total capital assets, net") as it represents the final calculated value after adjustments, but assign it an empty section name ("").
        - For example, in a section with rows like "Computer", "Website development", "Total property and equipment", "Less: accumulated depreciation", and "Total property and equipment, net", you should include only "Computer", "Website development", "Less: accumulated depreciation", and "Total property and equipment, net", skipping "Total property and equipment", and assign "Total property and equipment, net" to an empty section ("").

        4. **Clean the Data**:
        - Clean up the numbers by removing dollar signs, commas, and converting parentheses to negative values (e.g., (16,974) to -16974).
        - Treat '-' as 0.
        - Ensure all values are returned as strings.

        5. **Return the Data in JSON Format**:
        - Return a JSON object with two keys:
            - `"columns"`: a list with a single value: `"pdf_amount"`.
            - `"tables"`: a list of objects with keys "section", "label", and "values" (where "values" is a single-element list containing the amount for the "pdf_amount" column).
        - Ensure the response is a valid JSON string, enclosed in triple backticks with the language identifier 'json' (e.g., ```json ... ```).
        - Do not include any text outside the JSON structure. Ensure the JSON is properly formatted with correct syntax.

        Example output:
        ```json
        {{
            "columns": ["pdf_amount"],
            "tables": [
                {{"section": "Capital assets not being depreciated", "label": "Land", "values": ["5000"]}},
                {{"section": "Capital assets being depreciated", "label": "Furniture", "values": ["5000"]}},
                {{"section": "Capital assets being depreciated", "label": "Equipment", "values": ["3000"]}},
                {{"section": "Less: accumulated depreciation", "label": "Rental dwellings and other structures", "values": ["-1000"]}},
                {{"section": "", "label": "Total capital assets, net", "values": ["7000"]}}
            ]
        }}


        ```

        If no table is found, return an empty structure:
        ```json
        {{
            "columns": [],
            "tables": []
        }}
        ```

        Raw text:
        {raw_text}
        """
        
        response = gemini_model.generate_content(prompt)
        response_content = response.text.strip()
        logger.debug(f"Gemini AI Response (Table Extraction): {response_content}")

        json_match = re.search(r'```json\s*(.*?)\s*```', response_content, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            json_str = response_content

        table_data = json.loads(json_str)
        if not isinstance(table_data, dict) or "columns" not in table_data or "tables" not in table_data:
            raise ValueError("Gemini AI response does not contain the expected 'columns' and 'tables' keys")
        return table_data
    except json.JSONDecodeError as e:
        logger.error(f"JSONDecodeError in extract_table_with_gemini: {str(e)}")
        return {"error": f"Failed to parse Gemini AI response as JSON: {str(e)}", "raw_response": response_content}
    except Exception as e:
        logger.error(f"Exception in extract_table_with_gemini: {str(e)}")
        return {"error": f"Failed to extract table with Gemini AI: {str(e)}", "raw_response": response_content}

def preprocess_excel_data(excel_data):
    try:
        df = pd.DataFrame(excel_data)
        df['AMOUNTS'] = pd.to_numeric(
            df['AMOUNTS'].replace({',': '', r'\$': '', r'\(': '-', r'\)': '', ' ': ''}, regex=True),
            errors='coerce'
        ).fillna(0)

        dep_amort_mask = df['GL_CODE'].str.contains('Accumulated Amortization|Accumulated Depreciation', case=False, na=False)
        dep_amort_rows = df[dep_amort_mask]
        other_rows = df[~dep_amort_mask]

        processed_data = other_rows.to_dict(orient='records')
        if not dep_amort_rows.empty:
            combined_row = {
                'GL_CODE': 'Accumulated Depreciation and Amortization',
                'ACCOUNT_TYPE': dep_amort_rows['ACCOUNT_TYPE'].iloc[0] if not dep_amort_rows['ACCOUNT_TYPE'].empty else '',
                'AMOUNTS': dep_amort_rows['AMOUNTS'].sum(),
                'DATE': dep_amort_rows['DATE'].iloc[0] if not dep_amort_rows['DATE'].empty else ''
            }
            processed_data.append(combined_row)
        return processed_data
    except Exception as e:
        logger.error(f"Exception in preprocess_excel_data: {str(e)}")
        return excel_data

# In variance_utils.py

def generate_pdf_to_gl_mapping_with_gemini(pdf_descriptions: list[str], gl_descriptions: list[str]) -> dict:
    """
    Uses Gemini to create a high-accuracy mapping from PDF capital asset categories
    to GL ACCOUNT_DESCRIPTION(s).
    Returns: {"Furniture and fixtures": ["Furniture & Fixtures", "Office Furniture - Admin"], ...}
    """
    pdf_unique = [d.strip() for d in pdf_descriptions if d.strip()]
    gl_unique = [d.strip() for d in gl_descriptions if d.strip() and pd.notna(d)]

    prompt = f"""
    You are an expert forensic auditor specializing in fixed asset rollforwards and financial statement tie-outs.

    Below are the **exact line item descriptions** from the audited financial statement note (PDF):

    PDF_LINES:
    {json.dumps(pdf_unique, indent=2)}

    Below are **all unique GL account descriptions** from the client's general ledger / trial balance:

    GL_ACCOUNTS:
    {json.dumps(gl_unique, indent=2)}

    Your task:
    For **every** PDF line above, determine which GL account(s) it corresponds to.
    - One PDF line can map to multiple GL accounts (common).
    - Use exact or very close matches (ignore case, punctuation, minor word differences like "Equipment" vs "Equip").
    - If no reasonable match exists, use "NO_MATCH".

    Return ONLY a valid JSON object (no extra text, no markdown):

    {{
    "Land": ["Land", "Real Estate - Land"],
    "Buildings": ["Building", "Building Improvements"],
    "Furniture and fixtures": ["Furniture & Fixtures", "Office Furniture"],
    "Computer equipment": ["Computer Hardware", "Laptops & Desktops"],
    "Vehicles": ["Company Vehicles", "Automobiles"],
    "Leasehold improvements": ["Leasehold Improvements - NYC Office"],
    "Construction in progress": ["CIP - New Warehouse"],
    "Less: accumulated depreciation": ["Accumulated Depreciation - Furniture", "Acc Dep - Equipment", "Accumulated Amortization"]
    }}

    PDF lines to map (do not skip any):
    {json.dumps(pdf_unique, indent=2)}
    """

    try:
        response = gemini_model.generate_content(
            prompt
        )
        text = response.text.strip()

        # Extract JSON block
        json_match = re.search(r"\{.*\}", text, re.DOTALL)
        if json_match:
            mapping = json.loads(json_match.group(0))
            # Filter out any NO_MATCH entries optionally
            # cleaned_mapping = {k: [v for v in vals if v != "NO_MATCH"] for k, vals in mapping.items() if any(vv != "NO_MATCH" for vv in vals)}
            
            cleaned_mapping = {
                k: [v for v in (vals if isinstance(vals, list) else [vals]) if v != "NO_MATCH"]
                for k, vals in mapping.items()
                if any(v != "NO_MATCH" for v in (vals if isinstance(vals, list) else [vals]))
            }

            print(f"Gemini PDF to GL mapping: \n{cleaned_mapping}")
            logger.info(f"Gemini PDF to GL mapping: \n{cleaned_mapping}")
            return cleaned_mapping
        else:
            print("Gemini did not return valid JSON. Raw output:")
            print(text)
            return {}
    except Exception as e:
        print(f"Gemini mapping failed: {e}")
        return {}


def generate_pdf_to_listing_mapping_with_gemini(pdf_descriptions: list[str], listing_categories: list[str]) -> dict:
    """
    Uses Gemini to create a mapping from PDF audit categories to Excel asset listing categories.
    This is separate from the GL mapping and specifically for matching against the asset_listing.xlsx file.
    
    Returns: {"Mutual Help dwellings": ["Building and Improvement"], 
              "Rental dwellings and other structures": ["Building and Improvement", "Leasehold Improvements"], 
              "Furniture, equipment, and vehicles": ["Furniture and Fixtures", "Office Equipment", "Vehicles"], ...}
    """
    pdf_unique = [d.strip() for d in pdf_descriptions if d.strip()]
    listing_unique = [d.strip() for d in listing_categories if d.strip() and pd.notna(d)]

    prompt = f"""
    You are an expert forensic auditor specializing in capital asset classifications.

    Below are the **audit category descriptions** from the financial statement note (PDF):

    PDF_AUDIT_CATEGORIES:
    {json.dumps(pdf_unique, indent=2)}

    Below are **all unique category names** from the client's detailed asset listing Excel file:

    EXCEL_ASSET_CATEGORIES:
    {json.dumps(listing_unique, indent=2)}

    Your task:
    For **every** PDF audit category above, determine which Excel asset category/categories it corresponds to.
    - One PDF category can map to multiple Excel categories (very common).
    - Use semantic matching - understand what types of assets belong together:
      * "Mutual Help dwellings" or "Rental dwellings" would map to building-related categories
      * "Furniture, equipment, and vehicles" would map to furniture, office equipment, machinery, and vehicle categories
      * "Furniture and equipment" (without vehicles) would map to furniture and office equipment, but NOT vehicles
      * "Land" maps to land categories
      * "Intangible assets" maps to intangible or software categories
    - Match based on the nature of the asset, not exact text matching
    - If no reasonable match exists, use "NO_MATCH"
    - Be inclusive - if an asset type could reasonably belong to an audit category, include it

    Return ONLY a valid JSON object (no extra text, no markdown):

    {{
    "Mutual Help dwellings": ["Building and Improvement", "Leasehold Improvements"],
    "Rental dwellings and other structures": ["Building and Improvement", "Leasehold Improvements"],
    "Furniture, equipment, and vehicles": ["Furniture and Fixtures", "Office Equipment", "Computer and IT Equipment", "Machinery", "Vehicles"],
    "Furniture, equipment and vehicles": ["Furniture and Fixtures", "Office Equipment", "Computer and IT Equipment", "Machinery", "Vehicles"],
    "Furniture and equipment": ["Furniture and Fixtures", "Office Equipment", "Computer and IT Equipment", "Machinery"],
    "Vehicles": ["Vehicles"],
    "Land": ["Land"],
    "Intangible assets": ["Intangible Assets"]
    }}

    PDF audit categories to map (do not skip any):
    {json.dumps(pdf_unique, indent=2)}
    """

    try:
        response = gemini_model.generate_content(
            prompt
        )
        text = response.text.strip()

        # Extract JSON block
        json_match = re.search(r"\{.*\}", text, re.DOTALL)
        if json_match:
            mapping = json.loads(json_match.group(0))
            # Filter out any NO_MATCH entries
            cleaned_mapping = {k: [v for v in vals if v != "NO_MATCH"] for k, vals in mapping.items() if any(vv != "NO_MATCH" for vv in vals)}
            
            print(f"Gemini PDF to Asset Listing mapping: \n{cleaned_mapping}")
            logger.info(f"Gemini PDF to Asset Listing mapping: \n{cleaned_mapping}")
            return cleaned_mapping
        else:
            print("Gemini did not return valid JSON. Raw output:")
            print(text)
            return {}
    except Exception as e:
        print(f"Gemini asset listing mapping failed: {e}")
        return {}

def calculate_variance(gl_df=None, pdf_df=None, mapping: dict = None):
    """
    Now uses a proper mapping (from Gemini) instead of fuzzy word matching.
    Skips matching for known total/summary lines like 'Total capital assets, net'.
    """
    results = []
    if isinstance(gl_df, list):
        gl_df = pd.DataFrame(gl_df)
    if isinstance(pdf_df, list):
        pdf_df = pd.DataFrame(pdf_df)

    # === BLOCKLIST: Descriptions that are totals/net lines → NO GL matching ===
    SKIP_PHRASES = [
        "total capital assets being depreciated, net",
        "total capital assets, net",
        "total capital assets being depreciated net",
        "component unit capital assets, net",
        "capital assets, net",
        "total property, plant and equipment, net",
        "total fixed assets, net",
        "net capital assets",
        "total depreciable assets, net",
        "total capital assets, depreciated net",
    ]

    def is_skip_line(desc):
        if not desc:
            return False
        desc_lower = desc.lower().strip()
        return any(phrase in desc_lower for phrase in SKIP_PHRASES)

    # Clean GL amounts
    gl_df["AMOUNTS"] = pd.to_numeric(
        gl_df["AMOUNTS"].astype(str).str.replace(r"[,$()]", "", regex=True),
        errors="coerce"
    ).fillna(0)

    # Normalize text for comparison
    def norm(text):
        return re.sub(r"[^a-z0-9]", "", str(text).lower()) if pd.notna(text) else ""

    gl_df["norm_desc"] = gl_df["ACCOUNT_DESCRIPTION"].apply(norm)

    # Build lookup: normalized GL desc → list of rows
    gl_lookup = {}
    for _, row in gl_df.iterrows():
        key = norm(row["ACCOUNT_DESCRIPTION"])
        gl_lookup.setdefault(key, []).append(row)

    last_section = None

    for _, pdf_row in pdf_df.iterrows():
        pdf_desc = str(pdf_row.get("Description") or pdf_row.get("description", "") or "").strip()
        section = str(pdf_row.get("section") or pdf_row.get("Section", "") or "").strip()
        pdf_amt = float(pdf_row.get("pdf_amount") or 0)

        # Section header
        if section and section != last_section:
            results.append({
                "GL_CODE": None,
                "Section": section,
                "Description": f"── {section} ──",
                "PY_Report Beginning": None,
                "Beginning as per GL": None,
                "Variance(PY v.s. GL)": None,
                "Additions": None
            })
            last_section = section

        # === SKIP MATCHING FOR TOTAL/NET LINES ===
        if is_skip_line(pdf_desc):
            results.append({
                "GL_CODE": "—",
                "Section": section,
                "Description": pdf_desc,
                "PY_Report Beginning": round(pdf_amt, 2),
                "Beginning as per GL": 0.0,
                "Variance(PY v.s. GL)": round(-pdf_amt, 2),  # or leave as None if preferred
                "Additions": 0
            })
            continue  # ← Important: skip all matching logic below

        matched_codes = set()
        total_excel = 0.0

        # PRIMARY: Use Gemini-generated mapping
        if mapping and pdf_desc in mapping:
            target_gl_descs = mapping[pdf_desc]
            for target in target_gl_descs:
                target_norm = norm(target)
                for gl_norm, rows in gl_lookup.items():
                    if (target_norm in gl_norm or 
                        gl_norm in target_norm or 
                        any(word in gl_norm for word in target_norm.split())):
                        for row in rows:
                            desc_lower = str(row["ACCOUNT_DESCRIPTION"]).lower()

                            # Section-based filtering for accum dep
                            is_accum = any(k in desc_lower for k in ["accumulated", "depreciation", "amortization", "acc dep"])
                            if "less: accumulated depreciation" in section.lower() and not is_accum:
                                continue
                            if "being depreciated" in section.lower() and is_accum:
                                continue

                            matched_codes.add(str(row["GL_CODE"]).strip())
                            total_excel += float(row["AMOUNTS"])

        # FALLBACK: Only if mapping gave nothing and not using mapping
        elif not matched_codes and not mapping:
            words = set(re.findall(r"\w+", pdf_desc.lower()))
            for _, row in gl_df.iterrows():
                gl_words = set(re.findall(r"\w+", str(row["ACCOUNT_DESCRIPTION"]).lower()))
                if words & gl_words:
                    desc_lower = str(row["ACCOUNT_DESCRIPTION"]).lower()
                    is_accum = any(k in desc_lower for k in ["accumulated", "depreciation", "amortization"])
                    if "less: accumulated depreciation" in section.lower() and not is_accum:
                        continue
                    if "being depreciated" in section.lower() and is_accum:
                        continue
                    matched_codes.add(str(row["GL_CODE"]).strip())
                    total_excel += float(row["AMOUNTS"])

        variance = total_excel - pdf_amt

        results.append({
            "GL_CODE": ", ".join(sorted(matched_codes)) if matched_codes else "—",
            "Section": section,
            "Description": pdf_desc,
            "PY_Report Beginning": round(pdf_amt, 2),
            "Beginning as per GL": round(total_excel, 2),
            "Variance(PY v.s. GL)": round(variance, 2),
            "Additions": 0
        })

    return {"variances": results}

