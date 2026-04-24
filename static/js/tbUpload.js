 
      let tbPreviewData = [];
      let tbSelectedHeaderRow = null;
      let tbFullExcelRows = [];
      let tbProcessedDF = [];

      async function previewTBFile(e) {
        const file = e.target.files[0];
        if (!file) return;

        const data = await file.arrayBuffer();
        const workbook = XLSX.read(data, { type: "array" });
        const firstSheet = workbook.Sheets[workbook.SheetNames[0]];
        let rows = XLSX.utils.sheet_to_json(firstSheet, {
          header: 1,
          raw: false,
        });

        rows = rows.filter((row) =>
          row.some((cell) => cell && cell.toString().trim() !== "")
        );
        rows = rows.map((row) => {
          let firstNonEmpty = row.findIndex(
            (cell) => cell && cell.toString().trim() !== ""
          );
          return firstNonEmpty === -1 ? [] : row.slice(firstNonEmpty);
        });

        tbFullExcelRows = rows;
        tbPreviewData = rows.slice(0, 30);

        let html = "<table><thead>";
        tbPreviewData.forEach((row, rIdx) => {
          html +=
            `<tr><td style="color:#1976d2;font-weight:bold">Row ${rIdx}</td>` +
            row.map((cell) => `<td>${cell || ""}</td>`).join("") +
            "</tr>";
        });
        html += "</thead></table>";
        // document.getElementById("tbPreview").innerHTML = html;

        let headerOptions = tbPreviewData
          .map((row, i) => {
            let rowPreview = row.join(" | ").slice(0, 80);
            return `<option value="${i}">${rowPreview}</option>`;
          })
          .join("");

        document.getElementById("tbHeaderRowSelect").innerHTML = `
		<label>Select Header Row:</label>
		<select onchange="setTBHeaderRow(this.value)">
		<option value="">-- choose --</option>
		${headerOptions}
		</select>`;
      }


    function setTBHeaderRow(rowIndex) {
  tbSelectedHeaderRow = parseInt(rowIndex);
  if (isNaN(tbSelectedHeaderRow)) {
    document.getElementById("tbColumnMapping").innerHTML = "";
    return;
  }
  const headers = tbPreviewData[tbSelectedHeaderRow];
 
  const dropdown = (id) =>
    `<select id="${id}" onchange="enforceUniqueTBSelection()">
      <option value="">-- choose --</option>
      ${headers
        .map((h, i) => `<option value="${i}">${h || "Column " + i}</option>`)
        .join("")}
    </select>`;
 
  document.getElementById("tbColumnMapping").innerHTML = `
    <h4>Map Columns</h4>
    <label>GL Code: ${dropdown("tbGlCodeSelect")}</label><br>
    <label>Account Description: ${dropdown("tbAccountDescriptionSelect")}</label><br>
    <label>Amounts: ${dropdown("tbAmountsSelect")}</label><br>
    <label>Type: ${dropdown("tbTypeSelect")}</label><br>
    <label>Map Description: ${dropdown("tbMapDescSelect")}</label><br>
    <button class="action" onclick="processTB()">Process</button>`;
}
function enforceUniqueTBSelection() {
  const selects = [
    "tbGlCodeSelect",
    "tbAccountDescriptionSelect",
    "tbAmountsSelect",
    "tbTypeSelect",
    "tbMapDescSelect",
  ].map((id) => document.getElementById(id));
 
  const chosen = new Set(selects.map((s) => s.value).filter((v) => v !== ""));
 
  selects.forEach((sel) => {
    [...sel.options].forEach((opt) => {
      if (opt.value !== "" && chosen.has(opt.value) && sel.value !== opt.value) {
        opt.disabled = true;
      } else {
        opt.disabled = false;
      }
    });
  });
}
// In tbUpload.js

async function processTB() {
  if (!tbFullExcelRows.length || tbSelectedHeaderRow === null) {
    alert("Please upload file and select header row first");
    return;
  }

  const glCol = document.getElementById("tbGlCodeSelect").value;
  const acctCol = document.getElementById("tbAccountDescriptionSelect").value;
  const amtCol = document.getElementById("tbAmountsSelect").value;
  const typeCol = document.getElementById("tbTypeSelect").value;
  const MapCol = document.getElementById("tbMapDescSelect").value;

  // 🔒 Validation
  if ([glCol, acctCol, amtCol].some(v => v === "")) {
    alert("Please select all required columns before processing.");
    return;
  }

  // Show loader if you have one, or just log
  if(typeof showLoader === "function") showLoader();

  let cleanedRows = tbFullExcelRows.filter((row) =>
    row.some((cell) => cell && cell.toString().trim() !== "")
  );
  cleanedRows = cleanedRows.map((row) => {
    let firstNonEmpty = row.findIndex(
      (cell) => cell && cell.toString().trim() !== ""
    );
    return firstNonEmpty === -1 ? [] : row.slice(firstNonEmpty);
  });

  const headers = cleanedRows[tbSelectedHeaderRow];
  // const renameMap = {
  //   [parseInt(glCol)]: "GL_CODE",
  //   [parseInt(acctCol)]: "ACCOUNT_TYPE",
  //   [parseInt(amtCol)]: "AMOUNTS",
  // };

  const renameMap = {
    [parseInt(glCol)]: "GL_CODE",
    [parseInt(acctCol)]: "ACCOUNT_DESCRIPTION",
    [parseInt(amtCol)]: "AMOUNTS",
    [parseInt(typeCol)]: "Type",
    [parseInt(MapCol)]: "Map_Description",
  };

  const renamedHeaders = headers.map(
    (h, i) => renameMap[i] || h || `Column${i}`
  );
  const dataRows = cleanedRows.slice(tbSelectedHeaderRow + 1);

  tbProcessedDF = dataRows.map((row) => {
    const obj = {};
    renamedHeaders.forEach((colName, i) => {
      obj[colName] = row[i];
    });
    return obj;
  });

  // 1. Hide the old static preview container since we are using Tabulator now
  const oldPreview = document.getElementById("tbProcessedPreview");
  if(oldPreview) oldPreview.style.display = "none";

  // 2. Send initial processed data to API
  try {
    const res = await fetch(`/upload/${currentClientId}/${currentYear}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slot: "3", data: tbProcessedDF }),
    });

    const result = await res.json();
    console.log("TB API Response:", result);

    // 3. Initialize Tabulator with the processed data
    // We use 'tb' as the type identifier used in workflow.js
    if (typeof initTabulatorTable === "function") {
        initTabulatorTable("tb-tabulator-table", tbProcessedDF, "tb");
        // ADD THIS LINE: Show the add column controls now that table is ready
        const actions = document.getElementById("tb-table-actions");
        if(actions) actions.style.display = "flex";

        // >>> ADD THIS <<<
        // Show the Finalize section now that TB is processed
        const finalizeSection = document.getElementById("section-finalize");
        if(finalizeSection) finalizeSection.style.display = "block";
    } else {
        console.error("initTabulatorTable function not found. Ensure workflow.js is loaded.");
    }

    // 4. Update progress UI
    if(typeof renderStepProgress === "function") renderStepProgress();
    if(typeof hideLoader === "function") hideLoader();

    // 5. Do NOT call nextStep(). 
    // Let the user review the Tabulator table and click "Next" manually.
    
  } catch (err) {
    console.error("TB Upload failed:", err);
    if(typeof hideLoader === "function") hideLoader();
  }
}



      // async function uploadTB() {
      //   const file = document.getElementById("tbFile").files[0];
      //   if (!file || tbSelectedHeaderRow === null) {
      //     alert("Please upload file and select header row");
      //     return;
      //   }

      //   const columns = [
      //     parseInt(document.getElementById("tbGlCodeSelect").value),
      //     parseInt(document.getElementById("tbAccountDescriptionSelect").value),
      //     parseInt(document.getElementById("tbAmountsSelect").value),
      //   ];

      //   const formData = new FormData();
      //   formData.append("files", file);
      //   formData.append("slot", "3"); // TB slot = 3
      //   formData.append("tb_columns", JSON.stringify(columns));
      //   formData.append("tb_header_row", tbSelectedHeaderRow);

      //   const res = await fetch(`/upload/${currentClientId}/${currentYear}`, {
      //     method: "POST",
      //     body: formData,
      //   });
      //   const result = await res.json();
      //   if (res.ok) {
      //     ("TB uploaded:", result);
      //     nextStep();
      //   } else {
      //     alert("Upload failed: " + JSON.stringify(result));
      //   }
      // }
 