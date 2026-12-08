(function () {
  // callApi, openModal, submitForm and the notes live in forms.js
  const { callApi, openModal, clearErrors, submitForm, leaveNote, showLeftNote } = window.HopeForms;
  const modal = document.getElementById("newSaleModal");
  const button = document.getElementById("newSaleButton");

  // A note left by the save that reloaded the page
  showLeftNote("saleNote", document.getElementById("listNote"));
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
        leaveNote("saleNote", "Sale " + sale.transno + " created.");
        // Show the new sale: search for its number
        window.location.href = "/sales?q=" + encodeURIComponent(sale.transno);
      }
    );
  });
})();
