let yearWorkbook = null;

let yearListingTable = null;               // Tabulator instance for the year drawer
let disposedListingTable = null;           // NEW: Tabulator instance for disposed tab
let yearTableData = null;                  // Holds data from loaded final.xlsx

/* ---------- 1. OPEN / CLOSE DRAWER ---------- */
function toggleYearListingsDrawer(e) {
  e.stopPropagation();
  const drawer = document.getElementById('year-listings-ui');
  const isHidden = drawer.style.display === 'none';
  if (isHidden) openYearListingsDrawer();
  else hideYearListingsDrawer();
}

function openYearListingsDrawer() {
  const drawer = document.getElementById('year-listings-ui');
  drawer.style.display = 'block';
  document.getElementById('year-listings-title').textContent = currentYear;
  drawer.classList.add('show');

  // ---- NEW: reset the decision-tree UI ----
  resetYearDrawer();
  // load any existing final.xlsx (manual flow may already have a table)
  renderYearResultsInline(); // This populates the main (asset) tab

  // ---- NEW: Reset tab UI ----
  // Show asset listing tab, hide disposed
  if (document.getElementById('assetListingTab')) {
      document.getElementById('assetListingTab').style.display = 'block';
  }
  if (document.getElementById('disposedListingTab')) {
      document.getElementById('disposedListingTab').style.display = 'none';
  }
  
  // Set 'Asset Listings' as active, 'Disposed' as inactive
  const assetTabBtn = document.getElementById('assetTabBtn');
  const disposedTabBtn = document.getElementById('disposedTabBtn');
  
  if (assetTabBtn) {
      assetTabBtn.classList.add('active');
      assetTabBtn.style.background = '#1565c0;';
  }
  if (disposedTabBtn) {
      disposedTabBtn.classList.remove('active');
      disposedTabBtn.style.background = 'transparent';
  }


  // Destroy the disposed table so it reloads fresh
  if (disposedListingTable) {
    try { disposedListingTable.destroy(); } catch(e){}
    disposedListingTable = null;
  }
  // Reset disposed container
  const disposedContainer = document.getElementById("disposedPreviewContainer");
  if (disposedContainer) {
    disposedContainer.innerHTML = `<p style="color:#777;text-align:center;padding:40px;margin:0;font-style:italic;">
        Loading Disposed Assets...
      </p>`;
  }
}

function hideYearListingsDrawer() {
  const drawer = document.getElementById('year-listings-ui');
  drawer.classList.remove('show');
  setTimeout(() => drawer.style.display = 'none', 400);

  // Clean up both tables
  if (yearListingTable) {
    try { yearListingTable.destroy(); } catch(e) {}
    yearListingTable = null;
  }
  if (disposedListingTable) {
    try { disposedListingTable.destroy(); } catch(e) {}
    disposedListingTable = null;
  }
}

/* =============== NEW TAB MANAGEMENT =============== */
function showYearTab(event, tabId) {
  // Hide all tab content
  document.querySelectorAll('#year-listings-ui .tab-content').forEach(tab => {
    tab.style.display = 'none';
  });
  // Deactivate all tab links
  document.querySelectorAll('#year-listings-ui .tab-link').forEach(link => {
    link.classList.remove('active');
    link.style.background = 'transparent'; // Simple style reset
  });

  // Show the target tab content
  const targetTab = document.getElementById(tabId);
  if (targetTab) {
      targetTab.style.display = 'block';
  }

  // Activate the target tab link
  if (event && event.currentTarget) {
    event.currentTarget.classList.add('active');
    event.currentTarget.style.background = '#1565c0'; // Simple active style
  }

  // Load data for the tab
  if (tabId === 'disposedListingTab') {
    renderDisposedResults(); // New function
  } else if (tabId === 'assetListingTab') {
    // Main table is loaded on drawer open, but redraw if it exists
    if (yearListingTable) {
        yearListingTable.redraw(true);
    }
  }
}

/* =============== FILE & SHEET MANAGEMENT =============== */
let yearUploadedFiles = [];
let yearUploadedWorkbooks = {};
let yearAllSheets = [];
let yearSelectedSheetsToIgnore = new Set();
let yearPDFiles = [];

async function handleYearFileSelect(event) {
  const files = Array.from(event.target.files);
  if (!files.length || !currentClientId || !currentYear) {
    alert("No files selected or context missing.");
    return;
  }

  yearUploadedFiles = files;
  yearUploadedWorkbooks = {};
  yearAllSheets = [];
  yearPDFiles = files.filter(f => f.name.toLowerCase().endsWith(".pdf"));
  const excelFiles = files.filter(f => !f.name.toLowerCase().endsWith(".pdf"));

  // Reset UI
  yearSelectedSheetsToIgnore.clear();
  document.getElementById("yearSelectedSheetsCount").textContent = "0";
  document.getElementById("yearTotalSheetsCount").textContent = "0";

  const section = document.getElementById("yearSheetsToIgnoreSection");
  section.style.display = excelFiles.length > 0 ? "block" : "none";

  showLoader();
  try {
    // Upload ALL files
    await Promise.all(files.map(file => uploadYearSingleFile(file)));

    alert("All files uploaded successfully!");

    // Parse sheets if Excel present
    if (excelFiles.length > 0) {
      for (const file of excelFiles) {
        const buffer = await file.arrayBuffer();
        const wb = XLSX.read(buffer, { type: "array" });
        yearUploadedWorkbooks[file.name] = wb;

        wb.SheetNames.forEach(sheet => {
          yearAllSheets.push(`${file.name}:${sheet}`);
        });
      }
      renderYearSheetDropdown(yearAllSheets);
    }

  } catch (err) {
    alert("Some files failed to upload: " + err.message);
  } finally {
    hideLoader();
  }
}

async function uploadYearSingleFile(file) {
  const form = new FormData();
  form.append("file", file);

  const res = await fetch(`/upload_asset_year/${currentClientId}/${currentYear}`, {
    method: "POST",
    body: form
  });

  if (!res.ok) {
    const data = await res.json();
    throw new Error(`${file.name}: ${data.error || "Upload failed"}`);
  }
}

function renderYearSheetDropdown(sheetList) {
  const container = document.querySelector("#yearSheetDropdownMenu div");
  container.innerHTML = "";

  sheetList.forEach(name => {
    container.innerHTML += `
      <label style="display:flex; gap:8px; padding:6px;">
        <input type="checkbox" value="${name}">
        ${name}
      </label>`;
  });

  document.getElementById("yearTotalSheetsCount").textContent = sheetList.length;
}

function populateYearSheetCheckboxes() {
  const container = document.querySelector('#yearSheetDropdownMenu > div');
  if (!container) return;
  container.innerHTML = '';
  yearAllSheets.forEach(name => {
    const div = document.createElement('div');
    div.className = 'sheet-checkbox';
    div.innerHTML = `
      <input type="checkbox" id="year_sheet_${name}" value="${name}"
             ${yearSelectedSheetsToIgnore.has(name) ? 'checked' : ''}>
      <label for="year_sheet_${name}" style="margin:0;cursor:pointer;flex:1;">${name}</label>
    `;
    const cb = div.querySelector('input');
    cb.addEventListener('click', ev => ev.stopPropagation());
    cb.addEventListener('change', () => {
      cb.checked ? yearSelectedSheetsToIgnore.add(name) : yearSelectedSheetsToIgnore.delete(name);
      updateYearSelectedCount();
    });
    container.appendChild(div);
  });
  document.getElementById('yearTotalSheetsCount').textContent = yearAllSheets.length;
}

function updateYearSelectedCount() {
  document.getElementById('yearSelectedSheetsCount').textContent = yearSelectedSheetsToIgnore.size;
}

function toggleYearSheetDropdown() {
  const menu = document.getElementById('yearSheetDropdownMenu');
  menu.style.display = (menu.style.display === 'block') ? 'none' : 'block';
}

document.addEventListener('click', e => {
  const wrapper = document.getElementById('yearSheetDropdownWrapper');
  if (wrapper && !wrapper.contains(e.target)) {
    const menu = document.getElementById('yearSheetDropdownMenu');
    if (menu) menu.style.display = 'none';
  }
});


/* ---------- 5. PROCESS & SAVE LOGIC ---------- */

async function processAndSaveYearInline() {
  if (!yearUploadedFiles.length) return alert("Please upload at least one file.");

  const hasExcel = yearUploadedFiles.some(f => !f.name.toLowerCase().endsWith(".pdf"));
  const hasPDF = yearUploadedFiles.some(f => f.name.toLowerCase().endsWith(".pdf"));

  // ---- PDF only mode ----
  if (!hasExcel && hasPDF) {
    await processYearPDFOnly();
    return;
  }

  // ---- Excel present ----
  const ignoreChecked = Array.from(
    document.querySelectorAll("#yearSheetDropdownMenu input[type='checkbox']:checked")
  ).map(cb => cb.value);

  const payload = {};

  // Object.entries(yearUploadedWorkbooks).forEach(([fileName, workbook]) => {
  //   workbook.SheetNames.forEach(sheet => {
  //     const key = `${fileName}:${sheet}`;
  //     if (!ignoreChecked.includes(key)) {
  //       const rows = XLSX.utils.sheet_to_json(workbook.Sheets[sheet], { header: 1, raw: false });
  //       payload[key] = rows;
  //     }
  //   });
  // });

  // Iterate over all available sheets (format: "filename:sheetname")
  for (const fullSheetName of yearAllSheets) {
      if (ignoreChecked.includes(fullSheetName)) {
          continue; // Skip ignored sheets
      }

      // Deconstruct the name
      const [fileName, sheetName] = fullSheetName.split(':');
      const workbook = yearUploadedWorkbooks[fileName];

      if (!workbook) {
          console.error(`Workbook for file ${fileName} not found!`);
          continue;
      }
      
      const sheet = workbook.Sheets[sheetName];
      
      // Convert sheet data to array of arrays (header: 1)
      const rows = XLSX.utils.sheet_to_json(sheet, {
          header: 1,
          raw: false,
          blankrows: false,
      });
      // Use the full sheet name as the key in the payload for the server
      payload[fullSheetName] = rows;
  }
  
  if (Object.keys(payload).length === 0) {
    alert("No sheets selected to process (all ignored).");
    return;
  }
  

  const btn = document.getElementById("yearProcessBtnInline");
  btn.disabled = true;
  btn.innerText = "Processing…";
  showLoader();

  try {
    const res = await fetch(`/process_asset_year/${currentClientId}/${currentYear}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.error || "Server error");
    }

    await yearListingCalculationTrigger(); // Use 'year' version
    showManualFlow();
    renderYearResultsInline();
    alert("Year listings processed!");

  } catch (e) {
    alert("Processing failed: " + e.message);
  } finally {
    btn.disabled = false;
    btn.innerText = "Process";
    hideLoader();
  }
}

async function processYearPDFOnly() {
  const btn = document.getElementById("yearProcessBtnInline");
  btn.disabled = true;
  btn.innerText = "Processing PDFs…";
  showLoader();

  try {
    // Note: The /process_pdfs_year/ endpoint was hypothetical.
    // We reuse /process_pdfs/ from the original code, assuming it's client-ID based.
    // If you created a specific /process_pdfs_year/ endpoint, use that.
    // For this fix, I'll assume the /process_pdfs/ endpoint is what's intended.
    // Let's create a hypothetical /process_pdfs_year/ for consistency
    const res = await fetch(`/process_pdfs_year/${currentClientId}/${currentYear}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pdf_count: yearPDFiles.length }) // Send count or file list
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.error || "PDF extraction error");
    }

    showManualFlow();
    renderYearResultsInline();
    yearListingCalculationTrigger(); // Use 'year' version
    alert("PDFs processed successfully!");

  } catch (err) {
    alert(err.message);
  } finally {
    btn.disabled = false;
    btn.innerText = "Process";
    hideLoader();
  }
}

function processYearFromDropdown() {
  document.getElementById('yearSheetDropdownMenu').style.display = 'none';
  processAndSaveYearInline();
}


/* ---------- 6. TABULATOR RENDER (ASSET LISTING) ---------- */

async function renderYearResultsInline() {
  const container = document.getElementById("yearPreviewContainer");

  try {
    const res = await fetch(`/load_asset_listing_year/${currentClientId}/${currentYear}`);
    const result = await res.json();

    if (!result.exists) {
      container.innerHTML = `<p style="color:#777;text-align:center;padding:40px;margin:0;font-style:italic;">
        No final asset listing yet – upload and process a file first.
      </p>`;
      if (yearListingTable && typeof yearListingTable.destroy === 'function') {
          yearListingTable.destroy();
          yearListingTable = null;
      }
      yearTableData = null;
      return;
    }

    yearTableData = result;

    // Only rebuild if structure changed or first load
    if (!yearListingTable || JSON.stringify(result.columns) !== JSON.stringify(yearListingTable.getColumns().map(c => c.getField()))) {
      if (yearListingTable) yearListingTable.destroy();
    container.innerHTML = ``;
    console.log("Rebuilding year listing table with new structure.");
    // <div id="yearAssetPager" style="background:#f7f9fc;border-top:1px solid #f2f2f2;padding:4px 8px;text-align:center;"></div>
      container.innerHTML = `
        <div id="yearAssetTableWrapper" style="min-height:300px; border:1px solid #e0e0e0; border-radius:8px; overflow:hidden; background:#fafafa;">
          <div id="yearAssetTable" style="flex:1;overflow:auto;"></div>
        </div>`;

      // yearListingTable = new Tabulator("#yearAssetTable", {
      //   data: result.data,
      //   layout: "fitDataStretch",
      //   selectable: true,
      //   height: "100%",
      //   pagination: "local",
      //   paginationSize: 12,
      //   paginationElement: document.getElementById("yearAssetPager"),
      //   addRowPos: "bottom",
      //   movableColumns: true,
      //   clipboard: true,
      //   reactiveData: true,
      //   headerFilterPlaceholder: "search...",
      //   columns: [
      //     { title: "", formatter: "rowSelection", titleFormatter: "rowSelection", hozAlign: "center", headerSort: false, width: 50 },
      //     ...result.columns.map(c => ({
      //       title: c,
      //       field: c,
      //       editor: "input",
      //       headerFilter: "input",
      //       headerFilterLiveFilter: true,
      //       headerSort: true
      //     }))
      //   ],
      //   cellEdited: cell => {
      //     cell.getElement().style.backgroundColor = "#fff7cc";
      //   }
      // });
    
      yearListingTable = new Tabulator("#yearAssetTable", {
    data: result.data,
    layout: "fitDataFill",
    height: "500px",
    virtualDom: true,
    // ... other settings ...
    columns: [
        {
            title: "",
            formatter: "rowSelection",
            titleFormatter: "rowSelection",
            hozAlign: "center",
            headerSort: false,
        },
        ...result.columns.map((c, index) => {
        let colTitle = c.toLowerCase();
        
        // Define common "skip" keywords for dates and descriptions
        const skipKeywords = ["date", "item", "status", "desc", "id", "class", "folio"];
        
        // Determine if we should calculate a sum
        // We skip if the title contains a keyword or if the index is 0
        const shouldSkip = skipKeywords.some(key => colTitle.includes(key));

        let config = {
            title: c,
            field: c,
            editor: "input",
            headerFilter: "input",
            headerFilterLiveFilter: true,
            headerSort: true
        };

        if (index === 0) {
            config.bottomCalc = function() { return "TOTALS:"; };
        } else if (!shouldSkip) {
            // Apply sum only to potential numeric columns (Cost, Life, Depreciation, etc.)
            config.bottomCalc = "sum";
            config.bottomCalcParams = { precision: 2 };
            config.hozAlign = "right"; // Align numbers to the right for better readability
        }

        return config;
    })
    ],
});

    
    } else {
      // Same structure → just update data
      yearListingTable.setData(result.data);
    }
  } catch (e) {
    console.error(e);
    container.innerHTML = `<p style="color:red;">Error loading data.</p>`;
  }
}

/* ---------- 7. TABULATOR RENDER (DISPOSED LISTING) ---------- */
async function renderDisposedResults() {
  const container = document.getElementById("disposedPreviewContainer");
  
  // Prevent re-fetching if table already exists and is visible
  if (disposedListingTable) {
    //  disposedListingTable.redraw(true);
    //  return;
    try { disposedListingTable.destroy(); } catch(e) {}
    disposedListingTable = null;
  }

  try {
    const res = await fetch(`/load_disposed_assets/${currentClientId}/${currentYear}`); 
    const result = await res.json();

    if (!result.exists) {
      container.innerHTML = `<p style="color:#777;text-align:center;padding:40px;margin:0;font-style:italic;">
        No disposed assets found for this year.
      </p>`;
      if (disposedListingTable) { disposedListingTable.destroy(); disposedListingTable = null; }
      return;
    }

    // Data exists, build table WITH Buttons
    container.innerHTML = `
      <div style="margin-bottom: 10px; display: flex; gap: 10px;">
        <button onclick="saveDisposedChanges()" style="padding: 6px 12px; cursor: pointer; background-color: #1565c0; color: white; border: none; border-radius: 4px;">
            Save Disposed Changes
        </button>
        <button onclick="deleteDisposedRows()" style="padding: 6px 12px; cursor: pointer; background-color: #f44336; color: white; border: none; border-radius: 4px;">
            Delete Selected
        </button>
      </div>
      <div id="disposedAssetTableWrapper" style="height:100%;display:flex;flex-direction:column;">
        <div id="disposedAssetTable" style="flex:1;overflow:auto;"></div>
        <div id="disposedAssetPager" style="background:#f7f9fc;border-top:1px solid #dbe3f3;padding:4px 8px;text-align:center;"></div>
      </div>`;

    if (disposedListingTable) disposedListingTable.destroy();

    disposedListingTable = new Tabulator("#disposedAssetTable", {
      data: result.data,
      layout: "fitDataStretch",
      height: "100%",
      selectable: true, // Enables row selection logic
      pagination: "local",
      paginationSize: 12,
      paginationElement: document.getElementById("disposedAssetPager"),
      movableColumns: true,
      clipboard: true,
      headerFilterPlaceholder: "search...",
      // Highlight edited cells
      cellEdited: cell => {
          cell.getElement().style.backgroundColor = "#fff7cc";
      },
      columns: [
        // 1. Add Checkbox Column
        { title: "", formatter: "rowSelection", titleFormatter: "rowSelection", hozAlign: "center", headerSort: false, width: 50 },
        // 2. Map remaining columns and make them EDITABLE
        ...result.columns.map(c => ({
          title: c,
          field: c,
          editor: "input", // Makes the cell editable
          headerFilter: "input",
          headerFilterLiveFilter: true,
          headerSort: true
        }))
      ]
    });

  } catch (e) {
    console.error(e);
    container.innerHTML = `<p style="color:red;">Error loading disposed assets.</p>`;
  }
}

/* ---------- 8. ROW ACTIONS (ADD, SAVE, DISPOSE) ---------- */
function addYearRowInline() {
  if (yearListingTable) yearListingTable.addRow({}, true);
}

async function disposeYearSelectedRowsInline() {
  if (!yearListingTable) return;
  const selectedRows = yearListingTable.getSelectedRows();
  if (!selectedRows.length) {
    alert('No rows selected to dispose.');
    return;
  }

  if (!confirm(`This will move ${selectedRows.length} row(s) to the 'Disposed Assets' file and remove them from this table. Continue?`)) {
    return;
  }

  const dataToDispose = selectedRows.map(row => row.getData());

  showLoader(); 
  try {
    const res = await fetch(`/dispose_assets/${currentClientId}/${currentYear}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ assets: dataToDispose })
    });

    const result = await res.json();
    if (!res.ok) {
      throw new Error(result.error || 'Failed to dispose assets.');
    }

    // On success, remove the rows from the local table
    selectedRows.forEach(row => row.delete());

    // ---- NEW ----
    // If the disposed table is already rendered, destroy it so it re-fetches
    // when the user clicks the tab.
    if (disposedListingTable) {
      disposedListingTable.destroy();
      disposedListingTable = null;
    }
    // Clear the container
    document.getElementById("disposedPreviewContainer").innerHTML = `<p style="color:#777;text-align:center;padding:40px;margin:0;font-style:italic;">
      Loading Disposed Assets...
    </p>`;

    alert(`Successfully disposed ${dataToDispose.length} asset(s). Click 'Save' to persist the changes to this listing.`);

  } catch (err) {
    alert('Error during disposal: ' + err.message);
  } finally {
    hideLoader();
  }
}

/* ---------- NEW: DISPOSED ROW ACTIONS ---------- */

async function saveDisposedChanges() {
  if (!currentClientId || !disposedListingTable) return alert('Nothing to save.');
  
  const editedData = disposedListingTable.getData();
  const btn = event.target; // Get reference to button to change text/disable
  const originalText = btn.innerText;

  btn.disabled = true;
  btn.innerText = "Saving...";

  try {
    // Ensure you have a route in Flask/Backend to handle this:
    // @app.route('/save_disposed_assets/<client_id>/<year>', methods=['POST'])
    const res = await fetch(`/save_disposed_assets/${encodeURIComponent(currentClientId)}/${currentYear}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ data: editedData })
    });
    
    const resp = await res.json();

    if (resp.success) {
      alert('Disposed assets saved successfully!');
      // Optional: Refresh to clear "edited" cell highlights
      disposedListingTable.setData(editedData); 
    } else {
      throw new Error(resp.error || "Unknown error");
    }
  } catch (err) {
    alert('Failed to save disposed assets: ' + err.message);
  } finally {
    btn.disabled = false;
    btn.innerText = originalText;
  }
}

function deleteDisposedRows() {
  if (!disposedListingTable) return;
  
  const selectedRows = disposedListingTable.getSelectedRows();
  
  if (!selectedRows.length) {
    alert('No rows selected to delete.');
    return;
  }

  if (confirm(`Are you sure you want to delete ${selectedRows.length} row(s) from the Disposed list? \n\n(Click 'Save Disposed Changes' afterwards to make this permanent)`)) {
    selectedRows.forEach(row => row.delete());
  }
}

async function saveYearFinalInline() {
  if (!currentClientId || !yearListingTable) return alert('Nothing to save.');
  const edited = yearListingTable.getData();

  // ***** CORRECTED ENDPOINT *****
  const res = await fetch(`/save_final_year/${encodeURIComponent(currentClientId)}/${currentYear}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data: edited })
  });
  const resp = await res.json();

  if (resp.success) {
    alert('Changes saved to final.xlsx successfully!');
    // hideYearListingsDrawer();               // close drawer after save (feel free to change)
  } else {
    alert('Failed to save: ' + (resp.error || 'Unknown error'));
  }
}


/* ==============================================================
   NEW FLOW INTEGRATION (add-new → >10? → upload / manual)
   ============================================================== */

/* ---------- 1. RESET FUNCTION (Called by openYearListingsDrawer) ---------- */
function resetYearDrawer() {
  // hide everything that belongs to a previous flow
  document.getElementById('stepAddNew')?.style.removeProperty('display');
  document.getElementById('stepMoreThan10')?.style.setProperty('display', 'none');
  document.getElementById('uploadFlow')?.style.setProperty('display', 'none');
  

  // clear any previous file / sheet state
  yearWorkbook = null;
  yearAllSheets = [];
  yearSelectedSheetsToIgnore.clear();
  
  // Safety check for elements inside 'uploadFlow'
  const yearFilesInput = document.getElementById('yearFiles');
  if (yearFilesInput) yearFilesInput.value = '';
  
  const selectedSheetsCount = document.getElementById('yearSelectedSheetsCount');
  if (selectedSheetsCount) selectedSheetsCount.textContent = '0';

  const totalSheetsCount = document.getElementById('yearTotalSheetsCount');
  if (totalSheetsCount) totalSheetsCount.textContent = '0';
}

/* ---------- 2. DECISION-TREE HELPERS ---------- */

/* Yes → ask about quantity */
function onAddNewYes() {
  document.getElementById('stepAddNew').style.display = 'none';
  document.getElementById('stepMoreThan10').style.display = 'block';
}

/* No → just show manual flow, trigger calculation */
async function onAddNewNo() {
  // Trigger the backend calculation
  const res = await yearListingCalculationTrigger();


  // ***** FIX FOR "DRAWER CLOSING" *****
  // Always show the main UI (tabs + manual buttons)
  document.getElementById('stepAddNew').style.display = 'none';
  
  // We no longer call hideYearListingsDrawer() here
  renderYearResultsInline();
}

/* >10 → show upload UI */
function showUploadFlow() {
  const stepMoreThan10 = document.getElementById('stepMoreThan10');
  const uploadFlow = document.getElementById('uploadFlow');
  

  if (!stepMoreThan10 || !uploadFlow) {
    console.error("Required elements not found in DOM:", { stepMoreThan10, uploadFlow });
    return;
  }

  stepMoreThan10.style.display = 'none';
  uploadFlow.style.display = 'block';
  
}

/* ≤10 → show manual UI (Add / Save / Delete + table) */
function showManualFlow() {
  document.getElementById('stepMoreThan10').style.display = 'none';
  document.getElementById('uploadFlow').style.display = 'none';
  

  // make sure the table is rendered (it will be if final.xlsx exists)
  yearListingCalculationTrigger();
  
  setTimeout(renderYearResultsInline, 3000);
}


async function yearListingCalculationTrigger() {
  if (!currentClientId || !currentYear) return;

  try {
    await fetch(`/calculate_year_listing/${currentClientId}/${currentYear}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" }
    });
    console.log("Year listing calculation route triggered");
  } catch (err) {
    console.error("Calculation trigger failed:", err);
  }
}