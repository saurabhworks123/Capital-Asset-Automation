// // // static/js/workflow.js
// // let workflowFirstOpen = true;

// // 1. Define Global Variables for Table Instances so we can access data later
// var glTabulatorInstance = null;
// var tbTabulatorInstance = null;

// let workflowFirstOpen = true;

// // async function openWorkflow(clientId, year) {
// //   currentClientId = clientId;
// //   currentYear = year;
// //   currentView = "workflow";
// //   setTopbarActions(currentView);
// //   const res = await fetch(`/status/${clientId}/${year}`);
// //   const status = res.ok ? await res.json() : {};
// //   window.stepStatus = status;
// //   if (workflowFirstOpen) {
// //     let maxCompleted = 0;
// //     Object.keys(status).forEach(k => { if (status[k]) maxCompleted = Math.max(maxCompleted, parseInt(k)); });
// //     currentStep = maxCompleted + 1;
// //     if (currentStep > 4) currentStep = 4;
// //     workflowFirstOpen = false;
// //   }
// //   document.getElementById("main-content").innerHTML = `
// //     <div id="content-header"></div>
// //     <div class="step-progress" id="step-progress"></div>
// //     <div id="workflow-step"></div>`;
// //   setTimeout(() => { renderStepProgress(); renderStep(); renderContentHeader("workflow"); }, 0);
// // }


// async function openWorkflow(clientId, year) {
//   currentClientId = clientId;
//   currentYear = year;
//   currentView = "workflow";
//   setTopbarActions(currentView);
//   const res = await fetch(`/status/${clientId}/${year}`);
//   const status = res.ok ? await res.json() : {};
//   window.stepStatus = status;
  
//   if (workflowFirstOpen) {
//     let maxCompleted = 0;
//     Object.keys(status).forEach(k => { if (status[k]) maxCompleted = Math.max(maxCompleted, parseInt(k)); });
//     currentStep = maxCompleted + 1;
//     if (currentStep > 4) currentStep = 4;
//     workflowFirstOpen = false;
//   }
  
//   document.getElementById("main-content").innerHTML = `
//     <div id="content-header"></div>
//     <div class="step-progress" id="step-progress"></div>
//     <div id="workflow-step"></div>`;
  
//   setTimeout(() => { renderStepProgress(); renderStep(); renderContentHeader("workflow"); }, 0);
// }

// // function renderStep() {
// //   const stepDiv = document.getElementById("workflow-step");
// //   switch (currentStep) {
// //     // case 1:
// //     //   stepDiv.innerHTML = `
// //     //   <div class="step-form">
// //     //     <div class="step-header">
// //     //     <h2>Step 1: Client Info & Audit PDF</h2>
// //     //     <div class="step-actions">
// //     //       <button class="action" onclick="uploadAuditPdf()">Process</button>
// //     //       <button class="action" onclick="nextStep()">Next</button>
// //     //     </div>
// //     //     </div>
// //     //     <label>Client Name</label><input id="metaClientName" style="width:100%;padding:6px;">
// //     //     <label>Fiscal End Date</label>
// //     //     <input id="metaFiscalYear" type="date" style="width:100%;padding:6px;" onkeydown="return false;" onclick="this.showPicker();">
// //         // <div class="file-upload">
// //         //   <label>Audit PDF</label>
// //         //   <input id="auditPdfFile" type="file" accept=".pdf">
// //         // </div>
// //         // <div id="pdfTablePreview" style="margin-top:20px;"></div>
// //     //   </div>`;
// //       // if (window.stepStatus["1"]) {
// //       //   loadExistingPreview("pdf", "pdfTablePreview");
// //       // }
// //     //   loadExistingMeta();
// //     //   break;
    
// //     case 1:
// //       stepDiv.innerHTML = `
// //       <div class="step-form">
// //         <div class="step-header">
// //           <h2>Step 1: Client Info & Audit PDF</h2>
// //           <div class="step-actions">
// //             <button onclick="uploadAuditPdf()">Save</button>
// //             <button onclick="nextStep()">Next</button>
// //           </div>
// //         </div>
      
// //         <label>Client Name <span class="required">*</span></label>
// //         <input id="metaClientName" type="text">
  
// //         <label>Fiscal End Date <span class="required">*</span></label>
// //         <input id="metaFiscalYear" type="date">
  
// //         <div class="file-upload">
// //           <label>Audit PDF</label>
// //           <input id="auditPdfFile" type="file" accept=".pdf">
// //         </div>
// //         <div id="pdfTablePreview" style="margin-top:20px;"></div>
  
// //         <label>Plan Type <span class="required">*</span></label>
// //         <div class="plan-type-options">
// //           <label>
// //             <input type="radio" name="planType" value="5000" id="plan5000">
// //             5000
// //           </label>
// //           <label>
// //             <input type="radio" name="planType" value="10000" id="plan10000">
// //             10000
// //           </label>
// //         </div>
  
// //         <label>Capital Outlay Codes<span class="required">*</span></label>
// //         <div id="glCodesContainer" class="gl-codes-container">
// //           <input id="glCodeInput" type="text" placeholder="Enter GL code & press Enter">
// //         </div>
// //       </div>`;
// //       if (window.stepStatus["1"]) {
// //         loadExistingPreview("pdf", "pdfTablePreview");
// //       };
// //       loadExistingMeta();
  
// //       // activate gl code input handler
// //       setupGlCodeInput();
// //       break;
  
    
// //     case 2:
// //       stepDiv.innerHTML = `
// //       <div class="step-form">
// //         <div class="step-header">
// //           <h2>Step 2: Upload GL File</h2>
// //           <div class="step-actions">
// //             <button class="action" onclick="processGL()">Process</button>
// //             <button onclick="prevStep()">Back</button>
// //             <button class="action" onclick="uploadGL()">Next</button>
// //           </div>
// //         </div>
// //         <div class="file-upload">
// //           <label>GL File</label>
// //           <input id="glFile" type="file" accept=".xlsx,.xls" onchange="previewGLFile(event)">
// //         </div>
// //         <div id="headerRowSelect" style="margin-top:10px;"></div>
// //         <div id="columnMapping" style="margin-top:10px;"></div>
// //         <div id="processedPreview" class="df-preview-container"></div>
// //         <div id="glPreview" class="df-preview-container"></div>
// //       </div>`;
// //       if (window.stepStatus["2"]) {
// //         loadExistingPreview("gl", "glPreview");
// //       }
// //       break;
// //     case 3:
// //       stepDiv.innerHTML = `
// //       <div class="step-form">
// //         <div class="step-header">
// //         <h2>Step 3: Upload TB File</h2>
// //         <div class="step-actions">
// //           <button class="action" onclick="processTB()">Process</button>
// //           <button onclick="prevStep()">Back</button>
// //           <button class="action" onclick="nextStep()">Next</button>
// //         </div>
// //         </div>
// //         <div class="file-upload">
// //           <label>TB File</label>
// //           <input id="tbFile" type="file" accept=".xlsx,.xls" onchange="previewTBFile(event)">
// //         </div>
// //         <div id="tbHeaderRowSelect" style="margin-top:10px;"></div>
// //         <div id="tbColumnMapping" style="margin-top:10px;"></div>
// //         <div id="tbProcessedPreview" class="df-preview-container"></div>
// //       </div>`;
// //       if (window.stepStatus["3"]) {
// //         // loadExistingPreview("tb", "tbPreview");
// //         loadExistingPreview("tb", "tbProcessedPreview");
// //       }
// //       break;
    
// //     //   case 4:
// //     //   stepDiv.innerHTML = `
// //     //   <div class="step-form">
// //     //     <div class="step-header">
// //     //     <h2>Step 4: Review CA Addition File</h2>
// //     //     <div class="step-actions">
// //     //       <button onclick="prevStep()">Back</button>
// //     //       <button class="action" onclick="nextStep()">Next</button>
// //     //     </div>
// //     //     </div>
// //     //     <div id="caAddReview">
// //     //     </div>
// //     //     <button class="action" onclick="glCAAdditionSelection()">CA Addition Selection Complete</button>
// //     //     <div id="caAddMatchResults" style="margin-top:20px;"></div>
// //     //     <button class="action" onclick="saveCAAdditionSelections()">Save Final Selections</button>
// //     //   </div>`;
// //     //   loadCAAdditionFile();
// //     //   break;
// //     // case 5:
// //     //   stepDiv.innerHTML = `
// //     //   <div class="step-form">
// //     //     <div class="step-header">
// //     //     <h2>Step 5: Variance Calculation and CA amounts adding</h2>
// //     //     <div class="step-actions">
// //     //       <button onclick="prevStep()">Back</button>
// //     //       <button class="action" onclick="nextStep()">Next</button>
// //     //     </div>
// //     //     </div>
// //     //     <div id="variance_ca" class="df-preview-container"></div>
// //     //     <div id="variancecaAddReview"></div>
// //     //     <div id="caAddMatchResults"></div>
// //     //     <button class="action" onclick="CAAdditionSelection()">CA Addition Selection Complete</button>
// //     //   </div>`;
// //     //   fetch(`/variance/${currentClientId}/${currentYear}`)
// //     //     .then(res => res.json())
// //     //     .then(data => {
// //     //       if (data.error) {
// //     //         document.getElementById("variance_ca").innerHTML = `<div style="color:red">${data.error}</div>`;
// //     //       } else {
// //     //         let html = "<h3>Variance Table</h3><table border='1'><tr>";
// //     //         data.columns.forEach(col => { html += `<th>${col}</th>` });
// //     //         html += "</tr>";
// //     //         data.variance.forEach(row => {
// //     //           html += "<tr>";
// //     //           data.columns.forEach(col => {
// //     //             html += `<td>${row[col] ?? ""}</td>`;
// //     //           });
// //     //           html += "</tr>";
// //     //         });
// //     //         html += "</table>";
// //     //         document.getElementById("variance_ca").innerHTML = html;
// //     //       }
// //     //     })
// //     //     .catch(err => {
// //     //       document.getElementById("variance_ca").innerHTML = `<div style="color:red">${err}</div>`;
// //     //     });
// //     //   loadFinalCA();
// //     //   break;
    
// //       case 4:
// //       stepDiv.innerHTML = `
// //       <div class="step-form">
// //         <div class="step-header">
// //           <h2>Step 4: Download Final Results</h2>
// //         </div>
// //         <div class="step-actions">
// //           <button onclick="prevStep()">Back</button>
// //           <button class="action" onclick="downloadFinalExcel()">Download Final Excel</button>
// //         </div>
// //       </div>`;
// //       break;
// //     default:
// //       stepDiv.innerHTML = `<div class="step-form"><h2>Step ${currentStep}</h2>
// //       <button class="action" onclick="nextStep()">Next</button></div>`;
// //   }
// // }

// function renderStep() {
//   const stepDiv = document.getElementById("workflow-step");
//   switch (currentStep) {
//     case 1:
//       // ... (Keep existing Step 1 code) ...
//       stepDiv.innerHTML = `
//       <div class="step-form">
//         <div class="step-header">
//           <h2>Step 1: Client Info & Audit PDF</h2>
//           <div class="step-actions">
//             <button onclick="uploadAuditPdf()">Save</button>
//             <button onclick="nextStep()">Next</button>
//           </div>
//         </div>
//         <label>Client Name <span class="required">*</span></label>
//         <input id="metaClientName" type="text">
//         <label>Fiscal End Date <span class="required">*</span></label>
//         <input id="metaFiscalYear" type="date">
//         <div class="file-upload">
//           <label>Audit PDF</label>
//           <input id="auditPdfFile" type="file" accept=".pdf">
//         </div>
//         <div id="pdfTablePreview" style="margin-top:20px;"></div>
//         <label>Plan Type <span class="required">*</span></label>
//         <div class="plan-type-options">
//           <label><input type="radio" name="planType" value="5000" id="plan5000"> 5000</label>
//           <label><input type="radio" name="planType" value="10000" id="plan10000"> 10000</label>
//         </div>
//         <label>Capital Outlay Codes<span class="required">*</span></label>
//         <div id="glCodesContainer" class="gl-codes-container">
//           <input id="glCodeInput" type="text" placeholder="Enter GL code & press Enter">
//         </div>
//       </div>`;
//       if (window.stepStatus["1"]) { loadExistingPreview("pdf", "pdfTablePreview"); };
//       loadExistingMeta();
//       setupGlCodeInput();
//       break;
  
//     // // ===========================
//     // // UPDATED STEP 2 (GL Upload)
//     // // ===========================
//     // case 2:
//     //   stepDiv.innerHTML = `
//     //   <div class="step-form">
//     //     <div class="step-header">
//     //       <h2>Step 2: Upload GL File</h2>
//     //       <div class="step-actions">
//     //         <button class="action" onclick="processGL()">Process Upload</button>
//     //         <button onclick="prevStep()">Back</button>
//     //         <button class="action" onclick="nextStep()">Next</button>
//     //       </div>
//     //     </div>
        
//     //     <div class="file-upload">
//     //       <label>GL File</label>
//     //       <input id="glFile" type="file" accept=".xlsx,.xls" onchange="previewGLFile(event)">
//     //     </div>

//     //     <div id="headerRowSelect" style="margin-top:10px;"></div>
//     //     <div id="columnMapping" style="margin-top:10px;"></div>

//     //     <div style="margin-top: 20px;">
//     //          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
//     //             <h3>GL Data Preview</h3>
//     //             <button class="primary-btn" onclick="saveGLChanges()" style="width:auto; padding: 4px 18px;">Save Table Changes</button>
//     //          </div>
//     //          <div id="gl-tabulator-table"></div>
//     //     </div>
//     //   </div>`;
      
//     //   // Load existing data if available
//     //   if (window.stepStatus["2"]) {
//     //      // Note: You need to ensure loadExistingPreview fetches JSON data, not HTML.
//     //      // If it fetches HTML, you'll need to change the endpoint to return JSON.
//     //      fetchAndRenderTabulator("gl", "gl-tabulator-table"); 
//     //   }
//     //   break;

//     case 2:
//       stepDiv.innerHTML = `
//       <div class="step-form">
//         <div class="step-header">
//           <h2>Step 2: Upload GL File</h2>
//           <div class="step-actions">
//             <button class="action" onclick="processAndSaveGL()">Process Upload</button> <button onclick="prevStep()">Back</button>
//             <button class="action" onclick="nextStep()">Next</button>
//           </div>
//         </div>
        
//         <div class="file-upload">
//           <label>GL File</label>
//           <input id="glFile" type="file" accept=".xlsx,.xls" onchange="uploadGLFile(event)"> 
//         </div>

//         <div id="headerRowSelect" style="margin-top:10px;"></div>
//         <div id="columnMapping" style="margin-top:10px;"></div>

//         <div style="margin-top: 20px;">
//              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
//                 <h3 style="margin:0;">GL Data Preview</h3>
//                 <button class="primary-btn" onclick="saveGLChanges()" style="width:auto; padding: 4px 18px;">Save Table Changes</button>
//              </div>
//              <div id="gl-tabulator-table"></div>
//         </div>
//       </div>`;
      
//       // Load existing data if available
//       if (window.stepStatus["2"]) {
//          // This will load and render the already processed GL_2.xlsx
//          fetchAndRenderTabulator("gl", "gl-tabulator-table"); 
//       }
//       break;


//     // ===========================
//     // UPDATED STEP 3 (TB Upload)
//     // ===========================
//     // case 3:
//     //   stepDiv.innerHTML = `
//     //   <div class="step-form">
//     //     <div class="step-header">
//     //       <h2>Step 3: Upload TB File</h2>
//     //       <div class="step-actions">
//     //         <button class="action" onclick="processTB()">Process Upload</button>
//     //         <button onclick="prevStep()">Back</button>
//     //         <button class="action" onclick="nextStep()">Next</button>
//     //       </div>
//     //     </div>

//     //     <div class="file-upload">
//     //       <label>TB File</label>
//     //       <input id="tbFile" type="file" accept=".xlsx,.xls" onchange="previewTBFile(event)">
//     //     </div>

//     //     <div id="tbHeaderRowSelect" style="margin-top:10px;"></div>
//     //     <div id="tbColumnMapping" style="margin-top:10px;"></div>

//     //     <div style="margin-top: 20px;">
//     //          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
//     //             <h3>TB Data Preview</h3>
//     //             <button class="primary-btn" onclick="saveTBChanges()" style="width:auto; padding: 5px 15px;">Save Table Changes</button>
//     //          </div>
//     //          <div id="tb-tabulator-table"></div>
//     //     </div>
//     //   </div>`;
      
//     //   if (window.stepStatus["3"]) {
//     //     fetchAndRenderTabulator("tb", "tb-tabulator-table");
//     //   }
//     //   break;

//     case 3:
//       stepDiv.innerHTML = `
//       <div class="step-form">
//         <div class="step-header">
//           <h2>Step 3: Upload TB File</h2>
//           <div class="step-actions">
//             <button class="action" onclick="processTB()">Process Upload</button>
//             <button onclick="prevStep()">Back</button>
//             <button class="action" onclick="nextStep()">Next</button>
//           </div>
//         </div>

//         <div class="file-upload">
//           <label>TB File</label>
//           <input id="tbFile" type="file" accept=".xlsx,.xls" onchange="previewTBFile(event)">
//         </div>

//         <div id="tbHeaderRowSelect" style="margin-top:10px;"></div>
//         <div id="tbColumnMapping" style="margin-top:10px;"></div>

//         <div style="margin-top: 20px;">
//              <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
//                 <h3 style="margin:0;">TB Data Preview</h3>
                
//                 <div id="tb-table-actions" style="display:none; gap: 10px;">
//                     <button class="secondary-btn" onclick="addTBColumnPrompt()">+ Add Column</button>
//                     <button class="secondary-btn" onclick="saveTBChanges()">Save Table Changes</button>
//                 </div>
//              </div>
//              <div id="tb-tabulator-table"></div>
//         </div>
//       </div>`;
      
//       if (window.stepStatus["3"]) {
//         fetchAndRenderTabulator("tb", "tb-tabulator-table");
//         // Show buttons since data exists
//         setTimeout(() => {
//             const actions = document.getElementById("tb-table-actions");
//             if(actions) actions.style.display = "flex";
//         }, 100);
//       }
//       break;

//     case 4:
//       stepDiv.innerHTML = `
//       <div class="step-form">
//         <div class="step-header">
//           <h2>Step 4: Download Final Results</h2>
//         </div>
//         <div class="step-actions">
//           <button onclick="prevStep()">Back</button>
//           <button class="action" onclick="downloadFinalExcel()">Download Final Excel</button>
//         </div>
//       </div>`;
//       break;

//     default:
//       stepDiv.innerHTML = `<div class="step-form"><h2>Step ${currentStep}</h2>
//       <button class="action" onclick="nextStep()">Next</button></div>`;
//   }
// }


// // static/js/workflow.js
// 1. Define Global Variables for Table Instances so we can access data later
var glTabulatorInstance = null;
var tbTabulatorInstance = null;

let workflowFirstOpen = true;

// === NEW: Loader and UI Helpers ===

/**
 * Shows the global processing loader.
 * @param {string} mainMessage - The main message to display.
 * @param {string} subMessage - The secondary, detailed message.
 */
function showLoader(mainMessage = "Processing...", subMessage = "Please wait, this may take a moment.") {
    const loader = document.getElementById("loader");
    // Ensure loader element structure from i.html is present (spinner, loader-main-message, loader-sub-message)
    if (loader) {
        document.getElementById("loader-main-message").innerText = mainMessage;
        document.getElementById("loader-sub-message").innerText = subMessage;
        loader.style.display = "flex";
    }
}

/**
 * Hides the global processing loader.
 */
function hideLoader() {
    const loader = document.getElementById("loader");
    if (loader) {
        loader.style.display = "none";
    }
}

/**
 * Toggles the visibility of the Show Result button in the topbar.
 * (Assumes the button has id="show-result-btn" and is globally available in i.html topbar)
 * @param {boolean} isVisible - True to show, False to hide.
 */
function toggleShowResultButton(isVisible) {
    const btn = document.getElementById("show-result-btn");
    if (btn) {
        btn.style.display = isVisible ? 'block' : 'none';
    }
}

/**
 * Checks if the final Excel file exists and controls the Show Result button visibility.
 */
async function checkAndToggleResultButton() {
    // The presence of a file named after the client in the year folder (e.g., Client_ID.xlsx) indicates completion.
    try {
        const res = await fetch(`/status/${currentClientId}/${currentYear}`);
        const status = res.ok ? await res.json() : {};
        // Status 4 indicates the final excel has been generated and saved (TB upload/process step)
        toggleShowResultButton(status["4"] === true); 
    } catch (e) {
        console.error("Error checking result status:", e);
        toggleShowResultButton(false);
    }
}

/**
 * Renders the dedicated result view UI, including the download button.
 */
function showResultUI() {
    currentView = "result";
    // Assuming currentClientName is set when clients are loaded/selected
    const clientName = window.currentClientName || 'Client';
    const year = currentYear || 'Year';

    // Set main content to the result view
    document.getElementById("main-content").innerHTML = `
      <div id="content-header"></div>
      <div class="step-progress" id="step-progress" style="display: none;"></div>
      <div id="result-view" class="step-form">
        <div class="step-header">
            <h2>Final Capital Asset Results</h2>
        </div>
        <p style="font-size: 1.1em; color: #1976d2;">
            The final output Excel file has been generated for <strong>${clientName} - ${year}</strong>.
        </p>
        <div style="margin-top: 30px; border: 1px solid #ccc; padding: 20px; border-radius: 8px; background: #f8f8f8; display: flex; flex-direction: column; align-items: center;">
             <p style="margin-bottom: 20px;">
                <strong id="final-file-name">CapitalAssets_${clientName}_${year}.xlsx</strong>
             </p>
             <button class="primary-btn" onclick="downloadFinalExcel()" style="width: auto; padding: 10px 25px; font-weight: 600;">
                 Download Final Excel
             </button>
        </div>
        <div style="margin-top: 20px;">
            <button class="action" onclick="gotoStep(3)">Back to TB Upload</button>
        </div>
      </div>`;
    
    // You might also want to update the breadcrumb here if applicable
    // renderContentHeader("Result"); 
}

// === Wrapper for Step 3 Process ===
/**
 * Handles the Step 3 Process click: displays loader, calls processTB, hides loader, and enables result button.
 */
async function handleProcessTBWithLoader() {
    showLoader(
        "Processing Trial Balance and Finalizing Output...",
        "This involves calculating variance, running AI matching, and generating the final Excel. This may take a minute."
    );
    try {
        // Assuming processTB is an async function that sends TB data and triggers variance calculation/final excel generation
        // Note: processTB is likely defined in tbUpload.js, and must return a Promise.
        await processTB(); 
        
        // Wait a moment for status to register in the file system
        await new Promise(resolve => setTimeout(resolve, 1500)); 
        
        // Check status and update UI
        await checkAndToggleResultButton();
        
        alert("Processing complete! You can now view and download the results.");
        
        // Instead of nextStep(), just reload the workflow UI which will show the new completed status.
        // It stays on Step 3 for the moment, and the user clicks the "Show Result" button.
        openWorkflow(currentClientId, currentYear);
        
    } catch (error) {
        alert("Processing failed: " + (error.message || "Unknown error occurred."));
        console.error("TB Processing Error:", error);
    } finally {
        hideLoader();
    }
}

// ... existing openWorkflow function ...
async function openWorkflow(clientId, year) {
  currentClientId = clientId;
  currentYear = year;
  currentView = "workflow";
  setTopbarActions(currentView);
  const res = await fetch(`/status/${clientId}/${year}`);
  const status = res.ok ? await res.json() : {};
  window.stepStatus = status;
  
  // ✅ NEW: Control the topbar button visibility based on result file existence
  await checkAndToggleResultButton(); 

  if (workflowFirstOpen) {
    let maxCompleted = 0;
    Object.keys(status).forEach(k => { if (status[k]) maxCompleted = Math.max(maxCompleted, parseInt(k)); });
    currentStep = maxCompleted + 1;
    // The workflow now only has Steps 1, 2, 3
    if (currentStep > 3) currentStep = 3; 
    workflowFirstOpen = false;
  }
  
  document.getElementById("main-content").innerHTML = `
    <div id="content-header"></div>
    <div class="step-progress" id="step-progress"></div>
    <div id="workflow-step"></div>`;
  
  setTimeout(() => { renderStepProgress(); renderStep(); renderContentHeader("workflow"); }, 0);
}


function renderStep() {
  const stepDiv = document.getElementById("workflow-step");
  switch (currentStep) {
    case 1:
      stepDiv.innerHTML = `
      <div class="step-form">
        <div class="step-header">
          <h2>Step 1: Client Info & Audit PDF</h2>
          <div class="step-actions">
            <button onclick="uploadAuditPdf()">Save</button>
            <button onclick="nextStep()">Next</button>
          </div>
        </div>
        <label>Client Name <span class="required">*</span></label>
        <input id="metaClientName" type="text">
        <label>Fiscal End Date <span class="required">*</span></label>
        <input id="metaFiscalYear" type="text" placeholder="MM-DD-YYYY">
        <div class="file-upload">
        <label>Audit PDF</label>
        <input id="auditPdfFile" type="file" accept=".pdf">
        </div>
        <div id="pdfTablePreview" style="margin-top:20px;"></div>
        <label>Plan Type <span class="required">*</span></label>
        <div class="plan-type-options">
        <label><input type="radio" name="planType" value="5000" id="plan5000"> 5000</label>
        <label><input type="radio" name="planType" value="10000" id="plan10000"> 10000</label>
        </div>
        
        </div>`;
        // <input id="metaFiscalYear" type="date">
      if (window.stepStatus["1"]) { loadExistingPreview("pdf", "pdfTablePreview"); };
      loadExistingMeta();

      // Re-apply Flatpickr after inserting the HTML (this is the key!)
  setTimeout(() => {
    const input = document.getElementById("metaFiscalYear");

    // Destroy previous instance if user navigates back/forth
    if (input?._flatpickr) {
      input._flatpickr.destroy();
    }

    // This is the correct format → MM-DD-YYYY (4-digit year)
    flatpickr("#metaFiscalYear", {
      dateFormat: "m-d-Y",   // m = month, d = day, Y = 4-digit year
      allowInput: true
    });

    // Optional: restore saved date
    if (window.savedMeta?.fiscalEndDate) {
      input._flatpickr.setDate(window.savedMeta.fiscalEndDate, true);
    }
  }, 0);
      // setupGlCodeInput();
      // <label>Capital Outlay Codes<span class="required">*</span></label>
      //   <div id="glCodesContainer" class="gl-codes-container">
      //     <input id="glCodeInput" type="text" placeholder="Enter GL code & press Enter">
      //   </div>
      break;
  
      // <button class="action" onclick="processAndSaveGL()">Process Upload</button> <button onclick="prevStep()">Back</button>
    case 2:
      stepDiv.innerHTML = `
      <div class="step-form">
        <div class="step-header">
          <h2>Step 2: Upload GL File</h2>
          <div class="step-actions">
            <button class="action" onclick="nextStep()">Next</button>
          </div>
        </div>
        
        <div class="file-upload">
          <label>GL File</label>
          <input id="glFile" type="file" accept=".xlsx,.xls" onchange="uploadGLFile(event)"> 
        </div>

        <div id="headerRowSelect" style="margin-top:10px;"></div>
        <div id="columnMapping" style="margin-top:10px;"></div>

        <div style="margin-top: 20px;">
             <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <h3 style="margin:0;">GL Data Preview</h3>
                <button class="primary-btn" onclick="saveGLChanges()" style="width:auto; padding: 4px 18px;">Save Table Changes</button>
             </div>
             <div id="gl-tabulator-table"></div>
        </div>
      </div>`;
      
      if (window.stepStatus["2"]) {
         fetchAndRenderTabulator("gl", "gl-tabulator-table"); 
      }
      break;


      // <button class="action" onclick="handleProcessTBWithLoader()">Process Upload</button>
    case 3:
      stepDiv.innerHTML = `
      <div class="step-form">
        <div class="step-header">
          <h2>Step 3: Upload TB File</h2>
          <div class="step-actions">
          <button onclick="prevStep()">Back</button>
            <button class="action" onclick="nextStep()">View Result</button>
          </div>
        </div>

        <div class="file-upload">
          <label>TB File</label>
          <input id="tbFile" type="file" accept=".xlsx,.xls" onchange="previewTBFile(event)">
        </div>

        <div id="tbHeaderRowSelect" style="margin-top:10px;"></div>
        <div id="tbColumnMapping" style="margin-top:10px;"></div>

        <div style="margin-top: 20px;">
             <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <h3 style="margin:0;">TB Data Preview</h3>
                
                <div id="tb-table-actions" style="display:none; gap: 10px;">
                    <button class="secondary-btn" onclick="addTBColumnPrompt()">+ Add Column</button>
                    <button class="secondary-btn" onclick="saveTBChanges()">Save Table Changes</button>
                </div>
             </div>
             <div id="tb-tabulator-table"></div>
        </div>
      </div>`;
      
      if (window.stepStatus["3"]) {
        fetchAndRenderTabulator("tb", "tb-tabulator-table");
        setTimeout(() => {
            const actions = document.getElementById("tb-table-actions");
            if(actions) actions.style.display = "flex";
        }, 100);
      }
      break;

    default:
      // When currentStep > 3 (after completing the last step), show the completion message
      stepDiv.innerHTML = `<div class="step-form">
          <h2>Process Complete!</h2>
          <p>The final processing is finished. Please click the <strong>View Results</strong> button in the top right corner to download the final Excel file.</p>
          <div class="step-actions">
              <button onclick="gotoStep(3)">Back to Step 3</button>
              <button class="action" onclick="showResultUI()">View Results</button>
          </div>
      </div>`;
  }
}

// ... (Rest of the file remains the same) ...
// Ensure you update renderStepProgress in uploadStatus.js to only show Steps 1, 2, 3

// ==========================================
// NEW HELPER FUNCTIONS FOR TABULATOR & SAVING
// ==========================================

/**
 * UPDATED: Add Column using simple prompts (No bulky UI)
 */
function addTBColumnPrompt() {
    if (!tbTabulatorInstance) {
        alert("Table is not active.");
        return;
    }

    // 1. Get Column Name
    const colName = prompt("Enter the name for the new column:");
    if (!colName || colName.trim() === "") return; // User cancelled

    // 2. Check duplicates
    const existingCols = tbTabulatorInstance.getColumns();
    const exists = existingCols.some(col => col.getField() === colName.trim());
    if (exists) {
        alert(`Column "${colName}" already exists!`);
        return;
    }

    // 3. Get Default Value
    const colValue = prompt(`Enter the default value for "${colName}" (or leave empty):`) || "";

    // 4. Add Column and Update Data
    tbTabulatorInstance.addColumn({
        title: colName,
        field: colName,
        editor: "input",
        headerFilter: "input"
    })
    .then(function(column) {
        // Update all rows with the default value
        const rows = tbTabulatorInstance.getRows();
        rows.forEach(row => {
            row.update({ [colName]: colValue });
        });
        // alert(`Column "${colName}" added.`);
    })
    .catch(function(error){
        console.error(error);
        alert("Error adding column.");
    });
}

/**
 * Generic function to Initialize Tabulator
 * @param {string} containerId - HTML ID of the div
 * @param {Array} tableData - JSON array of data objects
 * @param {string} type - 'gl' or 'tb' (to assign to global variable)
 */


function initTabulatorTable(containerId, tableData, type) {
    if (!tableData || tableData.length === 0) return;

    // Auto-generate columns based on the first row keys
    // We make them editable using 'editor: "input"'
    let column = Object.keys(tableData[0]).map(key => {
        return { 
            title: key, 
            field: key, 
            editor: "input", 
            headerFilter: "input" // Optional: Adds search box in header
        };
    });

    let columns = Object.keys(tableData[0]).map(key => {
        return { title: key, field: key, editor: "input", headerFilter: "input" };
    });

    let tableConfig = {
        data: tableData,
        // columns: columns,
        // layout: "fitDataFill", // Fits columns to data, stretches if needed
        // height: "500px",       // Fixed height with scroll
        // pagination: "local",   // Client-side pagination
        // paginationSize: 50,    // Rows per page
        // movableColumns: true,
        layout: "fitDataStretch",
        selectable: true,
        height: "100%",
        pagination: "local",
        paginationSize: 12,
        paginationElement: document.getElementById("yearAssetPager"),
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
                width: 50
            },
            ...Object.keys(tableData[0]).map(c => ({
                title: c,
                field: c,
                editor: "input",
                headerFilter: "input",
                headerFilterLiveFilter: true,
                headerSort: true
            }))
        ],
        cellEdited: cell => {
          cell.getElement().style.backgroundColor = "#fff7cc";
        }
    };

    // Initialize and assign to global var
    if (type === 'gl') {
        glTabulatorInstance = new Tabulator("#" + containerId, tableConfig);
    } else if (type === 'tb') {
        tbTabulatorInstance = new Tabulator("#" + containerId, tableConfig);
    }
}

/**
 * Helper to fetch existing JSON data and render table (for page reloads)
 */
async function fetchAndRenderTabulator(type, containerId) {
    try {
        // We use the existing preview route which returns { columns: [...], data: [...] }
        const res = await fetch(`/preview/${type}/${currentClientId}/${currentYear}`);
        
        if (res.ok) {
            const result = await res.json();
            // Pass result.data because your API returns the rows inside a "data" key
            if (result.data && Array.isArray(result.data)) {
                initTabulatorTable(containerId, result.data, type);
            }
        } else {
            console.warn(`No existing data found for ${type}`);
        }
    } catch (e) {
        console.error(`Error loading ${type} data:`, e);
    }
}

/**
 * Save GL Data
 */
async function saveGLChanges() {
    if (!glTabulatorInstance) return alert("No table loaded to save.");
    
    const tableData = glTabulatorInstance.getData(); // Get all rows

    try {
        const res = await fetch(`/save_gl_data/${currentClientId}/${currentYear}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ data: tableData })
        });

        const result = await res.json();
        if (res.ok) {
            alert("GL Data saved successfully!");
        } else {
            alert("Error saving: " + (result.error || "Unknown error"));
        }
    } catch (err) {
        console.error(err);
        alert("Failed to save data.");
    }
}

/**
 * Save TB Data
 */
async function saveTBChanges() {
    if (!tbTabulatorInstance) return alert("No table loaded to save.");
    
    const tableData = tbTabulatorInstance.getData(); // Get all rows

    try {
        const res = await fetch(`/save_tb_data/${currentClientId}/${currentYear}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ data: tableData })
        });

        const result = await res.json();
        if (res.ok) {
            alert("TB Data saved successfully!");
        } else {
            alert("Error saving: " + (result.error || "Unknown error"));
        }
    } catch (err) {
        console.error(err);
        alert("Failed to save data.");
    }
}

function downloadFinalExcel() {
  window.location.href = `/download/${currentClientId}/${currentYear}`;
}

function gotoStep(step) {
  const completed = Object.keys(window.stepStatus)
    .filter(k => window.stepStatus[k])
    .map(k => parseInt(k));
  const maxCompleted = completed.length ? Math.max(...completed) : 0;

  if (window.stepStatus[step]) {
    currentStep = step;
    openWorkflow(currentClientId, currentYear);
    return;
  }

  if (step === maxCompleted + 1) {
    currentStep = step;
    openWorkflow(currentClientId, currentYear);
    return;
  }

  // if ((step === 5 || step === 6) && window.stepStatus["4"]) {
  //   currentStep = step;
  //   openWorkflow(currentClientId, currentYear);
  //   return;
  // }
}

function nextStep() {
  // if (!window.stepStatus[currentStep] && currentStep !== 5) {
  //   alert(`Please complete Step ${currentStep} before moving on.`);
  //   return;
  // }
  currentStep++;
  if (currentStep > 4) currentStep = 4;
  openWorkflow(currentClientId, currentYear);
}

function prevStep() {
  if (currentStep > 0) {
    currentStep--;
    if (currentStep < 1) currentStep = 1;
    openWorkflow(currentClientId, currentYear);
  }
}