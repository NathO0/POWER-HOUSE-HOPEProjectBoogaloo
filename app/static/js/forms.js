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
    const first = focusTarget || modal.querySelector("input:not([disabled]):not([type=hidden]), select");
    // The dialog fades in from visibility: hidden, and a hidden element ignores focus(),
    // so wait until the browser has drawn it as visible.
    if (first) requestAnimationFrame(() => requestAnimationFrame(() => first.focus()));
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

  // Delete and Restore through one confirm dialog (partials/_confirm_dialog.html).
  // Buttons carry data-delete or data-restore with the record's key, and data-name.
  // A key of two parts is written with a slash ("DM0007/2026-07-01"), which becomes
  // two parts of the address. data-label, when present, is how the dialog names the record.
  // options: modal, noun ("Customer"), api ("/api/customers/"), noteKey ("customerNote"), and
  // afterChange(deleting), which runs after a successful change instead of reloading the page
  function wireDeleteRestore({ modal, noun, api, noteKey, afterChange }) {
    if (!modal) return;
    const title = modal.querySelector("[data-confirm-title]");
    const text = modal.querySelector("[data-confirm-text]");
    const confirmButton = modal.querySelector("[data-confirm-button]");
    const cancelButton = modal.querySelector(".confirm-actions [data-close]");
    const note = modal.querySelector(".note");
    const canRestore = modal.dataset.canRestore === "yes";
    const lower = noun.toLowerCase();
    let pending = null; // { deleting: true or false, key }

    function askToConfirm(deleting, key, name, givenLabel) {
      const label = givenLabel || key + (name ? " (" + name + ")" : "");
      pending = { deleting, key, noteName: givenLabel || key };
      if (deleting) {
        title.textContent = "Delete " + lower + "?";
        text.textContent =
          noun + " " + label + " will be removed from the active list. " +
          (canRestore ? "It stays on the Inactive tab, where you can restore it." : "Only an admin can restore it.");
        confirmButton.textContent = "Delete";
        confirmButton.className = "btn btn-danger";
      } else {
        title.textContent = "Restore " + lower + "?";
        text.textContent = noun + " " + label + " will be active again.";
        confirmButton.textContent = "Restore";
        confirmButton.className = "btn btn-solid";
      }
      note.hidden = true;
      note.textContent = "";
      confirmButton.hidden = false;
      confirmButton.disabled = false;
      openModal(modal, cancelButton); // the safe choice has the focus
    }

    document.querySelectorAll("[data-delete]").forEach((button) => {
      button.addEventListener("click", () => askToConfirm(true, button.dataset.delete, button.dataset.name, button.dataset.label));
    });
    document.querySelectorAll("[data-restore]").forEach((button) => {
      button.addEventListener("click", () => askToConfirm(false, button.dataset.restore, button.dataset.name, button.dataset.label));
    });

    confirmButton.addEventListener("click", async () => {
      if (!pending) return;
      const { deleting, key, noteName } = pending;
      confirmButton.disabled = true;
      try {
        const path = key.split("/").map(encodeURIComponent).join("/");
        const url = api + path + (deleting ? "" : "/restore");
        const result = await callApi(url, deleting ? "DELETE" : "POST");
        if (result.ok) {
          leaveNote(noteKey, noun + " " + noteName + (deleting ? " deleted." : " restored."));
          if (afterChange) afterChange(deleting);
          else window.location.reload();
          return;
        }
        // A refused delete says why, for example "3 active sale(s) still exist for this customer."
        note.textContent = [result.error || "Something went wrong.", result.detail].filter(Boolean).join(" ");
        note.hidden = false;
        if (result.detail) {
          confirmButton.hidden = true; // trying again cannot work until the related records are deleted
          cancelButton.focus();
        }
      } catch (err) {
        note.textContent = "Could not reach the server. Please try again.";
        note.hidden = false;
      } finally {
        confirmButton.disabled = false;
      }
    });
  }

  return { callApi, openModal, clearErrors, showErrors, submitForm, leaveNote, showLeftNote, wireDeleteRestore };
})();
