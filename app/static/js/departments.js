(function () {
  // The dialogs and their wiring live in forms.js, shared with the other screens
  const { wireAddEdit, wireDeleteRestore, showLeftNote } = window.HopeForms;

  // A note left by the save that reloaded the page
  showLeftNote("departmentNote", document.getElementById("listNote"));

  wireAddEdit({
    addModal: document.getElementById("addDepartmentModal"),
    addButton: document.getElementById("addDepartmentButton"),
    editModal: document.getElementById("editDepartmentModal"),
    api: "/api/departments",
    noun: "Department",
    noteKey: "departmentNote",
    recordName: "department",
    keyField: "deptcode",
    fill: (form, department) => {
      document.getElementById("editDeptcode").value = department.deptcode;
      form.elements.deptname.value = department.deptname || "";
    },
    editBody: (data) => ({ deptname: data.deptname }),
    // Show the new department: search for its code
    afterAdd: (department) => "/hr/departments?q=" + encodeURIComponent(department.deptcode),
  });

  wireDeleteRestore({
    modal: document.getElementById("confirmDepartmentModal"),
    noun: "Department",
    api: "/api/departments/",
    noteKey: "departmentNote",
  });
})();
