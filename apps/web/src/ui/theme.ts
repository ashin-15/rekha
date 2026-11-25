export const themeKey = "rekha-theme";

export const initializeTheme = `(() => {
  const root = document.documentElement;
  let stored;
  try { stored = localStorage.getItem("${themeKey}"); } catch {}
  if (stored === "light" || stored === "dark") {
    root.dataset.themeChoice = stored;
    root.dataset.theme = stored;
  } else {
    root.dataset.theme = "dark";
  }
})();`;
