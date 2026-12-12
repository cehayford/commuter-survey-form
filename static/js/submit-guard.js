export function initSubmitGuard() {
  const forms = Array.from(document.querySelectorAll("form[data-survey-form]"));

  forms.forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (form.dataset.submitting === "true") {
        event.preventDefault();
        return;
      }

      form.dataset.submitting = "true";
      const button = form.querySelector('button[type="submit"]');
      if (button) {
        button.dataset.busy = "true";
        button.setAttribute("aria-busy", "true");
      }
    });
  });

  window.addEventListener("pageshow", () => {
    forms.forEach((form) => {
      delete form.dataset.submitting;
      const button = form.querySelector('button[type="submit"]');
      if (button) {
        delete button.dataset.busy;
        button.removeAttribute("aria-busy");
      }
    });
  });
}
