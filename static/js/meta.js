// async function uploadAuditPdf() {
//   const clientName = document.getElementById("metaClientName").value;
//   const fiscalYear = document.getElementById("metaFiscalYear").value;
//   const fileInput = document.getElementById("auditPdfFile");
//   const file = fileInput.files[0];

//   if (!clientName || !fiscalYear || !file) {
//     alert("Please provide client name, fiscal year, and select a PDF file.");
//     return;
//   }
//   showLoader()

//   const formData = new FormData();
//   formData.append("pdfs", file);
//   formData.append("pdf_slot", "1");
//   formData.append("meta_client_name", clientName);
//   formData.append("meta_fiscal_end_date", fiscalYear);
//   formData.append("slot", "1");

//   try {
//     const res = await fetch(`/upload/${currentClientId}/${currentYear}`, {
//       method: "POST",
//       body: formData
//     });
//     const result = await res.json();
//     ("API Response:", result);

//     // ✅ Fetch the pdf_table.csv after processing
//     const tableRes = await fetch(`/pdf_table/${currentClientId}/${currentYear}`);
//     const tableData = await tableRes.json();
//     if (tableData.error) {
//       console.error(tableData.error);
//       hideLoader()
//       alert("Error fetching PDF table: " + tableData.error);
//     } else {
//       renderPdfTable(tableData);
//       renderStepProgress()
// setTimeout(() => {
//   hideLoader();
//   nextStep();
// }, 2000);
//     }
//   } catch (err) {
//     console.error("Upload failed:", err);
//   }
// }

// Helper function to render table
function renderPdfTable(tableData) {
  const container = document.getElementById("pdfTablePreview");
  if (!container) return;

  let html = "<table border='1' style='width:100%;border-collapse:collapse'>";
  html += "<thead><tr>";
  tableData.columns.forEach(col => {
    html += `<th>${col}</th>`;
  });
  html += "</tr></thead><tbody>";

  tableData.rows.forEach(row => {
    html += "<tr>";
    tableData.columns.forEach(col => {
      html += `<td>${row[col] ?? ""}</td>`;
    });
    html += "</tr>";
  });

  html += "</tbody></table>";
  container.innerHTML = html;
}


// function setupGlCodeInput() {
//   const input = document.getElementById("glCodeInput");
//   const container = document.getElementById("glCodesContainer");
 
//   input.addEventListener("keydown", function (e) {
//     if (e.key === "Enter" && input.value.trim() !== "") {
//       e.preventDefault();
//       addGlCode(input.value.trim(), container);
//       input.value = "";
//     }
//   });
// }
 
function addGlCode(code, container) {
  const tag = document.createElement("span");
  tag.className = "gl-tag";
  tag.textContent = code;
 
  // remove button
  const removeBtn = document.createElement("button");
  removeBtn.textContent = "x";
  removeBtn.className = "remove-btn";
  removeBtn.onclick = () => tag.remove();
 
  tag.appendChild(removeBtn);
  container.insertBefore(tag, document.getElementById("glCodeInput"));
}
 
function getGlCodes() {
  return Array.from(document.querySelectorAll(".gl-tag"))
    .map(tag => tag.firstChild.textContent); // firstChild = code text
}
 
 
async function uploadAuditPdf() {
  const clientName = document.getElementById("metaClientName").value;
  const fiscalYear = document.getElementById("metaFiscalYear").value;
  const fileInput = document.getElementById("auditPdfFile");
  const file = fileInput.files[0];
  const planType = document.querySelector("input[name='planType']:checked")?.value;
  const glCodes = getGlCodes();
 
  if (!clientName || !fiscalYear || !file || !planType) {
    alert("Please provide all required fields (Client Name, Fiscal Year, PDF, Plan Type).");
    return;
  }

  showLoader(
    "Processing Audit PDF...",
    "Extracting data from the PDF and saving client info. Please wait."
  );
 
  const formData = new FormData();
  formData.append("pdfs", file);  
  formData.append("pdf_slot", "1");
  formData.append("meta_client_name", clientName);
  formData.append("meta_fiscal_end_date", fiscalYear);
  formData.append("meta_plan_type", planType);
  formData.append("meta_gl_codes", JSON.stringify(glCodes));
  formData.append("slot", "1");
 
  try {
    const res = await fetch(`/upload/${currentClientId}/${currentYear}`, {
      method: "POST",
      body: formData,
    });
 
    const result = await res.json();
    console.log("API Response:", result);

    // ✅ Fetch the pdf_table.csv after processing
    const tableRes = await fetch(`/pdf_table/${currentClientId}/${currentYear}`);
    const tableData = await tableRes.json();
    if (tableData.error) {
      console.error(tableData.error);
      hideLoader();
      alert("Error fetching PDF table: " + tableData.error);
    } else {
      renderPdfTable(tableData);
      renderStepProgress();
      setTimeout(() => {
        hideLoader();
        nextStep();
      }, 2000);
    }

  } catch (err) {
    console.error("Upload failed:", err);
    hideLoader();
    alert("Upload failed. Please try again.");
  }

  renderStepProgress();
}