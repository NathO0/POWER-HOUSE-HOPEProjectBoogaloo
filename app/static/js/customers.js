(function () {
  // callApi, openModal, submitForm and the notes live in forms.js, shared with the product screen
  const { callApi, openModal, clearErrors, submitForm, leaveNote, showLeftNote, wireDeleteRestore } = window.HopeForms;
  const addModal = document.getElementById("addCustomerModal");
  const editModal = document.getElementById("editCustomerModal");
  const listNote = document.getElementById("listNote");

  // All text from the server goes in with textContent, never as HTML.

  // A note left by the save that reloaded the page
  showLeftNote("customerNote", listNote);

  // ---- Add Customer ----
  const addButton = document.getElementById("addCustomerButton");
  if (addModal && addButton) {
    const addForm = addModal.querySelector("form");
    addButton.addEventListener("click", () => {
      addForm.reset();
      clearErrors(addForm);
      openModal(addModal);
    });
    addForm.addEventListener("submit", (e) => {
      e.preventDefault();
      submitForm(
        addForm,
        (data) => callApi("/api/customers", "POST", data),
        (result) => {
          // Show the new customer: search for its number
          leaveNote("customerNote", "Customer " + result.customer.custno + " added.");
          window.location.href = "/customers?q=" + encodeURIComponent(result.customer.custno);
        }
      );
    });
  }

  // ---- Edit Customer ----
  if (editModal) {
    const editForm = editModal.querySelector("form");
    let editing = null; // the customer number being edited

    document.querySelectorAll("[data-edit]").forEach((button) => {
      button.addEventListener("click", async () => {
        const custno = button.dataset.edit;
        try {
          // Load the current values, in case someone else changed them
          const result = await callApi("/api/customers/" + encodeURIComponent(custno), "GET");
          if (!result.ok) {
            listNote.textContent = result.error || "Could not load the customer.";
            listNote.hidden = false;
            return;
          }
          editing = result.customer.custno;
          editForm.reset();
          clearErrors(editForm);
          document.getElementById("editCustno").value = result.customer.custno;
          editForm.elements.custname.value = result.customer.custname || "";
          editForm.elements.address.value = result.customer.address || "";
          editForm.elements.payterm.value = result.customer.payterm || "";
          openModal(editModal);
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
          callApi("/api/customers/" + encodeURIComponent(editing), "PATCH", {
            custname: data.custname,
            address: data.address,
            payterm: data.payterm,
          }),
        () => {
          leaveNote("customerNote", "Customer " + editing + " saved.");
          window.location.reload();
        }
      );
    });
  }

  // ---- Delete and Restore: one confirm dialog for both (forms.js) ----
  wireDeleteRestore({
    modal: document.getElementById("confirmCustomerModal"),
    noun: "Customer",
    api: "/api/customers/",
    noteKey: "customerNote",
  });
})();
