import streamlit as st
import pandas as pd
import io
import os
import json
import re
import logging
import tempfile
from datetime import datetime
from werkzeug.utils import secure_filename
from utils.pdf_utils import extract_table_from_pdf, convert_pdf_to_markdown, markdown_to_excel
from utils.excel_utils import process_gl_file, get_ca_add_del_columns
from utils.variance_utils import preprocess_excel_data, calculate_variance_with_mistral
import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from io import BytesIO
import time