(function () {
  // The dialogs and their wiring live in forms.js, shared with the other screens
  const { wireAddEdit, showLeftNote } = window.HopeForms;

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
    },
    editBody: (data) => ({
      lastname: data.lastname,
      firstname: data.firstname,
      gender: data.gender,
      birthdate: data.birthdate,
      hiredate: data.hiredate,
    }),
    // Show the new employee: search for the number, with no filters that could hide them
    afterAdd: (employee) => "/hr/employees?q=" + encodeURIComponent(employee.empno),
  });
})();
