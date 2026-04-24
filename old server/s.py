
from flask import Flask, request, send_from_directory, jsonify, send_file, abort
from werkzeug.utils import secure_filename
import os
import pandas as pd
import json
import io
import logging
import PyPDF2
from datetime import datetime
from utils.pdf_utils import extract_table_from_pdf, convert_pdf_to_markdown, markdown_to_excel
from utils.excel_utils import process_gl_file, get_ca_add_del_columns
from utils.variance_utils import preprocess_excel_data, calculate_variance_with_mistral
import re
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from io import BytesIO

app = Flask(__name__)
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploaded_data')
INDEX_HTML = os.path.join(os.path.dirname(__file__), 'i.html')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB

CARDS_FILE = os.path.join(os.path.dirname(__file__), 'cards.json')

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


def generate_excel_output_capital_assets(
    variance_df, gl_data, tb_data, ca_addition_df=None, ca_deletion_df=None, pdf_table_df=None,
    client_name=None, fiscal_end_date=None
):
    """
    Generate an Excel file with all relevant sheets and a header row for client name and fiscal year.
    Sheets: Testwork, GL_Extract, TB_Extract, CA_Addition, CA_Deletion, Audit_Table
    """
    wb = Workbook()
    header_font = Font(bold=True)
    header_fill = PatternFill(start_color="D3D3D3", end_color="D3D3D3", fill_type="solid")
    row_fill_even = PatternFill(start_color="F8F9F9", end_color="F8F9F9", fill_type="solid")
    row_fill_odd = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

    def add_header(sheet, row):
        if client_name:
            sheet.append(["Client Name:", client_name])
            sheet.cell(row=row, column=1).font = header_font
            row += 1
        if fiscal_end_date:
            sheet.append(["Fiscal End Year:", fiscal_end_date])
            sheet.cell(row=row, column=1).font = header_font
            row += 1
        sheet.append([])
        return row + 1

    # Testwork Sheet
    tw_sheet = wb.create_sheet("Testwork")
    row = 1
    row = add_header(tw_sheet, row)
    if not variance_df.empty:
        headers = list(variance_df.columns)
        for col_idx, header in enumerate(headers, 1):
            cell = tw_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
        row += 1
        for i, data_row in enumerate(variance_df.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 1):
                cell = tw_sheet.cell(row=row, column=col_idx, value=value)
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
            row += 1
    for col in tw_sheet.columns:
        max_length = max(len(str(cell.value or '')) for cell in col)
        tw_sheet.column_dimensions[col[0].column_letter].width = max_length + 2

    # GL_Extract Sheet
    gl_sheet = wb.create_sheet("GL_Extract")
    row = 1
    row = add_header(gl_sheet, row)
    if gl_data is not None and not gl_data.empty:
        headers = list(gl_data.columns)
        for col_idx, header in enumerate(headers, 1):
            cell = gl_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
        row += 1
        for i, data_row in enumerate(gl_data.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 1):
                cell = gl_sheet.cell(row=row, column=col_idx, value=value)
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
            row += 1
    for col in gl_sheet.columns:
        max_length = max(len(str(cell.value or '')) for cell in col)
        gl_sheet.column_dimensions[col[0].column_letter].width = max_length + 2

    # TB_Extract Sheet
    tb_sheet = wb.create_sheet("TB_Extract")
    row = 1
    row = add_header(tb_sheet, row)
    if tb_data is not None and not tb_data.empty:
        headers = list(tb_data.columns)
        for col_idx, header in enumerate(headers, 1):
            cell = tb_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
        row += 1
        for i, data_row in enumerate(tb_data.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 1):
                cell = tb_sheet.cell(row=row, column=col_idx, value=value)
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
            row += 1
    for col in tb_sheet.columns:
        max_length = max(len(str(cell.value or '')) for cell in col)
        tb_sheet.column_dimensions[col[0].column_letter].width = max_length + 2

    # CA_Addition Sheet
    ca_add_sheet = wb.create_sheet("CA_Addition")
    row = 1
    row = add_header(ca_add_sheet, row)
    if ca_addition_df is not None and not ca_addition_df.empty:
        headers = list(ca_addition_df.columns)
        for col_idx, header in enumerate(headers, 1):
            cell = ca_add_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
        row += 1
        for i, data_row in enumerate(ca_addition_df.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 1):
                cell = ca_add_sheet.cell(row=row, column=col_idx, value=value)
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
            row += 1
    for col in ca_add_sheet.columns:
        max_length = max(len(str(cell.value or '')) for cell in col)
        ca_add_sheet.column_dimensions[col[0].column_letter].width = max_length + 2

    # CA_Deletion Sheet
    ca_del_sheet = wb.create_sheet("CA_Deletion")
    row = 1
    row = add_header(ca_del_sheet, row)
    if ca_deletion_df is not None and not ca_deletion_df.empty:
        headers = list(ca_deletion_df.columns)
        for col_idx, header in enumerate(headers, 1):
            cell = ca_del_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
        row += 1
        for i, data_row in enumerate(ca_deletion_df.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 1):
                cell = ca_del_sheet.cell(row=row, column=col_idx, value=value)
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
            row += 1
    for col in ca_del_sheet.columns:
        max_length = max(len(str(cell.value or '')) for cell in col)
        ca_del_sheet.column_dimensions[col[0].column_letter].width = max_length + 2

    # Audit_Table Sheet
    audit_sheet = wb.create_sheet("Audit_Table")
    row = 1
    row = add_header(audit_sheet, row)
    print(f"pdf_table_df: {pdf_table_df}")
    if pdf_table_df is not None and not pdf_table_df.empty:
        headers = list(pdf_table_df.columns)
        print(f"pdf_table_df columns: {headers}")
        for col_idx, header in enumerate(headers, 1):
            cell = audit_sheet.cell(row=row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
        row += 1
        for i, data_row in enumerate(pdf_table_df.itertuples(index=False), 1):
            for col_idx, value in enumerate(data_row, 1):
                cell = audit_sheet.cell(row=row, column=col_idx, value=value)
                cell.fill = row_fill_even if row % 2 == 0 else row_fill_odd
            row += 1
    for col in audit_sheet.columns:
        max_length = max(len(str(cell.value or '')) for cell in col)
        audit_sheet.column_dimensions[col[0].column_letter].width = max_length + 2

    # Remove default sheet if present
    if 'Sheet' in wb.sheetnames:
        wb.remove(wb['Sheet'])
    excel_buffer = BytesIO()
    wb.save(excel_buffer)
    excel_buffer.seek(0)
    return excel_buffer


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
    # meta_data = {'client_name': meta_client_name, 'fiscal_end_date': meta_fiscal_end_date}
    # try:
    #     with open(meta_path, 'w', encoding='utf-8') as f:
    #         json.dump(meta_data, f)
    # except Exception as e:
    #     logger.error(f"Failed to save metadata: {str(e)}")
    #     return jsonify({'error': f'Failed to save metadata: {str(e)}'}), 500
 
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
                # df = pd.read_excel(file_path, header=None, engine='openpyxl')

                # # Clean leading empty rows/columns
                # while len(df) > 0 and df.iloc[0].isnull().all():
                #     df = df.iloc[1:].reset_index(drop=True)
                # while len(df.columns) > 0 and df.iloc[:, 0].isnull().all():
                #     df = df.iloc[:, 1:]
                # df = df.dropna(axis=1, how='all')
                if idx == 1:  # Client Info & Audit PDF
 
                   
                    # Save metadata
                    meta_path = os.path.join(card_folder, 'meta.json')
                    meta_data = {'client_name': meta_client_name, 'fiscal_end_date': meta_fiscal_end_date}
                    with open(meta_path, 'w', encoding='utf-8') as f:
                        json.dump(meta_data, f)
 
                    saved_files = []
                    if pdfs:
                        pdf = pdfs[0]
                        if pdf and pdf.filename:
                            pdf_filename = 'audit.pdf'
                            pdf_path = os.path.join(card_folder, pdf_filename)
                            pdf.save(pdf_path)
                            search_terms = ["Capital Assets", "Net Assets", "Property and Equipment", "PROPERTY A ND EQUIPMENT"]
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
                    # if not (excel_columns and excel_header_row):
                    #     return jsonify({'error': 'GL upload requires both columns and header row selection.'}), 400
                    # columns = json.loads(excel_columns)
                    # header_row_idx = int(excel_header_row)

                    # if header_row_idx >= len(df):
                    #     return jsonify({'error': 'Header row index out of range.'}), 400

                    # column_names = ['GL_CODE', 'ACCOUNT_TYPE', 'AMOUNTS', 'DATE']
                    # for i, new_name in zip(columns, column_names[:len(columns)]):
                    #     if i < len(df.columns):
                    #         df.iat[header_row_idx, i] = new_name

                    # header = df.iloc[header_row_idx].tolist()
                    # df = df.iloc[header_row_idx + 1:]
                    # df.columns = [
                    #     str(h).strip() if h and str(h).strip() != "" else f"Column{i}"
                    #     for i, h in enumerate(header)
                    # ]

                    # df_path = os.path.join(card_folder, f'GL_2.pkl')
                    # df.to_pickle(df_path)
                    # saved_files.append({
                    #     'slot': idx,
                    #     'original': filename,
                    #     'dataframe': os.path.basename(df_path)
                    # })
                    df = pd.DataFrame(processed_data)
                    excel_path = os.path.join(card_folder, "GL_2.xlsx")
                    print(excel_path)
                    df.to_excel(excel_path, index=False)

                elif idx == 3:  # TB File
                    # if not (tb_columns and tb_header_row):
                    #     return jsonify({'error': 'TB upload requires both columns and header row selection.'}), 400
                    # columns = json.loads(tb_columns)
                    # header_row_idx = int(tb_header_row)
                    # if header_row_idx >= len(df):
                    #     return jsonify({'error': 'Header row index out of range.'}), 400
                    # column_names = ['GL_CODE', 'AMOUNTS', 'DESCRIPTION']
                    # for i, new_name in zip(columns, column_names[:len(columns)]):
                    #     if i < len(df.columns):
                    #         df.iat[header_row_idx, i] = new_name
                    # header = df.iloc[header_row_idx].tolist()
                    # df = df.iloc[header_row_idx + 1:]
                    # df.columns = [str(h) for h in header]
                    # df_path = os.path.join(card_folder, f'TB_3.pkl')
                    # df.to_pickle(df_path)
                    # saved_files.append({'slot': idx, 'original': filename, 'dataframe': os.path.basename(df_path)})
                    df = pd.DataFrame(processed_data)
                    excel_path = os.path.join(card_folder, "TB_3.xlsx")
                    df.to_excel(excel_path, index=False)

                elif idx == 4:  # CA Addition
                    # if not (ca_add_columns and ca_add_header_row):
                    #     return jsonify({'error': 'CA Addition upload requires both columns and header row selection.'}), 400
                    # columns = json.loads(ca_add_columns)
                    # header_row_idx = int(ca_add_header_row)
                    # if header_row_idx >= len(df):
                    #     return jsonify({'error': 'Header row index out of range.'}), 400
                    # column_names = ['Description', 'Amount', 'Date', 'GL_CODE']
                    # for i, new_name in zip(columns, column_names[:len(columns)]):
                    #     if i < len(df.columns):
                    #         df.iat[header_row_idx, i] = new_name
                    # header = df.iloc[header_row_idx].tolist()
                    # df = df.iloc[header_row_idx + 1:]
                    # df.columns = [str(h) for h in header]
                    # df_path = os.path.join(card_folder, f'CA_Addition_4.pkl')
                    # df.to_pickle(df_path)
                    # saved_files.append({'slot': idx, 'original': filename, 'dataframe': os.path.basename(df_path)})
                    df = pd.DataFrame(processed_data)
                    print(df.head(5))
                    for col in ['Cost', 'Life']:
                        if col in df.columns:
                            # logger.debug(f"CA {file_type}: Raw '{col}' values before cleaning: {df[col].tolist()}")

                            df[col] = df[col].astype(str).apply(
                                lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
                            )
                            # logger.debug(f"CA {file_type}: Cleaned '{col}' values: {df[col].tolist()}")

                            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
                            # logger.debug(f"CA {file_type}: Numeric '{col}' values: {df_data[col].tolist()}")

                    if 'Life' in df.columns and 'Cost' in df.columns:
                        # logger.debug(f"CA {file_type}: 'AMOUNTS' for calculation: {df_data['AMOUNTS'].tolist()}")
                        # logger.debug(f"CA {file_type}: 'LIFE' for calculation: {df_data['LIFE'].tolist()}")

                        df['DEP CALCULATION AS PER AUDITOR'] = df.apply(
                            lambda row: round(row['Cost'] / row['Life'], 2) if row['Life'] != 0 else 0,
                            axis=1
                        )
                    # df['Date'] = pd.to_datetime(df['Date'], format="%m/%d/%Y", errors='coerce')
                    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
                    print(df['Date'].head(10))
                    meta_path = os.path.join(card_folder, 'meta.json')
                    with open(meta_path, 'r', encoding='utf-8') as f:
                        meta = json.load(f)
                        meta_fiscal_end_date = meta.get('fiscal_end_date', None)
                    print(f"meta_fiscal_end_date : {meta_fiscal_end_date}")
                    # dt = pd.to_datetime(meta_fiscal_end_date, format="%Y-%m-%d")
                    fiscal_end_date_dt = pd.to_datetime(meta_fiscal_end_date, format="%Y-%m-%d")
                    print(f"iscal_end_date_dt : {fiscal_end_date_dt}")
                    fiscal_end_date_minus_12m = fiscal_end_date_dt - pd.DateOffset(months=12)
                    print(f"fiscal_end_date_minus_12m : {fiscal_end_date_minus_12m}")
                    df_within_12m = df[df['Date'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt)]
                    is_category_header = pd.Series([False] * len(df), index=df.index)
                    if 'Description' in df.columns and 'DEP CALCULATION AS PER AUDITOR' in df.columns:
                        is_category_header = (df['Description'].astype(str).str.strip() != '') & \
                                                (df['DEP CALCULATION AS PER AUDITOR'].abs() < 0.001)
                    # Identify data rows that are "before 12 months" (must have a valid date not in the last 12 months)
                    is_data_row_and_before_12m = pd.Series([False] * len(df), index=df.index)
                    if 'Date' in df.columns:
                        is_data_row_and_before_12m = df['Date'].notna() & \
                                                        (~df['Date'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt))

                    # Include rows if they are category headers OR data rows before 12 months
                    df_before_12m = df[is_category_header | is_data_row_and_before_12m]
                    df_within_12m.to_csv(os.path.join(card_folder, 'ca_add_within_12m.csv'), index=False)
                    df_before_12m.to_csv(os.path.join(card_folder, 'ca_add_before_12m.csv'), index=False)
                    excel_path = os.path.join(card_folder, "CA_Addition_4.xlsx")
                    df.to_excel(excel_path, index=False)

                elif idx == 5:  # CA Deletion
                    # if not (ca_del_columns and ca_del_header_row):
                    #     return jsonify({'error': 'CA Deletion upload requires both columns and header row selection.'}), 400
                    # columns = json.loads(ca_del_columns)
                    # header_row_idx = int(ca_del_header_row)
                    # if header_row_idx >= len(df):
                    #     return jsonify({'error': 'Header row index out of range.'}), 400
                    # column_names = ['Description', 'Amount', 'Date', 'GL_CODE']
                    # for i, new_name in zip(columns, column_names[:len(columns)]):
                    #     if i < len(df.columns):
                    #         df.iat[header_row_idx, i] = new_name
                    # header = df.iloc[header_row_idx].tolist()
                    # df = df.iloc[header_row_idx + 1:]
                    # df.columns = [str(h) for h in header]
                    # df_path = os.path.join(card_folder, f'CA_Deletion_5.pkl')
                    # df.to_pickle(df_path)
                    # saved_files.append({'slot': idx, 'original': filename, 'dataframe': os.path.basename(df_path)})
                    df = pd.DataFrame(processed_data)
                    for col in ['AMOUNTS', 'LIFE']:
                        if col in df.columns:
                            # logger.debug(f"CA {file_type}: Raw '{col}' values before cleaning: {df[col].tolist()}")

                            df[col] = df[col].astype(str).apply(
                                lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
                            )
                            # logger.debug(f"CA {file_type}: Cleaned '{col}' values: {df[col].tolist()}")

                            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
                            # logger.debug(f"CA {file_type}: Numeric '{col}' values: {df_data[col].tolist()}")

                    if 'LIFE' in df.columns and 'AMOUNTS' in df.columns:
                        # logger.debug(f"CA {file_type}: 'AMOUNTS' for calculation: {df_data['AMOUNTS'].tolist()}")
                        # logger.debug(f"CA {file_type}: 'LIFE' for calculation: {df_data['LIFE'].tolist()}")

                        df['DEP CALCULATION AS PER AUDITOR'] = df.apply(
                            lambda row: round(row['AMOUNTS'] / row['LIFE'], 2) if row['LIFE'] != 0 else 0,
                            axis=1
                        )
                    df['Date'] = pd.to_datetime(df['Date'], errors='coerce')
                    fiscal_end_date_dt = pd.to_datetime(meta_fiscal_end_date, format="%m/%d/%Y")
                    fiscal_end_date_minus_12m = fiscal_end_date_dt - pd.Timedelta(days=365)
                    df_within_12m = df[df['Date'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt)]
                    is_category_header = pd.Series([False] * len(df), index=df.index)
                    if 'Description' in df.columns and 'DEP CALCULATION AS PER AUDITOR' in df.columns:
                        is_category_header = (df['Description'].astype(str).str.strip() != '') & \
                                                (df['DEP CALCULATION AS PER AUDITOR'].abs() < 0.001)
                    # Identify data rows that are "before 12 months" (must have a valid date not in the last 12 months)
                    is_data_row_and_before_12m = pd.Series([False] * len(df), index=df.index)
                    if 'Date' in df.columns:
                        is_data_row_and_before_12m = df['Date'].notna() & \
                                                        (~df['Date'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt))

                    # Include rows if they are category headers OR data rows before 12 months
                    df_before_12m = df[is_category_header | is_data_row_and_before_12m]
                    df_within_12m.to_csv(os.path.join(card_folder, 'ca_del_within_12m.csv'), index=False)
                    df_before_12m.to_csv(os.path.join(card_folder, 'ca_del_before_12m.csv'), index=False)
                    excel_path = os.path.join(card_folder, "CA_Deletion_4.xlsx")
                    df.to_excel(excel_path, index=False)

                else:
                    return jsonify({'error': 'Invalid slot'}), 400

            except Exception as e:
                # logger.error(f"Failed to process {filename}: {str(e)}")
                # return jsonify({'error': f'Failed to process {filename}: {str(e)}'}), 500
                logger.error(f"Failed to process : {str(e)}")
                return jsonify({'error': f'Failed to process : {str(e)}'}), 500

    # elif pdf_slot:
    #     idx = int(pdf_slot)
    #     pdf = pdfs[0] if pdfs else None
    #     if pdf and pdf.filename:
    #         pdf_filename = 'Audit_PDF_1.pdf'
    #         pdf_path = os.path.join(card_folder, pdf_filename)
    #         print(f"pdf_path: {pdf_path}")

    #         pdf.save(pdf_path)
    #         search_terms = ["Capital Assets", "Net Assets", "Property and Equipment"]
    #         result = extract_table_from_pdf(pdf_path, search_terms)
    #         print(result)
    #         if "dataframe" in result:
    #             df = pd.DataFrame(result["dataframe"])
    #             print(df)
    #         with open(os.path.join(card_folder, f'{pdf_filename}.meta.json'), 'w', encoding='utf-8') as meta_f:
    #             json.dump({'original': pdf.filename}, meta_f)
    #         saved_files.append({'slot': idx, 'original': pdf.filename, 'pdf': os.path.basename(pdf_path)})
            

    return jsonify({'saved': saved_files}), 200


@app.route('/pdf_table/<card_id>/<year>', methods=['GET'])
def get_pdf_table(card_id, year):
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    csv_path = os.path.join(card_folder, "pdf_table.xlsx")
    if not os.path.exists(csv_path):
        return jsonify({"error": "pdf_table.xlsx not found"}), 404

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
import numpy as np
@app.route('/variance/<card_id>/<year>', methods=['GET','POST'])
def get_variance(card_id, year):
    if request.method == 'GET':
        card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))

        # Load PDF table
        pdf_path = os.path.join(card_folder, "pdf_table.xlsx")
        if not os.path.exists(pdf_path):
            return jsonify({"error": "pdf_table.xlsx not found"}), 404
        pdf_df = pd.read_excel(pdf_path)
        pdf_df = pdf_df.fillna("")

        # Load GL file
        gl_path = os.path.join(card_folder, "GL_2.xlsx")
        if not os.path.exists(gl_path):
            return jsonify({"error": "GL_2.xlsx not found"}), 404
        gl_df = pd.read_excel(gl_path)
        # Filter by date and account type
        if 'DATE' in gl_df.columns:
            gl_df = gl_df[
                gl_df['DATE'].astype(str).str.contains('Opening Balance|Current Balance', case=False, na=False)
            ]
        if 'ACCOUNT_TYPE' in gl_df.columns:
            gl_df = gl_df[
                gl_df['ACCOUNT_TYPE'].astype(str).str.contains('fixed assets', case=False, na=False)
            ]
        gl_df = gl_df.reset_index(drop=True)
        gl_df.to_csv(os.path.join(card_folder, "gl_date_filter.csv"), index=False)
        # Preprocess GL
        # preprocessed_gl = preprocess_excel_data(gl_df)

        # Calculate variance
        try:
            variance_result = calculate_variance_with_mistral(
                gl_df=gl_df,
                pdf_df=pdf_df
            )

            if "error" in variance_result:
                return jsonify({"error": variance_result["error"]}), 500

            # Variance DataFrame
            variance_df = pd.DataFrame(variance_result.get("variances", []))
            variance_df.to_csv(os.path.join(card_folder, "variance_debug.csv"), index=False)

            # Load CA Addition / Deletion CSVs if available
            ca_add_within_file = os.path.join(card_folder, "ca_add_within_12m.csv")
            ca_add_before_file = os.path.join(card_folder, "ca_add_before_12m.csv")
            ca_del_within_file = os.path.join(card_folder, "ca_del_within_12m.csv")
            ca_del_before_file = os.path.join(card_folder, "ca_del_before_12m.csv")

            # Read CSVs if present, else empty DataFrame
            ca_add_within_df = pd.read_csv(ca_add_within_file) if os.path.exists(ca_add_within_file) else pd.DataFrame()
            ca_add_before_df = pd.read_csv(ca_add_before_file) if os.path.exists(ca_add_before_file) else pd.DataFrame()
            ca_del_within_df = pd.read_csv(ca_del_within_file) if os.path.exists(ca_del_within_file) else pd.DataFrame()
            ca_del_before_df = pd.read_csv(ca_del_before_file) if os.path.exists(ca_del_before_file) else pd.DataFrame()

            # Ensure Additions column always exists
            if "Additions" not in variance_df.columns:
                variance_df["Additions"] = 0

            # Add Deletions column only if deletion files exist
            if os.path.exists(ca_del_within_file) or os.path.exists(ca_del_before_file):
                if "Deletions" not in variance_df.columns:
                    variance_df["Deletions"] = 0

            # Replace NaN with ""
            variance_df = variance_df.fillna("")
            ca_add_within_df = ca_add_within_df.fillna("")
            ca_add_before_df = ca_add_before_df.fillna("")
            ca_del_within_df = ca_del_within_df.fillna("")
            ca_del_before_df = ca_del_before_df.fillna("")

            return jsonify({
                "variance": variance_df.to_dict(orient="records"),
                "ca_add_within_12m": ca_add_within_df.to_dict(orient="records") if not ca_add_within_df.empty else None,
                "ca_add_before_12m": ca_add_before_df.to_dict(orient="records") if not ca_add_before_df.empty else None,
                "ca_del_within_12m": ca_del_within_df.to_dict(orient="records") if not ca_del_within_df.empty else None,
                "ca_del_before_12m": ca_del_before_df.to_dict(orient="records") if not ca_del_before_df.empty else None,
                "columns": variance_df.columns.tolist()
            })
        except Exception as e:
            import traceback
            print(traceback.format_exc())
            return jsonify({"error": str(e)}), 500
    elif request.method == 'POST':
        import json

        try:
            data = request.get_json(force=True)
            if isinstance(data, str):
                data = json.loads(data)
        except Exception as e:
            return jsonify({"error": f"Invalid JSON: {str(e)}"}), 400

        if not isinstance(data, list):
            return jsonify({"error": "Expected a list of records"}), 400

        card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
        variance_path = os.path.join(card_folder, "variance_debug.csv")
        tb_df = pd.read_excel(os.path.join(card_folder, "TB_3.xlsx"))
    
        if not os.path.exists(variance_path):
            return jsonify({"error": "variance_debug.csv not found"}), 404

        variance_df = pd.read_csv(variance_path)
        variance_df["GL_CODE"] = (
            variance_df["GL_CODE"]
            .replace("", np.nan)                # replace empty string with NaN
            .dropna()                           # drop NaN temporarily
            .astype(float)                      # convert to float
            .astype(int)                        # then int
            .astype(str)                        # finally string
        )
        print(f'gl_codes: {variance_df["GL_CODE"].to_list()}')
        tb_df["GL_CODE"] = tb_df["GL_CODE"].astype(str)
        print(f'tb_gl_codes: {tb_df["GL_CODE"].to_list()}')
        # tb_df["AMOUNTS"] = pd.to_numeric(tb_df["AMOUNTS"], errors='coerce').fillna(0)
        tb_df["AMOUNTS"] = (
            tb_df["AMOUNTS"]
            .astype(str)
            .str.replace(",", "", regex=False)     # remove commas
            .str.replace("(", "-", regex=False)    # convert (200) ? -200
            .str.replace(")", "", regex=False)
            .str.strip()
        )
        tb_df["AMOUNTS"] = pd.to_numeric(tb_df["AMOUNTS"], errors="coerce").fillna(0)
        print(f'tb_amounts: {tb_df["AMOUNTS"].to_list()}')
        if not variance_df.empty and 'GL_CODE' in variance_df.columns:
            gl_codes = (
                variance_df['GL_CODE']
                .fillna("")                # handle NaN
                .astype(str)
                .str.strip()
            )
            gl_codes = gl_codes[gl_codes != ""].unique()   # ?? skip empty

            if 'GL_CODE' in tb_df.columns:
                filtered_tb_data = tb_df[
                    tb_df['GL_CODE'].astype(str).str.strip().isin(gl_codes)
                ]
            else:
                filtered_tb_data = pd.DataFrame(columns=tb_df.columns)
        if "Additions" not in variance_df.columns:
            variance_df["Additions"] = 0
        if any(item["category"] == "Deletion" for item in data) and "Deletions" not in variance_df.columns:
            variance_df["Deletions"] = 0

        # --- normalize helper ---
        def normalize(text):
            return str(text).lower().replace("&", "and").replace("  ", " ").strip()

        # Pre-normalize dataframe columns
        variance_df["__norm_section"] = variance_df["Section"].apply(normalize)
        variance_df["__norm_desc"] = variance_df["Description"].apply(normalize)

        # Update from data
        for item in data:
            division = normalize(item["division"])
            section = normalize(item["section"])
            category = item["category"]
            total = float(item["total"])

            mask = (
                (variance_df["__norm_desc"] == division) &
                (variance_df["__norm_section"] == section)
            )

            if mask.any():
                if category == "Addition":
                    variance_df.loc[mask, "Additions"] = total
                elif category == "Deletion":
                    variance_df.loc[mask, "Deletions"] = total
            else:
                print(f"?? No match for {item['division']} - {item['section']}")

        # Drop helper cols before saving
        variance_df = variance_df.drop(columns=["__norm_section", "__norm_desc"])

        if "Deletions" in variance_df.columns:
            variance_df["Ending_Balance"] = (
                variance_df["pdf_amount"] + variance_df["Additions"] - variance_df["Deletions"].fillna(0)
            )
        else:
            variance_df["Ending_Balance"] = variance_df["pdf_amount"] + variance_df["Additions"]
        # Build lookup
        filtered_tb_data.to_csv(os.path.join(card_folder, "tb_filtered.csv"), index=False)
        tb_lookup = filtered_tb_data.set_index("GL_CODE")["AMOUNTS"].to_dict()
        print(f'tb_lookup: {tb_lookup}')
        # Map into variance_df
        variance_df["As_per_Tb"] = variance_df["GL_CODE"].map(tb_lookup).fillna(0)
        variance_df["Ending_Variance"] = variance_df["Ending_Balance"] - variance_df["As_per_Tb"]
        variance_df.to_csv(variance_path, index=False)
        compl = {}
        json_path = os.path.join(card_folder, "final.json")
        with open(json_path, "w") as f:
            json.dump(compl, f, indent=2)

        # return jsonify({"message": "Variance updated successfully"}), 200
        return variance_df.to_json(orient="records"), 200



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


@app.route('/ca_gl_mapping/<card_id>/<year>', methods=['POST'])
def save_ca_gl_mapping(card_id, year):
    mappings = request.get_json()
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    mapping_path = os.path.join(card_folder, 'ca_gl_mapping.json')
    try:
        with open(mapping_path, 'w', encoding='utf-8') as f:
            json.dump(mappings, f)
        return jsonify({'success': True})
    except Exception as e:
        logger.error(f"Failed to save CA-GL mapping: {str(e)}")
        return jsonify({'error': f'Failed to save CA-GL mapping: {str(e)}'}), 500


@app.route('/ca_gl_mapping/<card_id>/<year>', methods=['GET'])
def get_ca_gl_mapping(card_id, year):
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))
    mapping_path = os.path.join(card_folder, 'ca_gl_mapping.json')
    if not os.path.exists(mapping_path):
        return jsonify({'mappings': []})
    try:
        with open(mapping_path, 'r', encoding='utf-8') as f:
            mappings = json.load(f)
        return jsonify({'mappings': mappings})
    except Exception as e:
        logger.error(f"Failed to read CA-GL mapping: {str(e)}")
        return jsonify({'error': str(e)}), 500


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
    print(f"card_folder: {card_folder}, filename: {filename}")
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

    # try:
    #     df_gl = pd.read_excel(gl_file)
    #     if "AMOUNTS" not in df_gl.columns:
    #         return jsonify({"error": "GL file missing AMOUNTS column"}), 400
    
    #     results = []
    #     for div in divisions:
    #         total = div.get("total", 0)
    #         matches = df_gl.loc[df_gl["AMOUNTS"] == total, "AMOUNTS"].tolist()
    #         results.append({
    #             "division": div.get("division"),
    #             "total": total,
    #             "matches": matches
    #         })

    #     return jsonify({"results": results})
    AMOUNT_MATCH_TOLERANCE = 1.00

    # try:
    #     df_gl = pd.read_excel(gl_file)
    #     if "AMOUNTS" not in df_gl.columns:
    #         return jsonify({"error": "GL file missing AMOUNTS column"}), 400
    #     # Convert GL AMOUNTS column to numeric (coerce errors ? NaN, then drop them)
    #     df_gl["AMOUNTS"] = (
    #         df_gl["AMOUNTS"]
    #         .astype(str)                                # ensure string
    #         .str.replace(r"[,$]", "", regex=True)       # remove commas and $ if present
    #         .str.replace(r"\((.*)\)", r"-\1", regex=True)  # convert (1234) ? -1234
    #     )

    #     # Now convert to numeric
    #     df_gl["AMOUNTS"] = pd.to_numeric(df_gl["AMOUNTS"], errors="coerce")
    #     df_gl = df_gl.dropna(subset=["AMOUNTS"])
    #     # df_gl.to_csv(os.path.join(card_folder, "GL_2_cleaned.csv"), index=False)  # For debugging
    #     results = []
    #     for div in divisions:
    #         # total = div.get("total", 0)
    #         total = pd.to_numeric(div.get("total", 0), errors="coerce")
    #         print(f"Processing division: {div.get('division')} with total: {total}")
    #         if pd.isna(total):
    #             total = 0

    #         # Check tolerance for both positive and negative total
    #         # matched_rows = df_gl.loc[
    #         #     (df_gl["AMOUNTS"].sub(total).abs() < AMOUNT_MATCH_TOLERANCE) |
    #         #     (df_gl["AMOUNTS"].sub(-total).abs() < AMOUNT_MATCH_TOLERANCE),
    #         #     "AMOUNTS"
    #         # ].tolist()
    #         # ? Match rows
    #         matched_rows = df_gl.loc[
    #             (df_gl["AMOUNTS"].sub(total).abs() < AMOUNT_MATCH_TOLERANCE) |
    #             (df_gl["AMOUNTS"].sub(-total).abs() < AMOUNT_MATCH_TOLERANCE)
    #         ]

    #         # ? Keep only required columns
    #         cols_to_keep = ["GL_CODE", "ACCOUNT_DESCRIPTION", "AMOUNTS"]
    #         available_cols = [c for c in cols_to_keep if c in matched_rows.columns]
    #         matched_rows = matched_rows[available_cols].reset_index(drop=True)
    #         # Convert matched rows to list of dicts (for JSON response)
    #         matches = matched_rows.to_dict(orient="records")
    #         print(f"matched row: \n{matches}")
    #         results.append({
    #             "section": div.get("section"),
    #             "division": div.get("division"),
    #             "total": total,
    #             "category": div.get("category"),
    #             "matches": matches
    #         })
    #     return jsonify({"results": results})
    # except Exception as e:
    #     import traceback
    #     print("ERROR:", e)
    #     print(traceback.format_exc())
    #     return jsonify({"error": str(e), "results": []}), 500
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
        "4": os.path.exists(os.path.join(card_folder, "CA_Addition_4.xlsx")),
        "5": os.path.exists(os.path.join(card_folder, "CA_Deletion_4.xlsx")),
        "6": os.path.exists(os.path.join(card_folder, "ca_add_before_12m.csv")),
        "7": os.path.exists(os.path.join(card_folder, "final.json")),
        "8": os.path.exists(os.path.join(card_folder, "variance_debug.csv")),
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
    # ?? TODO: Load all the dataframes (variance_df, final_gl_data, etc.)
    # For example:
    card_folder = os.path.join(UPLOAD_FOLDER, secure_filename(card_id), str(year))

    variance_df = pd.read_csv(os.path.join(card_folder, "variance_debug.csv"))
    gl_data_1 = pd.read_csv(os.path.join(card_folder, "gl_date_filter.csv"))
    gl_data_2 = pd.read_csv(os.path.join(card_folder, "final_ca_addition.csv"))
    final_gl_data = pd.concat([gl_data_1, gl_data_2], ignore_index=True).drop_duplicates().reset_index(drop=True)
    filtered_tb_data = pd.read_csv(os.path.join(card_folder, "tb_filtered.csv"))

    ca_addition_path = os.path.join(card_folder, "CA_Addition_4.xlsx")
    ca_deletion_path = os.path.join(card_folder, "CA_Deletion_4.xlsx")
    pdf_table_path = os.path.join(card_folder, "pdf_table.xlsx")

    ca_addition_df = pd.read_excel(ca_addition_path) if os.path.exists(ca_addition_path) else None
    ca_deletion_df = pd.read_excel(ca_deletion_path) if os.path.exists(ca_deletion_path) else None
    pdf_table_df = pd.read_excel(pdf_table_path) if os.path.exists(pdf_table_path) else None
    if pdf_table_df is not None:
        pdf_table_df = pdf_table_df.fillna("")

    # Get client info (replace with your own logic)
    client_name = "Client_" + card_id
    fiscal_end_date = year

    # ?? Call your generator
    excel_buffer = generate_excel_output_capital_assets(
        variance_df,
        final_gl_data,
        filtered_tb_data,
        ca_addition_df=ca_addition_df,
        ca_deletion_df=ca_deletion_df,
        pdf_table_df=pdf_table_df,
        client_name=client_name,
        fiscal_end_date=fiscal_end_date
    )

    meta_path = os.path.join(card_folder, 'meta.json')
    try:
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta_data = json.load(f)
            client_value = meta_data.get('client_name')
            fiscal_date = meta_data.get('fiscal_end_date')
            print("Fiscal Date:", fiscal_date)
            print("Client:", client_value)
    except FileNotFoundError:
        print(f"meta.json not found in {card_folder}")
    except json.JSONDecodeError:
        print("meta.json is not a valid JSON file")
    # ?? Return file as downloadable attachment
    filename = f"CapitalAssets_{client_value}_{fiscal_date}.xlsx"
    return send_file(
        excel_buffer,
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
    })
 
 

# if __name__ == '__main__':
#     app.run(debug=True)
 

import argparse

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='10.10.200.19', help='Host IP')
    parser.add_argument('--port', type=int, default=8502, help='Port number')
    args = parser.parse_args()

    app.run(host=args.host, port=args.port)