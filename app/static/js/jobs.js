(function () {
  // The dialogs and their wiring live in forms.js, shared with the other screens
  const { wireAddEdit, wireDeleteRestore, showLeftNote } = window.HopeForms;

  // A note left by the save that reloaded the page
  showLeftNote("jobNote", document.getElementById("listNote"));

  wireAddEdit({
    addModal: document.getElementById("addJobModal"),
    addButton: document.getElementById("addJobButton"),
    editModal: document.getElementById("editJobModal"),
    api: "/api/jobs",
    noun: "Job",
    noteKey: "jobNote",
    recordName: "job",
    keyField: "jobcode",
    fill: (form, job) => {
      document.getElementById("editJobcode").value = job.jobcode;
      form.elements.jobdesc.value = job.jobdesc || "";
    },
    editBody: (data) => ({ jobdesc: data.jobdesc }),
    // Show the new job: search for its code
    afterAdd: (job) => "/hr/jobs?q=" + encodeURIComponent(job.jobcode),
  });

  wireDeleteRestore({
    modal: document.getElementById("confirmJobModal"),
    noun: "Job",
    api: "/api/jobs/",
    noteKey: "jobNote",
  });
})();
