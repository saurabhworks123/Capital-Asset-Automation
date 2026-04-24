// static/js/clientModal.js
function openClientModal() {
    document.getElementById("client-modal").style.display = "flex";
  }
  function closeModal(id) {
    document.getElementById(id).style.display = "none";
  }
  async function addClient() {
    const name = document.getElementById("client-name").value.trim();
    const tenant = document.getElementById("tenant-name").value.trim();
    if (!name) { alert("Client name is required"); return; }
    const date = new Date().toISOString().split("T")[0];
    const id = `${name.toLowerCase().replace(/[^a-z0-9]+/g, "_")}_${date.replace(/-/g, "")}`;
    const card = { id, name, date, tenant };
    const ok = await apiAddCard(card);
    if (ok) {
      await refreshClientsFromServer();
      closeModal("client-modal");
      openClientYears(id);
      openYearModal(id);
    } else {
      alert("Failed to add client.");
    }
  }
  async function deleteClient(e, clientId) {
    e.stopPropagation();
    if (!confirm("Delete this client?")) return;
    const res = await fetch(`/delete_card/${clientId}`, { method: "DELETE" });
    if (res.ok) {
      await refreshClientsFromServer();
      renderClients();
    } else {
      alert("Failed to delete client");
    }
  }