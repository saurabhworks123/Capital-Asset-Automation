let previewData = {}; // Store preview data per sheet {filename: {sheet: [rows]}}
let fullExcelData = {}; // Store full data per sheet {filename: {sheet: [rows]}}
let selectedSheets = {}; // Store selected sheets per file {filename: [sheetNames]}
let configurations = {}; // Store per-sheet configs {filename: {sheet: {headerRow: number, mapping: {target: source}}}}
let processedResults = []; // Store processed results
let excelFiles = []; // Store Excel files for processing

// Suggest header row based on non-empty, string-like content
function suggestHeaderRow(rows) {
  for (let i = 0; i < Math.min(rows.length, 15); i++) { // Increased to check more rows
    const row = rows[i];
    const nonEmpty = row.filter(cell => cell && cell.toString().trim() !== '').length;
    const isStringy = row.some(cell => cell && isNaN(cell) && cell.toString().trim().length > 2);
    const hasRelevantHeaders = row.some(cell => 
      cell && ['Description', 'Acquisition Date', 'Life', 'Cost', 'Total Cost'].some(h => 
        cell.toString().toLowerCase().includes(h.toLowerCase())
      )
    );
    if (nonEmpty >= row.length * 0.4 && (isStringy || hasRelevantHeaders)) {
      //console.log(`Suggested header row ${i} for row: ${row.join(' | ')}`);
      return i;
    }
  }
  //console.log('No suitable header row found, defaulting to 0');
  return 0;
}

// Handle file selection and preview
async function previewFiles(e) {
  const files = e.target.files;
  if (!files || files.length === 0) return;

  excelFiles = [];
  previewData = {};
  fullExcelData = {};
  selectedSheets = {};
  configurations = {};

  // Separate Excel files for analysis
  for (const file of files) {
    const filename = file.name;
    const ext = filename.slice(filename.lastIndexOf('.')).toLowerCase();
    if (['.xlsx', '.xls'].includes(ext)) {
      excelFiles.push(file);
    }
  }

  // Analyze Excel files
  for (const file of excelFiles) {
    const filename = file.name;
    const formData = new FormData();
    formData.append('file', file);
    try {
      const res = await fetch('/analyze_excel', {
        method: 'POST',
        body: formData,
      });
      const result = await res.json();
      if (!result.ok) {
        alert(`Error analyzing ${filename}: ${result.error || 'Unknown error'}`);
        continue;
      }

      // Store sheet names
      selectedSheets[filename] = result.sheets;
      previewData[filename] = {};
      fullExcelData[filename] = {};
      configurations[filename] = {};

      // Read Excel file client-side for preview
      const data = await file.arrayBuffer();
      const workbook = XLSX.read(data, { type: 'array' });

      // Process each sheet
      for (const sheetName of result.sheets) {
        const worksheet = workbook.Sheets[sheetName];
        let rows = XLSX.utils.sheet_to_json(worksheet, { header: 1, raw: false });

        // Clean rows: remove empty rows and trim leading empty columns
        rows = rows.filter((row) =>
          row.some((cell) => cell && cell.toString().trim() !== '')
        );
        rows = rows.map((row) => {
          let firstNonEmpty = row.findIndex(
            (cell) => cell && cell.toString().trim() !== ''
          );
          return firstNonEmpty === -1 ? [] : row.slice(firstNonEmpty);
        });

        // Store full data and preview (first 30 rows)
        fullExcelData[filename][sheetName] = rows;
        previewData[filename][sheetName] = rows.slice(0, 30);

        // Initialize configuration with suggested header row
        configurations[filename][sheetName] = {
          headerRow: suggestHeaderRow(rows) + 1,
          mapping: {}
        };
        //console.log(`Initialized config for ${filename} - ${sheetName}:`, configurations[filename][sheetName]);
      }
    } catch (err) {
      console.error(`Error analyzing ${filename}:`, err);
      alert(`Failed to analyze ${filename}.`);
    }
  }

  // Render UI if there are Excel files
  if (excelFiles.length > 0) {
    renderFileSelection();
    renderPreview(excelFiles[0].name, Object.keys(previewData[excelFiles[0].name])[0]);
  } else {
    document.getElementById('sheetSelection').innerHTML = '';
    document.getElementById('excelPreview').innerHTML = '';
    document.getElementById('headerRowSelect').innerHTML = '';
    document.getElementById('columnMapping').innerHTML = '';
  }
}

// Render file and sheet selection UI
function renderFileSelection() {
  const fileSelectHtml = `
    <label>Select Excel File to Configure:</label>
    <select id="fileSelect" onchange="updateFilePreview()">
      ${excelFiles.map((file) => `<option value="${file.name}">${file.name}</option>`).join('')}
    </select>
    <label>Select Sheets to Process:</label>
    <select id="sheetSelect" multiple size="5">
      ${selectedSheets[excelFiles[0].name].map((sheet) => `<option value="${sheet}" selected>${sheet}</option>`).join('')}
    </select>
    <button onclick="updateSheetPreview()">Update Preview</button>
  `;
  document.getElementById('sheetSelection').innerHTML = fileSelectHtml;
}

// Update preview when file is selected
function updateFilePreview() {
  const fileSelect = document.getElementById('fileSelect');
  const filename = fileSelect.value;
  const sheetName = selectedSheets[filename][0];
  renderPreview(filename, sheetName);
  document.getElementById('sheetSelect').innerHTML = selectedSheets[filename]
    .map((sheet) => `<option value="${sheet}" selected>${sheet}</option>`)
    .join('');
}

// Update preview when sheet is selected
function updateSheetPreview() {
  const fileSelect = document.getElementById('fileSelect');
  const sheetSelect = document.getElementById('sheetSelect');
  const filename = fileSelect.value;
  const sheetName = sheetSelect.value || selectedSheets[filename][0];
  renderPreview(filename, sheetName);
}

// Render preview and header/column mapping UI for a sheet
function renderPreview(filename, sheetName) {
  if (!previewData[filename] || !previewData[filename][sheetName]) return;

  const rows = previewData[filename][sheetName];
  let html = '<table><thead>';
  rows.forEach((row, rIdx) => {
    html += `<tr><td style="color:#1976d2;font-weight:bold">Row ${rIdx}</td>`;
    html += row.map((cell) => `<td>${cell || ''}</td>`).join('');
    html += '</tr>';
  });
  html += '</thead></table>';
  document.getElementById('excelPreview').innerHTML = html;

  // Header row selection
  const headerOptions = rows
    .map((row, i) => {
      let rowPreview = row.join(' | ').slice(0, 80);
      return `<option value="${i}">${rowPreview}</option>`;
    })
    .join('');
  document.getElementById('headerRowSelect').innerHTML = `
    <label>Select Header Row for ${sheetName} (File: ${filename}):</label>
    <select onchange="setHeaderRow('${filename}', '${sheetName}', this.value)">
      <option value="">-- choose --</option>
      ${headerOptions}
    </select>
  `;

  // Set current header row if already selected
  if (configurations[filename][sheetName].headerRow !== null) {
    document.getElementById('headerRowSelect').querySelector('select').value =
      configurations[filename][sheetName].headerRow - 1;
    setHeaderRow(filename, sheetName, configurations[filename][sheetName].headerRow - 1);
  }
}

// Set header row for a sheet
function setHeaderRow(filename, sheetName, rowIndex) {
  const headerRow = parseInt(rowIndex);
  if (isNaN(headerRow)) {
    document.getElementById('columnMapping').innerHTML = '';
    configurations[filename][sheetName].headerRow = 1;
    //console.log(`Reset headerRow to 1 for ${filename} - ${sheetName}`);
    return;
  }
  const headers = previewData[filename][sheetName][headerRow];
  const nonEmptyHeaders = headers.filter(h => h && h.toString().trim() !== '').length;
  if (nonEmptyHeaders < headers.length * 0.3) {
    alert(`Selected header row for ${sheetName} contains mostly empty or generic values (e.g., ${headers.slice(0, 3).join(', ')}). Please choose a row with column names like 'Description', 'Acquisition Date', or 'Life'.`);
  }
  configurations[filename][sheetName].headerRow = headerRow + 1; // Store as 1-based
  //console.log(`Set headerRow to ${headerRow + 1} for ${filename} - ${sheetName}: ${headers.join(', ')}`);

  const dropdown = (id) =>
    `<select id="${id}" onchange="enforceUniqueSelection('${filename}', '${sheetName}')">
      <option value="">-- choose --</option>
      ${headers
        .map((h, i) => `<option value="${h}">${h || 'Column ' + i}</option>`)
        .join('')}
    </select>`;

  document.getElementById('columnMapping').innerHTML = `
    <h4>Map Columns for ${sheetName} (File: ${filename})</h4>
    <label>Item: ${dropdown('itemSelect')}</label><br>
    <label>Acquisition Date: ${dropdown('acquisitionDateSelect')}</label><br>
    <label>Life: ${dropdown('lifeSelect')}</label><br>
    <label>Acquisition Cost/Amount: ${dropdown('acquisitionCostSelect')}</label><br>
  `;

  // Restore previous mappings if any
  const mapping = configurations[filename][sheetName].mapping;
  if (mapping['item']) document.getElementById('itemSelect').value = mapping['item'];
  if (mapping['Acquisition Date']) document.getElementById('acquisitionDateSelect').value = mapping['Acquisition Date'];
  if (mapping['life']) document.getElementById('lifeSelect').value = mapping['life'];
  if (mapping['Acquisition Cost/ Amount']) document.getElementById('acquisitionCostSelect').value = mapping['Acquisition Cost/ Amount'];
  
  //console.log(`Current mappings for ${filename} - ${sheetName}:`, mapping);
  enforceUniqueSelection(filename, sheetName);
}

// Enforce unique column selections
function enforceUniqueSelection(filename, sheetName) {
  const selects = [
    'itemSelect',
    'acquisitionDateSelect',
    'lifeSelect',
    'acquisitionCostSelect',
  ].map((id) => document.getElementById(id));

  const chosen = new Set(selects.map((s) => s.value).filter((v) => v !== ''));

  selects.forEach((sel) => {
    [...sel.options].forEach((opt) => {
      if (opt.value !== '' && chosen.has(opt.value) && sel.value !== opt.value) {
        opt.disabled = true;
      } else {
        opt.disabled = false;
      }
    });
  });

  // Update configurations
  configurations[filename][sheetName].mapping = {
    item: document.getElementById('itemSelect').value,
    'Acquisition Date': document.getElementById('acquisitionDateSelect').value,
    life: document.getElementById('lifeSelect').value,
    'Acquisition Cost/ Amount': document.getElementById('acquisitionCostSelect').value,
  };
  //console.log(`Updated mappings for ${filename} - ${sheetName}:`, configurations[filename][sheetName].mapping);
}

// Process selected sheets
async function processSheets() {
  // Collect selected sheets across all Excel files
  const allSelectedSheets = [];
  const fileSelect = document.getElementById('fileSelect');
  const filename = fileSelect ? fileSelect.value : excelFiles[0]?.name;
  const sheetSelect = document.getElementById('sheetSelect');
  const selected = Array.from(sheetSelect.selectedOptions).map((opt) => opt.value);
  selectedSheets[filename] = selected;
  selected.forEach((sheet) => allSelectedSheets.push({ filename, sheet }));

  if (!allSelectedSheets.length) {
    alert('Please select at least one sheet to process.');
    return;
  }

  // Validate and log configurations
  //console.log('Configurations before processing:', configurations);
  for (const { filename, sheet } of allSelectedSheets) {
    const config = configurations[filename][sheet];
    if (!config.headerRow || Object.values(config.mapping).every((v) => v === '')) {
      alert(`Please configure header row and column mappings for sheet ${sheet} in file ${filename}`);
      return;
    }
    const unmapped = ['item', 'Acquisition Date', 'life', 'Acquisition Cost/ Amount'].filter(
      col => !config.mapping[col] || config.mapping[col] === ''
    );
    if (unmapped.length > 0) {
      alert(`Warning: The following columns are not mapped for ${sheet} in ${filename}: ${unmapped.join(', ')}`);
    }
  }

  // Show confirmation dialog with configurations
  let configSummary = 'Selected sheets and mappings:\n';
  for (const { filename, sheet } of allSelectedSheets) {
    const config = configurations[filename][sheet];
    configSummary += `\n${filename} - ${sheet}:\n`;
    configSummary += `  Header Row: ${config.headerRow}\n`;
    configSummary += `  Mappings: ${JSON.stringify(config.mapping, null, 2)}\n`;
  }
  if (!confirm(`Proceed with processing?\n${configSummary}`)) {
    return;
  }

  // Find the Excel file corresponding to each selected sheet
  const formData = new FormData();
  const processedFiles = new Set();
  for (const { filename, sheet } of allSelectedSheets) {
    const file = excelFiles.find((f) => f.name === filename);
    if (file && !processedFiles.has(filename)) {
      formData.append('files', file);
      processedFiles.add(filename);
    }
  }
  formData.append('selectedSheets', JSON.stringify(allSelectedSheets));
  formData.append('configurations', JSON.stringify(configurations));

  try {
    showLoader();
    const res = await fetch('/process_upload', {
      method: 'POST',
      body: formData,
    });
    const result = await res.json();
    hideLoader();

    if (!result.ok) {
      alert('Processing failed: ' + (result.error || 'Unknown error'));
      return;
    }

    processedResults = result.results;
    renderProcessedResults();
  } catch (err) {
    hideLoader();
    console.error('Processing failed:', err);
    alert('Failed to process sheets.');
  }
}

// Render processed results
function renderProcessedResults() {
  let html = '<h4>Processed Results</h4>';
  for (const result of processedResults) {
    if (result.error || result.note) {
      html += `<p>Error in ${result.file} (${result.sheet}): ${result.error || result.note}</p>`;
      if (result.expected_headers && result.found_headers) {
        html += `<p>Expected headers: ${result.expected_headers.join(', ')}</p>`;
        html += `<p>Found headers: ${result.found_headers.join(', ')}</p>`;
      }
      continue;
    }
    html += `<h5>${result.file} - ${result.sheet} (${result.rows} rows)</h5>`;
    html += '<table><thead><tr>';
    html += result.columns.map((col) => `<th>${col}</th>`).join('');
    html += '</tr></thead><tbody>';
    result.data.forEach((row) => {
      html += '<tr>';
      result.columns.forEach((col) => {
        html += `<td>${row[col] || ''}</td>`;
      });
      html += '</tr>';
    });
    html += '</tbody></table>';
  }
  document.getElementById('processedPreview').innerHTML = html;
  document.getElementById('processedPreview').style.display = 'block';
}


// Loader functions
function showLoader() {
  document.getElementById('loader').style.display = 'block';
}
function hideLoader() {
  document.getElementById('loader').style.display = 'none';
}