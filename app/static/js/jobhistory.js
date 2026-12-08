(function () {
  // callApi, openModal, submitForm, the notes and the confirm dialog live in forms.js
  const { callApi, openModal, clearErrors, submitForm, leaveNote, showLeftNote, wireDeleteRestore } = window.HopeForms;
  const addModal = document.getElementById("addJobHistoryModal");
  const editModal = document.getElementById("editJobHistoryModal");
  const listNote = document.getElementById("listNote");

  // All text from the server goes in with textContent, never as HTML.

  // A note left by the save that reloaded the page
  showLeftNote("jobHistoryNote", listNote);

  // A record's key is "EMPNO/JOBCODE/YYYY-MM-DD": each part goes into the address
  function recordPath(key) {
    return key.split("/").map(encodeURIComponent).join("/");
  }

  // ---- Add Job Record ----
  const addButton = document.getElementById("addJobHistoryButton");
  if (addModal && addButton) {
    const addForm = addModal.querySelector("form");
    const employee = addForm.elements.empno; // a select, or a hidden box on one employee's page

    // Start from the employee's job and department today: a promotion usually keeps the
    // department and a transfer the job, so only one of them needs changing
    function startFromCurrentJob() {
      const source = employee.tagName === "SELECT" ? employee.selectedOptions[0] : employee;
      addForm.elements.jobcode.value = (source && source.dataset.jobcode) || "";
      addForm.elements.deptcode.value = (source && source.dataset.deptcode) || "";
    }

    addButton.addEventListener("click", () => {
      addForm.reset();
      addForm.elements.effdate.value = addModal.dataset.today; // today in the Philippines, from the server
      clearErrors(addForm);
      startFromCurrentJob();
      openModal(addModal);
    });
    if (employee.tagName === "SELECT") employee.addEventListener("change", startFromCurrentJob);

    addForm.addEventListener("submit", (e) => {
      e.preventDefault();
      submitForm(
        addForm,
        (data) => callApi("/api/job-history", "POST", data),
        (result) => {
          const r = result.record;
          leaveNote("jobHistoryNote", "Job record added for " + r.empno + " from " + r.effdate + ".");
          // Show the employee's history, where the new record now is
          window.location.href = "/hr/job-history?employee=" + encodeURIComponent(r.empno);
        }
      );
    });
  }

  // ---- Edit Job Record ----
  if (editModal) {
    const editForm = editModal.querySelector("form");
    let editing = null; // the key of the record being edited

    document.querySelectorAll("[data-edit]").forEach((button) => {
      button.addEventListener("click", async () => {
        const key = button.dataset.edit;
        try {
          // Load the current values, in case someone else changed them
          const result = await callApi("/api/job-history/" + recordPath(key), "GET");
          if (!result.ok) {
            listNote.textContent = result.error || "Could not load the job record.";
            listNote.hidden = false;
            return;
          }
          editing = key;
          editForm.reset();
          clearErrors(editForm);
          const r = result.record;
          document.getElementById("editJhEmployee").value = r.name + " · " + r.empno;
          editForm.elements.jobcode.value = r.jobcode;
          editForm.elements.deptcode.value = r.deptcode || "";
          editForm.elements.effdate.value = r.effdate;
          editForm.elements.salary.value = r.salary;
          openModal(editModal, editForm.elements.jobcode);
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
          callApi("/api/job-history/" + recordPath(editing), "PATCH", {
            jobcode: data.jobcode,
            deptcode: data.deptcode,
            effdate: data.effdate,
            salary: data.salary,
          }),
        (result) => {
          const r = result.record;
          leaveNote("jobHistoryNote", "Job record of " + r.empno + " from " + r.effdate + " saved.");
          window.location.reload();
        }
      );
    });
  }

  // ---- Delete and Restore: one confirm dialog for both (forms.js) ----
  wireDeleteRestore({
    modal: document.getElementById("confirmJobHistoryModal"),
    noun: "Job record",
    api: "/api/job-history/",
    noteKey: "jobHistoryNote",
  });
})();
