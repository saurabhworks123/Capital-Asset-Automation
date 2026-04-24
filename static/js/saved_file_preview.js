
      async function loadExistingPreview(stepName, containerId) {
  try {
    const res = await fetch(`/preview/${stepName}/${currentClientId}/${currentYear}`);
    if (!res.ok) {
      document.getElementById(containerId).innerHTML = "<p style='color:red'>File not found</p>";
      return;
    }

    const { columns, data } = await res.json();

    // Build table
    let html = "<table class='preview-table'><thead><tr>";
    columns.forEach(col => {
      html += `<th>${col}</th>`;
    });
    html += "</tr></thead><tbody>";

    data.forEach(row => {
      html += "<tr>";
      columns.forEach(col => {
        html += `<td>${row[col] ?? ""}</td>`;
      });
      html += "</tr>";
    });

    html += "</tbody></table>";

    document.getElementById(containerId).innerHTML = html;
  } catch (err) {
    console.error(`Failed to load existing ${stepName}:`, err);
    document.getElementById(containerId).innerHTML = `<p style='color:red'>Error loading ${stepName} preview</p>`;
  }
}
