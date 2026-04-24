/* ==============================================================
   static/js/listingsUI.js
   – Full-featured asset-listings drawer (upload → ignore → process → edit)
   ============================================================= */

// Global State (UPDATED)
let workbook = null; // No longer used for multi-file processing, kept for potential legacy use elsewhere
let uploadedFiles = [];
let uploadedWorkbooks = {}; // <-- NEW: Stores XLSX workbook objects keyed by filename
let allSheets = []; // Stores sheet names in format "filename:sheetname"
let selectedSheetsToIgnore = new Set(); // Sheets the user wants to skip
let pdfFiles = []; // Stores PDF file objects
// let listingTable = null; // Tabulator instance

/* -----------------------------------------------------------------
   Loader helpers (shared with the rest of the app)
   ----------------------------------------------------------------- */
function showLoader() {
  const l = document.getElementById("loader");
  if (l) l.style.display = "flex";
}
function hideLoader() {
  const l = document.getElementById("loader");
  if (l) l.style.display = "none";
}

/* -----------------------------------------------------------------
   Drawer open / close
   ----------------------------------------------------------------- */
function showListingsUIForClient(clientId) {
  currentClientId = clientId;
  const addYearBtn = document.getElementById("topbar-add-year-btn");
  if (addYearBtn) addYearBtn.style.display = "none";

  const ui = document.getElementById("listings-ui");
  ui.style.display = "block";
  document.getElementById("previewContainer").innerHTML =
    "<p style='color:gray'>Loading final.xlsx (if exists)…</p>";

  renderResultsInline();   // load any existing final.xlsx
}

/* slide-in / slide-out */
function toggleListingsUI(clientId) {
  const ui = document.getElementById("listings-ui");
  const btn = document.getElementById("toggleAddAssetBtn");
  const addYearBtn = document.getElementById("topbar-add-year-btn");
  const visible = ui.classList.contains("show");

  if (visible) {
    ui.classList.remove("show");
    btn.textContent = "+ Add Asset";
    setTimeout(() => {
      ui.style.display = "none";
      if (addYearBtn) addYearBtn.style.display = "inline-block";
    }, 400);
  } else {
    ui.style.display = "block";
    showListingsUIForClient(clientId);
    ui.classList.add("show");
    btn.textContent = "− Hide Asset";
    if (addYearBtn) addYearBtn.style.display = "none";
    setTimeout(() => ui.scrollIntoView({ behavior: "smooth", block: "start" }), 250);
  }
}
function hideListingsUI() {
  const ui = document.getElementById("listings-ui");
  ui.classList.remove("show");
  const btn = document.getElementById("toggleAddAssetBtn");
  const addYearBtn = document.getElementById("topbar-add-year-btn");
  if (btn) btn.textContent = "+ Add Asset";
  if (addYearBtn) addYearBtn.style.display = "inline-block";
}

/* -----------------------------------------------------------------
   1. FILE → UPLOAD → CLIENT-SIDE PARSING (UPDATED)
   ----------------------------------------------------------------- */
async function handleMultipleFileSelect(event) {
  const files = Array.from(event.target.files);
  if (!files.length || !currentClientId) {
    alert("No files selected or client not loaded.");
    return;
  }

  uploadedFiles = files;
  uploadedWorkbooks = {}; // Reset stored workbooks
  allSheets = []; // Reset all sheets list
  selectedSheetsToIgnore.clear();
  
  pdfFiles = files.filter(f => f.name.toLowerCase().endsWith('.pdf'));
  const excelFiles = files.filter(f => !f.name.toLowerCase().endsWith('.pdf'));

  // Reset UI counts
  document.getElementById("selectedSheetsCount").textContent = "0";
  document.getElementById("totalSheetsCount").textContent = "0";

  // Show/hide sheet ignore section based on Excel files existence
  const sheetsSection = document.getElementById("sheetsToIgnoreSection");
  if (excelFiles.length === 0) {
    sheetsSection.style.display = "none";
  } else {
    sheetsSection.style.display = "block";
  }

  // Upload all files first
  showLoader();
  try {
    const uploadPromises = files.map(file => uploadSingleFile(file));
    await Promise.all(uploadPromises);
    alert("All files uploaded successfully!");

    // Parse Excel files (if any)
    if (excelFiles.length > 0) {
      for (const file of excelFiles) {
        // Read the file buffer
        const buffer = await file.arrayBuffer();
        
        // Use XLSX.read with type: "array" for ArrayBuffer
        const excelWorkbook = XLSX.read(buffer, { type: "array" });
        uploadedWorkbooks[file.name] = excelWorkbook; // Store by filename

        // Populate allSheets using the format "filename:sheetname"
        excelWorkbook.SheetNames.forEach(sheet => {
          allSheets.push(`${file.name}:${sheet}`);
        });
      }
      // Render the dropdown using the combined sheet list
      renderSheetDropdown(allSheets);
    }
    
  } catch (err) {
    alert("Some files failed to upload or parse: " + err.message);
    console.error(err);
  } finally {
    hideLoader();
  }
}

async function uploadSingleFile(file) {
  const formData = new FormData();
  formData.append("file", file);

  // NOTE: This uses the /upload_asset/ endpoint, which saves the raw file.
  const res = await fetch(`/upload_asset/${currentClientId}`, {
    method: "POST",
    body: formData
  });

  if (!res.ok) {
    const data = await res.json();
    throw new Error(`${file.name}: ${data.error || "Upload failed"}`);
  }
}

/* -----------------------------------------------------------------
   2. SHEET-IGNORE DROPDOWN (UPDATED)
   ----------------------------------------------------------------- */
function renderSheetDropdown(sheetList) {
  const menu = document.getElementById("sheetDropdownMenu");
  if (!menu) return;

  const container = menu.querySelector("div");
  if (!container) return;
  container.innerHTML = "";

  // Set the global allSheets list
  allSheets = sheetList; 
  // We keep selectedSheetsToIgnore and updateSelectedCount below

  sheetList.forEach(name => {
    const label = document.createElement('label');
    label.style.cssText = 'display:flex; gap:8px; padding:6px;';
    
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.value = name;
    // Set checked state based on current selection set
    checkbox.checked = selectedSheetsToIgnore.has(name);
    
    // --- CRITICAL FIX: Add Event Listener ---
    checkbox.addEventListener('change', (e) => {
        if (e.target.checked) {
            selectedSheetsToIgnore.add(name);
        } else {
            selectedSheetsToIgnore.delete(name);
        }
        updateSelectedCount(); // Updates the sheet count
    });
    // --- End CRITICAL FIX ---

    label.appendChild(checkbox);
    label.appendChild(document.createTextNode(name));
    container.appendChild(label);
  });

  document.getElementById("totalSheetsCount").textContent = allSheets.length;
  updateSelectedCount(); // Update the displayed count
}


/* toggle dropdown */
function toggleSheetDropdown() {
  const menu = document.getElementById("sheetDropdownMenu");
  if (!menu) return;
  const hidden = menu.style.display === "none" || !menu.style.display;
  menu.style.display = hidden ? "block" : "none";
}

/* close when clicking outside */
document.addEventListener("click", e => {
  const wrapper = document.getElementById("sheetDropdownWrapper");
  if (!wrapper) return;
  if (!wrapper.contains(e.target)) {
    const menu = document.getElementById("sheetDropdownMenu");
    if (menu) menu.style.display = "none";
  }
});

/* select-all / clear-all */
function selectAllSheets(select) {
  allSheets.forEach(name => {
    // Find the corresponding checkbox by iterating the dropdown contents
    const cb = document.querySelector(`#sheetDropdownMenu input[value="${name}"]`);
    if (cb) {
      cb.checked = select;
      select ? selectedSheetsToIgnore.add(name) : selectedSheetsToIgnore.delete(name);
    }
  });
  updateSelectedCount();
}
function updateSelectedCount() {
  const el = document.getElementById("selectedSheetsCount");
  if (el) el.textContent = selectedSheetsToIgnore.size;
}

/* -----------------------------------------------------------------
   3. PROCESS → SEND TO SERVER → RENDER TABULATOR (UPDATED)
   ----------------------------------------------------------------- */
async function processAndSaveInline() {
  
  const hasExcel = Object.keys(uploadedWorkbooks).length > 0;
  const hasPDF = pdfFiles.length > 0;

  if (!hasExcel && !hasPDF) {
      alert("Please upload at least one Excel or PDF file first.");
      return;
  }

  if (!hasExcel && hasPDF) {
    // PDF-only mode → call PDF processing endpoint
    await processPDFOnly();
    return;
  }
  
  // --- Start Excel Processing Flow (with optional PDF files uploaded) ---
  
  const payload = {};
  
  // Get currently checked sheets to ignore
  const ignoreChecked = Array.from(
      document.querySelectorAll("#sheetDropdownMenu input[type='checkbox']:checked")
  ).map(cb => cb.value);

  // Iterate over all available sheets (format: "filename:sheetname")
  for (const fullSheetName of allSheets) {
      if (ignoreChecked.includes(fullSheetName)) {
          continue; // Skip ignored sheets
      }

      // Deconstruct the name
      const [fileName, sheetName] = fullSheetName.split(':');
      const workbook = uploadedWorkbooks[fileName];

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


  /* ---- UI feedback ---- */
  const btn = document.getElementById("processBtnInline");
  const preview = document.getElementById("previewContainer");
  if (btn) { btn.disabled = true; btn.textContent = "Processing…"; }
  preview.innerHTML = '<p style="color:blue;">Processing on server, please wait...</p>';
  showLoader();

  try {
    // Send the consolidated sheet data to the server
    const res = await fetch(`/process_asset/${currentClientId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.error || "Server error");
    }

    /* success → reload the final table */
    renderResultsInline();
    alert("Asset processed and saved!");
  } catch (e) {
    console.error(e);
    alert("Processing failed: " + e.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "Process"; }
    hideLoader();
  }
}

/* process button inside the dropdown */
function processFromDropdown() {
  const menu = document.getElementById("sheetDropdownMenu");
  if (menu) menu.style.display = "none";
  processAndSaveInline();
}


async function processPDFOnly() {
  const btn = document.getElementById("processBtnInline");
  const preview = document.getElementById("previewContainer");
  if (btn) { btn.disabled = true; btn.textContent = "Processing PDFs..."; }
  preview.innerHTML = '<p style="color:blue;">Extracting tables from PDFs using AI...</p>';
  showLoader();

  try {
    const res = await fetch(`/process_pdfs/${currentClientId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pdf_count: pdfFiles.length })
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.error || "PDF processing failed");
    }

    const result = await res.json();
    renderResultsInline();  // Will load the generated asset_listing.xlsx
    alert("PDFs processed successfully!");
  } catch (e) {
    console.error(e);
    alert("PDF processing failed: " + e.message);
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = "Process"; }
    hideLoader();
  }
}

// Define the custom sum function once (outside the render function for efficiency)
function safeSum(values, data, calcParams) {
    return values.reduce((total, val) => {
        // Coerce string to number, handling commas and basic cleanup
        let num = parseFloat(String(val).replace(/[^0-9.-]/g, ''));
        return total + (isNaN(num) ? 0 : num);
    }, 0);
}

// /* -----------------------------------------------------------------
//    4. LOAD & RENDER FINAL.XLSX (Tabulator)
//    ----------------------------------------------------------------- */
// async function renderResultsInline() {
//   const container = document.getElementById("previewContainer");

//   /* ask the server for the current final.xlsx */
//   const res = await fetch(`/load_asset_listing/${currentClientId}`);
//   const result = await res.json();

//   if (!result.exists) {
//     container.innerHTML = `
//       <p style="color:#777;text-align:center;padding:40px 20px;margin:0;font-style:italic;">
//         No final asset listing yet – upload and process a file first.
//       </p>`;
//     // Safely destroy Tabulator instance if it exists
//     if (window.listingTable && typeof window.listingTable.destroy === "function") {
//         window.listingTable.destroy();
//         window.listingTable = null;
//     }
//     return;
//   }

//   /* build Tabulator container */
//   container.innerHTML = `
//     <div id="assetTableWrapper" style="height:100%;display:flex;flex-direction:column;">
//       <div id="assetTable" style="flex:1;overflow:auto;"></div>
//       <div id="assetPager" style="background:#f7f9fc;border-top:1px solid #dbe3f3;padding:4px 8px;text-align:center;"></div>
//     </div>`;

//   /* destroy old instance if any */
//   if (window.listingTable && typeof window.listingTable.destroy === "function") window.listingTable.destroy();

//   // window.listingTable = new Tabulator("#assetTable", {
//   //   data: result.data,
//   //   layout: "fitDataStretch",
//   //   selectable: true,
//   //   height: "100%",
//   //   pagination: "local",
//   //   paginationSize: 12,
//   //   paginationElement: document.getElementById("assetPager"),
//   //   addRowPos: "bottom",
//   //   movableColumns: true,
//   //   clipboard: true,
//   //   reactiveData: true,
//   //   headerFilterPlaceholder: "search...",
//   //   columns: [
//   //     {
//   //       title: "",
//   //       formatter: "rowSelection",
//   //       titleFormatter: "rowSelection",
//   //       hozAlign: "center",
//   //       headerSort: false,
//   //       width: 50
//   //     },
//   //     ...result.columns.map(c => ({
//   //       title: c,
//   //       field: c,
//   //       editor: "input",
//   //       headerFilter: "input",
//   //       headerFilterLiveFilter: true,
//   //       headerSort: true
//   //     }))
//   //   ],
//   //   cellEdited: cell => cell.getElement().style.backgroundColor = "#fff7cc"
//   // });

//   window.listingTable = new Tabulator("#assetTable", {
//     data: result.data,
//     layout: "fitDataFill",
//     selectable: true,

//     // 🔹 Enable scrolling
//     height: "500px",        // or any fixed height (e.g. "70vh")
//     virtualDom: true,       // improves performance for large tables

//     addRowPos: "bottom",
//     movableColumns: true,
//     clipboard: true,
//     reactiveData: true,
//     headerFilterPlaceholder: "search...",
//     columns: [
//         {
//             title: "",
//             formatter: "rowSelection",
//             titleFormatter: "rowSelection",
//             hozAlign: "center",
//             headerSort: false,
//         },
//         ...result.columns.map((c, index) => {
//             let colTitle = c.toLowerCase();
            
//             const skipKeywords = ["date", "item", "status", "desc", "id", "class", "folio", "description", "name"];
            
//             // Skip sum for obvious non-numeric columns
//             const shouldSkip = skipKeywords.some(key => colTitle.includes(key));

//             let config = {
//                 title: c,
//                 field: c,
//                 editor: "input",
//                 headerFilter: "input",
//                 headerFilterLiveFilter: true,
//                 headerSort: true
//             };

//             if (index === 0) {
//                 config.bottomCalc = () => "TOTALS:";
//             } else if (!shouldSkip) {
//                 // Use safe custom sum instead of "sum"
//                 config.bottomCalc = safeSum;
//                 config.bottomCalcParams = { precision: 2 };
//                 config.hozAlign = "right";
                
//                 // Optional: format the total cell nicely
//                 config.bottomCalcFormatter = "money";  // or your preferred formatter
//                 config.bottomCalcFormatterParams = { precision: 2 };
//             }

//             return config;
//     })
//     ],

// });


// }

/* -----------------------------------------------------------------
   4. LOAD & RENDER FINAL.XLSX (Tabulator)
   ----------------------------------------------------------------- */
async function renderResultsInline() {
  const container = document.getElementById("previewContainer");

  const res = await fetch(`/load_asset_listing/${currentClientId}`);
  const result = await res.json();

  if (!result.exists) {
    container.innerHTML = `
      <p style="color:#777;text-align:center;padding:40px 20px;margin:0;font-style:italic;">
        No final asset listing yet – upload and process a file first.
      </p>`;
    if (window.listingTable && typeof window.listingTable.destroy === "function") {
        window.listingTable.destroy();
        window.listingTable = null;
    }
    return;
  }

  /* FIX: Use the same HTML structure as the year drawer. 
     Removed overflow:auto from the #assetTable div so Tabulator handles scrolling.
  */
  container.innerHTML = `
    <div id="assetTableWrapper" style="min-height:300px; border:1px solid #e0e0e0; border-radius:8px; overflow:hidden; background:#fafafa;">
      <div id="assetTable" style="flex:1;"></div>
    </div>`;

  if (window.listingTable && typeof window.listingTable.destroy === "function") window.listingTable.destroy();

  window.listingTable = new Tabulator("#assetTable", {
    data: result.data,
    layout: "fitDataFill",
    selectable: true,
    height: "500px",        // This pins the header and footer inside this height
    virtualDom: true,       
    addRowPos: "bottom",
    movableColumns: true,
    clipboard: true,
    reactiveData: true,
    headerFilterPlaceholder: "search...",
    columns: [
        {
            title: "",
            formatter: "rowSelection",
            titleFormatter: "rowSelection",
            hozAlign: "center",
            headerSort: false,
            // frozen: false, // Ensure no columns are frozen as per your request
        },
        ...result.columns.map((c, index) => {
            let colTitle = c.toLowerCase();
            const skipKeywords = ["date", "item", "status", "desc", "id", "class", "folio", "tag", "qty"];
            const shouldSkip = skipKeywords.some(key => colTitle.includes(key));

            let config = {
                title: c,
                field: c,
                editor: "input",
                headerFilter: "input",
                headerFilterLiveFilter: true,
                headerSort: true
            };

            // if (index === 0) {
            //     config.bottomCalc = function() { return "TOTALS:"; };
            // } else if (!shouldSkip) {
            //     config.bottomCalc = "sum";
            //     config.bottomCalcParams = { precision: 2 };
            //     config.hozAlign = "right";
            // }

            if (index === 0) {
                config.bottomCalc = () => "TOTALS:";
            } else if (!shouldSkip) {
                // Use safe custom sum instead of "sum"
                config.bottomCalc = safeSum;
                config.bottomCalcParams = { precision: 2 };
                config.hozAlign = "right";
                
                // Optional: format the total cell nicely
                config.bottomCalcFormatter = "money";  // or your preferred formatter
                config.bottomCalcFormatterParams = { precision: 2 };
            }
            return config;
        })
    ],
  });
}

/* -----------------------------------------------------------------
   5. ROW ACTIONS (Add / Delete / Save)
   ----------------------------------------------------------------- */
function addRowInline() {
  if (window.listingTable) window.listingTable.addRow({}, true);
}
function deleteSelectedRowsInline() {
  if (!window.listingTable) return;
  const rows = window.listingTable.getSelectedRows();
  if (!rows.length) { alert("No rows selected."); return; }
  if (confirm(`Delete ${rows.length} selected row(s)?`)) rows.forEach(r => r.delete());
}
async function saveFinalInline() {
  if (!currentClientId || !window.listingTable) return alert("Nothing to save.");
  const edited = window.listingTable.getData();

  const res = await fetch(`/save_final/${encodeURIComponent(currentClientId)}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ data: edited })
  });
  const resp = await res.json();

  if (resp.success) {
    alert("Changes saved to final.xlsx successfully!");
    hideListingsUI();
  } else {
    alert("Failed to save: " + (resp.error || "Unknown error"));
  }
}

/* -----------------------------------------------------------------
   6. OPTIONAL: Refresh dropdown when drawer opens (in case a file
       was already uploaded before opening the UI)
   ----------------------------------------------------------------- */
function showListingsUI() {
  document.getElementById("listings-ui").style.display = "block";
  // Attempt to re-render the dropdown if sheets are loaded
  if (allSheets.length > 0) {
      renderSheetDropdown(allSheets);
  }
  updateSelectedCount();
}