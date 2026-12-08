(function () {
  // callApi, openModal, submitForm and the notes live in forms.js
  const { callApi, openModal, clearErrors, submitForm, leaveNote, showLeftNote, wireDeleteRestore } = window.HopeForms;

  // ---- Delete and Restore (S4-DEV-07): one confirm dialog for both (forms.js) ----
  showLeftNote("saleNote", document.getElementById("listNote"));
  wireDeleteRestore({
    modal: document.getElementById("confirmSaleModal"),
    noun: "Sale",
    api: "/api/sales/",
    noteKey: "saleNote",
    // The DB Admin's reminder (S4-DBA-05): a restored sale comes back without its items and payments
    restoreText: (label) =>
      "Sale " + label + " will be active again. Its items and payments stay deleted until they are restored on its page.",
  });

  // ---- New Sale ----
  const modal = document.getElementById("newSaleModal");
  const button = document.getElementById("newSaleButton");
  if (!modal || !button) return;

  const form = modal.querySelector("form");
  const dateBox = form.elements.salesdate;
  const people = form.elements.empno;
  // Every employee the server offered; the list shows those working on the sale date
  const everyone = Array.from(people.options).filter((o) => o.value);

  function workingOn(option, day) {
    const hired = option.dataset.hired;
    const left = option.dataset.left;
    // YYYY-MM-DD text sorts like the dates it holds
    return (!hired || hired <= day) && (!left || day <= left);
  }

  function offerSalespeople() {
    const day = dateBox.value;
    const chosen = people.value;
    const placeholder = people.options[0];
    const fitting = day ? everyone.filter((o) => workingOn(o, day)) : everyone;
    people.replaceChildren(placeholder, ...fitting);
    // Keep the choice if that person still works on the new date
    people.value = fitting.some((o) => o.value === chosen) ? chosen : "";
  }

  button.addEventListener("click", () => {
    form.reset();
    dateBox.value = dateBox.dataset.today; // today in the Philippines, from the server
    offerSalespeople();
    clearErrors(form);
    openModal(modal, dateBox);
  });
  dateBox.addEventListener("change", offerSalespeople);

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    submitForm(
      form,
      (data) => callApi("/api/sales", "POST", data),
      (result) => {
        const sale = result.sale;
        leaveNote("itemNote", "Sale " + sale.transno + " created. Add its items next.");
        // Open the new sale's page, where its items are added (S4-DEV-02)
        window.location.href = "/sales/" + encodeURIComponent(sale.transno);
      }
    );
  });
})();
