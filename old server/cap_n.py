from imports import *

# Set the browser tab title
st.set_page_config(
    page_title="Capital Assets",
    page_icon=r"cap.png",
    layout="wide",
)

# Configure logging
logging.basicConfig(level=logging.DEBUG)
log_dir = "./"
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
logger.info("Logging initialized. Starting application.")

# Define upload folder
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'Uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# --- Sidebar Navigation and Stepper ---
steps = [
    "1. Upload PDF",
    "2. Upload Gl",
    "3. Upload TB",
    "4. Fiscal Year & CA Addition",
    "5. CA Deletion",
    "6. CA Listing to GL Mapping",
    "7. Variance Calculation",
    "8. Final Mapping & Download Workbook"
]

if 'current_step' not in st.session_state:
    st.session_state.current_step = 0

with st.sidebar:
    # st.title("Navigation")
    st.markdown("<h1 style='margin-top: -50px;'>Navigation</h1>", unsafe_allow_html=True)
    st.markdown("#### How to Use")
    st.info("""
    ###### 1. Follow the steps in order for best results.
    ###### 2. Each step will unlock the next after completion.
    ###### 3. Use the sidebar to navigate or reset.
    ###### 4. Download your workbook at the end.
    """)
    st.markdown("#### Progress:")
    st.progress((st.session_state.current_step + 1) / len(steps))
    st.markdown("---")
    st.session_state.current_step = st.radio(
        "Go to Step",
        list(range(len(steps))),
        format_func=lambda i: steps[i],
        index=st.session_state.current_step
    )
    st.markdown("---")
    # st.progress((st.session_state.current_step + 1) / len(steps))
    
    if st.button("Reset All", type="primary"):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()

# --- Main UI ---
st.markdown("<h1 style='text-align: center;'>Capital Assets</h1>", unsafe_allow_html=True)

AMOUNT_MATCH_TOLERANCE = 1.00  # Define tolerance for amount matching

# Initialize session state
if 'pdf_result' not in st.session_state:
    st.session_state.pdf_result = {}
if 'excel_result' not in st.session_state:
    st.session_state.excel_result = {}
if 'tb_result' not in st.session_state:
    st.session_state.tb_result = {}
if 'ca_addition_result' not in st.session_state:
    st.session_state.ca_addition_result = {}
if 'ca_deletion_result' not in st.session_state:
    st.session_state.ca_deletion_result = {}
if 'ca_gl_matches' not in st.session_state:
    st.session_state.ca_gl_matches = {}
if 'variance_result' not in st.session_state:
    st.session_state.variance_result = {}
if 'ca_gl_mapping' not in st.session_state:
    st.session_state.ca_gl_mapping = []
if 'file_identifiers' not in st.session_state:
    st.session_state.file_identifiers = {
        'pdf_file': None,
        'excel_file': None,
        'tb_file': None,
        'ca_addition_file': None,
        'ca_deletion_file': None,
        'ca_addition_processed_identifier': None,
        'ca_deletion_processed_identifier': None
    }
if 'processing_flags' not in st.session_state:
    st.session_state.processing_flags = {
        'process_excel': False,
        'process_tb': False,
        'process_ca_addition': False,
        'process_ca_deletion': False,
        'process_assets': False
    }
if 'ca_addition_raw_data' not in st.session_state:
    st.session_state.ca_addition_raw_data = None
if 'ca_addition_raw_header_index' not in st.session_state:
    st.session_state.ca_addition_raw_header_index = 0
if 'ca_deletion_raw_data' not in st.session_state:
    st.session_state.ca_deletion_raw_data = None
if 'ca_deletion_raw_header_index' not in st.session_state:
    st.session_state.ca_deletion_raw_header_index = 0
if 'ca_addition_intermediate_excel' not in st.session_state:
    st.session_state.ca_addition_intermediate_excel = None
if 'ca_deletion_intermediate_excel' not in st.session_state:
    st.session_state.ca_deletion_intermediate_excel = None
if 'excel_unfiltered_dataframe' not in st.session_state:
    st.session_state.excel_unfiltered_dataframe = None
if 'tb_unfiltered_dataframe' not in st.session_state:
    st.session_state.tb_unfiltered_dataframe = None
if 'excel_column_mapping' not in st.session_state:
    st.session_state.excel_column_mapping = None
if 'tb_column_mapping' not in st.session_state:
    st.session_state.tb_column_mapping = None
if 'fiscal_end_date' not in st.session_state:
    st.session_state.fiscal_end_date = None
if 'fiscal_end_date_minus_12m' not in st.session_state:
    st.session_state.fiscal_end_date_minus_12m = None
if 'ca_addition_within_12m' not in st.session_state:
    st.session_state.ca_addition_within_12m = pd.DataFrame()
if 'ca_addition_before_12m' not in st.session_state:
    st.session_state.ca_addition_before_12m = pd.DataFrame()
if 'ca_deletion_within_12m' not in st.session_state:
    st.session_state.ca_deletion_within_12m = pd.DataFrame()
if 'ca_deletion_before_12m' not in st.session_state:
    st.session_state.ca_deletion_before_12m = pd.DataFrame()
if 'manual_addition_mappings' not in st.session_state:
    st.session_state.manual_addition_mappings = {}
if 'manual_deletion_mappings' not in st.session_state:
    st.session_state.manual_deletion_mappings = {}

# Add state flags for step-by-step UI control
if 'show_pdf' not in st.session_state:
    st.session_state.show_pdf = True
if 'show_excel' not in st.session_state:
    st.session_state.show_excel = False
if 'show_tb' not in st.session_state:
    st.session_state.show_tb = False
if 'show_ca_addition' not in st.session_state:
    st.session_state.show_ca_addition = False
if 'ask_ca_deletion' not in st.session_state:
    st.session_state.ask_ca_deletion = False
if 'show_ca_deletion' not in st.session_state:
    st.session_state.show_ca_deletion = False
if 'show_ca_gl' not in st.session_state:
    st.session_state.show_ca_gl = False
if 'show_variance' not in st.session_state:
    st.session_state.show_variance = False
if 'show_workbook' not in st.session_state:
    st.session_state.show_workbook = False

def get_file_identifier(file):
    return f"{file.name}:{file.size}" if file else None

# --- Step 1: Upload PDF ---
if st.session_state.current_step == 0:
    st.markdown("### Step 1: Upload the Audit Table PDF")
    # Ask for client name
    client_name = st.text_input("Enter Client Name", value=st.session_state.get('client_name', ''))
    st.session_state.client_name = client_name
    st.info("Please upload the PDF containing the capital assets table. The app will extract the relevant data automatically.")
    pdf_file = st.file_uploader("Upload PDF", type=["pdf"], key="pdf_file")
    pdf_identifier = get_file_identifier(pdf_file)
    if pdf_file and (pdf_identifier != st.session_state.file_identifiers['pdf_file'] or not st.session_state.pdf_result or "error" in st.session_state.pdf_result):
        st.success(f"Uploaded: {pdf_file.name} ({pdf_file.size/1024:.1f} KB)")
        if st.button("Extract Table from PDF", type="primary"):
            with st.spinner("Extracting PDF table..."):
                search_terms = ["Capital Assets", "Net Assets", "Property and Equipment"]
                result = extract_table_from_pdf(pdf_file, search_terms)

                # Store extracted result but DO NOT change steps
                st.session_state.pdf_result = result
                st.session_state.file_identifiers['pdf_file'] = get_file_identifier(pdf_file)

               # st.session_state.pdf_result = result
               # st.session_state.file_identifiers['pdf_file'] = pdf_identifier
                st.session_state.variance_result = {}
                st.session_state.processing_flags['process_assets'] = False
                st.session_state.show_excel = True
                st.session_state.show_tb = False
                st.session_state.show_ca_addition = False
                st.session_state.ask_ca_deletion = False
                st.session_state.show_ca_deletion = False
                st.session_state.show_ca_gl = False
                st.session_state.show_variance = False
                st.session_state.show_workbook = False
               

            #if 'pdf_result' in st.session_state:
            if st.session_state.get("pdf_result"):
                if "error" in st.session_state.pdf_result:
                    st.error(st.session_state.pdf_result["error"])
                elif "dataframe" in st.session_state.pdf_result:
                    with st.expander("PDF Table Results", expanded=True):
                        df = pd.DataFrame(st.session_state.pdf_result["dataframe"])
                        st.dataframe(df, use_container_width=True)
                        # if st.button("Next: GL Process", type="primary"):
                            # st.session_state.current_step = 1
                            # st.rerun()                       
                        # output = io.BytesIO()
                        # with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                        #     df.to_excel(writer, index=False, sheet_name='Table_Data')
                        # output.seek(0)
                        # st.download_button("Download Extracted Table", data=output, file_name="pdf_table.xlsx")
                else:
                    st.warning(st.session_state.pdf_result.get("warning", "No tables found."))

            
    #  Button to proceed manually
    if st.button(" Next:Upload Excel ", type="primary"):
        st.session_state.current_step = 1
        st.rerun()
                
# --- Step 2: Upload Excel ---
if st.session_state.current_step == 1:
    st.markdown("### Step 2: Upload General Ledger File (Excel)")
    st.info("Upload your Excel file containing GL data. You'll map columns in the next step.")
    excel_file = st.file_uploader("Upload Excel File", type=['xlsx', 'xls'], key="excel_file")
    if excel_file:
        excel_identifier = f"{excel_file.name}_{excel_file.size}_{excel_file.type}"
        if excel_identifier != st.session_state.file_identifiers.get('excel_file'):
            st.session_state.excel_result = {}
            st.session_state.file_identifiers['excel_file'] = excel_identifier
            st.session_state.excel_unfiltered_dataframe = None
            st.session_state.excel_column_mapping = None
            st.session_state.excel_header_row = 0
            st.session_state.variance_result = {}
            st.session_state.show_tb = True
            st.session_state.show_ca_addition = True
            st.session_state.ask_ca_deletion = False
            st.session_state.show_ca_deletion = False
            st.session_state.show_ca_gl = False
            st.session_state.show_variance = False
            st.session_state.process_gl = False
        try:
            with st.expander("Raw Excel Data"):
                try:
                    df_raw = pd.read_excel(excel_file, header=None)
                    raw_data_display = df_raw.fillna('').astype(str)
                    st.dataframe(raw_data_display)
                    st.session_state._excel_raw_df = df_raw.fillna('').astype(str)
                except Exception as e:
                    st.error(f"Error reading raw Excel file: {e}")
                    st.session_state._excel_raw_df = pd.DataFrame()

            header_row_index_user = st.number_input(
                "Header Row Index (Enter the row number as it appears in Excel, e.g., 1 for first row)",
                min_value=1,
                value=st.session_state.excel_result.get("header_row_index", 1),
                key="excel_header_row_index_user",
                help="Enter the row number as it appears in Excel (e.g., 1 for first row, 2 for second row)."
            )
            header_row_index = header_row_index_user - 1

            # Read the Excel file with the selected header row
            excel_data = pd.read_excel(excel_file, header=header_row_index)
            st.session_state.excel_unfiltered_dataframe = excel_data
            excel_columns = [''] + excel_data.columns.tolist()
            st.session_state.process_gl = True
            st.write("Map the columns in your Excel file to the required fields:")
            
            col1, col2 = st.columns(2)
            with col1:
                gl_code_col = st.selectbox(
                    "Select column for GL Code",
                    excel_columns,
                    index=excel_columns.index(st.session_state.excel_column_mapping['GL_CODE']) if st.session_state.excel_column_mapping and 'GL_CODE' in st.session_state.excel_column_mapping and st.session_state.excel_column_mapping['GL_CODE'] in excel_columns else 0,
                    key="GL_CODE_col"
                )
                account_type_col = st.selectbox(
                    "Select column for Account Type",
                    excel_columns,
                    index=excel_columns.index(st.session_state.excel_column_mapping['ACCOUNT_TYPE']) if st.session_state.excel_column_mapping and 'ACCOUNT_TYPE' in st.session_state.excel_column_mapping and st.session_state.excel_column_mapping['ACCOUNT_TYPE'] in excel_columns else 0,
                    key="excel_account_type_col"
                )
            with col2:
                amount_col = st.selectbox(
                    "Select column for Amounts",
                    excel_columns,
                    index=excel_columns.index(st.session_state.excel_column_mapping['AMOUNTS']) if st.session_state.excel_column_mapping and 'AMOUNTS' in st.session_state.excel_column_mapping and st.session_state.excel_column_mapping['AMOUNTS'] in excel_columns else 0,
                    key="excel_amount_col"
                )
                date_col = st.selectbox(
                    "Select column for Date",
                    excel_columns,
                    index=excel_columns.index(st.session_state.excel_column_mapping['DATE']) if st.session_state.excel_column_mapping and 'DATE' in st.session_state.excel_column_mapping and st.session_state.excel_column_mapping['DATE'] in excel_columns else 0,
                    key="excel_date_col"
                )
                description_col = st.selectbox(
                    "Select column for Account Description",
                    excel_columns,
                    index=excel_columns.index(st.session_state.excel_column_mapping['ACCOUNT_DESCRIPTION']) if st.session_state.excel_column_mapping and 'ACCOUNT_DESCRIPTION' in st.session_state.excel_column_mapping and st.session_state.excel_column_mapping['ACCOUNT_DESCRIPTION'] in excel_columns else 0,
                    key="excel_description_col"
                )

            column_mapping = {
                'GL_CODE': gl_code_col,
                'ACCOUNT_TYPE': account_type_col,
                'AMOUNTS': amount_col,
                'DATE': date_col,
                'ACCOUNT_DESCRIPTION': description_col
            }
            st.session_state.excel_column_mapping = column_mapping

            if all(col != '' for col in [gl_code_col, account_type_col, amount_col, date_col, description_col]):
                excel_data_mapped = excel_data.rename(columns={
                    gl_code_col: 'GL_CODE',
                    account_type_col: 'ACCOUNT_TYPE',
                    amount_col: 'AMOUNTS',
                    date_col: 'DATE',
                    description_col: 'ACCOUNT_DESCRIPTION'
                })
                st.session_state.excel_unfiltered_dataframe = excel_data_mapped
                st.write("Excel Data Preview (Mapped):")
                st.dataframe(excel_data_mapped.head())
                logger.info(f"Excel header row: {header_row_index}")
                logger.info(f"Excel column mapping applied: {column_mapping}")
                logger.info(f"Excel data sample: {excel_data_mapped.head().to_dict(orient='records')}")
            else:
                st.warning("Please map all required columns (GL Code, Account Type, Amounts, Date, Account Description).")
                st.session_state.process_gl = False
            if st.button("Next:Upload TB ", type="primary"):
                st.session_state.current_step = 2
                st.rerun()

        except Exception as e:
            st.error(f"Error reading Excel file: {e}")
            logger.error(f"Excel file processing error: {str(e)}", exc_info=True)
            st.session_state.process_gl = False

# --- Step 3: Upload TB ---
if st.session_state.current_step == 2:
    st.markdown("### Step 3: Upload Trial Balance (TB) Excel File")
    st.info("Upload your TB Excel file. You'll map columns for TB as well.")
    tb_file = st.file_uploader("Upload Excel (TB Data)", type=["xlsx", "xls"], key="tb_file")
    tb_identifier = get_file_identifier(tb_file)
    if tb_file:
        st.success(f"Uploaded: {tb_file.name} ({tb_file.size/1024:.1f} KB)")
        try:
            if tb_identifier != st.session_state.file_identifiers.get('tb_file'):
                st.session_state.tb_result = {}
                st.session_state.file_identifiers['tb_file'] = tb_identifier
                st.session_state.tb_unfiltered_dataframe = None
                st.session_state.tb_column_mapping = None
                st.session_state.ca_gl_matches = {}
                st.session_state.ca_gl_mapping = []
                st.session_state.variance_result = {}
                st.session_state.processing_flags['process_assets'] = False
                st.session_state.show_ca_addition = True
                st.session_state.ask_ca_deletion = False
                st.session_state.show_ca_deletion = False
                st.session_state.show_ca_gl = False
                st.session_state.show_variance = False
                st.session_state.show_workbook = False

            with st.expander("Raw TB Excel Data"):
                try:
                    df_raw = pd.read_excel(tb_file, header=None)
                    raw_data_display = df_raw.fillna('').astype(str)
                    st.dataframe(raw_data_display)
                    st.session_state._tb_raw_df = df_raw.fillna('').astype(str)
                except Exception as e:
                    st.error(f"Error reading raw TB Excel file: {e}")
                    st.session_state._tb_raw_df = pd.DataFrame()

            header_row_index_user = st.number_input(
                "Header Row Index (Enter the row number as it appears in Excel, e.g., 1 for first row)",
                min_value=1,
                value=st.session_state.tb_result.get("header_row_index", 1),
                key="tb_header_row_index_user",
                help="Enter the row number as it appears in Excel (e.g., 1 for first row, 2 for second row)."
            )
            header_row_index = header_row_index_user - 1

            if not st.session_state._tb_raw_df.empty and header_row_index >= len(st.session_state._tb_raw_df):
                st.error(f"Header row index {header_row_index_user} is out of range (file has {len(st.session_state._tb_raw_df)} rows).")
            else:
                columns = []
                if not st.session_state._tb_raw_df.empty:
                    try:
                        df_raw_header = st.session_state._tb_raw_df.iloc[header_row_index]
                        columns = [str(x).strip() if str(x).strip() else f"Column_{i}" for i, x in enumerate(df_raw_header)]
                        columns = [""] + columns
                    except Exception as e:
                        st.warning(f"Could not read headers from row {header_row_index_user}: {e}")
                        columns = [""]

                col1, col2 = st.columns(2)
                with col1:
                    gl_code_col = st.selectbox(
                        "GL Code Column",
                        columns,
                        index=columns.index(st.session_state.tb_column_mapping.get("GL_CODE", "") if st.session_state.tb_column_mapping else "") if (st.session_state.tb_column_mapping and st.session_state.tb_column_mapping.get("GL_CODE", "") in columns) else 0,
                        key="tb_gl_code_column"
                    )
                    amount_col = st.selectbox(
                        "Amount Column",
                        columns,
                        index=columns.index(st.session_state.tb_column_mapping.get("AMOUNTS", "") if st.session_state.tb_column_mapping else "") if (st.session_state.tb_column_mapping and st.session_state.tb_column_mapping.get("AMOUNTS", "") in columns) else 0,
                        key="tb_amount_col"
                    )
                with col2:
                    description_col = st.selectbox(
                        "Description Column",
                        columns,
                        index=columns.index(st.session_state.tb_column_mapping.get("DESCRIPTION", "") if st.session_state.tb_column_mapping else "") if (st.session_state.tb_column_mapping and st.session_state.tb_column_mapping.get("DESCRIPTION", "") in columns) else 0,
                        key="tb_description_col"
                    )

                process_tb_clicked = st.button("Process TB Excel (Read and Map Columns)")
                if process_tb_clicked:
                    if not st.session_state._tb_raw_df.empty and header_row_index < len(st.session_state._tb_raw_df):
                        if not all([gl_code_col, amount_col, description_col]):
                            st.warning("Please select GL Code, Amount, and Description columns.")
                        else:
                            with st.spinner("Processing TB Excel..."):
                                try:
                                    # Read the Excel file with the specified header row
                                    df = pd.read_excel(tb_file, header=header_row_index)
                                    # Rename columns based on user selection
                                    selected_cols_map = {
                                        "GL_CODE": gl_code_col,
                                        "AMOUNTS": amount_col,
                                        "DESCRIPTION": description_col
                                    }
                                    # Ensure selected columns exist in the DataFrame
                                    missing_cols = [col for col in selected_cols_map.values() if col and col not in df.columns]
                                    if missing_cols:
                                        st.error(f"Selected columns {missing_cols} not found in TB Excel file.")
                                        st.session_state.tb_result = {"error": f"Missing columns: {missing_cols}"}
                                        st.session_state.tb_unfiltered_dataframe = None
                                        st.session_state.tb_column_mapping = None
                                    else:
                                        # Select and rename columns
                                        df_selected = df[[col for col in selected_cols_map.values() if col]].copy()
                                        df_selected.columns = ["GL_CODE", "AMOUNTS", "DESCRIPTION"]
                                        # Clean data
                                        df_selected['GL_CODE'] = df_selected['GL_CODE'].astype(str).str.strip()
                                        df_selected['AMOUNTS'] = pd.to_numeric(df_selected['AMOUNTS'], errors='coerce').fillna(0.0)
                                        df_selected['DESCRIPTION'] = df_selected['DESCRIPTION'].astype(str).str.strip()
                                        st.session_state.tb_result = {
                                            "dataframe": df_selected.to_dict(orient='records'),
                                            "header_row_index": header_row_index,
                                            "selected_cols_map": selected_cols_map
                                        }
                                        st.session_state.tb_unfiltered_dataframe = df_selected
                                        st.session_state.tb_column_mapping = selected_cols_map
                                        st.session_state.show_ca_addition = True
                                        st.session_state.ask_ca_deletion = False
                                        st.session_state.show_ca_deletion = False
                                        st.session_state.show_ca_gl = False
                                        st.session_state.show_variance = False
                                        st.session_state.show_workbook = False
                                        logger.info(f"TB processing result: {st.session_state.tb_result}")
                                        logger.info(f"TB column mapping saved: {st.session_state.tb_column_mapping}")
                                except Exception as e:
                                    st.error(f"Error processing TB Excel file: {e}")
                                    st.session_state.tb_result = {"error": str(e)}
                                    st.session_state.tb_unfiltered_dataframe = None
                                    st.session_state.tb_column_mapping = None
                                    logger.error(f"Error in TB processing: {str(e)}", exc_info=True)
                    else:
                        st.error("TB Excel file is empty or header row index is invalid.")
                        st.session_state.tb_result = {"error": "Empty file or invalid header row index"}
                        st.session_state.tb_unfiltered_dataframe = None
                        st.session_state.tb_column_mapping = None

            if st.session_state.tb_unfiltered_dataframe is not None and not st.session_state.tb_unfiltered_dataframe.empty:
                with st.expander("TB Excel Data (After Column Mapping, Before Filters)"):
                    st.dataframe(st.session_state.tb_unfiltered_dataframe)
                    output = io.StringIO()
                    st.session_state.tb_unfiltered_dataframe.to_csv(output, index=False)
                    output.seek(0)


            if "error" in st.session_state.tb_result:
                st.error(st.session_state.tb_result["error"])
            if st.button("Next: Fiscal Year & CA Addition", type="primary"):
                st.session_state.current_step = 3
                st.rerun()
        except Exception as e:
            st.error(f"Error reading TB Excel file: {e}")
            logger.error(f"TB file processing error: {str(e)}", exc_info=True)

# --- Step 4: Fiscal Year & CA Addition ---
if st.session_state.current_step == 3:
    st.markdown("### Step 4: Fiscal Year & CA Addition")
    st.info("Select the fiscal year and upload the CA Addition file.")
    # Fiscal year input
    def update_fiscal_end_date():
        selected_date = st.session_state.fiscal_end_date_picker
        if selected_date:
            st.session_state.fiscal_end_date = selected_date.strftime("%m/%d/%Y")
            fiscal_end_date_dt = pd.to_datetime(selected_date)
            st.session_state.fiscal_end_date_minus_12m = (fiscal_end_date_dt - pd.Timedelta(days=365)).strftime("%m/%d/%Y")
        else:
            st.session_state.fiscal_end_date = None
            st.session_state.fiscal_end_date_minus_12m = None

    default_date = None
    if st.session_state.fiscal_end_date:
        try:
            default_date = datetime.strptime(st.session_state.fiscal_end_date, "%m/%d/%Y").date()
        except ValueError:
            default_date = None

    st.date_input(
        "Select Fiscal End Year",
        value=default_date,
        key="fiscal_end_date_picker",
        on_change=update_fiscal_end_date
    )
    if st.session_state.fiscal_end_date:
        st.success(f"Selected Fiscal End Date: {st.session_state.fiscal_end_date}")
    ca_addition_file = st.file_uploader("Upload CA Addition (Excel/PDF)", type=["xlsx", "xls", "pdf"], key="ca_addition_file")
    ca_addition_identifier = get_file_identifier(ca_addition_file)
    if ca_addition_file:
        st.success(f"Uploaded: {ca_addition_file.name} ({ca_addition_file.size/1024:.1f} KB)")
        header_row_index = st.number_input(
            "Header Row Index (Enter the row number as it appears in Excel or converted PDF table, e.g., 1 for first row)",
            min_value=1,
            value=st.session_state.ca_addition_raw_header_index + 1,
            key="ca_addition_header_row_index_user"
        ) - 1
        process_raw_addition_data = False
        if ca_addition_identifier != st.session_state.file_identifiers.get('ca_addition_file'):
            process_raw_addition_data = True
            st.session_state.ca_addition_raw_header_index = header_row_index
        elif st.session_state.ca_addition_raw_data is None or header_row_index != st.session_state.ca_addition_raw_header_index:
            process_raw_addition_data = True
            st.session_state.ca_addition_raw_header_index = header_row_index
        if process_raw_addition_data:
            with st.spinner("Reading raw CA Addition data..."):
                try:
                    if ca_addition_file.name.lower().endswith('.pdf'):
                        with tempfile.TemporaryDirectory() as temp_dir:
                            pdf_path = os.path.join(temp_dir, secure_filename(ca_addition_file.name))
                            with open(pdf_path, 'wb') as f:
                                f.write(ca_addition_file.getvalue())
                            markdown_content = convert_pdf_to_markdown(pdf_path)
                            if not markdown_content:
                                st.error("Failed to convert CA Addition PDF to Markdown.")
                                st.session_state.ca_addition_raw_data = pd.DataFrame()
                                st.session_state.ca_addition_intermediate_excel = pd.DataFrame()
                            else:
                                excel_path = os.path.join(temp_dir, 'ca_addition_raw_view.xlsx')
                                if not markdown_to_excel(markdown_content, excel_path):
                                    st.error("Failed to convert Markdown to Excel for CA Addition.")
                                    st.session_state.ca_addition_raw_data = pd.DataFrame()
                                    st.session_state.ca_addition_intermediate_excel = pd.DataFrame()
                                else:
                                    df_raw = pd.read_excel(excel_path, header=None)
                                    st.session_state.ca_addition_raw_data = df_raw.fillna('').astype(str)
                                    st.session_state.ca_addition_intermediate_excel = df_raw.fillna('').astype(str)
                    else:
                        df_raw = pd.read_excel(ca_addition_file, header=None)
                        st.session_state.ca_addition_raw_data = df_raw.fillna('').astype(str)
                        st.session_state.ca_addition_intermediate_excel = df_raw.fillna('').astype(str)
                except Exception as e:
                    st.error(f"Error reading raw CA Addition file: {e}")
                    st.session_state.ca_addition_raw_data = pd.DataFrame()
                    st.session_state.ca_addition_intermediate_excel = pd.DataFrame()
                st.session_state.file_identifiers['ca_addition_file'] = ca_addition_identifier
        if st.session_state.ca_addition_raw_data is not None and not st.session_state.ca_addition_raw_data.empty:
            if header_row_index >= len(st.session_state.ca_addition_raw_data):
                st.error(f"Header row index {header_row_index+1} is out of range (file has {len(st.session_state.ca_addition_raw_data)} rows).")
            else:
                with st.expander("Raw CA Addition Data"):
                    st.dataframe(st.session_state.ca_addition_raw_data)
                if ca_addition_file.name.lower().endswith('.pdf') and st.session_state.ca_addition_intermediate_excel is not None:
                    with st.expander("Intermediate CA Addition Excel Data (After PDF Conversion)"):
                        st.dataframe(st.session_state.ca_addition_intermediate_excel)
        columns = []
        if st.session_state.ca_addition_raw_data is not None and not st.session_state.ca_addition_raw_data.empty:
            if header_row_index < len(st.session_state.ca_addition_raw_data):
                try:
                    df_raw_header = st.session_state.ca_addition_raw_data.iloc[header_row_index]
                    columns = [str(x).strip() if str(x).strip() else f"Column_{i}" for i, x in enumerate(df_raw_header)]
                except Exception as e:
                    logger.warning(f"Could not read headers from row {header_row_index+1}: {e}")
                    columns = [""]
        col1, col2 = st.columns(2)
        with col1:
            date_col = st.selectbox("Date Column", [""] + columns, key="ca_addition_date_column")
            amount_col = st.selectbox("Amount Column", [""] + columns, key="ca_addition_amount_column")
        with col2:
            life_col = st.selectbox("Life Column", [""] + columns, key="ca_addition_life_column")
            description_col = st.selectbox("Description Column", [""] + columns, key="ca_addition_description_column")
        if ca_addition_identifier != st.session_state.file_identifiers.get('ca_addition_processed_identifier'):
            st.session_state.ca_addition_result = {}
            st.session_state.file_identifiers['ca_addition_processed_identifier'] = ca_addition_identifier
        if st.button("Process CA Addition", type="primary"):
            if st.session_state.ca_addition_raw_data is not None and not st.session_state.ca_addition_raw_data.empty and header_row_index < len(st.session_state.ca_addition_raw_data):
                if not all([date_col, amount_col, life_col]):
                    st.warning("Please select Date, Amount, and Life columns.")
                elif not st.session_state.fiscal_end_date:
                    st.warning("Please select a valid fiscal end date before processing CA Addition.")
                else:
                    with st.spinner("Processing CA Addition..."):
                        result = get_ca_add_del_columns(
                            ca_addition_file, "addition", header_row_index,
                            date_col, amount_col, life_col, description_col
                        )
                        logger.debug(f"CA Addition result type: {type(result.get('dataframe'))}")
                        logger.debug(f"CA Addition result content: {result.get('dataframe')}")
                        st.session_state.ca_addition_result = result
                        st.session_state.file_identifiers['ca_addition_processed_identifier'] = ca_addition_identifier
                        st.session_state.ca_gl_matches = {}
                        st.session_state.ca_gl_mapping = []
                        st.session_state.variance_result = {}
                        st.session_state.processing_flags['process_assets'] = False
                        st.session_state.ask_ca_deletion = True
                        st.session_state.show_ca_deletion = False
                        st.session_state.show_ca_gl = False
                        st.session_state.show_variance = False
                        st.session_state.show_workbook = False

                        # Categorize CA Addition amounts by date
                        if "dataframe" in result:
                            # Convert list to DataFrame if necessary
                            if isinstance(result["dataframe"], list):
                                df = pd.DataFrame(result["dataframe"])
                            else:
                                df = result["dataframe"]
                            # Check if DataFrame is not empty
                            if not df.empty:
                                try:
                                    df['DATE'] = pd.to_datetime(df['DATE'], errors='coerce')
                                    fiscal_end_date_dt = pd.to_datetime(st.session_state.fiscal_end_date, format="%m/%d/%Y")
                                    fiscal_end_date_minus_12m = fiscal_end_date_dt - pd.Timedelta(days=365)

                                    df_within_12m = df[df['DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt)]
                                    # Identify category headers: non-empty description and zero depreciation calculation.
                                    # These should be preserved even if their DATE field is NaT.
                                    is_category_header = pd.Series([False] * len(df), index=df.index)
                                    if 'ASSET DESCRIPTION' in df.columns and 'DEP CALCULATION AS PER AUDITOR' in df.columns:
                                        is_category_header = (df['ASSET DESCRIPTION'].astype(str).str.strip() != '') & \
                                                                (df['DEP CALCULATION AS PER AUDITOR'].abs() < 0.001)
                                    
                                    # Identify data rows that are "before 12 months" (must have a valid date not in the last 12 months)
                                    is_data_row_and_before_12m = pd.Series([False] * len(df), index=df.index)
                                    if 'DATE' in df.columns:
                                        is_data_row_and_before_12m = df['DATE'].notna() & \
                                                                        (~df['DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt))

                                    # Include rows if they are category headers OR data rows before 12 months
                                    df_before_12m = df[is_category_header | is_data_row_and_before_12m]

                                    st.session_state.ca_addition_within_12m = df_within_12m
                                    st.session_state.ca_addition_before_12m = df_before_12m

                                    with st.expander("CA Addition - Within 12 Months (Capital assets, being depreciated)"):
                                        st.dataframe(df_within_12m)
                                    with st.expander("CA Addition - Before 12 Months (Less: accumulated depreciation)"):
                                        st.dataframe(df_before_12m)
                                except Exception as e:
                                    st.error(f"Error processing CA Addition dates: {e}")
                                    st.session_state.ca_addition_within_12m = pd.DataFrame()
                                    st.session_state.ca_addition_before_12m = pd.DataFrame()
                            else:
                                st.session_state.ca_addition_within_12m = pd.DataFrame()
                                st.session_state.ca_addition_before_12m = pd.DataFrame()
                                st.warning("CA Addition DataFrame is empty.")
                        else:
                            st.session_state.ca_addition_within_12m = pd.DataFrame()
                            st.session_state.ca_addition_before_12m = pd.DataFrame()
                            if "error" in result:
                                st.error(result["error"])
            if "dataframe" in st.session_state.ca_addition_result and "error" not in st.session_state.ca_addition_result:
                    with st.expander("CA Addition Results"):
                        df = pd.DataFrame(st.session_state.ca_addition_result["dataframe"])
                        st.dataframe(df)
                        if 'DEP CALCULATION AS PER AUDITOR' in df.columns:
                            non_zero_dep = df['DEP CALCULATION AS PER AUDITOR'].abs() >= 0.01
                            if not non_zero_dep.any():
                                st.warning("All 'Dep Calculation as per Auditor' values are zero or near-zero.")
                                if 'AMOUNTS' in df.columns and 'LIFE' in df.columns:
                                    st.write("AMOUNTS and LIFE values:")
                                    st.dataframe(df[['AMOUNTS', 'LIFE', 'DEP CALCULATION AS PER AUDITOR']])
                        output = io.StringIO()
                        df.to_csv(output, index=False)
                        output.seek(0)
        if st.button("Next: CA Deletion", type="primary"):
            st.session_state.current_step = 4
            st.rerun()
        elif "error" in st.session_state.ca_addition_result:
            st.error(st.session_state.ca_addition_result["error"])

# --- Step 5: CA Deletion ---
if st.session_state.current_step == 4:
    st.markdown("### Step 5: CA Deletion")
    st.info("If you have a CA Deletion file, upload it here. Otherwise, proceed.")
    ca_deletion_file = st.file_uploader("Upload CA Deletion (Excel/PDF)", type=["xlsx", "xls", "pdf"], key="ca_deletion_file")
    ca_deletion_identifier = get_file_identifier(ca_deletion_file)
    if ca_deletion_file:
        st.success(f"Uploaded: {ca_deletion_file.name} ({ca_deletion_file.size/1024:.1f} KB)")
        header_row_index = st.number_input(
            "Header Row Index (Enter the row number as it appears in Excel or converted PDF table, e.g., 1 for first row)",
            min_value=1,
            value=st.session_state.ca_deletion_raw_header_index + 1,
            key="ca_deletion_header_row_index_user"
        ) - 1
        process_raw_deletion_data = False
        if ca_deletion_identifier != st.session_state.file_identifiers.get('ca_deletion_file'):
            process_raw_deletion_data = True
            st.session_state.ca_deletion_raw_header_index = header_row_index
        elif st.session_state.ca_deletion_raw_data is None or header_row_index != st.session_state.ca_deletion_raw_header_index:
            process_raw_deletion_data = True
            st.session_state.ca_deletion_raw_header_index = header_row_index
        if process_raw_deletion_data:
            with st.spinner("Reading raw CA Deletion data..."):
                try:
                    if ca_deletion_file.name.lower().endswith('.pdf'):
                        with tempfile.TemporaryDirectory() as temp_dir:
                            pdf_path = os.path.join(temp_dir, secure_filename(ca_deletion_file.name))
                            with open(pdf_path, 'wb') as f:
                                f.write(ca_deletion_file.getvalue())
                            markdown_content = convert_pdf_to_markdown(pdf_path)
                            if not markdown_content:
                                st.error("Failed to convert CA Deletion PDF to Markdown.")
                                st.session_state.ca_deletion_raw_data = pd.DataFrame()
                                st.session_state.ca_deletion_intermediate_excel = pd.DataFrame()
                            else:
                                excel_path = os.path.join(temp_dir, 'ca_deletion_raw_view.xlsx')
                                if not markdown_to_excel(markdown_content, excel_path):
                                    st.error("Failed to convert Markdown to Excel for CA Deletion.")
                                    st.session_state.ca_deletion_raw_data = pd.DataFrame()
                                    st.session_state.ca_deletion_intermediate_excel = pd.DataFrame()
                                else:
                                    df_raw = pd.read_excel(excel_path, header=None)
                                    st.session_state.ca_deletion_raw_data = df_raw.fillna('').astype(str)
                                    st.session_state.ca_deletion_intermediate_excel = df_raw.fillna('').astype(str)
                    else:
                        df_raw = pd.read_excel(ca_deletion_file, header=None)
                        st.session_state.ca_deletion_raw_data = df_raw.fillna('').astype(str)
                        st.session_state.ca_deletion_intermediate_excel = df_raw.fillna('').astype(str)
                except Exception as e:
                    st.error(f"Error reading raw CA Deletion file: {e}")
                    st.session_state.ca_deletion_raw_data = pd.DataFrame()
                    st.session_state.ca_deletion_intermediate_excel = pd.DataFrame()
                st.session_state.file_identifiers['ca_deletion_file'] = ca_deletion_identifier
        if st.session_state.ca_deletion_raw_data is not None and not st.session_state.ca_deletion_raw_data.empty:
            if header_row_index >= len(st.session_state.ca_deletion_raw_data):
                st.error(f"Header row index {header_row_index+1} is out of range (file has {len(st.session_state.ca_deletion_raw_data)} rows).")
            else:
                with st.expander("Raw CA Deletion Data"):
                    st.dataframe(st.session_state.ca_deletion_raw_data)
                if ca_deletion_file.name.lower().endswith('.pdf') and st.session_state.ca_deletion_intermediate_excel is not None:
                    with st.expander("Intermediate CA Deletion Excel Data (After PDF Conversion)"):
                        st.dataframe(st.session_state.ca_deletion_intermediate_excel)
        columns = []
        if st.session_state.ca_deletion_raw_data is not None and not st.session_state.ca_deletion_raw_data.empty:
            if header_row_index < len(st.session_state.ca_deletion_raw_data):
                try:
                    df_raw_header = st.session_state.ca_deletion_raw_data.iloc[header_row_index]
                    columns = [str(x).strip() if str(x).strip() else f"Column_{i}" for i, x in enumerate(df_raw_header)]
                except Exception as e:
                    logger.warning(f"Could not read headers from row {header_row_index+1}: {e}")
                    columns = [""]
        col1, col2 = st.columns(2)
        with col1:
            date_col = st.selectbox("Date Column", [""] + columns, key="ca_deletion_date_column")
            amount_col = st.selectbox("Amount Column", [""] + columns, key="ca_deletion_amount_column")
        with col2:
            life_col = st.selectbox("Life Column", [""] + columns, key="ca_deletion_life_column")
            description_col = st.selectbox("Description Column", [""] + columns, key="ca_deletion_description_column")
        if ca_deletion_identifier != st.session_state.file_identifiers.get('ca_deletion_processed_identifier'):
            st.session_state.ca_deletion_result = {}
            st.session_state.file_identifiers['ca_deletion_processed_identifier'] = ca_deletion_identifier
        if st.button("Process CA Deletion", type="primary"):
            if st.session_state.ca_deletion_raw_data is not None and not st.session_state.ca_deletion_raw_data.empty and header_row_index < len(st.session_state.ca_deletion_raw_data):
                if not all([date_col, amount_col, life_col]):
                    st.warning("Please select Date, Amount, and Life columns.")
                elif not st.session_state.fiscal_end_date:
                    st.warning("Please select a valid fiscal end date before processing CA Deletion.")
                else:
                    with st.spinner("Processing CA Deletion..."):
                        result = get_ca_add_del_columns(
                            ca_deletion_file, "deletion", header_row_index,
                            date_col, amount_col, life_col, description_col
                        )
                        st.session_state.ca_deletion_result = result
                        st.session_state.file_identifiers['ca_deletion_processed_identifier'] = ca_deletion_identifier
                        st.session_state.ca_gl_matches = {}
                        st.session_state.ca_gl_mapping = []
                        st.session_state.variance_result = {}
                        st.session_state.processing_flags['process_assets'] = False
                        st.session_state.current_step = 5
                        st.rerun()
                        if "dataframe" in result and not result["dataframe"].empty:
                            df = pd.DataFrame(result["dataframe"])
                            try:
                                df['DATE'] = pd.to_datetime(df['DATE'], errors='coerce')
                                fiscal_end_date_dt = pd.to_datetime(st.session_state.fiscal_end_date, format="%m/%d/%Y")
                                fiscal_end_date_minus_12m = fiscal_end_date_dt - pd.Timedelta(days=365)
                                df_within_12m = df[df['DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt)]
                                df_before_12m = df[~df['DATE'].between(fiscal_end_date_minus_12m, fiscal_end_date_dt) & df['DATE'].notna()]
                                st.session_state.ca_deletion_within_12m = df_within_12m
                                st.session_state.ca_deletion_before_12m = df_before_12m
                                with st.expander("CA Deletion - Within 12 Months (Capital assets, being depreciated)"):
                                    st.dataframe(df_within_12m)
                                with st.expander("CA Deletion - Before 12 Months (Less: accumulated depreciation)"):
                                    st.dataframe(df_before_12m)
                            except Exception as e:
                                st.error(f"Error processing CA Deletion dates: {e}")
                                st.session_state.ca_deletion_within_12m = pd.DataFrame()
                                st.session_state.ca_deletion_before_12m = pd.DataFrame()
                        else:
                            st.session_state.ca_deletion_within_12m = pd.DataFrame()
                            st.session_state.ca_deletion_before_12m = pd.DataFrame()
                            if "error" in result:
                                st.error(result["error"])
        if "dataframe" in st.session_state.ca_deletion_result and "error" not in st.session_state.ca_deletion_result:
            with st.expander("CA Deletion Results"):
                df = pd.DataFrame(st.session_state.ca_deletion_result["dataframe"])
                st.dataframe(df)
                output = io.StringIO()
                df.to_csv(output, index=False)
                output.seek(0)
        elif "error" in st.session_state.ca_deletion_result:
            st.error(st.session_state.ca_deletion_result["error"])
    if st.button("Next: CA to GL Mapping", type="primary"):
        st.session_state.current_step = 5
        st.rerun()

# --- Step 6: CA to GL Mapping ---
if st.session_state.current_step == 5:
    st.markdown("### Step 6: CA Listing to GL Mapping")
    st.info("Map your CA data to GL codes. Use the expanders below to review and confirm mappings.")
    

    if (st.session_state.ca_addition_result.get("dataframe") and 
    st.session_state.excel_unfiltered_dataframe is not None and 
    not st.session_state.excel_unfiltered_dataframe.empty):

        # Log the state of the DataFrames
        logger.info(f"CA Addition Within 12m: {st.session_state.ca_addition_within_12m}")
        logger.info(f"CA Addition Before 12m: {st.session_state.ca_addition_before_12m}")
        logger.info(f"CA Deletion Within 12m: {st.session_state.ca_deletion_within_12m}")
        logger.info(f"CA Deletion Before 12m: {st.session_state.ca_deletion_before_12m}")
        logger.info(f"Excel Data: {st.session_state.excel_unfiltered_dataframe}")

        # Convert Excel data for matching
        excel_df_for_matching = st.session_state.excel_unfiltered_dataframe.copy()
        all_gl_rows = excel_df_for_matching.to_dict(orient='records')
        gl_options = [""] + [f"{row.get('GL_CODE', 'N/A')} (Amount: {row.get('AMOUNTS', 'N/A')}, Date: {row.get('DATE', 'N/A')})" for row in all_gl_rows]

        # Function to display category-wise mapping UI for a CA DataFrame
        def display_mapping_ui(ca_df, section_title, source, date_category):
            if ca_df.empty:
                return  # Do not display "No data to map" message here; handled by caller

            st.subheader(section_title)
            # Identify categories based on zero DEP CALCULATION AS PER AUDITOR
            potential_categories = []
            if 'DEP CALCULATION AS PER AUDITOR' in ca_df.columns and 'ASSET DESCRIPTION' in ca_df.columns:
                for i, row_data in ca_df.iterrows():
                    try:
                        dep_calc_str = str(row_data.get('DEP CALCULATION AS PER AUDITOR', '')).strip()
                        dep_calc_str = re.sub(r'[^\d.-]', '', dep_calc_str)
                        if dep_calc_str:
                            dep_calc_val = float(dep_calc_str)
                            if abs(dep_calc_val) < 0.001:  # Identified as a category header
                                potential_categories.append({
                                    'original_index': i,
                                    'description': row_data.get('ASSET DESCRIPTION', f"Category at index {i}")
                                })
                    except (ValueError, TypeError):
                        continue

            if not potential_categories:
                st.info(f"No categories (rows with zero 'Dep Calculation') found in {section_title}.")
                return

            for cat_info in potential_categories:
                cat_header_original_idx = cat_info['original_index']
                cat_header_desc = cat_info['description']

                # Per-category session state keys
                s_key_selected_subs = f"pcat_selected_subs_{source}_{date_category}_{cat_header_original_idx}"
                s_key_sum = f"pcat_sum_{source}_{date_category}_{cat_header_original_idx}"
                s_key_gl_matches = f"pcat_gl_matches_{source}_{date_category}_{cat_header_original_idx}"
                s_key_selected_gl_str = f"pcat_selected_gl_str_{source}_{date_category}_{cat_header_original_idx}"

                # Initialize per-category session state if not present
                if s_key_selected_subs not in st.session_state:
                    st.session_state[s_key_selected_subs] = []
                if s_key_sum not in st.session_state:
                    st.session_state[s_key_sum] = 0.0
                if s_key_gl_matches not in st.session_state:
                    st.session_state[s_key_gl_matches] = []
                if s_key_selected_gl_str not in st.session_state:
                    st.session_state[s_key_selected_gl_str] = ""

                with st.expander(f"Category: {cat_header_desc} (Header Index: {cat_header_original_idx}) - Sum & Match Assets"):
                    sub_items_for_this_category = []
                    # Determine sub-items for the current category
                    for sub_item_idx in range(cat_header_original_idx + 1, len(ca_df)):
                        current_sub_row = ca_df.iloc[sub_item_idx]
                        try:
                            current_sub_dep_calc_str = str(current_sub_row.get('DEP CALCULATION AS PER AUDITOR', '')).strip()
                            current_sub_dep_calc_str = re.sub(r'[^\d.-]', '', current_sub_dep_calc_str)
                            if current_sub_dep_calc_str:
                                current_sub_dep_calc_val = float(current_sub_dep_calc_str)
                                if current_sub_dep_calc_val == 0.0:  # Found next category header
                                    break
                            sub_items_for_this_category.append({
                                'original_index': sub_item_idx,
                                'row_data': current_sub_row.to_dict()
                            })
                        except (ValueError, TypeError):
                            sub_items_for_this_category.append({
                                'original_index': sub_item_idx,
                                'row_data': current_sub_row.to_dict()
                            })

                    if not sub_items_for_this_category:
                        st.write("No assets found under this category.")
                        continue

                    selected_sub_indices = []
                    for sub_item_data in sub_items_for_this_category:
                        sub_item_orig_idx = sub_item_data['original_index']
                        sub_item_dict = sub_item_data['row_data']
                        sub_desc = sub_item_dict.get('ASSET DESCRIPTION', f"Asset at index {sub_item_orig_idx}")
                        sub_amount = sub_item_dict.get('DEP CALCULATION AS PER AUDITOR', 'N/A')

                        cb_key = f"pcat_sub_cb_{source}_{date_category}_{cat_header_original_idx}_{sub_item_orig_idx}"
                        is_checked = st.checkbox(
                            f"{sub_desc} (Dep Calc: {sub_amount})",
                            key=cb_key,
                            value=(sub_item_orig_idx in st.session_state[s_key_selected_subs])
                        )
                        if is_checked:
                            selected_sub_indices.append(sub_item_orig_idx)
                    st.session_state[s_key_selected_subs] = selected_sub_indices

                    sum_search_btn_key = f"pcat_sum_btn_{source}_{date_category}_{cat_header_original_idx}"
                    if st.button("Sum Assets for THIS Category & Search GL", key=sum_search_btn_key):
                        st.session_state[s_key_sum] = 0.0
                        st.session_state[s_key_gl_matches] = []
                        st.session_state[s_key_selected_gl_str] = ""

                        if not st.session_state[s_key_selected_subs]:
                            st.warning("Please select at least one asset under this category.")
                        else:
                            category_sum = 0.0
                            for item_idx in st.session_state[s_key_selected_subs]:
                                try:
                                    asset_row = ca_df.iloc[item_idx]
                                    amount_str = str(asset_row.get('DEP CALCULATION AS PER AUDITOR', '')).strip()
                                    amount_str = re.sub(r'[^\d.-]', '', amount_str)
                                    if amount_str:
                                        item_amount = float(amount_str)
                                        if item_amount != 0.0:
                                            category_sum += item_amount
                                except (ValueError, TypeError, IndexError) as e:
                                    logger.warning(f"Error parsing amount for asset idx {item_idx} in cat {cat_header_original_idx}: {e}")
                            st.session_state[s_key_sum] = category_sum
                            st.write(f"Sum for category '{cat_header_desc}': {category_sum:.2f}")

                            if category_sum == 0.0:
                                st.info("Sum for this category is zero. No GL search.")
                            else:
                                gl_matches = []
                                for gl_row in all_gl_rows:
                                    try:
                                        gl_amt_str = str(gl_row.get('AMOUNTS', '')).strip()
                                        gl_amt_str = re.sub(r'[^\d.-]', '', gl_amt_str)
                                        if not gl_amt_str:
                                            continue
                                        gl_amt = float(gl_amt_str)
                                        if gl_amt == 0.0:
                                            continue
                                        if (abs(category_sum - gl_amt) < AMOUNT_MATCH_TOLERANCE) or \
                                        (abs(category_sum - (-gl_amt)) < AMOUNT_MATCH_TOLERANCE):
                                            gl_matches.append(gl_row)
                                    except (ValueError, TypeError):
                                        continue
                                st.session_state[s_key_gl_matches] = gl_matches
                                if not gl_matches:
                                    st.info(f"No GL rows found for sum {category_sum:.2f} of category '{cat_header_desc}'.")

                    if st.session_state[s_key_gl_matches]:
                        st.write(f"Matching GL Rows for Category '{cat_header_desc}' Sum ({st.session_state[s_key_sum]:.2f}):")
                        st.dataframe(pd.DataFrame(st.session_state[s_key_gl_matches]))

                        gl_opts = [""] + [f"{gl_r.get('GL_CODE', 'N/A')} (Amount: {gl_r.get('AMOUNTS', 'N/A')}, Date: {gl_r.get('DATE', 'N/A')})" for gl_r in st.session_state[s_key_gl_matches]]
                        st.session_state[s_key_selected_gl_str] = st.selectbox(
                            f"Select GL Row for Category '{cat_header_desc}':",
                            gl_opts,
                            key=f"pcat_gl_sel_{source}_{date_category}_{cat_header_original_idx}",
                            index=gl_opts.index(st.session_state[s_key_selected_gl_str]) if st.session_state[s_key_selected_gl_str] in gl_opts else 0
                        )

                        confirm_btn_key = f"pcat_confirm_btn_{source}_{date_category}_{cat_header_original_idx}"
                        if st.button("Confirm Mapping of GL to THIS Category", key=confirm_btn_key):
                            if st.session_state[s_key_selected_gl_str]:
                                final_gl_row = next(
                                    (gl for gl in st.session_state[s_key_gl_matches] if 
                                    f"{gl.get('GL_CODE', 'N/A')} (Amount: {gl.get('AMOUNTS', 'N/A')}, Date: {gl.get('DATE', 'N/A')})" == st.session_state[s_key_selected_gl_str]),
                                    None
                                )

                                if 0 <= cat_header_original_idx < len(ca_df):
                                    category_header_row_data = ca_df.iloc[cat_header_original_idx].to_dict()
                                    if final_gl_row and category_header_row_data:
                                        # Remove previous mappings for this category
                                        st.session_state.ca_gl_mapping = [
                                            m for m in st.session_state.ca_gl_mapping if not (
                                                m.get('category_header_original_index') == cat_header_original_idx and
                                                m.get('source') == source and
                                                m.get('date_category') == date_category
                                            )
                                        ]
                                        # Add new mapping
                                        st.session_state.ca_gl_mapping.append({
                                            "ca_row_index": cat_header_original_idx,
                                            "ca_row": category_header_row_data,
                                            "selected_gl_row": final_gl_row,
                                            "match_type": "per_category_hierarchical_sum",
                                            "category_header_original_index": cat_header_original_idx,
                                            "category_header_description": cat_header_desc,
                                            "category_sum_value": st.session_state[s_key_sum],
                                            "contributing_sub_items_indices": st.session_state[s_key_selected_subs],
                                            "source": source,
                                            "date_category": date_category
                                        })
                                        st.success(f"Mapped GL row to Category '{cat_header_desc}' (Index: {cat_header_original_idx}).")
                                        # Reset UI state
                                        st.session_state[s_key_selected_subs] = []
                                        st.session_state[s_key_sum] = 0.0
                                        st.session_state[s_key_gl_matches] = []
                                        st.session_state[s_key_selected_gl_str] = ""
                                        st.rerun()
                                    else:
                                        st.error("Selected GL row data or Category Header data could not be retrieved.")
                                else:
                                    st.error(f"Category Header index {cat_header_original_idx} is out of bounds.")
                            else:
                                st.warning("Please select a GL row to map to this category.")

        # CA Addition Within 12 Months
        if not st.session_state.ca_addition_within_12m.empty:
            display_mapping_ui(
                st.session_state.ca_addition_within_12m,
                "CA Addition Matches - Within 12 Months (Capital assets, being depreciated)",
                "addition",
                "within_12m"
            )
        else:
            st.info("No data to map in CA Addition Matches - Within 12 Months (Capital assets, being depreciated).")

        # CA Addition Before 12 Months
        if not st.session_state.ca_addition_before_12m.empty:
            display_mapping_ui(
                st.session_state.ca_addition_before_12m,
                "CA Addition Matches - Before 12 Months (Less: accumulated depreciation)",
                "addition",
                "before_12m"
            )
        else:
            st.info("No data to map in CA Addition Matches - Before 12 Months (Less: accumulated depreciation).")

        # CA Deletion Within 12 Months (only if CA Deletion file was uploaded)
        if st.session_state.show_ca_deletion and not st.session_state.ca_deletion_within_12m.empty:
            display_mapping_ui(
                st.session_state.ca_deletion_within_12m,
                "CA Deletion Matches - Within 12 Months (Capital assets, being depreciated)",
                "deletion",
                "within_12m"
            )

        # CA Deletion Before 12 Months (only if CA Deletion file was uploaded)
        if st.session_state.show_ca_deletion and not st.session_state.ca_deletion_before_12m.empty:
            display_mapping_ui(
                st.session_state.ca_deletion_before_12m,
                "CA Deletion Matches - Before 12 Months (Less: accumulated depreciation)",
                "deletion",
                "before_12m"
            )

        # Debug: Display current mappings
        with st.expander("Current CA to GL Mappings (Debug)"):
            if st.session_state.ca_gl_mapping:
                mapping_df = pd.DataFrame([
                    {
                        "Category": m.get("category_header_description", "N/A"),
                        "Source": m.get("source", "N/A"),
                        "Date Category": m.get("date_category", "N/A"),
                        "GL Code": m.get("selected_gl_row", {}).get("GL_CODE", "N/A"),
                        "GL Amount": m.get("selected_gl_row", {}).get("AMOUNTS", "N/A"),
                        "GL Date": m.get("selected_gl_row", {}).get("DATE", "N/A"),
                        "CA Sum": m.get("category_sum_value", 0.0)
                    } for m in st.session_state.ca_gl_mapping
                ])
                st.dataframe(mapping_df)
                logger.info(f"Current CA to GL mappings: {st.session_state.ca_gl_mapping}")
            else:
                st.write("No CA to GL mappings stored.")
                logger.error("CA to GL mappings is empty.")

        st.session_state.show_variance = True
        if st.button("Next: Variance Calculation", type="primary"):
            st.session_state.current_step = 6
            st.rerun()

    else:
        st.info("Please upload and process CA Addition and Excel (GL Data) files.")
        st.session_state.show_variance = False



if st.session_state.current_step == 6:
    st.markdown("### Step 7: Variance Calculation")

    st.info("Calculate variances and review the results. You can manually map additions/deletions if needed.")
    process_assets_clicked = st.button("Calculate Variance", type="primary")

    if process_assets_clicked:
        if st.session_state.excel_unfiltered_dataframe is None or st.session_state.excel_unfiltered_dataframe.empty:
            st.warning("Please upload and process the Excel (GL Data) file first.")
        elif "dataframe" not in st.session_state.pdf_result or not st.session_state.pdf_result.get("dataframe"):
            st.warning("Please upload and process the PDF file first.")
        elif not st.session_state.fiscal_end_date:
            st.warning("Please select a valid fiscal end date before calculating variance.")
        else:
            with st.spinner("Calculating Variances..."):
                # Reset manual mappings
                st.session_state.manual_addition_mappings = {}
                if st.session_state.show_ca_deletion:
                    st.session_state.manual_deletion_mappings = {}

                # Get filtered GL data
                excel_data_for_variance_df = st.session_state.excel_unfiltered_dataframe.copy()

                # Filter by date and account type
                if 'DATE' in excel_data_for_variance_df.columns:
                    excel_data_for_variance_df = excel_data_for_variance_df[
                        excel_data_for_variance_df['DATE'].astype(str).str.contains('Opening Balance|Current Balance', case=False, na=False)
                    ]
                if 'ACCOUNT_TYPE' in excel_data_for_variance_df.columns:
                    excel_data_for_variance_df = excel_data_for_variance_df[
                        excel_data_for_variance_df['ACCOUNT_TYPE'].astype(str).str.contains('fixed asset', case=False, na=False)
                    ]

                # Save filtered for step 8
                st.session_state.excel_data_for_variance_df_filtered = excel_data_for_variance_df.copy()

                # Add GL rows from CA-GL mapping
                selected_gl_codes = set(excel_data_for_variance_df.get('GL_CODE', []).astype(str).str.strip().str.upper().tolist())
                additional_gl_rows = []

                for mapping in st.session_state.ca_gl_mapping:
                    selected_gl_row = mapping.get('selected_gl_row')
                    if selected_gl_row:
                        gl_code = str(selected_gl_row.get('GL_CODE', '')).strip().upper()
                        if gl_code and gl_code not in selected_gl_codes:
                            additional_gl_rows.append(selected_gl_row)
                            selected_gl_codes.add(gl_code)

                final_excel_data_list = excel_data_for_variance_df.to_dict(orient='records') + additional_gl_rows

                if not final_excel_data_list:
                    st.warning("No Excel data for variance calculation.")
                    st.session_state.variance_result = {"warning": "No data for variance calculation."}
                    st.session_state.processing_flags['process_assets'] = True
                    st.session_state.show_workbook = True
                else:
                    # Preprocess and calculate
                    # st.dataframe(st.session_state.pdf_result["dataframe"])
                    # st.dataframe(excel_data_for_variance_df)
                    if isinstance(st.session_state.pdf_result.get("dataframe"), list):
                        pdf_df = pd.DataFrame(st.session_state.pdf_result["dataframe"])
                    else:
                        st.warning("PDF data is not in expected list format.")
                        
                    preprocessed_excel_data = preprocess_excel_data(final_excel_data_list)
                    variance_result = calculate_variance_with_mistral(
                        gl_df=preprocessed_excel_data,
                        pdf_df=pdf_df
                    )
                    st.session_state.variance_result = variance_result
                    st.session_state.processing_flags['process_assets'] = True
                    st.session_state.show_workbook = True

                    if 'variances' not in variance_result or not variance_result['variances']:
                        st.warning("No variances calculated. Check input data or calculation logic.")
                    else:
                        variance_df = pd.DataFrame(variance_result['variances'])

                        
                        # Add Additions and Deletions columns
                        variance_df['Additions'] = 0.0
                        if st.session_state.show_ca_deletion:
                            variance_df['Deletions'] = 0.0

                        # Save to session
                        st.session_state.variance_df = variance_df
                        st.session_state.variance_result['variances'] = variance_df.to_dict(orient='records')

                        st.success("Variance calculation completed successfully.")

                        # Display variance table
                        st.subheader("Variance Table")
                        st.dataframe(
                            variance_df,
                            use_container_width=True
                        )

    # Button to go to Step 8
    if st.button("Next: Proceed to Manual Mapping", type="primary"):
        st.session_state.current_step = 7
        st.rerun()



##############
# --- Step 8: Manual Mapping Entry Point ---
if st.session_state.current_step == 7:
  #  st.markdown("### Step 8: Manual Mapping for Additions and Deletions")


        # Display variance results and manual mapping UI
    if st.session_state.processing_flags['process_assets']:
            # Ensure show_workbook remains True after variance calculation
            st.session_state.show_workbook = True

            if "error" in st.session_state.variance_result:
                st.error(st.session_state.variance_result["error"])
            elif 'variances' in st.session_state.variance_result and st.session_state.variance_result['variances']:
                st.subheader("Variance Results with Manual Additions/Deletions Mapping")

                # Verify CA data availability
                ca_addition_within_12m = st.session_state.ca_addition_within_12m
                ca_addition_before_12m = st.session_state.ca_addition_before_12m
                ca_deletion_within_12m = st.session_state.ca_deletion_within_12m
                ca_deletion_before_12m = st.session_state.ca_deletion_before_12m

                if ca_addition_within_12m.empty and ca_addition_before_12m.empty and ca_deletion_within_12m.empty and ca_deletion_before_12m.empty:
                    st.warning("No CA Addition or Deletion data available. Ensure CA to GL mapping was completed successfully.")
                    logger.warning("CA data empty in variance section despite GL mapping data being present.")

                # Initialize session state for manual mappings if not already done
                if 'manual_addition_mappings' not in st.session_state:
                    st.session_state.manual_addition_mappings = {}  # {section: {description: {category_idx: [sub_item_indices]}}}
                if 'manual_deletion_mappings' not in st.session_state and st.session_state.show_ca_deletion:
                    st.session_state.manual_deletion_mappings = {}  # {section: {description: {category_idx: [sub_item_indices]}}}

                # Create a copy of the variance DataFrame
                variance_df = pd.DataFrame(st.session_state.variance_result["variances"]).copy()

                # Dynamically extract sections and descriptions from variance_df
                sections = {}
                section_candidates = []
                descriptions_under_sections = {}

                if not variance_df.empty and 'Description' in variance_df.columns:
                    # Identify potential sections (broad categories)
                    all_descriptions = variance_df['Description'].dropna().astype(str).str.strip().tolist()
                    for desc in all_descriptions:
                        if not desc:
                            continue
                        # Heuristic to identify sections: Known section names or broad categories
                        if desc.lower() in ["capital assets, being depreciated", "less: accumulated depreciation"]:
                            section_candidates.append(desc)
                            sections[desc] = []
                            descriptions_under_sections[desc] = []
                        elif "total" in desc.lower() or desc.lower() in ["", "description"]:
                            # Skip total rows or invalid descriptions
                            continue
                        else:
                            # This is likely a description under a section
                            sections.setdefault("Unassigned", []).append(desc)

                    # Assign descriptions to sections based on their position in variance_df
                    current_section = None
                    description_indices = {}  # To store indices of descriptions in variance_df
                    for idx, desc in enumerate(variance_df['Description'].dropna().astype(str).str.strip()):
                        if desc.lower() in ["capital assets, being depreciated", "less: accumulated depreciation"]:
                            current_section = desc
                        elif current_section and desc not in section_candidates and desc in sections.get("Unassigned", []):
                            descriptions_under_sections[current_section].append(desc)
                            description_indices[desc] = idx
                            if desc in sections.get("Unassigned", []):
                                sections["Unassigned"].remove(desc)

                    # Clean up: Remove Unassigned if empty
                    if "Unassigned" in sections and not sections["Unassigned"]:
                        del sections["Unassigned"]
                else:
                    st.warning("No descriptions found in variance data. Manual mapping cannot proceed.")
                    logger.warning("Variance DataFrame is empty or missing 'Description' column.")
                    sections = {}

                # If no sections were identified, fall back to a simpler structure
                if not section_candidates:
                    st.warning("No sections identified in variance data. Treating all entries as descriptions under a default section.")
                    sections["Default Section"] = variance_df['Description'].dropna().astype(str).str.strip().tolist()
                    descriptions_under_sections["Default Section"] = sections["Default Section"]
                    for idx, desc in enumerate(variance_df['Description'].dropna().astype(str).str.strip()):
                        description_indices[desc] = idx

                # Function to identify categories in CA data
                def identify_categories(ca_df):
                    potential_categories = []
                    if 'DEP CALCULATION AS PER AUDITOR' in ca_df.columns and 'ASSET DESCRIPTION' in ca_df.columns:
                        for i, row_data in ca_df.iterrows():
                            try:
                                dep_calc_str = str(row_data.get('DEP CALCULATION AS PER AUDITOR', '')).strip()
                                dep_calc_str = re.sub(r'[^\d.-]', '', dep_calc_str)
                                if dep_calc_str:
                                    dep_calc_val = float(dep_calc_str)
                                    if abs(dep_calc_val) < 0.001:  # Identified as a category header
                                        potential_categories.append({
                                            'original_index': i,
                                            'description': row_data.get('ASSET DESCRIPTION', f"Category at index {i}")
                                        })
                            except (ValueError, TypeError):
                                logger.warning("Error parsing DEP CALCULATION AS PER AUDITOR at index %d", i)
                                continue
                    return potential_categories

                # Function to get sub-items under a category
                def get_sub_items(ca_df, cat_header_original_idx):
                    sub_items = []
                    for sub_item_idx in range(cat_header_original_idx + 1, len(ca_df)):
                        current_sub_row = ca_df.iloc[sub_item_idx]
                        try:
                            current_sub_dep_calc_str = str(current_sub_row.get('DEP CALCULATION AS PER AUDITOR', '')).strip()
                            current_sub_dep_calc_str = re.sub(r'[^\d.-]', '', current_sub_dep_calc_str)
                            if current_sub_dep_calc_str:
                                current_sub_dep_calc_val = float(current_sub_dep_calc_str)
                                if abs(current_sub_dep_calc_val) < 0.001:  # Found next category header
                                    break
                        except (ValueError, TypeError):
                            pass
                        sub_items.append({
                            'original_index': sub_item_idx,
                            'row_data': current_sub_row.to_dict()
                        })
                    return sub_items

                # Function to display mapping UI for a single description
                def display_mapping_ui_for_description(section, description, source, date_range_label):
                    
                    # Determine the appropriate CA DataFrame based on section
                    if section.lower() == "capital assets, being depreciated":
                        ca_df = st.session_state[f"ca_{source}_within_12m"]
                        date_category = "within_12m"
                    elif section.lower() == "less: accumulated depreciation":
                        ca_df = st.session_state[f"ca_{source}_before_12m"]
                        date_category = "before_12m"
                    else:
                        st.warning(f"Unknown section '{section}'. Cannot map {source.capitalize()} data.")
                        return

                    if ca_df.empty:
                        st.info(f"No {source.capitalize()} data available for {date_range_label}.")
                        return

                    categories = identify_categories(ca_df)
                    if not categories:
                        st.info(f"No categories (rows with zero 'Dep Calculation') found in {source.capitalize()} data for {date_range_label}.")
                        return

                    # Category selection
                    import uuid

                    unique_suffix = str(uuid.uuid4())[:8]
                    category_options = [f"{cat['description']} (Index: {cat['original_index']})" for cat in categories]
                    selected_category_str = st.selectbox(
                        f"Select {source.capitalize()} Category for Description '{description}' ({date_range_label})",
                        [""] + category_options,
                        key=f"var_cat_select_addition_before_12m_{section}_{description}"
                    )

                    if not selected_category_str:
                        return

                    # Extract selected category info
                    selected_cat_idx = int(selected_category_str.split("Index: ")[1].strip(")"))
                    selected_cat = next(cat for cat in categories if cat['original_index'] == selected_cat_idx)
                    cat_header_original_idx = selected_cat['original_index']
                    cat_header_desc = selected_cat['description']

                    # Per-description session state keys
                    s_key_selected_subs = f"var_selected_subs_{source}_{date_category}_{section.replace(' ', '_')}_{description.replace(' ', '_')}_{cat_header_original_idx}"
                    s_key_sum = f"var_sum_{source}_{date_category}_{section.replace(' ', '_')}_{description.replace(' ', '_')}_{cat_header_original_idx}"

                    # Initialize per-description session state
                    if s_key_selected_subs not in st.session_state:
                        st.session_state[s_key_selected_subs] = []
                    if s_key_sum not in st.session_state:
                        st.session_state[s_key_sum] = 0.0

                    # Use a container for category sub-items instead of a nested expander
                    with st.container():
                        st.markdown(f"**Category: {cat_header_desc} (Header Index: {cat_header_original_idx})**")
                        # Get sub-items for the selected category
                        sub_items_for_this_category = get_sub_items(ca_df, cat_header_original_idx)
                        if not sub_items_for_this_category:
                            st.write("No assets found under this category.")
                            return

                        # Display checkboxes for sub-items
                        selected_sub_indices = []
                        for sub_item_data in sub_items_for_this_category:
                            sub_item_orig_idx = sub_item_data['original_index']
                            sub_item_dict = sub_item_data['row_data']
                            sub_desc = sub_item_dict.get('ASSET DESCRIPTION', f"Asset at index {sub_item_orig_idx}")
                            sub_amount_val = sub_item_dict.get('DEP CALCULATION AS PER AUDITOR', 0.0)
                            try:
                                sub_amount_display = f"{float(sub_amount_val):.2f}"
                            except ValueError:
                                sub_amount_display = "N/A"

                            cb_key = f"var_sub_cb_{source}_{date_category}_{section.replace(' ', '_')}_{description.replace(' ', '_')}_{cat_header_original_idx}_{sub_item_orig_idx}"
                            is_checked = st.checkbox(
                                f"{sub_desc} (Dep Calc: {sub_amount_display})",
                                key=cb_key,
                                value=(sub_item_orig_idx in st.session_state[s_key_selected_subs])
                            )
                            if is_checked:
                                selected_sub_indices.append(sub_item_orig_idx)
                        st.session_state[s_key_selected_subs] = selected_sub_indices

                        sum_btn_key = f"var_sum_btn_{source}_{date_category}_{section.replace(' ', '_')}_{description.replace(' ', '_')}_{cat_header_original_idx}"
                        if st.button(f"Sum Assets and Map to Description '{description}'", key=sum_btn_key):
                            st.session_state[s_key_sum] = 0.0
                            if not st.session_state[s_key_selected_subs]:
                                st.warning("Please select at least one asset under this category.")
                            else:
                                category_sum = 0.0
                                for item_idx in st.session_state[s_key_selected_subs]:
                                    try:
                                        asset_row = ca_df.iloc[item_idx]
                                        amount_str = str(asset_row.get('DEP CALCULATION AS PER AUDITOR', '')).strip()
                                        amount_str = re.sub(r'[^\d.-]', '', amount_str)
                                        if amount_str:
                                            item_amount = float(amount_str)
                                            if abs(item_amount) >= 0.001:
                                                category_sum += item_amount
                                    except (ValueError, TypeError, IndexError) as e:
                                        logger.warning(f"Error parsing amount for asset idx {item_idx} in cat {cat_header_original_idx}: {e}")
                                st.session_state[s_key_sum] = category_sum
                                st.write(f"Sum for category '{cat_header_desc}': {category_sum:.2f}")

                                # Store the mapping
                                if description in description_indices:
                                    variance_idx = description_indices[description]
                                    if section not in st.session_state[f'manual_{source}_mappings']:
                                        st.session_state[f'manual_{source}_mappings'][section] = {}
                                    if description not in st.session_state[f'manual_{source}_mappings'][section]:
                                        st.session_state[f'manual_{source}_mappings'][section][description] = {}
                                    st.session_state[f'manual_{source}_mappings'][section][description][cat_header_original_idx] = {
                                        'sub_item_indices': st.session_state[s_key_selected_subs],
                                        'sum': category_sum
                                    }
                                    st.success(f"Mapped {source.capitalize()} sum {category_sum:.2f} to description '{description}' under section '{section}'.")
                                    # Update variance DataFrame
                                    if variance_idx < len(variance_df):
                                        column_name = 'Additions' if source == 'addition' else 'Deletions'
                                        variance_df.at[variance_idx, column_name] = category_sum
                                        st.session_state.variance_df = variance_df
                                        st.session_state.variance_result['variances'] = variance_df.to_dict(orient='records')
                                    else:
                                        st.warning(f"Variance index {variance_idx} out of bounds for description '{description}'.")
                                else:
                                    st.warning(f"Description '{description}' not found in variance data.")

                # Display variance table with manual mapping UI
                for section in sections:
                    with st.expander(f"Section: {section}"):
                        descriptions = descriptions_under_sections.get(section, [])
                        if not descriptions:
                            st.write("No descriptions found under this section.")
                            continue
                        for description in descriptions:
                            st.subheader(f"Description: {description}")
                            # Display Addition mapping UI
                            display_mapping_ui_for_description(
                                section,
                                description,
                                "addition",
                                "Within 12 Months" if section.lower() == "capital assets, being depreciated" else "Before 12 Months"
                            )
                            # Display Deletion mapping UI if applicable
                            if st.session_state.show_ca_deletion:
                                display_mapping_ui_for_description(
                                    section,
                                    description,
                                    "deletion",
                                    "Within 12 Months" if section.lower() == "capital assets, being depreciated" else "Before 12 Months"
                                )

                # Display updated variance table
                st.subheader("Variance Table with Additions/Deletions")
                st.dataframe(variance_df)
                output = io.StringIO()
                variance_df.to_csv(output, index=False)
                output.seek(0)
                # st.session_state.processing_flags['process_assets'] = True
                # st.session_state.current_step = 7
                # st.rerun()

            else:
                st.warning("No variance results available. Please calculate variances first.")
                st.session_state.processing_flags['process_assets'] = True
                st.session_state.current_step = 8
                st.rerun()                 
                    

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
    if pdf_table_df is not None and not pdf_table_df.empty:
        headers = list(pdf_table_df.columns)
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


# 
if st.session_state.current_step == 7:
    #st.markdown("### Step 8: Manual Mapping for Additions and Deletions")
    st.markdown("### Step 8: Download CA Rolldorward Testwork")
    st.info("Download your completed workbook with all processed data and results.")
    try:
        df = st.session_state.variance_df.copy()

        # Ensure numeric columns exist
        for col in ['Additions', 'Deletions', 'excel_amount']:
            if col not in df.columns:
                df[col] = 0.0

        # Type-safe conversions
        df['excel_amount'] = pd.to_numeric(df['excel_amount'], errors='coerce').fillna(0)
        df['Additions'] = pd.to_numeric(df['Additions'], errors='coerce').fillna(0)
        df['Deletions'] = pd.to_numeric(df['Deletions'], errors='coerce').fillna(0)

        # ✅ Calculate values
        df['Ending Balance'] = df['excel_amount'] + df['Additions'] - df['Deletions']
        df['Balance as per TB'] = df['Ending Balance']  # you can change this if TB source is different
        df['Variance (Ending Balance)'] = df['Ending Balance'] - df['Balance as per TB']

        # Remove summary/malformed rows (like 'Total capital...')
        df = df[~df['Description'].str.contains("Total capital", case=False, na=False)]
        df = df[df['GL_CODE'].notna()]
        df = df.reset_index(drop=True)

        # Columns to export (without excel_description)
        export_columns = [
            'Section', 'GL_CODE', 'Description',
            'pdf_amount', 'excel_amount', 'variance', 'Additions',
            'Deletions', 'Ending Balance', 'Balance as per TB', 'Variance (Ending Balance)'
        ]

        for col in export_columns:
            if col not in df.columns:
                df[col] = None

        df = df[export_columns]

        # Prepare DataFrames for each sheet
        # variance_df = pd.DataFrame(st.session_state.variance_result['variances']) if 'variances' in st.session_state.variance_result else pd.DataFrame()
        variance_df = df.copy()
        # --- Filtered GL_Extract logic ---
        gl_data = st.session_state.excel_unfiltered_dataframe if st.session_state.excel_unfiltered_dataframe is not None else pd.DataFrame()
        # Filtering logic for GL_Extract (as in cap_streamlit.py)
        date_col_name_std = 'DATE'
        type_col_name_std = 'ACCOUNT_TYPE'
        filtered_gl_data = gl_data
        if date_col_name_std in filtered_gl_data.columns:
            filtered_gl_data = filtered_gl_data[
                filtered_gl_data[date_col_name_std].astype(str).str.contains(
                    'Opening Balance|Current Balance', case=False, na=False
                ).fillna(False)
            ]
        if type_col_name_std in filtered_gl_data.columns:
            filtered_gl_data = filtered_gl_data[
                filtered_gl_data[type_col_name_std].astype(str).str.contains(
                    'fixed asset', case=False, na=False
                ).fillna(False)
            ]
        # Add mapped GL rows from CA to GL mapping
        mapped_gl_rows = []
        for mapping in st.session_state.ca_gl_mapping:
            selected_gl_row = mapping.get('selected_gl_row')
            if selected_gl_row and isinstance(selected_gl_row, dict):
                gl_row = {
                    'GL_CODE': str(selected_gl_row.get('GL_CODE', '')),
                    'ACCOUNT_TYPE': selected_gl_row.get('ACCOUNT_TYPE', ''),
                    'AMOUNTS': selected_gl_row.get('AMOUNTS', 0.0),
                    'DATE': selected_gl_row.get('DATE', ''),
                    'ACCOUNT_DESCRIPTION': selected_gl_row.get('ACCOUNT_DESCRIPTION', '')
                }
                mapped_gl_rows.append(gl_row)
        expected_gl_columns = ['GL_CODE', 'ACCOUNT_TYPE', 'AMOUNTS', 'DATE', 'ACCOUNT_DESCRIPTION']
        if mapped_gl_rows:
            mapped_gl_df = pd.DataFrame(mapped_gl_rows)
            for col in expected_gl_columns:
                if col not in mapped_gl_df.columns:
                    mapped_gl_df[col] = pd.NA
            mapped_gl_df = mapped_gl_df[expected_gl_columns]
            if not filtered_gl_data.empty:
                filtered_gl_data = filtered_gl_data[filtered_gl_data.columns.intersection(expected_gl_columns)]
                for col in expected_gl_columns:
                    if col not in filtered_gl_data.columns:
                        filtered_gl_data[col] = pd.NA
                filtered_gl_data = filtered_gl_data[expected_gl_columns]
                final_gl_data = pd.concat([filtered_gl_data, mapped_gl_df], ignore_index=True)
                final_gl_data = final_gl_data.drop_duplicates(subset=['GL_CODE'], keep='last')
            else:
                final_gl_data = mapped_gl_df
        else:
            if not filtered_gl_data.empty:
                filtered_gl_data = filtered_gl_data[filtered_gl_data.columns.intersection(expected_gl_columns)]
                for col in expected_gl_columns:
                    if col not in filtered_gl_data.columns:
                        filtered_gl_data[col] = pd.NA
                filtered_gl_data = filtered_gl_data[expected_gl_columns]
            final_gl_data = filtered_gl_data
        # --- Filtered TB_Extract logic ---
        tb_data = st.session_state.tb_unfiltered_dataframe if st.session_state.tb_unfiltered_dataframe is not None else pd.DataFrame()
        if not final_gl_data.empty and 'GL_CODE' in final_gl_data.columns:
            gl_codes = final_gl_data['GL_CODE'].astype(str).str.strip().unique()
            if 'GL_CODE' in tb_data.columns:
                filtered_tb_data = tb_data[
                    tb_data['GL_CODE'].astype(str).str.strip().isin(gl_codes)
                ]
            else:
                filtered_tb_data = pd.DataFrame(columns=tb_data.columns)
        else:
            filtered_tb_data = pd.DataFrame(columns=['GL_CODE', 'ACCOUNT_TYPE', 'AMOUNTS', 'DATE', 'ACCOUNT_DESCRIPTION'])
        ca_addition_df = pd.DataFrame(st.session_state.ca_addition_result["dataframe"]) if "dataframe" in st.session_state.ca_addition_result else pd.DataFrame()
        ca_deletion_df = pd.DataFrame(st.session_state.ca_deletion_result["dataframe"]) if "dataframe" in st.session_state.ca_deletion_result else pd.DataFrame()
        pdf_table_df = pd.DataFrame(st.session_state.pdf_result["dataframe"]) if "dataframe" in st.session_state.pdf_result else pd.DataFrame()
        client_name = st.session_state.get('client_name', '')
        fiscal_end_date = st.session_state.get('fiscal_end_date', '')
        excel_buffer = generate_excel_output_capital_assets(
            variance_df, final_gl_data, filtered_tb_data, ca_addition_df, ca_deletion_df, pdf_table_df,
            client_name=client_name, fiscal_end_date=fiscal_end_date
        )
        st.download_button(
            label="Download CA Rolldorward Testwork",
            data=excel_buffer,
            file_name=f"{client_name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    except Exception as e:
        st.error(f"Error generating workbook: {e}")
        logger.error(f"Workbook generation error: {str(e)}", exc_info=True)

   




    

