// static/js/yearModal.js
function openYearModal(clientId) {
    currentClientId = clientId;
    document.getElementById("year-modal").style.display = "flex";
  }
  async function addYear() {
    const val = document.getElementById("year-value").value;
    if (!val) return;
    const ok = await apiAddYear(currentClientId, val);
    if (ok) {
      await refreshClientsFromServer();
      closeModal("year-modal");
      openClientYears(currentClientId);
    } else {
      alert("Failed to add year.");
    }
  }
  async function deleteYear(e, clientId, year) {
    e.stopPropagation();
    if (!confirm("Delete this year?")) return;
    const res = await fetch(`/delete_year/${clientId}/${year}`, { method: "DELETE" });
    if (res.ok) {
      await refreshClientsFromServer();
      openClientYears(clientId);
    } else {
      alert("Failed to delete year");
    }
  }
  
  /* ----- prevent / \ in year field ----- */
  function enableYearInputRestriction() {
    const yearInput = document.getElementById("year-value");
    if (!yearInput) return;
    yearInput.addEventListener("keydown", e => { if (e.key === "/" || e.key === "\\") e.preventDefault(); });
    yearInput.addEventListener("input", () => { yearInput.value = yearInput.value.replace(/[\\/]/g, ""); });
  }
  const observer = new MutationObserver(() => {
    const yearInput = document.getElementById("year-value");
    if (yearInput) enableYearInputRestriction();
  });
  observer.observe(document.body, { childList: true, subtree: true });

  