export function initConditionalFields() {
  const controls = Array.from(document.querySelectorAll("[data-reveal-when]"));
  if (!controls.length) return;

  const form = controls[0].closest("form");
  if (!form) return;

  const sync = () => {
    controls.forEach((control) => {
      const wrapper = control.closest("[data-question]");
      const condition = control.dataset.revealWhen;
      if (!wrapper || !condition) return;

      const [controllerName, expectedValues] = condition.split(":");
      if (!controllerName || !expectedValues) return;

      const expected = new Set(expectedValues.split(","));
      const inputs = form.querySelectorAll(`[name="${CSS.escape(controllerName)}"]`);
      if (!inputs.length) return;

      const chosen = Array.from(inputs)
        .filter((input) => input.checked)
        .map((input) => input.value);
      const shouldShow = chosen.some((value) => expected.has(value));
      wrapper.hidden = !shouldShow;
    });
  };

  form.addEventListener("change", sync);
  sync();
}
