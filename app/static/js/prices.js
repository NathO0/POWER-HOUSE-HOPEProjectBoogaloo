(function () {
  // callApi, openModal, submitForm, the notes and the confirm dialog live in forms.js
  const { callApi, openModal, clearErrors, submitForm, leaveNote, showLeftNote, wireDeleteRestore } = window.HopeForms;
  const addModal = document.getElementById("addPriceModal");
  const editModal = document.getElementById("editPriceModal");
  const listNote = document.getElementById("listNote");

  // All text from the server goes in with textContent, never as HTML.

  // A note left by the save that reloaded the page
  showLeftNote("priceNote", listNote);

  // A price key is "CODE/YYYY-MM-DD": both parts go into the address
  function pricePath(key) {
    return key.split("/").map(encodeURIComponent).join("/");
  }

  // ---- Add Price ----
  const addButton = document.getElementById("addPriceButton");
  if (addModal && addButton) {
    const addForm = addModal.querySelector("form");
    const defaultDate = addForm.elements.effdate.value; // today in the Philippines, from the server
    addButton.addEventListener("click", () => {
      addForm.reset();
      addForm.elements.effdate.value = defaultDate;
      clearErrors(addForm);
      openModal(addModal);
    });
    addForm.addEventListener("submit", (e) => {
      e.preventDefault();
      submitForm(
        addForm,
        (data) => callApi("/api/prices", "POST", data),
        (result) => {
          const p = result.price;
          leaveNote("priceNote", "Price " + p.unitprice + " added for " + p.prodcode + " from " + p.effdate + ".");
          // Show the product's history, where the new price now is
          window.location.href = "/prices?product=" + encodeURIComponent(p.prodcode);
        }
      );
    });
  }

  // ---- Edit Price ----
  if (editModal) {
    const editForm = editModal.querySelector("form");
    let editing = null; // the key of the price being edited

    document.querySelectorAll("[data-edit]").forEach((button) => {
      button.addEventListener("click", async () => {
        const key = button.dataset.edit;
        try {
          // Load the current values, in case someone else changed them
          const result = await callApi("/api/prices/" + pricePath(key), "GET");
          if (!result.ok) {
            listNote.textContent = result.error || "Could not load the price.";
            listNote.hidden = false;
            return;
          }
          editing = key;
          editForm.reset();
          clearErrors(editForm);
          const p = result.price;
          document.getElementById("editPriceProduct").value = p.prodcode + " · " + (p.description || "");
          editForm.elements.effdate.value = p.effdate;
          editForm.elements.unitprice.value = p.unitprice;
          openModal(editModal, editForm.elements.unitprice);
        } catch (err) {
          listNote.textContent = "Could not reach the server. Please try again.";
          listNote.hidden = false;
        }
      });
    });

    editForm.addEventListener("submit", (e) => {
      e.preventDefault();
      submitForm(
        editForm,
        (data) =>
          callApi("/api/prices/" + pricePath(editing), "PATCH", {
            effdate: data.effdate,
            unitprice: data.unitprice,
          }),
        (result) => {
          const p = result.price;
          leaveNote("priceNote", "Price of " + p.prodcode + " from " + p.effdate + " saved (" + p.unitprice + ").");
          window.location.reload();
        }
      );
    });
  }

  // ---- Delete and Restore: one confirm dialog for both (forms.js) ----
  wireDeleteRestore({
    modal: document.getElementById("confirmPriceModal"),
    noun: "Price",
    api: "/api/prices/",
    noteKey: "priceNote",
  });
})();
