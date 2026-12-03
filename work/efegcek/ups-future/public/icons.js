const P = {
  home: '<path d="M4 10.5L12 4l8 6.5V19a1.5 1.5 0 0 1-1.5 1.5H15v-6H9v6H5.5A1.5 1.5 0 0 1 4 19z"/>',
  users: '<circle cx="9" cy="8.5" r="3.3"/><path d="M3.5 19.5c.6-3.2 2.8-5 5.5-5s4.9 1.8 5.5 5"/><path d="M15.5 5.6a3.2 3.2 0 0 1 0 6M17.2 14.7c1.8.6 3 2.2 3.3 4.8"/>',
  tag: '<path d="M3.8 12.6V5.3c0-.8.7-1.5 1.5-1.5h7.3l7.6 7.6a1.5 1.5 0 0 1 0 2.1l-7.3 7.3a1.5 1.5 0 0 1-2.1 0z"/><circle cx="8.3" cy="8.3" r="1.4"/>',
  plus: '<path d="M12 5.5v13M5.5 12h13"/>',
  sort: '<path d="M8 10l4-4 4 4M8 14l4 4 4-4"/>',
  sidebar: '<rect x="3" y="4" width="18" height="16" rx="3.5"/><path d="M9.5 4v16"/>',
  compose: '<path d="M12 4H7a3 3 0 0 0-3 3v10a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-5"/><path d="M18.4 3.6a2 2 0 0 1 2.9 2.9L13 14.8l-3.6.8.8-3.6z"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>',
  trend: '<path d="M3.5 16.5l5.5-5.5 4 4 7.5-7.5"/><path d="M15 7.5h5.5V13"/>',
  grid: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.8"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.8"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.8"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.8"/>',
  lock: '<rect x="5" y="10.5" width="14" height="10" rx="2.6"/><path d="M8.2 10.5V8a3.8 3.8 0 0 1 7.6 0v2.5"/><path d="M12 14.6v2"/>',
  chevron: '<path d="M7 10l5 5 5-5"/>',
  chevronRight: '<path d="M10 7l5 5-5 5"/>',
  clip: '<path d="M20.5 11.6l-8.2 8.2a5.3 5.3 0 0 1-7.5-7.5l8.4-8.4a3.6 3.6 0 0 1 5.1 5.1l-8.4 8.3a1.8 1.8 0 0 1-2.5-2.5l7.7-7.7"/>',
  target: '<path d="M12 3.2l2.6 2.6L12 8.4 9.4 5.8z"/><path d="M12 15.6l2.6 2.6-2.6 2.6-2.6-2.6z"/><path d="M5.8 9.4L8.4 12l-2.6 2.6L3.2 12z"/><path d="M18.2 9.4l2.6 2.6-2.6 2.6-2.6-2.6z"/>',
  dashCircle: '<circle cx="12" cy="12" r="7.8" stroke-dasharray="2.6 2.7"/>',
  dashSelect: '<path d="M10 4H6.5A2.5 2.5 0 0 0 4 6.5V10M4 14v3.5A2.5 2.5 0 0 0 6.5 20H10M14 4h3.5A2.5 2.5 0 0 1 20 6.5V10" stroke-dasharray="2.4 2.6"/><path d="M13.2 13.2l7.3 2.6-3.1 1.3-1.3 3.1z" fill="currentColor" stroke-linejoin="round"/>',
  spark: '<path d="M12 2.8c.5 4.6 2.6 6.7 7.2 7.2-4.6.5-6.7 2.6-7.2 7.2-.5-4.6-2.6-6.7-7.2-7.2 4.6-.5 6.7-2.6 7.2-7.2z" fill="currentColor" stroke="none"/><path d="M18.6 15.4c.2 1.8 1 2.6 2.8 2.8-1.8.2-2.6 1-2.8 2.8-.2-1.8-1-2.6-2.8-2.8 1.8-.2 2.6-1 2.8-2.8z" fill="currentColor" stroke="none"/>',
  cube: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9"/>',
  wave: '<path d="M4 10.5v3M7.2 8v8M10.4 5v14M13.6 8.5v7M16.8 6.5v11M20 10.5v3"/>',
  arrowUp: '<path d="M12 19V5.5M6.5 11L12 5.5 17.5 11"/>',
  stop: '<rect x="7.5" y="7.5" width="9" height="9" rx="2" fill="currentColor" stroke="none"/>',
  check: '<path d="M5.5 12.5l4.2 4.2L18.5 8"/>',
  checkCircle: '<circle cx="12" cy="12" r="8.5"/><path d="M8.5 12.2l2.4 2.4 4.6-4.8"/>',
  x: '<path d="M7 7l10 10M17 7L7 17"/>',
  copy: '<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="2.6"/><path d="M15.5 8.5V6.6A2.6 2.6 0 0 0 12.9 4H6.6A2.6 2.6 0 0 0 4 6.6v6.3a2.6 2.6 0 0 0 2.6 2.6h1.9"/>',
  trash: '<path d="M4.5 7h15M9.5 7V5.2c0-.7.5-1.2 1.2-1.2h2.6c.7 0 1.2.5 1.2 1.2V7M6.5 7l.9 11.4A2 2 0 0 0 9.4 20h5.2a2 2 0 0 0 2-1.6L17.5 7"/>',
  shield: '<path d="M12 3.2l7 2.8v5.6c0 4.4-2.9 7.6-7 9.2-4.1-1.6-7-4.8-7-9.2V6z"/><path d="M9 12l2.2 2.2L15.3 10"/>',
  alert: '<path d="M12 4.2l8.3 14.3a1.2 1.2 0 0 1-1 1.8H4.7a1.2 1.2 0 0 1-1-1.8z"/><path d="M12 10v4M12 17v.01"/>',
  info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5M12 8v.01"/>',
  refresh: '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4.5v4.2h-4.2"/>',
  arrowDown: '<path d="M12 5v14M6.5 13.5L12 19l5.5-5.5"/>',
  rise: '<path d="M7 17L17 7M9 7h8v8"/>',
  calendar: '<rect x="4" y="5.5" width="16" height="14.5" rx="3"/><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4"/>',
  upload: '<path d="M12 15V4.5M7.5 9L12 4.5 16.5 9"/><path d="M5 15v2.5A2.5 2.5 0 0 0 7.5 20h9a2.5 2.5 0 0 0 2.5-2.5V15"/>',
  user: '<circle cx="12" cy="8.5" r="3.8"/><path d="M5 20c.8-3.6 3.6-5.5 7-5.5s6.2 1.9 7 5.5"/>',
  mark: '<path d="M5.5 16.5c2.6-.3 4.5-2.1 6-4.5 1.3-2.2 3.2-3.9 7-4.4" stroke="#ffb500" stroke-width="2.4"/><circle cx="18.6" cy="7.6" r="1.9" fill="#ffb500" stroke="none"/>',
};

export function icon(name, cls = "icon") {
  return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[name] ?? ""}</svg>`;
}

export function hydrateIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach((el) => {
    if (el.dataset.hydrated) return;
    const name = el.dataset.icon;
    el.insertAdjacentHTML("afterbegin", icon(name, name === "chevron" ? "icon-sm" : "icon"));
    el.dataset.hydrated = "1";
  });
}
