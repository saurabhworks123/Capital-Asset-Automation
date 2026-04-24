import pandas as pd
import numpy as np
import re
import logging
import tempfile
import os
from werkzeug.utils import secure_filename
from .pdf_utils import convert_pdf_to_markdown, markdown_to_excel

# Configure logging
logger = logging.getLogger(__name__)

def process_gl_file(file, header_row_index, gl_code_col=None, type_col=None, amount_col=None, date_col=None):
    try:
        logger.debug(f"Processing Excel file with header_row_index (0-based): {header_row_index} (Excel row {header_row_index+1})")
        df = pd.read_excel(file, header=None)
        df = df.astype(str).replace('nan', '')
        if header_row_index < 0 or header_row_index >= len(df):
            return {
                "error": f"Header row index {header_row_index+1} is out of range (file has {len(df)} rows).",
                "header_row_index": header_row_index + 1,
                "raw_dataframe": df.to_dict(orient="records"),
                "columns": df.columns.tolist()
            }

        new_columns = df.iloc[header_row_index].str.strip().replace('', np.nan)
        columns = []
        column_counts = {}
        for i, col in enumerate(new_columns):
            if pd.notna(col):
                if col in column_counts:
                    column_counts[col] += 1
                    new_col = f"{col}_{column_counts[col]}"
                else:
                    column_counts[col] = 0
                    new_col = col
                columns.append(new_col)
            else:
                columns.append(f"Column_{i}")
        logger.debug(f"Detected columns from Excel row {header_row_index+1}: {columns}")

        df.columns = columns
        filtered_df = df.iloc[header_row_index + 1:].reset_index(drop=True)

        missing_cols = []
        selected_cols_map = {}
        if gl_code_col:
            selected_cols_map[gl_code_col] = 'GL_CODE'
            if gl_code_col not in filtered_df.columns:
                missing_cols.append(f"GL Code column (selected as {gl_code_col})")
        if type_col:
            selected_cols_map[type_col] = 'ACCOUNT_TYPE'
            if type_col not in filtered_df.columns:
                missing_cols.append(f"Type column (selected as {type_col})")
        if amount_col:
            selected_cols_map[amount_col] = 'AMOUNTS'
            if amount_col not in filtered_df.columns:
                missing_cols.append(f"Amount column (selected as {amount_col})")
        if date_col:
            selected_cols_map[date_col] = 'DATE'
            if date_col not in filtered_df.columns:
                missing_cols.append(f"Date column (selected as {date_col})")

        if missing_cols:
            return {
                "error": f"Selected columns not found: {', '.join(missing_cols)}",
                "header_row_index": header_row_index + 1,
                "raw_dataframe": filtered_df.to_dict(orient="records"),
                "columns": filtered_df.columns.tolist(),
                "selected_cols_map": selected_cols_map
            }

        df_processed = filtered_df.rename(columns=selected_cols_map)

        kept_cols = list(selected_cols_map.values()) + [col for col in df_processed.columns if col not in selected_cols_map.values()]
        df_processed = df_processed[kept_cols]

        return {
            "dataframe": df_processed.to_dict(orient="records"),
            "raw_dataframe": filtered_df.to_dict(orient="records"),
            "columns": df_processed.columns.tolist(),
            "selected_cols_map": selected_cols_map,
            "header_row_index": header_row_index + 1
        }
    except Exception as e:
        logger.error(f"Exception in process_excel_file: {str(e)}")
        raw_df_dict = {}
        try:
            raw_df_dict = df.iloc[header_row_index + 1:].reset_index(drop=True).to_dict(orient="records")
        except Exception:
            pass
        return {
            "error": f"Server error: {str(e)}",
            "header_row_index": header_row_index + 1,
            "raw_dataframe": raw_df_dict,
            "columns": df.columns.tolist() if 'df' in locals() else []
        }

def get_ca_add_del_columns(file, file_type, header_row_index, date_col, amount_col, life_col, description_col):
    try:
        logger.debug(f"Processing {file_type} with header_row_index (0-based): {header_row_index} (Excel row {header_row_index+1})")
        filename_lower = file.name.lower()
        df = None
        intermediate_excel = None

        if filename_lower.endswith('.pdf'):
            with tempfile.TemporaryDirectory() as temp_dir:
                pdf_path = os.path.join(temp_dir, secure_filename(file.name))
                with open(pdf_path, 'wb') as f:
                    f.write(file.getvalue())
                markdown_content = convert_pdf_to_markdown(pdf_path)
                if not markdown_content:
                    return {
                        "error": f"Failed to convert {file_type} PDF to Markdown.",
                        "header_row_index": header_row_index + 1
                    }
                excel_path = os.path.join(temp_dir, f'ca_{file_type}_temp.xlsx')
                if not markdown_to_excel(markdown_content, excel_path):
                    return {
                        "error": f"Failed to convert Markdown to Excel for {file_type}.",
                        "header_row_index": header_row_index + 1
                    }
                df = pd.read_excel(excel_path, header=None)
                intermediate_excel = df.fillna('').astype(str)
        elif filename_lower.endswith(('.xlsx', '.xls')):
            df = pd.read_excel(file, header=None)
            intermediate_excel = df.fillna('').astype(str)
        else:
            return {
                "error": "Invalid file format. Please upload a .pdf, .xlsx, or .xls file.",
                "header_row_index": header_row_index + 1
            }

        raw_data = df.fillna('').astype(str).values.tolist()
        if header_row_index < 0 or header_row_index >= len(df):
            return {
                "error": f"Header row index {header_row_index+1} is out of range (file has {len(df)} rows).",
                "raw_data": raw_data,
                "header_row_index": header_row_index + 1,
                "source": file_type,
                "intermediate_excel": intermediate_excel.to_dict(orient="records") if intermediate_excel is not None else []
            }

        new_columns = [str(x).strip() if str(x).strip() else f"Column_{i}" for i, x in enumerate(raw_data[header_row_index])]
        logger.debug(f"Header columns from row {header_row_index+1}: {new_columns}")

        data_rows = raw_data[header_row_index + 1:]
        fixed_rows = []
        for row in data_rows:
            if len(row) < len(new_columns):
                row = row + [''] * (len(new_columns) - len(row))
            elif len(row) > len(new_columns):
                row = row[:len(new_columns)]
            fixed_rows.append(row)

        df_data = pd.DataFrame(fixed_rows, columns=new_columns)
        df_data = df_data.loc[:, ~(df_data.columns.str.strip() == '')]
        df_data = df_data.loc[:, ~(df_data.eq('').all() | df_data.isna().all())]

        df_data.columns = [col.strip().upper() for col in df_data.columns]
        selected_cols_map = {
            'DATE': date_col.strip().upper() if date_col else '',
            'AMOUNTS': amount_col.strip().upper() if amount_col else '',
            'LIFE': life_col.strip().upper() if life_col else '',
            'ASSET DESCRIPTION': description_col.strip().upper() if description_col else ''
        }

        missing_cols = [app_col for app_col, user_col in selected_cols_map.items() if user_col and user_col not in df_data.columns]
        if missing_cols:
            return {
                "error": f"Selected columns not found: {', '.join(missing_cols)}",
                "raw_data": raw_data,
                "header_row_index": header_row_index + 1,
                "source": file_type,
                "intermediate_excel": intermediate_excel.to_dict(orient="records") if intermediate_excel is not None else []
            }

        column_mapping = {user_col: app_col for app_col, user_col in selected_cols_map.items() if user_col}
        df_data = df_data.rename(columns=column_mapping)

        for col in ['AMOUNTS', 'LIFE']:
            if col in df_data.columns:
                logger.debug(f"CA {file_type}: Raw '{col}' values before cleaning: {df_data[col].tolist()}")

                df_data[col] = df_data[col].astype(str).apply(
                    lambda x: re.sub(r'[^\d.-]', '', x) if pd.notna(x) and x.strip() != '' else '0'
                )
                logger.debug(f"CA {file_type}: Cleaned '{col}' values: {df_data[col].tolist()}")

                df_data[col] = pd.to_numeric(df_data[col], errors='coerce').fillna(0)
                logger.debug(f"CA {file_type}: Numeric '{col}' values: {df_data[col].tolist()}")

        if 'LIFE' in df_data.columns and 'AMOUNTS' in df_data.columns:
            logger.debug(f"CA {file_type}: 'AMOUNTS' for calculation: {df_data['AMOUNTS'].tolist()}")
            logger.debug(f"CA {file_type}: 'LIFE' for calculation: {df_data['LIFE'].tolist()}")

            df_data['DEP CALCULATION AS PER AUDITOR'] = df_data.apply(
                lambda row: round(row['AMOUNTS'] / row['LIFE'], 2) if row['LIFE'] != 0 else 0,
                axis=1
            )
            logger.debug(f"CA {file_type}: Calculated 'DEP CALCULATION AS PER AUDITOR' values: {df_data['DEP CALCULATION AS PER AUDITOR'].tolist()}")

        return {
            "columns": df_data.columns.tolist(),
            "dataframe": df_data.to_dict(orient="records"),
            "raw_data": raw_data,
            "header_row_index": header_row_index + 1,
            "source": file_type,
            "intermediate_excel": intermediate_excel.to_dict(orient="records") if intermediate_excel is not None else []
        }
    except Exception as e:
        logger.error(f"Exception in get_ca_add_del_columns ({file_type}): {str(e)}")
        return {
            "error": f"Server error processing {file_type}: {str(e)}",
            "header_row_index": header_row_index + 1,
            "source": file_type
        }