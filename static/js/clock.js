const formatter = new Intl.DateTimeFormat("en-GB", {
  weekday: "long",
  day: "numeric",
  month: "long",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
  timeZoneName: "short",
});

function greetingFor(hour) {
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

export function initClock() {
  const clocks = Array.from(document.querySelectorAll("[data-clock]"));
  const greetings = Array.from(document.querySelectorAll("[data-greeting]"));
  if (!clocks.length && !greetings.length) return;

  const render = () => {
    const now = new Date();
    const label = formatter.format(now);
    const greeting = greetingFor(now.getHours());

    clocks.forEach((clock) => {
      clock.textContent = label;
      clock.dateTime = now.toISOString();
    });

    greetings.forEach((element) => {
      element.textContent = greeting;
    });
  };

  render();
  window.setInterval(render, 15000);

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) render();
  });
}
