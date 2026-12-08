(function () {
  // callApi, openModal, submitForm and the notes live in forms.js, shared with the customer screen
  const { callApi, openModal, clearErrors, submitForm, leaveNote, showLeftNote, wireDeleteRestore } = window.HopeForms;
  const addModal = document.getElementById("addProductModal");
  const editModal = document.getElementById("editProductModal");
  const listNote = document.getElementById("listNote");

  // All text from the server goes in with textContent, never as HTML.

  // A note left by the save that reloaded the page
  showLeftNote("productNote", listNote);

  // ---- Add Product ----
  const addButton = document.getElementById("addProductButton");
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
        (data) => callApi("/api/products", "POST", data),
        (result) => {
          // Show the new product: search for its code
          leaveNote("productNote", "Product " + result.product.prodcode + " added. It has no price until one is added to its price history.");
          window.location.href = "/products?q=" + encodeURIComponent(result.product.prodcode);
        }
      );
    });
  }

  // ---- Edit Product ----
  if (editModal) {
    const editForm = editModal.querySelector("form");
    let editing = null; // the product code being edited

    document.querySelectorAll("[data-edit]").forEach((button) => {
      button.addEventListener("click", async () => {
        const prodcode = button.dataset.edit;
        try {
          // Load the current values, in case someone else changed them
          const result = await callApi("/api/products/" + encodeURIComponent(prodcode), "GET");
          if (!result.ok) {
            listNote.textContent = result.error || "Could not load the product.";
            listNote.hidden = false;
            return;
          }
          editing = result.product.prodcode;
          editForm.reset();
          clearErrors(editForm);
          document.getElementById("editProdcode").value = result.product.prodcode;
          editForm.elements.description.value = result.product.description || "";
          editForm.elements.unit.value = result.product.unit || "";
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
          callApi("/api/products/" + encodeURIComponent(editing), "PATCH", {
            description: data.description,
            unit: data.unit,
          }),
        () => {
          leaveNote("productNote", "Product " + editing + " saved.");
          window.location.reload();
        }
      );
    });
  }

  // ---- Delete and Restore: one confirm dialog for both (forms.js) ----
  // On the product page, a person who cannot see deleted products goes back to the
  // list after a delete, because the page they were on is now hidden from them.
  const productPage = document.querySelector("[data-product-page]");
  wireDeleteRestore({
    modal: document.getElementById("confirmProductModal"),
    noun: "Product",
    api: "/api/products/",
    noteKey: "productNote",
    afterChange: productPage
      ? (deleting) => {
          if (deleting && productPage.dataset.seeDeleted !== "yes") window.location.href = "/products";
          else window.location.reload();
        }
      : undefined,
  });
})();
