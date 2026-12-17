export function initChoiceLimits() {
  const groups = Array.from(document.querySelectorAll("[data-max-choices]"));

  groups.forEach((group) => {
    const max = Number(group.dataset.maxChoices);
    const inputs = Array.from(group.querySelectorAll('input[type="checkbox"]'));
    const note = group.querySelector("[data-choice-count]");
    const exclusives = new Set(
      (group.dataset.exclusiveValues || "").split(",").filter(Boolean),
    );
    if (!Number.isFinite(max) || max < 1 || !inputs.length) return;

    const checkedInputs = () => inputs.filter((input) => input.checked);

    const render = () => {
      const count = checkedInputs().length;
      group.toggleAttribute("data-limit-reached", count >= max);
      if (note) {
        note.classList.remove("is-warning");
        note.textContent = count ? `${count} of ${max} selected` : "";
      }
    };

    group.addEventListener("change", (event) => {
      const target = event.target;
      if (!(target instanceof HTMLInputElement) || target.type !== "checkbox") return;

      if (target.checked && exclusives.has(target.value)) {
        inputs.forEach((input) => {
          if (input !== target) input.checked = false;
        });
      } else if (target.checked && exclusives.size) {
        inputs.forEach((input) => {
          if (exclusives.has(input.value)) input.checked = false;
        });
      }

      if (checkedInputs().length > max) {
        target.checked = false;
        group.toggleAttribute("data-limit-reached", true);
        if (note) {
          note.textContent = `Choose up to ${max}.`;
          note.classList.add("is-warning");
          window.setTimeout(render, 1600);
        }
        return;
      }

      render();
    });

    render();
  });
}
