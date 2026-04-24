// async function loadFinalCA() {
//   const files = [
//     { name: "ca_add_within_12m.csv", label: "CA Addition (Within 12 Months)", required: true },
//     { name: "ca_add_before_12m.csv", label: "CA Addition (Before 12 Months)", required: true },
//     { name: "ca_del_within_12m.csv", label: "CA Deletion (Within 12 Months)", required: false },
//     { name: "ca_del_before_12m.csv", label: "CA Deletion (Before 12 Months)", required: false }
//   ];

//   let container = document.getElementById("variancecaAddReview");
//   container.innerHTML = "";

//   for (const file of files) {
//     try {
//       const res = await fetch(`/case_uploaded_data/${currentClientId}/${currentYear}/${file.name}`);

//       if (!res.ok) {
//         if (file.required && (file.name==="ca_add_within_12m.csv" || file.name==="ca_add_before_12m.csv")) {
//           container.innerHTML += `<p style="color:red">${file.label}: file not found</p>`;
//         }
//         // 🚀 skip optional files silently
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

//       // Section heading
//       let sectionHeading = document.createElement("h2");
//       sectionHeading.textContent = file.label;
//       sectionHeading.style.marginTop = "30px";
//       container.appendChild(sectionHeading);

//       const headers = rows[0];
//       const dataRows = rows.slice(1);

//       let currentTable = null;
//       let currentBody = null;

//       dataRows.forEach((row, idx) => {
//         if (!row.some(cell => cell && cell.toString().trim() !== "")) return;

//         if (row[0] && row.slice(1).every(cell => !cell || cell.toString().trim() === "")) {
//           if (currentTable) container.appendChild(currentTable);

//           let heading = document.createElement("h3");
//           heading.textContent = row[0];
//           heading.style.marginTop = "15px";
//           container.appendChild(heading);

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


async function loadFinalCA() {
  const files = [
    { name: "ca_add_within_12m.csv", label: "CA Addition (Within 12 Months)", required: true },
    { name: "ca_add_before_12m.csv", label: "CA Addition (Before 12 Months)", required: true },
    { name: "ca_del_within_12m.csv", label: "CA Deletion (Within 12 Months)", required: false },
    { name: "ca_del_before_12m.csv", label: "CA Deletion (Before 12 Months)", required: false }
  ];

  let container = document.getElementById("variancecaAddReview");
  container.innerHTML = "";

  for (const file of files) {
    try {
      const res = await fetch(`/case_uploaded_data/${currentClientId}/${currentYear}/${file.name}`);

      if (!res.ok) {
        if (file.required && (file.name==="ca_add_within_12m.csv" || file.name==="ca_add_before_12m.csv")) {
          container.innerHTML += `<p style="color:red">${file.label}: file not found</p>`;
        }
        // 🚀 skip optional files silently
        continue;
      }

      const blob = await res.blob();
      const data = await blob.arrayBuffer();
      const workbook = XLSX.read(data, { type: "array" });
      const sheet = workbook.Sheets[workbook.SheetNames[0]];
      const rows = XLSX.utils.sheet_to_json(sheet, { header: 1 });

      if (rows.length === 0) {
        container.innerHTML += `<p>${file.label}: No data found</p>`;
        continue;
      }

      // Section heading
      let sectionHeading = document.createElement("h2");
      sectionHeading.textContent = file.label;
      sectionHeading.style.marginTop = "30px";
      container.appendChild(sectionHeading);

      const headers = rows[0];
      const dataRows = rows.slice(1);

      let currentTable = null;
      let currentBody = null;

      dataRows.forEach((row, idx) => {
        if (!row.some(cell => cell && cell.toString().trim() !== "")) return;

        if (row[0] && row.slice(1).every(cell => !cell || cell.toString().trim() === "")) {
          if (currentTable) container.appendChild(currentTable);

          let heading = document.createElement("h3");
          heading.textContent = row[0];
          heading.style.marginTop = "15px";
          container.appendChild(heading);

          currentTable = document.createElement("table");
          currentTable.style.width = "100%";
          currentTable.style.borderCollapse = "collapse";

          let theadHtml = "<tr><th style='border:1px solid #ddd;padding:6px;'>Select</th>";
          headers.forEach(h => {
            theadHtml += `<th style="border:1px solid #ddd;padding:6px;">${h}</th>`;
          });
          theadHtml += "</tr>";

          currentTable.innerHTML = `<thead>${theadHtml}</thead><tbody></tbody>`;
          currentBody = currentTable.querySelector("tbody");
        } else if (currentBody) {
          let tr = document.createElement("tr");
          tr.innerHTML =
            `<td style="border:1px solid #ddd;padding:6px;text-align:center;">
               <input type="checkbox" data-row="${idx}">
             </td>` +
            headers.map((_, i) => `<td style="border:1px solid #ddd;padding:6px;">${row[i] || ""}</td>`).join("");
          currentBody.appendChild(tr);
        }
      });

      if (currentTable) container.appendChild(currentTable);

    } catch (err) {
      // Only show error for required files
      if (file.required) {
        console.error(`Error loading ${file.name}:`, err);
        container.innerHTML += `<p style="color:red">${file.label}: error loading file</p>`;
      }
    }
  }
}


async function CAAdditionSelection() {
  const container = document.getElementById("variancecaAddReview");
  const divisions = container.querySelectorAll("h3");
 
  let results = [];
  let jsonOutput = [];
 
  divisions.forEach(div => {
    const divisionName = div.textContent.trim();
    const parentSection = getParentSection(div);   // ✅ find nearest H2 (Addition or Deletion)
 
    const table = div.nextElementSibling;
    if (!table) return;
 
    const rows = table.querySelectorAll("tbody tr");
    const headerCells = table.querySelectorAll("thead tr th");
    let colIndexMap = {};
    headerCells.forEach((th, idx) => {
      colIndexMap[th.textContent.trim()] = idx;
    });
 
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
      // 🔹 Detect type (Addition/Deletion) + period (Within/Before)
      const category = parentSection.includes("Deletion") ? "Deletion" : "Addition";
      const period = parentSection.includes("Within") ? "Within 12 Months" : "Before 12 Months";
 
      const section = (category === "Addition" && period === "Within 12 Months")
        ? "Capital assets, being depreciated"
        : (category === "Addition" && period === "Before 12 Months")
          ? "Less: accumulated depreciation"
          : (category === "Deletion" && period === "Within 12 Months")
            ? "Capital assets, being depreciated"
            : "Less: accumulated depreciation";
 
      results.push({ division: divisionName, total: totalCost, category, period });
      jsonOutput.push({ division: divisionName, total: totalCost, section, category, period });
    }
  });
 
  updateVarianceTable(results);
//     setTimeout(() => {
//   renderStepProgress();
//   nextStep();
// }, 2000); // 2000 ms = 2 seconds
// console.log("Executed22");
 
  console.log("CA Addition/Deletion JSON Output:", JSON.stringify(jsonOutput, null, 2));
  // updateVarianceTable(results);
 
  // console.log("CA Addition JSON Output:", JSON.stringify(jsonOutput, null, 2));
  selected_inputs_json = JSON.stringify(jsonOutput);
  saveCAData(selected_inputs_json);

console.log("Executed");


}
