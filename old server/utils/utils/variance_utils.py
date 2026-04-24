import re
import json
import pandas as pd
import logging
import os
from dotenv import load_dotenv
from mistralai.client import MistralClient
from mistralai.models.chat_completion import ChatMessage

# Configure logging
logger = logging.getLogger(__name__)

# MISTRAL_API_KEY = "9bpAjoDmxIZNUPe1c93n7XLr9A2opkWK"

# Load environment variables from .env file
load_dotenv()

# Retrieve Gemini API key from environment variables
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")

# MISTRAL_API_KEY = "9bpAjoDmxIZNUPe1c93n7XLr9A2opkWK"
mistral_client = MistralClient(api_key=MISTRAL_API_KEY)

mistral_client = MistralClient(api_key=MISTRAL_API_KEY)


def extract_table_with_mistral(raw_text):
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
            - "Capital assets, being depreciated" or "Property and equipment being depreciated" (e.g., matches "Capital assets, being depreciated:", "Property and equipment being depreciated").
            - "Less: accumulated depreciation" (e.g., matches "Less: accumulated depreciation:", "Less: accumulated depreciation for:", "Less: accumulated depreciation and amortization").
        - Normalize section names to the following standard names:
            - For lines matching "Capital assets, being depreciated" or "Property and equipment being depreciated", use "Capital assets, being depreciated" as the section name.
            - For lines matching "Less: accumulated depreciation" (with any suffix like "for" or "and amortization"), use "Less: accumulated depreciation" as the section name.
        - Each row should have a label (e.g., "Furniture, fixtures, & equipment", "Land") followed by values corresponding to each column.
        - Rows without a label (e.g., total rows) should have an empty string as the label ("").
        - If a line does not match any section pattern but contains data (e.g., a row with a label and values), assign it to the last detected section.
        - For rows with labels containing "Total" and ending with "net" (e.g., "Total capital assets, net", "Total property and equipment, net"), assign an empty section name ("").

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
                {{"section": "Capital assets, being depreciated", "label": "Furniture", "values": ["5000"]}},
                {{"section": "Capital assets, being depreciated", "label": "Equipment", "values": ["3000"]}},
                {{"section": "Less: accumulated depreciation", "label": "Depreciation", "values": ["-1000"]}},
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
        messages = [ChatMessage(role="user", content=prompt)]
        response = mistral_client.chat(
            model="mistral-large-2411",
            messages=messages
        )
        response_content = response.choices[0].message.content
        logger.debug(f"Mistral AI Response (Table Extraction): {response_content}")

        json_match = re.search(r'```json\s*(.*?)\s*```', response_content, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            json_str = response_content

        table_data = json.loads(json_str)
        if not isinstance(table_data, dict) or "columns" not in table_data or "tables" not in table_data:
            raise ValueError("Mistral AI response does not contain the expected 'columns' and 'tables' keys")
        return table_data
    except json.JSONDecodeError as e:
        logger.error(f"JSONDecodeError in extract_table_with_mistral: {str(e)}")
        return {"error": f"Failed to parse Mistral AI response as JSON: {str(e)}", "raw_response": response_content}
    except Exception as e:
        logger.error(f"Exception in extract_table_with_mistral: {str(e)}")
        return {"error": f"Failed to extract table with Mistral AI: {str(e)}", "raw_response": response_content}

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

# def calculate_variance_with_mistral(gl_df=None, pdf_df=None):
#     results = []

#     # Ensure gl_df is a DataFrame
#     if isinstance(gl_df, list):
#         gl_df = pd.DataFrame(gl_df)
#     if isinstance(pdf_df, list):
#         pdf_df = pd.DataFrame(pdf_df)

#     def normalize_word(word):
#         # Remove trailing 's' for plural normalization
#         if word.endswith('s'):
#             return word[:-1]
#         return word

#     for _, pdf_row in pdf_df.iterrows():
#         pdf_desc = str(pdf_row.get("Description", "")).strip()
#         section = str(pdf_row.get("Section", "")).strip()
#         pdf_amt = float(pdf_row.get("pdf_amount", 0.0)) if pd.notnull(pdf_row.get("pdf_amount", 0.0)) else 0.0

#         matched_gl = None
#         excel_amt = None

#         # Tokenize and normalize PDF description into words (ignore case, ignore plural)
#         pdf_words = [normalize_word(w.lower()) for w in re.findall(r'\w+', pdf_desc)]

#         for _, gl_row in gl_df.iterrows():
#             gl_desc = str(gl_row.get("ACCOUNT_DESCRIPTION", "")).lower()
#             gl_code = str(gl_row.get("GL_CODE", "")).strip()
#             gl_amt = gl_row.get("AMOUNTS", 0.0)
#             is_acc_gl = "acc" in gl_desc

#             if section.lower() == "less: accumulated depreciation":
#                 if not is_acc_gl:
#                     continue
#             elif section.lower() == "capital assets, being depreciated":
#                 if is_acc_gl:
#                     continue

#             # Tokenize and normalize GL description
#             gl_words = [normalize_word(w) for w in re.findall(r'\w+', gl_desc)]

#             # Description word match (any word, ignoring plural)
#             if any(pdf_word in gl_words for pdf_word in pdf_words):
#                 matched_gl = gl_code
#                 excel_amt = gl_amt
#                 break  # Use first match only

#         results.append({
#             "GL_CODE": matched_gl if matched_gl else None,
#             "Section": section,
#             "Description": pdf_desc,
#             "pdf_amount": pdf_amt,
#             "excel_amount": excel_amt if excel_amt is not None else 0,
#             "variance": (excel_amt - pdf_amt) if excel_amt is not None else -pdf_amt,
#             "Additions": 0
#         })

#     return {"variances": results}

def calculate_variance_with_mistral(gl_df=None, pdf_df=None):
    results = []

    if isinstance(gl_df, list):
        gl_df = pd.DataFrame(gl_df)
    if isinstance(pdf_df, list):
        pdf_df = pd.DataFrame(pdf_df)

    def normalize_word(word):
        if word.endswith('s'):
            return word[:-1]
        return word

    last_section = None  # Track change in section

    for index, pdf_row in pdf_df.iterrows():
        pdf_desc = str(pdf_row.get("Description", "")).strip()
        section = str(pdf_row.get("Section", "")).strip()
        pdf_amt = float(pdf_row.get("pdf_amount", 0.0)) if pd.notnull(pdf_row.get("pdf_amount", 0.0)) else 0.0

        # Insert a "header" row above new sections
        if section != last_section:
            results.append({
                "Section": section,
                "GL_CODE": None,
                "Description": section,
                "pdf_amount": None,
                "excel_amount": None,
                "variance": None,
                "Additions": None
            })
            last_section = section

        matched_gl = None
        excel_amt = None
        pdf_words = [normalize_word(w.lower()) for w in re.findall(r'\w+', pdf_desc)]

        for _, gl_row in gl_df.iterrows():
            gl_desc = str(gl_row.get("ACCOUNT_DESCRIPTION", "")).lower()
            gl_code = str(gl_row.get("GL_CODE", "")).strip()
            gl_amt = gl_row.get("AMOUNTS", 0.0)
            is_acc_gl = "acc" in gl_desc

            if section.lower() == "less: accumulated depreciation":
                if not is_acc_gl:
                    continue
            elif section.lower() == "capital assets, being depreciated":
                if is_acc_gl:
                    continue

            gl_words = [normalize_word(w) for w in re.findall(r'\w+', gl_desc)]

            if any(pdf_word in gl_words for pdf_word in pdf_words):
                matched_gl = gl_code
                excel_amt = gl_amt
                break

        results.append({
            "GL_CODE": matched_gl if matched_gl else None,
            "Section": section,
            "Description": pdf_desc,
            "pdf_amount": pdf_amt,
            "excel_amount": excel_amt if excel_amt is not None else 0,
            "variance": (excel_amt - pdf_amt) if excel_amt is not None else -pdf_amt,
            "Additions": 0
        })

    return {"variances": results}
