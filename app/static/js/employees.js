(function () {
  // The dialogs and their wiring live in forms.js, shared with the other screens
  const { wireAddEdit, wireDeleteRestore, showLeftNote } = window.HopeForms;

  // A note left by the save that reloaded the page
  showLeftNote("employeeNote", document.getElementById("listNote"));

  wireAddEdit({
    addModal: document.getElementById("addEmployeeModal"),
    addButton: document.getElementById("addEmployeeButton"),
    editModal: document.getElementById("editEmployeeModal"),
    api: "/api/employees",
    noun: "Employee",
    noteKey: "employeeNote",
    recordName: "employee",
    keyField: "empno",
    fill: (form, employee) => {
      document.getElementById("editEmpno").value = employee.empno;
      form.elements.lastname.value = employee.lastname || "";
      form.elements.firstname.value = employee.firstname || "";
      form.elements.gender.value = employee.gender || "";
      form.elements.birthdate.value = employee.birthdate || "";
      form.elements.hiredate.value = employee.hiredate || "";
      form.elements.sepdate.value = employee.sepdate || "";
    },
    // An empty separation date clears it: the person works here again
    editBody: (data) => ({
      lastname: data.lastname,
      firstname: data.firstname,
      gender: data.gender,
      birthdate: data.birthdate,
      hiredate: data.hiredate,
      sepdate: data.sepdate || "",
    }),
    // Show the new employee: search for the number, with no filters that could hide them
    afterAdd: (employee) => "/hr/employees?q=" + encodeURIComponent(employee.empno),
  });

  // The Clear button beside an optional date box
  document.querySelectorAll("[data-clear-date]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = document.getElementById(button.dataset.clearDate);
      input.value = "";
      input.focus();
    });
  });

  // On the profile, a person who cannot see deleted employees goes back to the list after
  // a delete, because the page they were on is now hidden from them.
  const profile = document.querySelector("[data-employee-page]");
  wireDeleteRestore({
    modal: document.getElementById("confirmEmployeeModal"),
    noun: "Employee",
    api: "/api/employees/",
    noteKey: "employeeNote",
    afterChange: profile
      ? (deleting) => {
          if (deleting && profile.dataset.seeDeleted !== "yes") window.location.href = "/hr/employees";
          else window.location.reload();
        }
      : undefined,
  });
})();
