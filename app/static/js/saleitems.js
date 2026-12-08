(function () {
  // callApi, openModal, submitForm, the notes and the confirm dialog live in forms.js
  const { callApi, openModal, clearErrors, submitForm, leaveNote, wireDeleteRestore } = window.HopeForms;
  const page = document.querySelector("[data-sale]");
  const transno = page.dataset.sale;
  const api = "/api/sales/" + encodeURIComponent(transno) + "/items";
  const listNote = document.getElementById("listNote");
  const wholeUnits = JSON.parse(document.getElementById("wholeUnits").textContent);

  // All text from the server goes in with textContent, never as HTML. The note a save
  // leaves is shown by sale.js, which every sale page loads.

  function money(cents) {
    return (cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  // The amount the server will work out: quantity x unit price, rounded to the cent.
  // Done in hundredths, so no floating-point error creeps in. Nothing is shown for a
  // quantity the server would refuse (not a number, 0 or less, more than 2 decimals,
  // or a fraction of a product counted per piece).
  function amountCents(quantity, price, unit) {
    const text = quantity.replace(/,/g, "").trim();
    if (!/^\d+(\.\d{1,2})?$/.test(text)) return null;
    const q = Math.round(parseFloat(text) * 100);
    const p = Math.round(parseFloat(price) * 100);
    if (!Number.isFinite(p) || q <= 0 || (wholeUnits.includes(unit) && q % 100 !== 0)) return null;
    return Math.round((q * p) / 100);
  }

  // Shows the unit price, what the quantity is counted in, and the amount
  function showPrice(form, price, unit) {
    form.querySelector("[data-price-out]").textContent = price ? money(Math.round(parseFloat(price) * 100)) + " per " + unit : "—";
    form.querySelector("[data-unit-help]").textContent = unit
      ? wholeUnits.includes(unit) ? "Counted per " + unit + ": a whole number." : "In " + unit + ", up to 2 decimals."
      : "";
    const cents = price ? amountCents(form.elements.quantity.value, price, unit) : null;
    form.querySelector("[data-amount-out]").textContent = cents === null ? "—" : money(cents);
  }

  // ---- Add Item ----
  const addModal = document.getElementById("addItemModal");
  const addButton = document.getElementById("addItemButton");
  if (addModal && addButton) {
    const form = addModal.querySelector("form");
    const product = form.elements.prodcode;
    const refresh = () => {
      const option = product.selectedOptions[0];
      showPrice(form, option && option.dataset.price, option && option.dataset.unit);
    };
    addButton.addEventListener("click", () => {
      form.reset();
      clearErrors(form);
      refresh();
      openModal(addModal, product);
    });
    product.addEventListener("change", refresh);
    form.elements.quantity.addEventListener("input", refresh);
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      submitForm(
        form,
        (data) => callApi(api, "POST", { prodcode: data.prodcode, quantity: data.quantity }),
        (result) => {
          leaveNote("itemNote", "Item " + result.item.prodcode + " added to " + transno + ".");
          window.location.reload();
        }
      );
    });
  }

  // ---- Edit Item: the quantity only ----
  const editModal = document.getElementById("editItemModal");
  if (editModal) {
    const form = editModal.querySelector("form");
    let editing = null; // { prodcode, price, unit }
    const refresh = () => editing && showPrice(form, editing.price, editing.unit);

    document.querySelectorAll("[data-edit]").forEach((button) => {
      button.addEventListener("click", async () => {
        try {
          // Load the current values, in case someone else changed them
          const result = await callApi(api + "/" + encodeURIComponent(button.dataset.edit), "GET");
          if (!result.ok) {
            listNote.textContent = result.error || "Could not load the item.";
            listNote.hidden = false;
            return;
          }
          const item = result.item;
          editing = { prodcode: item.prodcode, price: item.unitprice, unit: item.unit };
          form.reset();
          clearErrors(form);
          document.getElementById("editItemProduct").value = item.prodcode + " · " + (item.description || "");
          form.elements.quantity.value = wholeUnits.includes(item.unit) ? String(parseInt(item.quantity, 10)) : item.quantity;
          refresh();
          openModal(editModal, form.elements.quantity);
        } catch (err) {
          listNote.textContent = "Could not reach the server. Please try again.";
          listNote.hidden = false;
        }
      });
    });
    form.elements.quantity.addEventListener("input", refresh);
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      submitForm(
        form,
        (data) => callApi(api + "/" + encodeURIComponent(editing.prodcode), "PATCH", { quantity: data.quantity }),
        () => {
          leaveNote("itemNote", "Item " + editing.prodcode + " of " + transno + " saved.");
          window.location.reload();
        }
      );
    });
  }

  // ---- Delete and Restore: one confirm dialog for both (forms.js) ----
  wireDeleteRestore({
    modal: document.getElementById("confirmItemModal"),
    scope: document.querySelector("[data-items-section]"), // the payments have Delete buttons too
    noun: "Item",
    api: api + "/",
    noteKey: "itemNote",
    // A sale has no Inactive tab: Admins see its deleted items in the same table
    deleteText: (label, canRestore) =>
      "Item " + label + " will be removed from sale " + transno + ", and the sale's total will no longer count it. " +
      (canRestore ? "It stays in the items table as Inactive, where you can restore it." : "Only an admin can restore it."),
  });
})();
