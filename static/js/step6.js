
// async function loadCAAdditionFile() {
//   try {
//     const res = await fetch(`/case_uploaded_data/${currentClientId}/${currentYear}/CA_Addition_4.xlsx`);
//     if (!res.ok) {
//       document.getElementById("caAddReview").innerHTML =
//         "<p style='color:red'>CA Addition file not found</p>";
//       return;
//     }

//     const blob = await res.blob();
//     const data = await blob.arrayBuffer();
//     const workbook = XLSX.read(data, { type: "array" });
//     const sheet = workbook.Sheets[workbook.SheetNames[0]];
//     const rows = XLSX.utils.sheet_to_json(sheet, { header: 1 });

//     if (rows.length === 0) {
//       document.getElementById("caAddReview").innerHTML = "<p>No data found in Excel</p>";
//       return;
//     }

//     // First row = headers
//     const headers = rows[0];
//     const dataRows = rows.slice(1);

//     let container = document.getElementById("caAddReview");
//     container.innerHTML = "";

//     let currentTable = null;
//     let currentBody = null;

//     dataRows.forEach((row, idx) => {
//       if (!row.some(cell => cell && cell.toString().trim() !== "")) return;

//       // Division header → only Asset Description (first col) filled
//       if (row[0] && row.slice(1).every(cell => !cell || cell.toString().trim() === "")) {
//         // Close previous table if exists
//         if (currentTable) {
//           container.appendChild(currentTable);
//         }

//         // Division heading
//         let heading = document.createElement("h3");
//         heading.textContent = row[0];
//         heading.style.marginTop = "20px";
//         container.appendChild(heading);

//         // Create new table with dynamic headers
//         currentTable = document.createElement("table");
//         currentTable.style.width = "100%";
//         currentTable.style.borderCollapse = "collapse";

//         let theadHtml = "<tr><th style='border:1px solid #ddd;padding:6px;'>Select</th>";
//         headers.forEach(h => {
//           theadHtml += `<th style="border:1px solid #ddd;padding:6px;">${h}</th>`;
//         });
//         theadHtml += "</tr>";

//         currentTable.innerHTML = `<thead>${theadHtml}</thead><tbody></tbody>`;
//         currentBody = currentTable.querySelector("tbody");
//       } else if (currentBody) {
//         // Add row under current division
//         let tr = document.createElement("tr");
//         tr.innerHTML =
//           `<td style="border:1px solid #ddd;padding:6px;text-align:center;">
//              <input type="checkbox" data-row="${idx}">
//            </td>` +
//           headers.map((_, i) => `<td style="border:1px solid #ddd;padding:6px;">${row[i] || ""}</td>`).join("");
//         currentBody.appendChild(tr);
//       }
//     });

//     // Append last table
//     if (currentTable) {
//       container.appendChild(currentTable);
//     }

//   } catch (err) {
//     console.error("Error loading CA Addition:", err);
//   }
// }

// async function loadCAAdditionFile() {
//   const files = [
//     { name: "ca_add_within_12m.csv", label: "CA Addition (Within 12 Months)", required: true },
//     { name: "ca_add_before_12m.csv", label: "CA Addition (Before 12 Months)", required: true },
//     // { name: "ca_del_within_12m.csv", label: "CA Deletion (Within 12 Months)", required: false },
//     // { name: "ca_del_before_12m.csv", label: "CA Deletion (Before 12 Months)", required: false }
//   ];

//   let container = document.getElementById("caAddReview");
//   container.innerHTML = "";

//   for (const file of files) {
//     try {
//       const res = await fetch(`/case_uploaded_data/${currentClientId}/${currentYear}/${file.name}`,);

//       if (!res.ok) {
//         if (file.required && (file.name==="ca_add_within_12m.csv" || file.name==="ca_add_before_12m.csv")) {
//           container.innerHTML += `<p style="color:red">${file.label}: file not found</p>`;
//         }
//         // 🚀 skip optional files silently
//         continue;
//       }

//       const blob = await res.blob();
//       const data = await blob.arrayBuffer();
//       console.log("Loaded file:", file.name, data);
//       const workbook = XLSX.read(data, { type: "array" });
//       const sheet = workbook.Sheets[workbook.SheetNames[0]];
//       const rows = XLSX.utils.sheet_to_json(sheet, { header: 1 });

//       if (rows.length === 0) {
//         container.innerHTML += `<p>${file.label}: No data found</p>`;
//         continue;
//       }

//       // Section heading
//       let sectionHeading = document.createElement("h2");
//       sectionHeading.textContent = file.label;
//       sectionHeading.style.marginTop = "30px";
//       container.appendChild(sectionHeading);

//       const headers = rows[0];
//       const dataRows = rows.slice(1);

//       console.log("Headers:", headers);
//       console.log("Data Rows:", dataRows);

//       let currentTable = null;
//       let currentBody = null;

//       dataRows.forEach((row, idx) => {
//         // console.log("Processing row:", row);
//         if (!row.some(cell => cell && cell.toString().trim() !== "")) {
//           console.log("Skipping empty row at index:", idx);
//           return;
//         }
//         console.log(`Row[0]: ${row[0]}, Row[1]: ${row[1]}`);
//         if (row[0] && row.slice(1).every(cell => !cell || cell.toString().trim() === "")) {
//           if (currentTable) container.appendChild(currentTable);

//           let heading = document.createElement("h3");
//           heading.textContent = row[0];
//           heading.style.marginTop = "15px";
//           container.appendChild(heading);
//           console.log("Division Heading:", row[0]);
//           currentTable = document.createElement("table");
//           currentTable.style.width = "100%";
//           currentTable.style.borderCollapse = "collapse";

//           let theadHtml = "<tr><th style='border:1px solid #ddd;padding:6px;'>Select</th>";
//           headers.forEach(h => {
//             theadHtml += `<th style="border:1px solid #ddd;padding:6px;">${h}</th>`;
//           });
//           theadHtml += "</tr>";

//           currentTable.innerHTML = `<thead>${theadHtml}</thead><tbody></tbody>`;
//           currentBody = currentTable.querySelector("tbody");
//         } else if (currentBody) {
//           let tr = document.createElement("tr");
//           console.log("Adding row:", row);
//           tr.innerHTML =
//             `<td style="border:1px solid #ddd;padding:6px;text-align:center;">
//                <input type="checkbox" data-row="${idx}">
//              </td>` +
//             headers.map((_, i) => `<td style="border:1px solid #ddd;padding:6px;">${row[i] || ""}</td>`).join("");
//           currentBody.appendChild(tr);
//         }
//       });

//       if (currentTable) container.appendChild(currentTable);

//     } catch (err) {
//       // Only show error for required files
//       if (file.required) {
//         console.error(`Error loading ${file.name}:`, err);
//         container.innerHTML += `<p style="color:red">${file.label}: error loading file</p>`;
//       }
//     }
//   }
// }


// async function loadCAAdditionFile() {
//   const files = [
//     { name: "ca_add_within_12m.csv", label: "CA Addition (Within 12 Months)", required: true },
//     { name: "ca_add_before_12m.csv", label: "CA Addition (Before 12 Months)", required: true },
//     // { name: "ca_del_within_12m.csv", label: "CA Deletion (Within 12 Months)", required: false },
//     // { name: "ca_del_before_12m.csv", label: "CA Deletion (Before 12 Months)", required: false }
//   ];

//   const container = document.getElementById("caAddReview");
//   container.innerHTML = "";

//   for (const file of files) {
//     try {
//       const res = await fetch(`/case_uploaded_data/${currentClientId}/${currentYear}/${file.name}`);

//       if (!res.ok) {
//         if (file.required) {
//           container.innerHTML += `<p style="color:red">${file.label}: file not found</p>`;
//         }
//         continue;
//       }

//       const blob = await res.blob();
//       const data = await blob.arrayBuffer();
//       const workbook = XLSX.read(data, { type: "array" });
//       const sheet = workbook.Sheets[workbook.SheetNames[0]];
//       const rows = XLSX.utils.sheet_to_json(sheet, { header: 1 });

//       if (rows.length === 0) {
//         container.innerHTML += `<p>${file.label}: No data found</p>`;
//         continue;
//       }

//       console.log(`✅ Loaded ${file.name}`, rows.length, "rows");

//       // Section heading
//       const sectionHeading = document.createElement("h2");
//       sectionHeading.textContent = file.label;
//       sectionHeading.style.marginTop = "30px";
//       sectionHeading.style.fontSize = "18px";
//       sectionHeading.style.fontWeight = "600";
//       container.appendChild(sectionHeading);

//       const headers = rows[0];
//       const dataRows = rows.slice(1);

//       // === Create table ===
//       const table = document.createElement("table");
//       table.style.width = "100%";
//       table.style.borderCollapse = "collapse";
//       table.style.marginTop = "10px";
//       table.style.fontSize = "14px";

//       // === Table header ===
//       let theadHtml = "<tr><th style='border:1px solid #ddd;padding:6px;'>Select</th>";
//       headers.forEach(h => {
//         theadHtml += `<th style="border:1px solid #ddd;padding:6px;background:#2196f3;">${h}</th>`;
//       });
//       theadHtml += "</tr>";
//       table.innerHTML = `<thead>${theadHtml}</thead><tbody></tbody>`;

//       const tbody = table.querySelector("tbody");

//       // === Populate table rows ===
//       dataRows.forEach((row, idx) => {
//         // skip empty rows
//         if (!row.some(cell => cell && cell.toString().trim() !== "")) return;

//         const tr = document.createElement("tr");
//         tr.innerHTML =
//           `<td style="border:1px solid #ddd;padding:6px;text-align:center;">
//              <input type="checkbox" data-row="${idx}">
//            </td>` +
//           headers.map((_, i) => {
//             let val = row[i] == null ? "" : row[i];
//             return `<td style="border:1px solid #ddd;padding:6px;">${val}</td>`;
//           }).join("");
//         tbody.appendChild(tr);
//       });

//       container.appendChild(table);

//     } catch (err) {
//       console.error(`❌ Error loading ${file.name}:`, err);
//       if (file.required) {
//         container.innerHTML += `<p style="color:red">${file.label}: error loading file</p>`;
//       }
//     }
//   }
// }


async function loadCAAdditionFile() {
  const files = [
    { name: "ca_add_within_12m.csv", label: "CA Addition (Within 12 Months)", required: true },
    { name: "ca_add_before_12m.csv", label: "CA Addition (Before 12 Months)", required: true }
  ];

  const container = document.getElementById("caAddReview");
  container.innerHTML = "";               // clear previous UI

  // -----------------------------------------------------------------
  // Helper – create a scrollable Tabulator table for ONE category
  // -----------------------------------------------------------------
  const createCategoryTable = (sectionLabel, category, headers, dataRows) => {
    // ---- wrapper for this category ----
    const catDiv = document.createElement("div");
    catDiv.style.marginTop = "30px";

    const catHead = document.createElement("h3");
    catHead.textContent = `${sectionLabel} – ${category}`;
    catHead.style.margin = "0 0 8px 0";
    catDiv.appendChild(catHead);

    const tableDiv = document.createElement("div");
    tableDiv.id = `tbl-${sectionLabel.replace(/\s+/g, "_")}-${category.replace(/\s+/g, "_")}`;
    tableDiv.style.height = "340px";               // scrollable height
    tableDiv.style.border = "1px solid #ddd";
    catDiv.appendChild(tableDiv);
    container.appendChild(catDiv);

    // ---- column definition (Select + original columns) ----
    const columns = [
      {
        title: "Select",
        field: "select",
        hozAlign: "center",
        formatter: "tickCross",
        width: 80,
        headerSort: false,
        cellClick: (e, cell) => cell.setValue(!cell.getValue())
      }
    ];
    headers.forEach(h => columns.push({ title: h, field: h, headerTooltip: h }));

    // ---- convert raw rows → objects (skip pure-header rows) ----
    const data = dataRows
      .filter(r => r.slice(1).some(c => c != null && c !== ""))   // keep only rows that have data after col-0
      .map((r, idx) => {
        const obj = { select: false };
        headers.forEach((h, i) => (obj[h] = r[i] == null ? "" : r[i]));
        obj._origIdx = idx;               // needed for glCAAdditionSelection()
        return obj;
      });

    // ---- initialise Tabulator ----
    new Tabulator(tableDiv, {
      data,
      columns,
      layout: "fitColumns",
      height: "100%",
      pagination: false,
      tooltipGenerationMode: "hover",
      headerFilterPlaceholder: "filter…"
    });
  };

  // -----------------------------------------------------------------
  // Load each CSV file
  // -----------------------------------------------------------------
  for (const file of files) {
    try {
      const res = await fetch(`/case_uploaded_data/${currentClientId}/${currentYear}/${file.name}`);
      if (!res.ok) {
        if (file.required) container.innerHTML += `<p style="color:red">${file.label}: file not found</p>`;
        continue;
      }

      const workbook = XLSX.read(await res.blob().then(b => b.arrayBuffer()), { type: "array" });
      const sheet = workbook.Sheets[workbook.SheetNames[0]];
      const rows = XLSX.utils.sheet_to_json(sheet, { header: 1 });

      if (!rows.length) {
        container.innerHTML += `<p>${file.label}: No data</p>`;
        continue;
      }

      // ---- Section heading (Within / Before) ----
      const sect = document.createElement("h2");
      sect.textContent = file.label;
      sect.style.cssText = "margin:30px 0 10px; font-size:18px; font-weight:600;";
      container.appendChild(sect);

      const headers = rows[0];
      const dataRows = rows.slice(1);

      // ---- Group by CATEGORY (col 0) ----
      const groups = {};                     // { "Building and Improvement": [row,…] , … }
      dataRows.forEach((row, idx) => {
        const cat = (row[0] || "").toString().trim();
        if (!cat) return;                  // safety
        if (!groups[cat]) groups[cat] = [];
        groups[cat].push(row);
      });

      // ---- Render a Tabulator table for every non-empty category ----
      Object.keys(groups).forEach(cat => {
        if (groups[cat].length === 0) return;
        createCategoryTable(file.label, cat, headers, groups[cat]);
      });

    } catch (e) {
      console.error(`Error loading ${file.name}:`, e);
      if (file.required) container.innerHTML += `<p style="color:red">${file.label}: error loading file</p>`;
    }
  }
}

async function saveCAAdditionSelections() {
  const resultDiv = document.getElementById("caAddMatchResults");
  const selections = [];

  resultDiv.querySelectorAll("select").forEach(sel => {
    const division = sel.getAttribute("name").replace("match_", "");
    const selectedOption = sel.options[sel.selectedIndex];

    if (selectedOption && selectedOption.value) {
      try {
        const glObj = JSON.parse(selectedOption.value); // ✅ convert string → object
        selections.push({
          division: division,
          ...glObj
        });
      } catch (e) {
        console.warn("Invalid selection for", division, selectedOption.value);
      }
    }
  });

  if (selections.length === 0) {
    alert("⚠️ No entries were selected!");
    return;
  }

  ("Selections being sent:", selections);

  try {
    const res = await fetch(`/ca_addition_save/${currentClientId}/${currentYear}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ selections })
    });

    const data = await res.json();
    if (data.success) {
      alert(`✅ Saved ${data.count} entries into final_ca_addition.csv`);
    } else {
      alert("❌ Error: " + (data.error || "Unknown error"));
    }
  } catch (err) {
    console.error("Error saving selections:", err);
  }
}



// async function glCAAdditionSelection() {
//   const container = document.getElementById("caAddReview");
//   const divisions = container.querySelectorAll("h3");
 
//   let results = [];
//   let jsonOutput = [];
 
//   divisions.forEach(div => {
//     const divisionName = div.textContent.trim();
//     const parentSection = getParentSection(div);   // ✅ find nearest H2 (Addition or Deletion)
 
//     const table = div.nextElementSibling;
//     if (!table) return;
 
//     const rows = table.querySelectorAll("tbody tr");
//     const headerCells = table.querySelectorAll("thead tr th");
//     let colIndexMap = {};
//     headerCells.forEach((th, idx) => {
//       colIndexMap[th.textContent.trim()] = idx;
//     });
 
//     let totalCost = 0;
//     let hasSelection = false;
 
//     rows.forEach(r => {
//       const checkbox = r.querySelector("input[type=checkbox]");
//       if (checkbox && checkbox.checked) {
//         hasSelection = true;
//         const cells = r.querySelectorAll("td");
//         const depCalcIndex = colIndexMap["DEP CALCULATION AS PER AUDITOR"];
//         if (depCalcIndex !== undefined) {
//           const cost = parseFloat(cells[depCalcIndex].textContent.replace(/,/g, "")) || 0;
//           totalCost += cost;
//         }
//       }
//     });
 
//     if (hasSelection) {
//       // 🔹 Detect type (Addition/Deletion) + period (Within/Before)
//       const category = parentSection.includes("Deletion") ? "Deletion" : "Addition";
//       const period = parentSection.includes("Within") ? "Within 12 Months" : "Before 12 Months";
 
//       const section = (category === "Addition" && period === "Within 12 Months")
//         ? "Capital assets, being depreciated"
//         : (category === "Addition" && period === "Before 12 Months")
//           ? "Less: accumulated depreciation"
//           : (category === "Deletion" && period === "Within 12 Months")
//             ? "Capital assets, being depreciated"
//             : "Less: accumulated depreciation";
 
//       results.push({ division: divisionName, total: totalCost, category, period });
//       jsonOutput.push({ division: divisionName, total: totalCost, section, category, period });
//     }
//   });
//   ("Computed totals:", results);
//   ("JSON Output:", jsonOutput);
// //  try {
// //     const res = await fetch(`/ca_addition_match/${currentClientId}/${currentYear}`, {
// //       method: "POST",
// //       headers: { "Content-Type": "application/json" },
// //       body: JSON.stringify({ divisions: jsonOutput })
// //     });
// //     const data = await res.json();

// //     if (!data.results) {
// //       console.error("Backend error:", data);
// //       resultDiv.innerHTML = `<div style="color:red">Error: ${data.error || "Unknown server error"}</div>`;
// //       return;
// //     }
// //     const resultDiv = document.getElementById("caAddMatchResults");
// //     resultDiv.innerHTML = "";

// //     data.results.forEach(r => {
// //       let divBlock = document.createElement("div");
// //       divBlock.style.marginBottom = "15px";

// //       // if (r.matches && r.matches.length > 1) {
// //       //   divBlock.innerHTML = `<b>${r.division}</b>: Multiple matches for total ${r.total}<br>` +
// //       //     r.matches.map(m => `<label><input type="radio" name="match_${r.division}" value="${m}"> ${m}</label>`).join("<br>");
// //       // } else if (r.matches && r.matches.length === 1) {
// //       //   divBlock.innerHTML = `<b>${r.division}</b>: Matched ${r.matches[0]}`;
// //       // } else {
// //       //   divBlock.innerHTML = `<b>${r.division}</b>: No match found for total ${r.total}`;
// //       // }
// //       if (r.matches && r.matches.length > 0) {
// //   // Build dropdown options
// //   // let options = r.matches.map(m =>
// //   //   `<option value="${m.GL_CODE}">
// //   //      ${m.GL_CODE || ''} | ${m.ACCOUNT_DESCRIPTION || ''} | ${m.AMOUNTS}
// //   //    </option>`
// //   // ).join("");
// //   let options = r.matches.map(m =>
// //   `<option value='${JSON.stringify(m)}'>
// //      ${m.GL_CODE} | ${m.ACCOUNT_DESCRIPTION} | ${m.AMOUNTS}
// //    </option>`
// // ).join("");

// //   divBlock.innerHTML = `
// //     <b>${r.division}</b>:<br>
// //     <select name="match_${r.division}" style="margin-top:5px; padding:4px; width:100%">
// //       ${options}
// //     </select>
// //   `;
// // } else {
// //   divBlock.innerHTML = `<b>${r.division}</b>: No match found for total ${r.total}`;
// // }
// //       resultDiv.appendChild(divBlock);
// //     });

// //   } catch (err) {
// //     console.error("Error sending CA Addition totals:", err);
// //   }

// try {
//   const res = await fetch(`/ca_addition_match/${currentClientId}/${currentYear}`, {
//     method: "POST",
//     headers: { "Content-Type": "application/json" },
//     body: JSON.stringify({ divisions: jsonOutput })
//   });

//   const data = await res.json();

//   const resultDiv = document.getElementById("caAddMatchResults");
//   resultDiv.innerHTML = ""; // clear old results

//   if (!data.results) {
//     console.error("Backend error:", data);
//     resultDiv.innerHTML = `<div style="color:red">Error: ${data.error || "Unknown server error"}</div>`;
//     return;
//   }

//   data.results.forEach(r => {
//     let divBlock = document.createElement("div");
//     divBlock.style.marginBottom = "15px";

//     // 🔹 Build a label like "CA Addition (Within 12 Months)"
//     let sectionLabel = `CA ${r.category} (${r.period})`;

//     if (r.matches && r.matches.length > 0) {
//       let options = r.matches.map(m =>
//         `<option value='${JSON.stringify(m)}'>
//            ${m.GL_CODE || ''} | ${m.ACCOUNT_DESCRIPTION || ''} | ${m.AMOUNTS}
//          </option>`
//       ).join("");

//       divBlock.innerHTML = `
//         <b>${sectionLabel}</b><br>
//         <i>${r.division} (Total: ${r.total})</i><br>
//         <select name="match_${r.division}" style="margin-top:5px; padding:4px; width:100%">
//           <option value="">-- Select Matching GL Entry --</option>
//           ${options}
//         </select>
//       `;
//     } else {
//       divBlock.innerHTML = `
//         <b>${sectionLabel}</b><br>
//         <i>${r.division}</i>: <span style="color:red">No match found for total ${r.total}</span>
//       `;
//     }

//     resultDiv.appendChild(divBlock);
//   });

// } catch (err) {
//   console.error("Error sending CA Addition totals:", err);
//   const resultDiv = document.getElementById("caAddMatchResults");
//   resultDiv.innerHTML = `<div style="color:red">Error: ${err.message}</div>`;
// }



// }


async function glCAAdditionSelection() {
  const container = document.getElementById("caAddReview");
  const divisions = container.querySelectorAll("h3");
  const results = [];
  const jsonOutput = [];

  divisions.forEach(div => {
    const divisionName = div.textContent.trim();
    const parentSection = div.closest("div.step-form").querySelector("h2").textContent;
    const table = div.nextElementSibling;
    if (!table) return;

    const rows = table.querySelectorAll("tbody tr");
    const headerCells = table.querySelectorAll("thead tr th");
    const colIndexMap = {};
    headerCells.forEach((th, idx) => (colIndexMap[th.textContent.trim()] = idx));

    let totalCost = 0;
    let hasSelection = false;

    rows.forEach(r => {
      const checkbox = r.querySelector("input[type=checkbox]");
      if (checkbox && checkbox.checked) {
        hasSelection = true;
        const cells = r.querySelectorAll("td");
        const depCalcIndex = colIndexMap["DEP CALCULATION AS PER AUDITOR"];
        if (depCalcIndex !== undefined) {
          const cost = parseFloat(cells[depCalcIndex].textContent.replace(/,/g, "")) || 0;
          totalCost += cost;
        }
      }
    });

    if (hasSelection) {
      const category = parentSection.includes("Deletion") ? "Deletion" : "Addition";
      const period = parentSection.includes("Within") ? "Within 12 Months" : "Before 12 Months";
      const section = (category === "Addition" && period === "Within 12 Months")
        ? "Capital assets, being depreciated"
        : "Less: accumulated depreciation";
      results.push({ division: divisionName, total: totalCost, category, period });
      jsonOutput.push({ division: divisionName, total: totalCost, section, category, period });
    }
  });

  console.log("JSON Output:", jsonOutput);

  const resultDiv = document.getElementById("caAddMatchResults");
  resultDiv.innerHTML = "<h3>Matching GL Entries</h3>";

  try {
    const res = await fetch(`/ca_addition_match/${currentClientId}/${currentYear}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ divisions: jsonOutput }),
    });

    const data = await res.json();
    if (!data.results) {
      resultDiv.innerHTML = `<div style="color:red">Error: ${data.error || "No results"}</div>`;
      return;
    }

    data.results.forEach(r => {
      const divBlock = document.createElement("div");
      divBlock.style.marginBottom = "15px";
      const sectionLabel = `CA ${r.category} (${r.period})`;

      if (r.matches && r.matches.length > 0) {
        const rowsHtml = r.matches
          .map(m => `<li>${m.GL_CODE} — ${m.ACCOUNT_DESCRIPTION} — ${m.AMOUNTS}</li>`)
          .join("");
        divBlock.innerHTML = `
          <b>${sectionLabel}</b><br>
          <i>${r.division} (Total: ${r.total})</i><br>
          <ul style="margin-top:4px;">${rowsHtml}</ul>
        `;
      } else {
        divBlock.innerHTML = `
          <b>${sectionLabel}</b><br>
          <i>${r.division}</i>: <span style="color:red">No match found for total ${r.total}</span>
        `;
      }
      resultDiv.appendChild(divBlock);
    });
  } catch (err) {
    console.error("Error sending CA Addition totals:", err);
    document.getElementById("caAddMatchResults").innerHTML = `<div style="color:red">${err.message}</div>`;
  }
}



