// Quote form: add/remove lines, fill lines from the catalog, filter vehicles by
// customer and preview totals. The server recalculates everything on save.
(function () {
  const form = document.getElementById("quote-form");
  if (!form) return;

  const data = JSON.parse(document.getElementById("quote-form-data").textContent);
  const linesBody = form.querySelector("[data-lines]");
  const template = document.getElementById("empty-line");
  const totalForms = form.querySelector("#id_lines-TOTAL_FORMS");
  const customerSelect = form.querySelector("#id_customer");
  const vehicleSelect = form.querySelector("#id_vehicle");

  const money = new Intl.NumberFormat("es-ES", { style: "currency", currency: "EUR" });
  const round = (value) => Math.round((value + Number.EPSILON) * 100) / 100;
  const toNumber = (input) => parseFloat(String(input.value).replace(",", ".")) || 0;

  // --- Lines -----------------------------------------------------------------

  function addLine() {
    // Django only reads as many forms as TOTAL_FORMS says, so it must go up with each new row.
    const index = Number(totalForms.value);
    const html = template.innerHTML.replace(/__prefix__/g, index);
    linesBody.insertAdjacentHTML("beforeend", html);
    totalForms.value = index + 1;
    updateTotals();
  }

  function removeLine(row) {
    // Rows are not removed from the DOM: Django needs the DELETE checkbox to delete saved lines.
    row.querySelector("input[name$='-DELETE']").checked = true;
    row.classList.add("d-none");
    updateTotals();
  }

  function fillFromCatalog(select) {
    const item = data.catalog[select.value];
    if (!item) return;
    const row = select.closest("[data-line]");
    row.querySelector("input[name$='-description']").value = item.description;
    row.querySelector("input[name$='-unit_price']").value = item.price;
  }

  // --- Customer and vehicle --------------------------------------------------

  function filterVehicles() {
    const customerId = Number(customerSelect.value);
    const selected = vehicleSelect.value;
    const vehicles = data.vehicles.filter((vehicle) => vehicle.customer === customerId);
    vehicleSelect.replaceChildren(new Option(customerId ? "Elige un vehículo" : "Elige antes un cliente", ""));
    for (const vehicle of vehicles) {
      vehicleSelect.add(new Option(vehicle.label, vehicle.id, false, String(vehicle.id) === selected));
    }
    if (vehicles.length === 1) vehicleSelect.value = vehicles[0].id;
  }

  // --- Totals (preview only) -------------------------------------------------

  function updateTotals() {
    let subtotal = 0;
    for (const row of linesBody.querySelectorAll("[data-line]")) {
      const quantity = toNumber(row.querySelector("input[name$='-quantity']"));
      const price = toNumber(row.querySelector("input[name$='-unit_price']"));
      const amount = round(quantity * price);
      row.querySelector("[data-line-amount]").textContent = money.format(amount);
      if (!row.classList.contains("d-none")) subtotal += amount;
    }
    subtotal = round(subtotal);
    const discountPercent = parseFloat(data.discounts[customerSelect.value] || "0");
    const vatPercent = parseFloat(data.vatRate);
    const discount = round((subtotal * discountPercent) / 100);
    const base = round(subtotal - discount);
    const vat = round((base * vatPercent) / 100);

    const set = (name, text) => (form.querySelector(`[data-total="${name}"]`).textContent = text);
    set("subtotal", money.format(subtotal));
    set("discount-percent", discountPercent.toLocaleString("es-ES"));
    set("discount", "−" + money.format(discount));
    set("base", money.format(base));
    set("vat-percent", vatPercent.toLocaleString("es-ES"));
    set("vat", money.format(vat));
    set("total", money.format(base + vat));
  }

  // --- Events ----------------------------------------------------------------

  form.querySelector("[data-add-line]").addEventListener("click", addLine);

  linesBody.addEventListener("click", (event) => {
    const button = event.target.closest("[data-remove-line]");
    if (button) removeLine(button.closest("[data-line]"));
  });

  linesBody.addEventListener("change", (event) => {
    if (event.target.name.endsWith("-catalog_item")) fillFromCatalog(event.target);
    updateTotals();
  });
  linesBody.addEventListener("input", updateTotals);

  customerSelect.addEventListener("change", () => {
    filterVehicles();
    updateTotals();
  });

  filterVehicles();
  updateTotals();
})();
