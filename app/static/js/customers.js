(function () {
  const addModal = document.getElementById("addCustomerModal");
  const editModal = document.getElementById("editCustomerModal");
  const listNote = document.getElementById("listNote");

  // All text from the server goes in with textContent, never as HTML.

  // A note left by the save that reloaded the page
  const saved = sessionStorage.getItem("customerNote");
  if (saved && listNote) {
    listNote.textContent = saved;
    listNote.hidden = false;
    sessionStorage.removeItem("customerNote");
  }

  async function callApi(url, method, data) {
    const options = { method, headers: { "Content-Type": "application/json" } };
    if (data !== undefined) options.body = JSON.stringify(data);
    const response = await fetch(url, options);
    if (response.status === 401) {
      window.location.href = "/?signin=1"; // the session ended
      return { ok: false, error: "Please sign in." };
    }
    return response.json();
  }

  function openModal(modal) {
    modal.classList.add("open");
    document.body.style.overflow = "hidden";
    const first = modal.querySelector("input:not([disabled]), select");
    if (first) first.focus();
  }

  function clearErrors(form) {
    form.querySelectorAll("[data-error-for]").forEach((p) => {
      p.hidden = true;
      p.textContent = "";
    });
    const note = form.querySelector(".note");
    note.hidden = true;
    note.textContent = "";
  }

  function showErrors(form, result) {
    let shown = 0;
    Object.entries(result.errors || {}).forEach(([field, message]) => {
      const p = form.querySelector('[data-error-for="' + field + '"]');
      if (p) {
        p.textContent = message;
        p.hidden = false;
        shown += 1;
      }
    });
    if (!shown) {
      const note = form.querySelector(".note");
      note.textContent = result.error || "Something went wrong.";
      note.hidden = false;
    }
  }

  // Sends a form. Errors appear next to the boxes. onSuccess runs when it worked.
  async function submitForm(form, send, onSuccess) {
    clearErrors(form);
    const button = form.querySelector("button[type=submit]");
    button.disabled = true;
    try {
      const result = await send(Object.fromEntries(new FormData(form)));
      if (result.ok) {
        onSuccess(result);
      } else {
        showErrors(form, result);
      }
    } catch (err) {
      const note = form.querySelector(".note");
      note.textContent = "Could not reach the server. Please try again.";
      note.hidden = false;
    } finally {
      button.disabled = false;
    }
  }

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
          sessionStorage.setItem("customerNote", "Customer " + result.customer.custno + " added.");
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
          sessionStorage.setItem("customerNote", "Customer " + editing + " saved.");
          window.location.reload();
        }
      );
    });
  }
})();
