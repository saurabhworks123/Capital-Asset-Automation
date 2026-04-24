// glUpload.js (Full Replacement)

let glPreviewData = []; // Full raw data (list of lists)
let selectedHeaderRow = null;
let currentMapping = {};
let currentHeaders = [];
let glStandardFields = []; // GL_CODE, ACCOUNT_TYPE, ...

// // Helper to remove any previous listeners
// function removeAllListeners(element, eventType) {
//     const new_element = element.cloneNode(true);
//     element.parentNode.replaceChild(new_element, element);
//     return new_element;
// }

// ===========================================
// STEP 1: UPLOAD AND AI DETECTION
// ===========================================

async function uploadGLFile(e) {
    const fileInput = e.target;
    const file = fileInput.files[0];
    if (!file) return;

    if(typeof showLoader === "function") showLoader();
    
    // Clear previous state and UI
    document.getElementById("headerRowSelect").innerHTML = "";
    document.getElementById("columnMapping").innerHTML = "";
    
    const formData = new FormData();
    formData.append("file", file);

    try {
        const res = await fetch(`/upload_gl_file/${currentClientId}/${currentYear}`, {
            method: "POST",
            body: formData,
        });

        const result = await res.json();
        
        if (res.ok && result.success) {
            glPreviewData = result.raw_rows;
            currentHeaders = result.headers;
            currentMapping = result.column_mapping;
            glStandardFields = result.standard_fields;
            
            // AI-detected index (absolute to raw_rows)
            const aiIndex = result.header_abs_index; 
            
            // Render the UI for header and column mapping confirmation
            renderGLHeaderSelection(aiIndex);
            renderGLColumnMapping(currentMapping, currentHeaders);
            
        } else {
            alert("GL AI Detection failed: " + (result.error || "Unknown error"));
        }
        
    } catch (err) {
        console.error("GL File upload and detection failed:", err);
        alert("GL File upload and detection failed.");
    } finally {
        if(typeof hideLoader === "function") hideLoader();
    }
}

// ===========================================
// STEP 2: RENDER UI FOR CONFIRMATION
// ===========================================

function renderGLHeaderSelection(suggestedIndex) {
    const headerContainer = document.getElementById("headerRowSelect");
    headerContainer.innerHTML = "<h4>Header Row Detection</h4>";
    
    const select = document.createElement("select");
    select.onchange = (e) => setGLHeaderRow(parseInt(e.target.value));
    
    glPreviewData.slice(0, 30).forEach((row, i) => { // Use first 30 rows as options
        const option = document.createElement("option");
        const rowPreview = row.slice(0, 50).join(" | ").slice(0, 100); // First 10 cells, 80 chars max
        option.value = i;
        option.textContent = `Row ${i + 1}: ${rowPreview}`;
        if (i === suggestedIndex) {
            option.selected = true;
        }
        select.appendChild(option);
    });
    
    headerContainer.appendChild(select);
    // Automatically set the header row based on the AI suggestion
    setGLHeaderRow(suggestedIndex);
}

function setGLHeaderRow(rowIndex) {
    selectedHeaderRow = rowIndex;
    if (isNaN(selectedHeaderRow) || selectedHeaderRow < 0) return;
    
    // Update currentHeaders based on the newly selected row from the full raw data
    // We only re-render the column mapping if the selected row is different
    const newHeaders = glPreviewData[selectedHeaderRow].map(h => String(h).trim());
    
    // Only re-map if the header row actually changed from the AI's initial guess
    if (JSON.stringify(newHeaders) !== JSON.stringify(currentHeaders)) {
        currentHeaders = newHeaders;
        // Re-run mapping for the new header row (or use original AI mapping if possible)
        // For simplicity, we just render the mapping with the new headers
        renderGLColumnMapping(currentMapping, currentHeaders);
    }
}

function renderGLColumnMapping(mapping, headers) {
    const mappingDiv = document.getElementById("columnMapping");
    mappingDiv.innerHTML = "<h4>Confirm Column Mapping</h4>";

    const dropdown = (standardField, currentValue) => {
        const selectId = `${standardField}Select`;
        const select = document.createElement("select");
        select.id = selectId;
        
        const defaultOption = document.createElement("option");
        defaultOption.value = "";
        defaultOption.textContent = `-- choose ${standardField} --`;
        select.appendChild(defaultOption);

        headers.forEach((h, i) => {
            const option = document.createElement("option");
            option.value = i;
            option.textContent = `${h || "Column " + i}`;
            
            // Select the AI-suggested option
            if (mapping[standardField] !== null && i === mapping[standardField]) {
                option.selected = true;
            }
            select.appendChild(option);
        });
        
        // Add event listener to enforce uniqueness (defined below)
        select.onchange = enforceUniqueSelection; 
        return select;
    };
    
    glStandardFields.forEach(field => {
        const label = document.createElement("label");
        label.textContent = `${field}: `;
        label.appendChild(dropdown(field, mapping[field]));
        mappingDiv.appendChild(label);
        mappingDiv.appendChild(document.createElement("br"));
    });
    
    // const button = document.createElement("button");
    // button.className = "action";
    // button.textContent = "Process and Save GL Data";
    // // We must ensure the original input element is cleaned of old listeners
    // const newButton = removeAllListeners(button, "click");
    // newButton.onclick = processAndSaveGL; 
    // mappingDiv.appendChild(newButton);

    // --- START FIX ---
    const button = document.createElement("button");
    button.className = "action";
    button.textContent = "Process and Save GL Data";
    
    // Assign the click handler directly to the newly created button
    button.onclick = processAndSaveGL; 
    
    // Append the button to the mapping container
    mappingDiv.appendChild(button);
    // --- END FIX ---
    
    // Initial check for unique selection
    enforceUniqueSelection(); 
}

function enforceUniqueSelection() {
    const selects = glStandardFields.map((field) => document.getElementById(`${field}Select`)).filter(s => s);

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

// ===========================================
// STEP 3: PROCESS AND SAVE DATA
// ===========================================

async function processAndSaveGL() {
    if (!glPreviewData.length || selectedHeaderRow === null) {
        alert("Please upload file and select header row first");
        return;
    }

    // Collect final user selections
    const finalMapping = {};
    let allSelected = true;
    glStandardFields.forEach(field => {
        const selectElement = document.getElementById(`${field}Select`);
        const value = selectElement ? selectElement.value : "";
        
        if (value === "") {
             allSelected = false;
        }
        finalMapping[field] = parseInt(value);
    });
    
    if (!allSelected) {
        alert("Please map all required columns before processing and saving.");
        return;
    }

    if(typeof showLoader === "function") showLoader();
    
    // 1. Send raw data PLUS user selections to the new backend route
    try {
        // The backend route will now handle the DataFrame construction, cleaning, and saving to GL_2.xlsx
        const res = await fetch(`/process_gl_manual/${currentClientId}/${currentYear}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                raw_rows: glPreviewData,              // The full data (list of lists)
                header_row_index: selectedHeaderRow,  // The 0-based index selected by user
                column_indices: finalMapping          // The final 0-based indices mapped by user
            }),
        });

        const result = await res.json();
        console.log("GL API Response:", result);

        if (res.ok && result.success && result.processed_data) {
            // 2. Initialize Tabulator with the processed data from the backend
            if (typeof initTabulatorTable === "function") {
                 // Clear previous table to avoid duplicates
                document.getElementById("gl-tabulator-table").innerHTML = "";
                // Render the table with the processed data
                initTabulatorTable("gl-tabulator-table", result.processed_data, "gl");
                
            } else {
                console.error("initTabulatorTable function not found.");
            }
            alert("GL Data processed and saved successfully!");
            // Unlock Manage Listings button now that GL is saved
            if (typeof unlockManageListings === "function") unlockManageListings();
            
        } else {
            alert("GL Processing failed: " + (result.error || "Unknown error"));
        }

        // 3. Update UI status
        if(typeof renderStepProgress === "function") renderStepProgress();
        
    } catch (err) {
        console.error("GL Processing failed:", err);
        alert("GL Processing failed due to network or server error.");
    } finally {
        if(typeof hideLoader === "function") hideLoader();
    }
}