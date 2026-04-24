// static/js/metaPreview.js
async function loadExistingMeta() {
    try {
      const res = await fetch(`/preview/meta/${currentClientId}/${currentYear}`);
      if (res.ok) {
        const data = await res.json();
        if (data.exists) {
          if (data.client_name) document.getElementById("metaClientName").value = data.client_name;
          if (data.fiscal_end_date) document.getElementById("metaFiscalYear").value = data.fiscal_end_date;
          return;
        }
      }
    } catch (err) { console.warn("No meta.json found", err); }
    if (window.currentClientName) document.getElementById("metaClientName").value = window.currentClientName;
  }