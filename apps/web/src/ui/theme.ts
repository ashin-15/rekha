export const themeKey = "rekha-theme";
export const themePreference = "(prefers-color-scheme: dark)";

export const initializeTheme = `(() => {
  const root = document.documentElement;
  let stored;
  try { stored = localStorage.getItem("${themeKey}"); } catch {}
  if (stored === "light" || stored === "dark") {
    root.dataset.themeChoice = stored;
    root.dataset.theme = stored;
  } else {
    root.dataset.theme = matchMedia("${themePreference}").matches ? "dark" : "light";
  }
})();`;
