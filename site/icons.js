const symbols = {
  menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
  back: '<path d="M20 12H4m7-7-7 7 7 7"/>',
  forward: '<path d="M4 12h16m-7-7 7 7-7 7"/>',
  up: '<path d="M12 20V4m-7 7 7-7 7 7"/>',
  right: '<path d="m9 6 6 6-6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  search: '<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>',
  close: '<path d="M6 6l12 12M6 18 18 6"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.4"/><rect x="14" y="3" width="7" height="7" rx="1.4"/><rect x="3" y="14" width="7" height="7" rx="1.4"/><rect x="14" y="14" width="7" height="7" rx="1.4"/>',
  list: '<path d="M8 5h13M8 12h13M8 19h13M3 5h.2M3 12h.2M3 19h.2"/>',
  history: '<path d="M3 5v5h5M3 10a9 9 0 1 1 1.2 7M12 7v5l3.5 2"/>',
  star: '<path d="M12 2.5 15 9l7 .8-5.2 4.9 1.4 6.8-6.2-3.4-6.2 3.4 1.4-6.8L2 9.8 9 9Z"/>',
  compare: '<path d="M3 7h17l-4-4m5 14H4l4 4M20 7l-4 4M4 17l4-4"/>',
  moon: '<path d="M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.5"/>',
  sort: '<path d="M7 20V4m-4 4 4-4 4 4m6-4v16m-4-4 4 4 4-4"/>',
  folder:
    '<path stroke="none" fill="#eca429" d="M1.5 6q0-2 2-2h6l2.5 3h8.5q2 0 2 2v9q0 2-2 2h-17q-2 0-2-2Z"/><path stroke="none" fill="#ffca51" d="M1.5 9h21v9q0 2-2 2h-17q-2 0-2-2Z"/>',
  car: '<path d="m4 11 2-5h12l2 5 2 2v5H2v-5l2-2Zm0 0h16M6 14h1m10 0h1M4 18v2h2v-2m12 0v2h2v-2"/>',
  engine: '<path d="M4 10h2V8h3V6h5v2h3l2 2h2v8h-2l-2 2H9l-2-3H4zM1 10v7M8 3h7M11 3v3M1 14h3"/>',
  gear: '<circle cx="6" cy="5" r="2"/><circle cx="12" cy="5" r="2"/><circle cx="18" cy="5" r="2"/><circle cx="6" cy="19" r="2"/><circle cx="12" cy="19" r="2"/><path d="M6 7v10M12 7v10M18 7v5H6"/>',
  home: '<path d="M2 11 12 3l10 8M5 9v12h5v-7h4v7h5V9"/>',
};
function icon(name) {
  return '<svg aria-hidden="true" viewBox="0 0 24 24">' + symbols[name] + "</svg>";
}
document.querySelectorAll("[data-icon]").forEach((el) => (el.innerHTML = icon(el.dataset.icon)));
