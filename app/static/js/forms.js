// Shared by the list screens that add and edit records (customers.js, products.js).
// Load this file first. All text from the server goes in with textContent, never as HTML.
window.HopeForms = (function () {
  // Calls a JSON API. A 401 means the session ended, so it goes back to the sign-in box.
  async function callApi(url, method, data) {
    const options = { method, headers: { "Content-Type": "application/json" } };
    if (data !== undefined) options.body = JSON.stringify(data);
    const response = await fetch(url, options);
    if (response.status === 401) {
      window.location.href = "/?signin=1";
      return { ok: false, error: "Please sign in." };
    }
    return response.json();
  }

  function openModal(modal, focusTarget) {
    modal.classList.add("open");
    document.body.style.overflow = "hidden";
    const first = focusTarget || modal.querySelector("input:not([disabled]), select");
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

  // Each field's message goes under its box. Anything else goes in the form's note.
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

  // A note that survives the page reload after a save, shown once in the list's note box
  function leaveNote(key, text) {
    sessionStorage.setItem(key, text);
  }

  function showLeftNote(key, element) {
    const text = sessionStorage.getItem(key);
    if (text && element) {
      element.textContent = text;
      element.hidden = false;
    }
    sessionStorage.removeItem(key);
  }

  return { callApi, openModal, clearErrors, showErrors, submitForm, leaveNote, showLeftNote };
})();
