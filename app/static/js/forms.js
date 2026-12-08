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
  // options: modal, noun ("Customer"), api ("/api/customers/"), noteKey ("customerNote"),
  // afterChange(deleting), which runs after a successful change instead of reloading the page, and
  // deleteText(label, canRestore) and restoreText(label), the dialog's words when the usual ones
  // do not fit, and scope, the part of the page whose buttons it wires (default: the whole page)
  function wireDeleteRestore({ modal, noun, api, noteKey, afterChange, deleteText, restoreText, scope }) {
    if (!modal) return;
    const title = modal.querySelector("[data-confirm-title]");
    const text = modal.querySelector("[data-confirm-text]");
    const confirmButton = modal.querySelector("[data-confirm-button]");
    const cancelButton = modal.querySelector(".confirm-actions [data-close]");
    const note = modal.querySelector(".note");
    const hint = modal.querySelector("[data-delete-hint]"); // an extra line shown only when deleting
    const dialog = modal.querySelector("[role=alertdialog]");
    const canRestore = modal.dataset.canRestore === "yes";
    const lower = noun.toLowerCase();
    let pending = null; // { deleting: true or false, key }

    function askToConfirm(deleting, key, name, givenLabel) {
      const label = givenLabel || key + (name ? " (" + name + ")" : "");
      pending = { deleting, key, noteName: givenLabel || key };
      if (deleting) {
        title.textContent = "Delete " + lower + "?";
        text.textContent = deleteText
          ? deleteText(label, canRestore)
          : noun + " " + label + " will be removed from the active list. " +
            (canRestore ? "It stays on the Inactive tab, where you can restore it." : "Only an admin can restore it.");
        confirmButton.textContent = "Delete";
        confirmButton.className = "btn btn-danger";
      } else {
        title.textContent = "Restore " + lower + "?";
        text.textContent = restoreText ? restoreText(label) : noun + " " + label + " will be active again.";
        confirmButton.textContent = "Restore";
        confirmButton.className = "btn btn-solid";
      }
      if (hint) {
        hint.hidden = !deleting;
        dialog.setAttribute("aria-describedby", text.id + (deleting ? " " + hint.id : ""));
      }
      note.hidden = true;
      note.textContent = "";
      confirmButton.hidden = false;
      confirmButton.disabled = false;
      openModal(modal, cancelButton); // the safe choice has the focus
    }

    const root = scope || document;
    root.querySelectorAll("[data-delete]").forEach((button) => {
      button.addEventListener("click", () => askToConfirm(true, button.dataset.delete, button.dataset.name, button.dataset.label));
    });
    root.querySelectorAll("[data-restore]").forEach((button) => {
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

  // Add and Edit through two dialogs, for screens whose record has a one-part key.
  // options:
  //   addModal, addButton, editModal    any of them may be missing (no right, no button)
  //   api ("/api/departments")          POST here to add; GET and PATCH api + "/" + key to edit
  //   noun ("Department"), noteKey      for the note shown after the page reloads
  //   recordName ("department")         the record's name in the JSON answer
  //   keyField ("deptcode")             the record's key in the JSON answer
  //   fill(form, record)                puts a loaded record into the Edit form
  //   editBody(data)                    what Edit sends, built from the form's values
  //   afterAdd(record)                  the address to open after Add (default: reload)
  // Edit buttons carry data-edit with the record's key.
  function wireAddEdit({ addModal, addButton, editModal, api, noun, noteKey, recordName, keyField, fill, editBody, afterAdd }) {
    const listNote = document.getElementById("listNote");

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
          (data) => callApi(api, "POST", data),
          (result) => {
            const record = result[recordName];
            leaveNote(noteKey, noun + " " + record[keyField] + " added.");
            if (afterAdd) window.location.href = afterAdd(record);
            else window.location.reload();
          }
        );
      });
    }

    if (editModal) {
      const editForm = editModal.querySelector("form");
      let editing = null; // the key of the record being edited

      document.querySelectorAll("[data-edit]").forEach((button) => {
        button.addEventListener("click", async () => {
          const key = button.dataset.edit;
          try {
            // Load the current values, in case someone else changed them
            const result = await callApi(api + "/" + encodeURIComponent(key), "GET");
            if (!result.ok) {
              listNote.textContent = result.error || "Could not load the " + noun.toLowerCase() + ".";
              listNote.hidden = false;
              return;
            }
            editing = result[recordName][keyField];
            editForm.reset();
            clearErrors(editForm);
            fill(editForm, result[recordName]);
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
          (data) => callApi(api + "/" + encodeURIComponent(editing), "PATCH", editBody(data)),
          () => {
            leaveNote(noteKey, noun + " " + editing + " saved.");
            window.location.reload();
          }
        );
      });
    }
  }

  return { callApi, openModal, clearErrors, showErrors, submitForm, leaveNote, showLeftNote, wireDeleteRestore, wireAddEdit };
})();
