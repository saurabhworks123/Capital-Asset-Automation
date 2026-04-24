import PyPDF2
import re
import pandas as pd
import logging
import tempfile
import pdfplumber
import os

# Configure logging
logger = logging.getLogger(__name__)

def extract_table_from_pdf(file_stream, search_terms):
    try:
        pdf_reader = PyPDF2.PdfReader(file_stream)
        text = "".join(page.extract_text() or "" for page in pdf_reader.pages)

        note_pattern = r"Note\s*(\d+)\s*[-–—:]\s*([^\n]+)"
        logger.info(f"Searching for notes with pattern: {note_pattern}")
        notes = [(match.start(), match.group(1), match.group(2).strip()) for match in re.finditer(note_pattern, text, re.IGNORECASE)]

        target_note = None
        target_note_number = None
        target_section_title = None
        for pos, note_number, section_title in notes:
            for term in search_terms:
                if re.search(term, section_title, re.IGNORECASE):
                    target_note = pos
                    target_note_number = note_number
                    target_section_title = section_title
                    break
            if target_note:
                break

        if not target_note:
            return {"error": "No section found with specified terms"}

        next_note_pos = len(text)
        next_note_number = "End of Document"
        for pos, num, _ in notes:
            if int(num) == int(target_note_number) + 1:
                next_note_pos = pos
                next_note_number = num
                break

        section_text = text[target_note:next_note_pos].strip()
        from .variance_utils import extract_table_with_gemini #extract_table_with_mistral
        table_data = extract_table_with_gemini(section_text)

        result = {
            "note_number": target_note_number,
            "section_title": target_section_title,
            "next_section": f"Note {next_note_number}",
        }
        logger.info(f"Extracted section: Note {target_note_number} - {target_section_title}")

        if isinstance(table_data, dict) and "error" in table_data:
            result["warning"] = table_data["error"]
            result["raw_text"] = section_text
        elif table_data and "columns" in table_data and "tables" in table_data:
            result["columns"] = table_data["columns"]
            result["tables"] = table_data["tables"]
            df_columns = ["Section", "Description"] + table_data["columns"]
            df_data = [[row["section"], row["label"]] + row["values"] for row in table_data["tables"]]
            df = pd.DataFrame(df_data, columns=df_columns)
            result["dataframe"] = df.to_dict(orient="records")
            sums = {}
            df_for_sums = df[~df["Description"].str.contains("total", case=False, na=False)]
            for col in table_data["columns"]:
                df_for_sums.loc[:, col] = pd.to_numeric(df_for_sums[col], errors='coerce')
                sum_value = df_for_sums[col].sum()
                sums[col] = int(sum_value) if not pd.isna(sum_value) else 0
            result["sums"] = sums
        else:
            result["warning"] = "No tables found in the specified section."
            result["raw_text"] = section_text

        return result
    except Exception as e:
        logger.error(f"Exception in extract_table_from_pdf: {str(e)}")
        return {"error": f"An error occurred: {str(e)}"}

# def convert_pdf_to_markdown(pdf_path):
#     try:
#         config = {"output_format": "markdown"}
#         config_parser = ConfigParser(config)
#         converter = PdfConverter(
#             config=config_parser.generate_config_dict(),
#             artifact_dict=create_model_dict(),
#             processor_list=config_parser.get_processors(),
#             renderer=config_parser.get_renderer(),
#             llm_service=config_parser.get_llm_service()
#         )
#         rendered = converter(pdf_path)
#         return rendered.markdown
#     except Exception as e:
#         logger.error(f"Error converting PDF to Markdown: {str(e)}")
#         return None

# import os
# def convert_pdf_to_markdown(pdf_input):
#     """
#     Accept either file path (str) or file-like object (stream).
#     """
#     try:
#         # --- CASE 1: It's a path (string) ---
#         if isinstance(pdf_input, str):
#             pdf_path = pdf_input

#         # --- CASE 2: It's a file stream (BytesIO, BufferedReader, etc.) ---
#         else:
#             # Save stream to temp file
#             import tempfile
#             with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
#                 if hasattr(pdf_input, 'read'):
#                     chunk = pdf_input.read(8192)
#                     while chunk:
#                         tmp.write(chunk)
#                         chunk = pdf_input.read(8192)
#                 else:
#                     tmp.write(pdf_input)
#                 pdf_path = tmp.name

#         # --- Now use the path ---
#         config = {"output_format": "markdown"}
#         config_parser = ConfigParser(config)
#         converter = PdfConverter(
#             config=config_parser.generate_config_dict(),
#             artifact_dict=create_model_dict(),
#             processor_list=config_parser.get_processors(),
#             renderer=config_parser.get_renderer(),
#             llm_service=config_parser.get_llm_service()
#         )
#         rendered = converter(pdf_path)
        
#         # Clean up temp file if created
#         if 'tmp' in locals():
#             os.unlink(pdf_path)

#         return rendered.markdown

#     except Exception as e:
#         logger.error(f"Error converting PDF to Markdown: {str(e)}")
#         return None

def convert_pdf_to_markdown(pdf_path_or_stream):
    """
    Extract ALL tables from PDF using pdfplumber.
    Returns list of DataFrames.
    """
    tables = []
    close_file = False

    try:
        # Handle file path or stream
        if isinstance(pdf_path_or_stream, str):
            pdf = pdfplumber.open(pdf_path_or_stream)
        else:
            # Stream → save to temp file
            import tempfile
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                chunk = pdf_path_or_stream.read(8192)
                while chunk:
                    tmp.write(chunk)
                    chunk = pdf_path_or_stream.read(8192)
                tmp_path = tmp.name
            pdf = pdfplumber.open(tmp_path)
            close_file = True

        for page in pdf.pages:
            page_tables = page.extract_tables()
            for table in page_tables:
                if table and len(table) > 1:  # has header + data
                    df = pd.DataFrame(table[1:], columns=table[0])
                    df = df.map(lambda x: x.strip() if isinstance(x, str) else x)
                    tables.append(df)

        pdf.close()
        if close_file:
            os.unlink(tmp_path)

    except Exception as e:
        logger.error(f"pdfplumber failed: {e}")
        if close_file and os.path.exists(tmp_path):
            os.unlink(tmp_path)

    return tables


def parse_markdown_table(md_content):
    try:
        lines = [line.strip() for line in md_content.splitlines() if line.strip()]
        table_start = next(i for i, line in enumerate(lines) if re.match(r'^\|.*\|$', line))
        headers = [h.strip() for h in lines[table_start][1:-1].split('|') if h.strip()]
        data_start = table_start + 1
        while data_start < len(lines) and re.match(r'^\|[\s\-:]*\|', lines[data_start]):
            data_start += 1
        data = []
        for line in lines[data_start:]:
            if not re.match(r'^\|.*\|$', line):
                break
            row = [cell.strip() for cell in line[1:-1].split('|')]
            if len(row) == len(headers):
                data.append(row)
        return pd.DataFrame(data, columns=headers)
    except Exception as e:
        logger.error(f"Error parsing Markdown table: {str(e)}")
        raise

def markdown_to_excel(md_content, output_excel_file):
    try:
        df = parse_markdown_table(md_content)
        df.to_excel(output_excel_file, index=False, engine='openpyxl')
        return True
    except Exception as e:
        logger.error(f"Error in markdown_to_excel: {str(e)}")
        return False
    
