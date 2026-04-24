let glPreviewData = [];
let selectedHeaderRow = null;
let fullExcelRows = [];
let processedDF = [];

async function previewGLFile(e) {
  const file = e.target.files[0];
  if (!file) return;

  const data = await file.arrayBuffer();
  const workbook = XLSX.read(data, { type: "array" });
  const firstSheet = workbook.Sheets[workbook.SheetNames[0]];
  let rows = XLSX.utils.sheet_to_json(firstSheet, {
    header: 1,
    raw: false,
  });
  // 🔹 CLEANING before header selection
  // remove empty rows
  rows = rows.filter((row) =>
    row.some((cell) => cell && cell.toString().trim() !== "")
  );
  // trim leading empty columns
  rows = rows.map((row) => {
    let firstNonEmpty = row.findIndex(
      (cell) => cell && cell.toString().trim() !== ""
    );
    return firstNonEmpty === -1 ? [] : row.slice(firstNonEmpty);
  });
  // store full Excel for later processing
  fullExcelRows = rows;

  // keep only first 30 rows for preview
  glPreviewData = rows.slice(0, 30);

  // render preview table (removed for brevity, but can be added back if needed)
  // ...

  // add header row selection dropdown
  let headerOptions = glPreviewData
    .map((row, i) => {
      let rowPreview = row.join(" | ").slice(0, 80); // truncate to 80 chars
      return `<option value="${i}">${rowPreview}</option>`;
    })
    .join("");

  document.getElementById("headerRowSelect").innerHTML = `
	  <label>Select Header Row:</label>
	  <select onchange="setHeaderRow(this.value)">
		<option value="">-- choose --</option>
		${headerOptions}
	  </select>`;
}

function setHeaderRow(rowIndex) {
  selectedHeaderRow = parseInt(rowIndex);
  if (isNaN(selectedHeaderRow)) {
    document.getElementById("columnMapping").innerHTML = "";
    return;
  }
  const headers = glPreviewData[selectedHeaderRow];
 
  const dropdown = (id) =>
    `<select id="${id}" onchange="enforceUniqueSelection()">
      <option value="">-- choose --</option>
      ${headers
        .map((h, i) => `<option value="${i}">${h || "Column " + i}</option>`)
        .join("")}
    </select>`;
 
  document.getElementById("columnMapping").innerHTML = `
    <h4>Map Columns</h4>
    <label>GL Code: ${dropdown("glCodeSelect")}</label><br>
    <label>Account Type: ${dropdown("accountTypeSelect")}</label><br>
    <label>Amounts: ${dropdown("amountsSelect")}</label><br>
    <label>Date: ${dropdown("dateSelect")}</label><br>
    <label>Account Description: ${dropdown("accountDescSelect")}</label><br>
    <button class="action" onclick="processGL()">Process</button>
    `;
}

function enforceUniqueSelection() {
  const selects = [
    "glCodeSelect",
    "accountTypeSelect",
    "amountsSelect",
    "dateSelect",
    "accountDescSelect",
  ].map((id) => document.getElementById(id));

  const chosen = new Set(selects.map((s) => s.value).filter((v) => v !== ""));

  selects.forEach((sel) => {
    [...sel.options].forEach((opt) => {
      if (opt.value !== "" && chosen.has(opt.value) && sel.value !== opt.value) {
        opt.disabled = true; // disable if already chosen elsewhere
      } else {
        opt.disabled = false; // re-enable if not chosen
      }
    });
  });
}

// In glUpload.js

async function processGL() {
  if (!fullExcelRows.length || selectedHeaderRow === null) {
    alert("Please upload file and select header row first");
    return;
  }

  const glCol = document.getElementById("glCodeSelect").value;
  const acctCol = document.getElementById("accountTypeSelect").value;
  const amtCol = document.getElementById("amountsSelect").value;
  const dateCol = document.getElementById("dateSelect").value;
  const descCol = document.getElementById("accountDescSelect").value;

  // ✅ Ensure all are selected
  if ([glCol, acctCol, amtCol, dateCol, descCol].some(v => v === "")) {
    alert("Please select all required columns before processing.");
    return;
  }

  if(typeof showLoader === "function") showLoader();

  let cleanedRows = fullExcelRows.filter((row) =>
    row.some((cell) => cell && cell.toString().trim() !== "")
  );
  cleanedRows = cleanedRows.map((row) => {
    let firstNonEmpty = row.findIndex(
      (cell) => cell && cell.toString().trim() !== ""
    );
    return firstNonEmpty === -1 ? [] : row.slice(firstNonEmpty);
  });

  const headers = cleanedRows[selectedHeaderRow];

  const renameMap = {
    [parseInt(glCol)]: "GL_CODE",
    [parseInt(acctCol)]: "ACCOUNT_TYPE",
    [parseInt(amtCol)]: "AMOUNTS",
    [parseInt(dateCol)]: "DATE",
    [parseInt(descCol)]: "ACCOUNT_DESCRIPTION",
  };

  const renamedHeaders = headers.map(
    (h, i) => renameMap[i] || h || `Column${i}`
  );

  const dataRows = cleanedRows.slice(selectedHeaderRow + 1);

  processedDF = dataRows.map((row) => {
    const obj = {};
    renamedHeaders.forEach((colName, i) => {
      obj[colName] = row[i];
    });
    return obj;
  });

  // 1. Hide the old static preview
  const oldPreview = document.getElementById("processedPreview");
  if (oldPreview) oldPreview.style.display = "none";

  // 2. Send data to backend
  try {
    const res = await fetch(`/upload/${currentClientId}/${currentYear}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        slot: "2",
        data: processedDF,
      }),
    });

    const result = await res.json();
    console.log("GL API Response:", result);

    // 3. Initialize Tabulator
    // We use 'gl' as the type identifier used in workflow.js
    if (typeof initTabulatorTable === "function") {
        initTabulatorTable("gl-tabulator-table", processedDF, "gl");
    } else {
        console.error("initTabulatorTable function not found. Ensure workflow.js is loaded.");
    }

    // 4. Update UI
    if(typeof renderStepProgress === "function") renderStepProgress();
    if(typeof hideLoader === "function") hideLoader();
    
    // 5. Do NOT call nextStep().
    
  } catch (err) {
    console.error("GL Upload failed:", err);
    if(typeof hideLoader === "function") hideLoader();
  }
}

async function uploadGL() {
  
  nextStep();

}


async function processGL() {
  if (!fullExcelRows.length || selectedHeaderRow === null) {
    alert("Please upload file and select header row first");
    return;
  }

  const glCol = document.getElementById("glCodeSelect").value;
  const acctCol = document.getElementById("accountTypeSelect").value;
  const amtCol = document.getElementById("amountsSelect").value;
  const dateCol = document.getElementById("dateSelect").value;
  const descCol = document.getElementById("accountDescSelect").value;

  // ✅ Ensure all are selected
  if ([glCol, acctCol, amtCol, dateCol, descCol].some(v => v === "")) {
    alert("Please select all required columns before processing.");
    return;
  }

  if(typeof showLoader === "function") showLoader();

  // 1. Hide the old static preview
  const oldPreview = document.getElementById("processedPreview");
  if (oldPreview) oldPreview.style.display = "none";
  
  // 2. Send raw data PLUS user selections to the new backend route
  try {
    const res = await fetch(`/process_gl_manual/${currentClientId}/${currentYear}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        raw_rows: fullExcelRows,              // The full data (list of lists)
        header_row_index: selectedHeaderRow,  // The 0-based index selected by user
        column_indices: {                     // The 0-based indices mapped by user
          GL_CODE: parseInt(glCol),
          ACCOUNT_TYPE: parseInt(acctCol),
          AMOUNTS: parseInt(amtCol),
          DATE: parseInt(dateCol),
          ACCOUNT_DESCRIPTION: parseInt(descCol),
        }
      }),
    });

    const result = await res.json();
    console.log("GL API Response:", result);

    if (res.ok && result.success && result.processed_data) {
        // 3. Initialize Tabulator with the processed data from the backend
        if (typeof initTabulatorTable === "function") {
            initTabulatorTable("gl-tabulator-table", result.processed_data, "gl");
        } else {
            console.error("initTabulatorTable function not found. Ensure workflow.js is loaded.");
        }
        
    } else {
        alert("GL Processing failed: " + (result.error || "Unknown error"));
    }

    // 4. Update UI
    if(typeof renderStepProgress === "function") renderStepProgress();
    if(typeof hideLoader === "function") hideLoader();
    
    // 5. Do NOT call nextStep().
    
  } catch (err) {
    console.error("GL Upload failed:", err);
    if(typeof hideLoader === "function") hideLoader();
  }
}