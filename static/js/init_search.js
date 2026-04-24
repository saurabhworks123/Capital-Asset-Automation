// static/js/init.js
let clients = [];
let currentClientId = null;
let currentYear = null;
let currentStep = 1;
let currentView = "clients";          // 'clients' | 'clientYears' | 'workflow'
let listingWorkbook = null;
let listingTable = null;              // Tabulator instance


function filterClients() {
  const input = document.getElementById('client-search');
  const filter = input.value.toLowerCase();
  const grid = document.getElementById('client-grid');
  // Change 'client-card' to 'card' to match your renderClients function
  const cards = grid.getElementsByClassName('card'); 

  for (let i = 0; i < cards.length; i++) {
    // Target the h3 tag which contains the client name
    const clientName = cards[i].querySelector('h3')?.innerText || "";
    
    if (clientName.toLowerCase().indexOf(filter) > -1) {
      cards[i].style.display = ""; 
    } else {
      cards[i].style.display = "none"; 
    }
  }
}

/* ---------- API helpers ---------- */
async function apiGetCards() {
  const res = await fetch("/cards");
  const data = await res.json();
  return data && data.cards ? data.cards : [];
}
async function apiAddCard(card) {
  const res = await fetch("/cards", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(card),
  });
  return res.ok;
}
async function apiAddYear(cardId, yearVal) {
  const res = await fetch(`/add_year/${cardId}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ year: yearVal }),
  });
  return res.ok;
}
async function refreshClientsFromServer() {
  clients = await apiGetCards();
}

/* ---------- Top-bar & breadcrumb ---------- */
function setTopbarActions(view) {
  const actions = document.getElementById("topbar-actions");
  if (!actions) return;
  actions.innerHTML = "";
  if (view === "clients") {
    const btn = document.createElement("button");
    btn.textContent = "+ Add Client";
    btn.onclick = openClientModal;
    btn.className = "btn-add-client";
    actions.appendChild(btn);
  } else if (view === "clientYears") {
    const addYearBtn = document.createElement("button");
    addYearBtn.textContent = "+ Add Year";
    addYearBtn.onclick = () => openYearModal(currentClientId);
    addYearBtn.className = "add-year-btn";
    addYearBtn.id = "topbar-add-year-btn";
    actions.appendChild(addYearBtn);
  }
  renderContentHeader(view);
}

// function showClients() {
//   currentView = "clients";
//   currentClientId = null;
//   currentYear = null;

  // const main = document.getElementById("main-content");
  // main.innerHTML = `
  //   <div id="content-header"></div>
  //   <div class="card-grid" id="client-grid"></div>`;
//   renderClients();
//   setTopbarActions(currentView);
//   renderContentHeader(currentView);
// }


function showClients() {
  currentView = "clients";
  currentClientId = null;
  currentYear = null;

  const main = document.getElementById("main-content");
  main.innerHTML = `
    <div id="content-header"></div>
    <div class="card-grid" id="client-grid"></div>`;

  // Change this: Only clear the grid, don't wipe the whole main-content
  const grid = document.getElementById("client-grid");
  const searchArea = document.getElementById("search-area");
  
  if(searchArea) searchArea.style.display = "block"; // Show search on client screen
  grid.innerHTML = ""; 
  
  renderClients();
  setTopbarActions(currentView);
  renderContentHeader(currentView);
}

function contentBreadcrumbHTML(view) {
  const items = [];
  items.push({ text: "Capital Asset Automation", onclick: "showClients()", active: view === "clients" });

  if (view === "clientYears" || view === "workflow") {
    const client = clients.find(c => c.id === currentClientId);
    const clientLabel = client && client.name ? client.name : "Client";
    items.push({ text: clientLabel, onclick: `openClientYears('${currentClientId}')`, active: view === "clientYears" });
    window.currentClientName = client ? client.name : "";
  }

  // ---- YEAR (left-aligned) -------------------------------------------------
  let yearItemHTML = '';
  if (view === "workflow" && currentYear) {
    yearItemHTML = `<span class="breadcrumb-item active">${String(currentYear)}</span>`;
  }

  // ---- Manage Listings Button (right-aligned, full height) -----------------
  let manageListingsBtnHTML = '';
  if (view === "workflow" && currentYear) {
    manageListingsBtnHTML = `
      <button id="manage-listings-btn"
              class="breadcrumb-action-btn"
              title="Manage asset listings for this year"
              onclick="toggleYearListingsDrawer(event)">
        Manage Listings
      </button>`;
  }

  // Render normal items (left side)
  const normalItems = items
    .map(i => `<span class="breadcrumb-item${i.active ? " active" : ""}"${i.onclick ? ` onclick="${i.onclick}"` : ""}>${i.text}</span>`)
    .join("");

  // Combine with year if present
  const leftContent = normalItems + yearItemHTML;

  // Full breadcrumb with flex layout
  return `
    <div class="breadcrumb" style="display: flex; justify-content: space-between; align-items: stretch; width: 100%;">
      <div class="breadcrumb-left" style="display: flex; align-items: center; gap: 0px; flex-wrap: wrap;">
        ${leftContent}
      </div>
      <div class="breadcrumb-right" style="display: flex; align-items: stretch;">
        ${manageListingsBtnHTML}
      </div>
    </div>`;
}

function renderContentHeader(view) {
  const headerHost = document.getElementById("content-header");
  if (headerHost) headerHost.innerHTML = contentBreadcrumbHTML(view);
}

/* ---------- Client list ---------- */
function renderClients() {
  const grid = document.getElementById("client-grid");
  grid.innerHTML = "";
  clients.forEach(c => {
    const div = document.createElement("div");
    div.className = "card";
    const tenantHtml = c.tenant ? `<div style="font-size:12px;color:#1976d2;margin-top:4px;">${c.tenant}</div>` : "";
    div.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h3>${c.name}</h3>
        <button class="delete-btn" onclick="deleteClient(event, '${c.id}')">Delete</button>
      </div>
      ${tenantHtml}
      <div style="font-size:12px;color:#888;margin-top:4px;">${c.date}</div>`;
    div.onclick = e => { if (!e.target.classList.contains("delete-btn")) openClientYears(c.id); };
    grid.appendChild(div);
  });
}

/* ---------- Init ---------- */
(async () => {
  await refreshClientsFromServer();
  currentView = "clients";
  setTopbarActions(currentView);
  document.getElementById("main-content").innerHTML = `<div id="content-header"></div><div class="card-grid" id="client-grid"></div>`;
  renderClients();
  renderContentHeader("clients");
})();

