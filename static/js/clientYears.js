// static/js/clientYears.js
function openClientYears(clientId) {
    currentClientId = clientId;
    currentView = "clientYears";
    setTopbarActions(currentView);
    const client = clients.find(c => c.id === clientId) || { years: [] };
    const years = Array.isArray(client.years) ? client.years : [];
    const container = document.getElementById("main-content");
    container.innerHTML = `
      <div id="content-header"></div>
      <div class="step-form">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <h2>Years for ${client.name || ""}</h2>
          <button id="toggleAddAssetBtn" class="primary-btn">+ Add Asset</button>
        </div>
        <div class="card-grid" id="years-grid" style="margin-top:10px;"></div>
      </div>`;
    const toggleBtn = document.getElementById("toggleAddAssetBtn");
    toggleBtn.onclick = () => toggleListingsUI(clientId);
    const grid = document.getElementById("years-grid");
    grid.innerHTML = "";
    years.forEach(y => {
      const yc = document.createElement("div");
      yc.className = "card";
      yc.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <h3>${y}</h3>
          <button class="delete-btn" onclick="deleteYear(event, '${clientId}', '${y}')">Delete</button>
        </div>`;
      yc.onclick = e => { if (!e.target.classList.contains("delete-btn")) openWorkflow(clientId, y); };
      grid.appendChild(yc);
    });
    renderContentHeader("clientYears");
  }