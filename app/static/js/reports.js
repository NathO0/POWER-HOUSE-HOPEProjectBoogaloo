(function () {
  // Print / Save as PDF: the browser's own print dialog, where "Save as PDF" is one of the
  // printers. What goes on paper is set by the print styles in partials/_report_style.html.
  document.querySelectorAll("[data-print]").forEach((button) => {
    button.addEventListener("click", () => window.print());
  });
})();
