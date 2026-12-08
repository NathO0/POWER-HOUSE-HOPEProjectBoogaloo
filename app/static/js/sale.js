(function () {
  // The sale page: the note a save leaves, and Payments (S4-DEV-03). The items are in saleitems.js.
  // callApi, openModal, submitForm, the notes and the confirm dialog live in forms.js.
  const { callApi, openModal, clearErrors, submitForm, leaveNote, showLeftNote, wireDeleteRestore } = window.HopeForms;
  const page = document.querySelector("[data-sale]");
  const transno = page.dataset.sale;
  const api = "/api/sales/" + encodeURIComponent(transno) + "/payments";
  const listNote = document.getElementById("listNote");

  // All text from the server goes in with textContent, never as HTML.
  // New Sale and item changes leave "itemNote", payments "paymentNote".
  showLeftNote("itemNote", listNote);
  showLeftNote("paymentNote", listNote);
  showLeftNote("saleNote", listNote);

  function money(cents) {
    return (cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  // An amount as whole cents, or null when the server would refuse it
  function cents(text) {
    const plain = text.replace(/,/g, "").trim();
    if (!/^\d+(\.\d{1,2})?$/.test(plain)) return null;
    return Math.round(parseFloat(plain) * 100);
  }

  // ---- Record Payment ----
  const modal = document.getElementById("recordPaymentModal");
  const button = document.getElementById("recordPaymentButton");
  if (modal && button) {
    const form = modal.querySelector("form");
    const amount = form.elements.amount;
    const balance = cents(amount.dataset.balance);
    const leftOut = form.querySelector("[data-left-out]");

    // What the sale will still owe; nothing for an amount the server would refuse
    const refresh = () => {
      const paying = cents(amount.value);
      leftOut.textContent = paying === null || paying <= 0 || paying > balance ? "—" : money(balance - paying);
    };

    button.addEventListener("click", () => {
      form.reset();
      clearErrors(form);
      form.elements.paydate.value = form.elements.paydate.dataset.today;
      amount.value = money(balance); // the usual case: the customer pays what is left
      refresh();
      openModal(modal, amount);
    });
    amount.addEventListener("input", refresh);
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      submitForm(
        form,
        (data) => callApi(api, "POST", { paydate: data.paydate, amount: data.amount }),
        (result) => {
          const left = Math.round(parseFloat(result.balance) * 100);
          leaveNote(
            "paymentNote",
            "Payment " + result.payment.orno + " of " + money(Math.round(parseFloat(result.payment.amount) * 100)) +
              " recorded. " + (left > 0 ? "Balance now " + money(left) + "." : "The sale is fully paid.")
          );
          window.location.reload();
        }
      );
    });
  }

  // ---- Delete Sale and Restore Sale (S4-DEV-07) ----
  wireDeleteRestore({
    modal: document.getElementById("confirmSaleModal"),
    scope: document.querySelector("[data-sale-actions]"),
    noun: "Sale",
    api: "/api/sales/",
    noteKey: "saleNote",
    deleteText: (label, canRestore) =>
      "Sale " + label + " will be removed from the sales list and from every total and report. " +
      (canRestore ? "It stays on the Inactive tab, where you can restore it." : "Only an admin can restore it."),
    restoreText: (label) =>
      "Sale " + label + " will be active again. Its items and payments stay deleted until you restore them on this page.",
    afterChange: (deleting) => {
      if (deleting && page.dataset.seeDeleted !== "yes") {
        // A user cannot open a deleted sale: back to the list, where the note is shown
        window.location.href = "/sales";
        return;
      }
      if (!deleting) {
        // The DB Admin's reminder (S4-DBA-05): the header comes back alone
        leaveNote("saleNote", "Sale " + transno + " restored. Its items and payments are still deleted: restore the ones you need below.");
      }
      window.location.reload();
    },
  });

  // ---- Delete and Restore a payment: one confirm dialog for both (forms.js) ----
  wireDeleteRestore({
    modal: document.getElementById("confirmPaymentModal"),
    scope: document.querySelector("[data-payments-section]"),
    noun: "Payment",
    api: api + "/",
    noteKey: "paymentNote",
    deleteText: (label, canRestore) =>
      "Payment " + label + " will no longer count, and the balance of sale " + transno + " goes up by its amount. " +
      (canRestore ? "It stays in the payments table as Inactive, where you can restore it." : "Only an admin can restore it."),
  });
})();
