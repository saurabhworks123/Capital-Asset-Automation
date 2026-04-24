
// // // async function renderStepProgress() {
// // //   const res = await fetch(`/status/${currentClientId}/${currentYear}`);
// // //   const status = res.ok ? await res.json() : {};

// // //   const steps = [
// // //     { id: 1, label: "Step 1" },
// // //     { id: 2, label: "Step 2" },
// // //     { id: 3, label: "Step 3" },
// // //     { id: 4, label: "Step 4" },
// // //     { id: 5, label: "Step 5" },
// // //     { id: 6, label: "Step 6" },
// // //     { id: 7, label: "Step 7" },
// // //     { id: 8, label: "Step 8" },
// // //   ];

// // //   let html = "";
// // //   steps.forEach((s) => {
// // //     let cls = "";
// // //     if (s.id === currentStep) cls = "active";
// // //     if (status[s.id]) cls = "completed";

// // //     // ✅ Make completed steps clickable
// // //     if (status[s.id]) {
// // //       html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
// // //     } else {
// // //       html += `<div class="${cls}">${s.label}</div>`;
// // //     }
// // //   });

// // //   document.getElementById("step-progress").innerHTML = html;

// // //   // keep status globally
// // //   window.stepStatus = status;
// // // }

// // async function renderStepProgress() {
// //   const res = await fetch(`/status/${currentClientId}/${currentYear}`);
// //   const status = res.ok ? await res.json() : {};

// //   const steps = [
// //     { id: 1, label: "Step 1" },
// //     { id: 2, label: "Step 2" },
// //     { id: 3, label: "Step 3" },
// //     { id: 4, label: "Step 4" },
// //     { id: 5, label: "Step 5 (Optional)" },
// //     { id: 6, label: "Step 6" },
// //     { id: 7, label: "Step 7" },
// //     { id: 8, label: "Step 8" },
// //   ];

// //   // find last completed
// //   let maxCompleted = 0;
// //   Object.keys(status).forEach(k => {
// //     if (status[k]) maxCompleted = Math.max(maxCompleted, parseInt(k));
// //   });

// //   let html = "";
// //   steps.forEach(s => {
// //     let cls = "";
// //     if (s.id === currentStep) cls = "active";
// //     if (status[s.id]) cls = "completed";

// //     // ✅ completed steps clickable
// //     if (status[s.id]) {
// //       html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
// //     }
// //     // ✅ after step 4 → make both 5 and 6 clickable
// //     else if ((s.id === 5 || s.id === 6) && status["4"] && !status["6"]) {
// //       html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
// //     }
// //     // ✅ normal next pending step clickable
// //     else if (s.id === maxCompleted + 1) {
// //       html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
// //     }
// //     // locked
// //     else {
// //       html += `<div class="${cls}">${s.label}</div>`;
// //     }
// //   });

// //   document.getElementById("step-progress").innerHTML = html;
// //   window.stepStatus = status;
// //   ("Step status from js:", window.stepStatus);
// // }


// // async function loadExistingPreview(stepName, containerId) {
// //   try {
// //     const res = await fetch(
// //       `/preview/${stepName}/${currentClientId}/${currentYear}`
// //     );
// //     if (!res.ok) {
// //       document.getElementById(containerId).innerHTML =
// //         "<p style='color:red'>File not found</p>";
// //       return;
// //     }

// //     const { columns, data } = await res.json();

// //     // Build table
// //     let html = "<table class='preview-table'><thead><tr>";
// //     columns.forEach((col) => {
// //       html += `<th>${col}</th>`;
// //     });
// //     html += "</tr></thead><tbody>";

// //     data.forEach((row) => {
// //       html += "<tr>";
// //       columns.forEach((col) => {
// //         html += `<td>${row[col] ?? ""}</td>`;
// //       });
// //       html += "</tr>";
// //     });

// //     html += "</tbody></table>";

// //     document.getElementById(containerId).innerHTML = html;
// //   } catch (err) {
// //     console.error(`Failed to load existing ${stepName}:`, err);
// //     document.getElementById(
// //       containerId
// //     ).innerHTML = `<p style='color:red'>Error loading ${stepName} preview</p>`;
// //   }
// // }

// async function renderStepProgress() {
//   const res = await fetch(`/status/${currentClientId}/${currentYear}`);
//   const status = res.ok ? await res.json() : {};

//   // Keep internal IDs (1,2,3,6,7,8) but show compact labels (Step 1..6)
//   const steps = [
//     { id: 1, label: "Step 1" },
//     { id: 2, label: "Step 2" },
//     { id: 3, label: "Step 3" },
//     { id: 4, label: "Step 4" }, // (old 6)
//     { id: 5, label: "Step 5" }, // REQUIRED — not optional
//     { id: 6, label: "Step 6" },
//   ];

//   // Helper: determine the first incomplete step among the kept order.
//   const order = [1, 2, 3, 4, 5, 6];
//   const nextAllowedId = (() => {
//     for (const id of order) {
//       if (!status[id]) return id;
//     }
//     return 6; // all done
//   })();

//   let html = "";
//   steps.forEach((s) => {
//     let cls = "";
//     if (s.id === currentStep) cls = "active";
//     if (status[s.id]) cls = "completed";

//     // Completed steps are clickable (to review)
//     if (status[s.id]) {
//       html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
//     }
//     // Only the single next required step is clickable (prevents skipping).
//     else if (s.id === nextAllowedId) {
//       html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
//     }
//     // Everything else is locked
//     else {
//       html += `<div class="${cls}">${s.label}</div>`;
//     }
//   });

//   document.getElementById("step-progress").innerHTML = html;
//   window.stepStatus = status;
// }


// async function renderStepProgress() {
//   const res = await fetch(`/status/${currentClientId}/${currentYear}`);
//   const status = res.ok ? await res.json() : {};

//   // 🔒 fallback to avoid total lock when status missing
//   const safeStatus = status && typeof status === "object" ? status : {};

//   const steps = [
//     { id: 1, label: "Step 1" },
//     { id: 2, label: "Step 2" },
//     { id: 3, label: "Step 3" },
//     { id: 4, label: "Step 4" }, // required
//     // { id: 5, label: "Step 5" }, // required
//     // { id: 6, label: "Step 6" }
//   ];

//   // determine next incomplete step
//   const order = steps.map(s => s.id);
//   let nextAllowedId = order[order.length - 1];
//   for (const id of order) {
//     if (!safeStatus[id]) {
//       nextAllowedId = id;
//       break;
//     }
//   }

//   // ✅ Always allow Step 1 if no status yet (so new year cards open)
//   if (Object.keys(safeStatus).length === 0) nextAllowedId = 1;

//   let html = "";
//   steps.forEach((s) => {
//     let cls = "";
//     if (s.id === currentStep) cls = "active";
//     if (safeStatus[s.id]) cls = "completed";

//     // completed = clickable for review
//     if (safeStatus[s.id]) {
//       html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
//     }
//     // only next pending = clickable
//     else if (s.id === nextAllowedId) {
//       html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
//     }
//     // everything else locked
//     else {
//       html += `<div class="${cls}">${s.label}</div>`;
//     }
//   });

//   document.getElementById("step-progress").innerHTML = html;
//   window.stepStatus = safeStatus;
// }


// ... in uploadStatus.js ...
async function renderStepProgress() {
  const res = await fetch(`/status/${currentClientId}/${currentYear}`);
  const status = res.ok ? await res.json() : {};

  const safeStatus = status && typeof status === "object" ? status : {};

  const steps = [
    { id: 1, label: "Step 1" },
    { id: 2, label: "Step 2" },
    { id: 3, label: "Step 3" }, // Final required step
  ];

  // determine next incomplete step
  const order = steps.map(s => s.id);
  let nextAllowedId = order[order.length - 1];
  for (const id of order) {
    if (!safeStatus[id]) {
      nextAllowedId = id;
      break;
    }
  }

  // Always allow Step 1 if no status yet 
  if (Object.keys(safeStatus).length === 0) nextAllowedId = 1;

  let html = "";
  steps.forEach((s) => {
    let cls = "";
    if (s.id === currentStep) cls = "active";
    // For Step 3, treat completion of Step 4 status as completion of Step 3 processing
    if (s.id === 3 && safeStatus["4"]) cls = "completed"; 
    else if (s.id !== 3 && safeStatus[s.id]) cls = "completed";


    // completed = clickable for review
    if (cls === "completed") {
      html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
    }
    // only next pending = clickable
    else if (s.id === nextAllowedId) {
      html += `<div class="${cls}" style="cursor:pointer" onclick="gotoStep(${s.id})">${s.label}</div>`;
    }
    // everything else locked
    else {
      html += `<div class="${cls}">${s.label}</div>`;
    }
  });

  document.getElementById("step-progress").innerHTML = html;
  window.stepStatus = safeStatus;
}


