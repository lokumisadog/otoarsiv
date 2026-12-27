"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const fmt = (n) => n.toLocaleString("tr-TR");
const norm = (s) =>
  s
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replaceAll("ı", "i");
const year = (s) => (s || "").replace(/\s*-\s*$/, " – günümüz").replace(" - ", " – ");
const nameTR = (s) =>
  s
    .replace(/\bHp\b/g, "bg")
    .replace(/(\d) Series\b/g, "$1 Serisi")
    .replace(/-class\b/gi, " Sınıfı");
const join = (...parts) => parts.filter(Boolean).join(" · ");
const main = $("main"),
  content = $("#content"),
  search = $("#search");
const nodes = new Map(),
  cache = new Map();
const read = (key) => JSON.parse(localStorage.getItem(key) || "[]");
const save = (key, value) => localStorage.setItem(key, JSON.stringify(value));
let favorites = read("favorites"),
  recent = read("recent"),
  compare = read("compare");
const featured = [
  "BMW",
  "Mercedes-Benz",
  "Audi",
  "Volkswagen",
  "Renault",
  "Fiat",
  "Ford",
  "Toyota",
  "Honda",
  "Peugeot",
  "Hyundai",
  "Opel",
  "Skoda",
  "Nissan",
  "Kia",
  "Volvo",
  "Porsche",
  "Tesla",
  "Citroen",
  "Seat",
  "Dacia",
  "Mazda",
  "Alfa Romeo",
  "Togg",
  "Mini",
  "Mitsubishi",
  "Land Rover",
  "Suzuki",
  "Chevrolet",
  "Jeep",
];
let catalog,
  brands,
  current,
  token = 0,
  detailTab = "tech",
  worker,
  toastTimeout;
let view = localStorage.getItem("catalogView") || "grid";
const sorts = {},
  expanded = new Set();
const kinds = {
  brand: "Marka",
  model: "Model",
  family: "Nesil",
  gen: "Kasa",
  engine: "Motor",
  gear: "Versiyon",
};
const folders = {
  brand: "Modeller",
  model: "Nesiller ve kasalar",
  family: "Kasa seçenekleri",
  gen: "Motor seçenekleri",
  engine: "Şanzıman seçenekleri",
};
const pages = {
  favorites: "Favorilerim",
  recent: "Son Gezilenler",
  compare: "Karşılaştır",
  search: "Arama sonuçları",
};
function load(url) {
  if (!cache.has(url))
    cache.set(
      url,
      fetch(url)
        .then((r) => {
          if (!r.ok) throw Error(url);
          return r.json();
        })
        .catch((err) => {
          cache.delete(url);
          throw err;
        }),
    );
  return cache.get(url);
}
function node(data, parent, kind, path, subtitle, img) {
  const item = { data, parent, kind, path, subtitle, img, name: nameTR(data.n) };
  nodes.set(path, item);
  return item;
}
const photo = (id) => (id ? "img/gen/" + id + ".jpg" : "");
function bodyTitle(g, family) {
  // Preserve distinctive body names, market, chassis code and facelift date.
  const modelName = family.parent.data.n;
  const local = g.n.startsWith(modelName + " ") ? g.n.slice(modelName.length).trim() : g.n;
  const number = family.data.n.slice(modelName.length + 1);
  let label = local
    .replace(bodyBeforeNumber, (match, n) =>
      n === number ? match.slice(0, match.lastIndexOf(n)).replace(/^(mk|mark) $/i, "") : match,
    )
    .replace(/[(,)]/g, " ")
    .replace(/\b([2-5])(?:-doors?| doors?|D|dr)\b/gi, "$1 kapı")
    .replace(/facelift\s*(\d{4})/gi, "$1 makyajı")
    .replace(/phase\b/gi, "Faz")
    .replace(/\s+/g, " ")
    .trim();
  if (label.startsWith(number + " ") || label === number) label = label.slice(number.length).trim();
  const body = g.body && g.body !== "—" ? g.body : "";
  if (!label || /^(?:\d kapı|\d{4} makyajı|Faz\b|[A-Z]{1,2}\d+\b)/.test(label)) label = join(body, label);
  label = label.replace(/([^· ]) (\d{4} makyajı)/, "$1 · $2");
  if (g.doors && !/kapı/.test(label) && /^\d$/.test(g.doors)) label = join(label, g.doors + " kapı");
  return nameTR(label || g.n);
}
const familyQueries = new Map();
function addFamilySearch(b, family) {
  const names = new Set([family.name]);
  const numeral = family.name.split(" ").at(-1);
  const index = romanNesil.indexOf(numeral);
  if (index >= 0) {
    const model = family.parent.name;
    names.add(model + " " + (index + 1));
    names.add(model + " mk" + (index + 1));
  }
  const prefixes = ["", b.n + " "];
  if (b.n === "Volkswagen") prefixes.push("vw ");
  for (const prefix of prefixes)
    for (const name of names) {
      const key = norm(prefix + name);
      if (!familyQueries.has(key)) familyQueries.set(key, []);
      familyQueries.get(key).push(family);
    }
}
function makeGeneration(g, parent) {
  const item = node(g, parent, "gen", "#/g/" + g.id, join(year(g.y), g.e + " motor"), photo(g.img && g.id));
  if (parent.kind === "family") item.name = bodyTitle(g, parent);
  else if (g.body && g.body !== "—") item.subtitle = join(g.body, item.subtitle);
  return item;
}
function initCatalog(data) {
  catalog = data;
  let models = 0;
  brands = data.brands.map((b) => {
    const brand = node(
      b,
      null,
      "brand",
      "#/b/" + b.id,
      fmt(b.models.length) + " model",
      b.logo ? "img/logo/" + b.id + ".png" : "",
    );
    brand.rank = featured.includes(b.n) ? featured.indexOf(b.n) : featured.length;
    brand.children = b.models.map((m) => {
      models++;
      const families = groupGenerations(b, m);
      const model = node(
        m,
        brand,
        "model",
        brand.path + "/m/" + m.id,
        join(year(m.y), m.g.length + " kasa kaydı", m.total + " versiyon"),
        photo(m.img),
      );
      model.children = families.map((f) => {
        if (f.variants.length === 1) return makeGeneration(f.variants[0], model);
        const cover = f.variants.find((g) => g.img && g.n === f.n) || f.variants.find((g) => g.img);
        const family = node(
          f,
          model,
          "family",
          model.path + "/f/" + f.id,
          join(year(f.y), f.variants.length + " kasa seçeneği"),
          photo(cover?.id),
        );
        family.children = f.variants.map((g) => makeGeneration(g, family));
        addFamilySearch(b, family);
        return family;
      });
      return model;
    });
    return brand;
  });
  $("#stats").innerHTML = [
    [brands.length, "Marka"],
    [models, "Model"],
    [data.versions, "Versiyon"],
  ]
    .map(([n, title]) => `<div><strong>${fmt(n)}</strong><span>${title}</span></div>`)
    .join("");
  drawTree();
  render();
}
function engineNode(g, i, e) {
  const item = node(e, g, "engine", g.path + "/e/" + i, join(e.code, e.fuel, e.t.length + " şanzıman"), "");
  item.children = e.t.map((t) => {
    const gear = node(t, item, "gear", item.path + "/t/" + t.id, join(t.d, year(t.y)), "");
    for (const id of t.aliases || []) {
      const oldPath = item.path + "/t/" + id;
      nodes.set(oldPath, gear);
      const replace = (key, paths) => {
        if (!paths.includes(oldPath)) return paths;
        const updated = [...new Set(paths.map((p) => (p === oldPath ? gear.path : p)))];
        save(key, updated);
        return updated;
      };
      favorites = replace("favorites", favorites);
      compare = replace("compare", compare);
      recent = replace("recent", recent);
    }
    return gear;
  });
  return item;
}
async function resolve(path) {
  const gid = path.match(/^#\/g\/(\d+)/)?.[1];
  if (gid) {
    const gen = nodes.get("#/g/" + gid);
    if (gen && !gen.record) {
      gen.record = await load("data/gen/" + gid + ".json");
      gen.children = gen.record.engines.map((e, i) => engineNode(gen, i, e));
    }
  } else if (path.startsWith("#/b/")) {
    const id = path.slice(4);
    path = "#/b/" + (catalog.aliases[id] || id.replace(/^\d+/, (v) => catalog.aliases[v] || v));
  }
  return nodes.get(path);
}
function chain(item) {
  const list = [];
  while (item) {
    list.unshift(item);
    item = item.parent;
  }
  return list;
}
function fullName(item) {
  const { brand, model, family, gen, engine, gear } = Object.fromEntries(chain(item).map((x) => [x.kind, x]));
  return [brand.name, gen ? nameTR(gen.data.n) : family?.name || model?.name, engine?.name, gear?.name]
    .filter(Boolean)
    .join(" ");
}
function toast(message) {
  clearTimeout(toastTimeout);
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  toastTimeout = setTimeout(() => ($("#toast").hidden = true), 2500);
}
function updateCounts() {
  $("#favorites small").textContent = favorites.length || "";
  $("#compare-count").hidden = !compare.length;
  $("#compare-count").textContent = compare.length;
}
function drawTree() {
  const q = norm($("#brand-query").value.trim());
  const tree = $("#tree");
  const selected = chain(current?.item);
  const scroll = tree.scrollTop;
  function branch(item) {
    const open = expanded.has(item.path);
    const expandable = item.kind !== "gen";
    return `<div class="branch"><div class="tree-row ${selected.includes(item) ? "active" : ""}">
    ${expandable ? `<button aria-label="${esc(item.name)} klasörü" aria-expanded="${open}" data-expand="${item.path}">${icon("right")}</button>` : "<span></span>"}
    <a href="${item.path}" title="${esc(item.name)}">${icon("folder")}<span>${esc(item.name)}</span>${item.kind === "brand" ? `<small>${item.children.length}</small>` : ""}</a></div>
    ${open && expandable ? `<div class="nest">${item.children.map(branch).join("")}</div>` : ""}</div>`;
  }
  tree.innerHTML =
    brands
      .filter((b) => norm(b.name).includes(q))
      .map(branch)
      .join("") || '<p class="empty">Marka bulunamadı.</p>';
  tree.scrollTop = scroll;
}
$("#tree").onclick = (e) => {
  const path = e.target.closest("[data-expand]")?.dataset.expand;
  if (!path) return;
  if (expanded.has(path)) expanded.delete(path);
  else expanded.add(path);
  drawTree();
  $(`[data-expand="${path}"]`).focus({ preventScroll: true });
};
$("#find-brand").onclick = () => {
  const input = $("#brand-query");
  input.hidden = !input.hidden;
  if (input.hidden) {
    input.value = "";
    drawTree();
  } else input.focus();
};
$("#brand-query").oninput = drawTree;
$("#menu").onclick = () => document.body.classList.toggle("drawer");
$("#scrim").onclick = () => document.body.classList.remove("drawer");
$("aside").addEventListener("click", (e) => {
  if (e.target.closest("a")) $("#scrim").click();
});
$("#info").onclick = () => $("dialog").showModal();
$("#close-dialog").onclick = () => $("dialog").close();
function theme(value) {
  document.documentElement.dataset.theme = value;
  $("#theme").innerHTML = icon(value === "dark" ? "sun" : "moon");
  $("#theme").ariaLabel = $("#theme").title = value === "dark" ? "Açık tema" : "Koyu tema";
}
theme(localStorage.getItem("theme") || "light");
$("#theme").onclick = () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  theme(next);
  localStorage.setItem("theme", next);
};

function star(item) {
  const on = favorites.includes(item.path);
  const title = on ? "Favorilerden çıkar" : "Favorilere ekle";
  return `<button class="star square" data-fav="${item.path}" aria-pressed="${on}" title="${title}" aria-label="${esc(item.name)} · ${title}">${icon("star")}</button>`;
}
function compareButton(item) {
  const active = compare.includes(item.path);
  return `<button class="action" data-compare="${item.path}" aria-pressed="${active}">${icon("compare")}${active ? "Karşılaştırmadan çıkar" : "Karşılaştırmaya ekle"}</button>`;
}
main.addEventListener("click", (e) => {
  const fav = e.target.closest("[data-fav]"),
    comp = e.target.closest("[data-compare]");
  if (fav) {
    const path = fav.dataset.fav;
    favorites = favorites.includes(path) ? favorites.filter((x) => x !== path) : [path, ...favorites];
    save("favorites", favorites);
    fav.outerHTML = star(nodes.get(path));
    if (current.level === "favorites") render();
  } else if (comp) {
    const path = comp.dataset.compare;
    if (compare.includes(path)) compare = compare.filter((x) => x !== path);
    else if (compare.length >= 3) return toast("En fazla 3 versiyon karşılaştırabilirsiniz.");
    else {
      compare.push(path);
      toast("Karşılaştırma listesine eklendi.");
    }
    save("compare", compare);
    comp.outerHTML = compareButton(nodes.get(path));
    if (current.level === "compare") render();
  }
  updateCounts();
});

// Keep search and the letter filter addressable, including with browser navigation.
let step = history.state?.step ?? 0,
  lastStep = step;
history.replaceState({ step }, "");
$("#back").onclick = () => history.back();
$("#forward").onclick = () => history.forward();
$("#up").onclick = () => {
  if (current) location.hash = current.item?.parent?.path || "#/";
};
window.addEventListener("hashchange", () => {
  if (history.state?.step == null) {
    lastStep = ++step;
    history.replaceState({ step }, "");
  } else step = history.state.step;
  if (catalog) render();
});
function breadcrumbs() {
  const { item, level, letter } = current;
  const atHome = !item && level === "brands";
  $("#crumbs").hidden = atHome;
  $("#crumbs").innerHTML =
    `<a href="#/">${icon("home")}Araç Kataloğu</a>` +
    (item
      ? chain(item)
          .map((x) => `${icon("right")}<a href="${x.path}">${esc(x.name)}</a>`)
          .join("")
      : pages[level]
        ? icon("right") + esc(pages[level])
        : "");
  $("#crumbs").scrollLeft = $("#crumbs").scrollWidth;
  $("#back").disabled = !step;
  $("#forward").disabled = step === lastStep;
  $("#up").disabled = atHome && !letter;
  $("#hero").hidden = !atHome;
  document.title = (item ? fullName(item) : pages[level] || "Araç Kataloğu") + " · OtoArşiv";
  for (const name of ["home", "favorites", "recent"])
    $("#" + name).classList.toggle("active", name === (item || atHome ? "home" : level));
  $(".compare").classList.toggle("active", level === "compare");
}
function empty(title, text, link = false) {
  return `<div class="empty"><strong>${esc(title)}</strong>${esc(text)}${link ? '<a class="action" href="#/">Kataloğa dön</a>' : ""}</div>`;
}
function fail(err) {
  console.error(err);
  content.innerHTML = empty(
    "Klasör açılamadı",
    "Veri dosyasına ulaşılamadı. Sayfayı yenileyerek tekrar deneyin.",
    true,
  );
}
async function render() {
  const id = ++token;
  const path = location.hash || "#/";
  let query = "";
  if (path.startsWith("#/search/")) {
    try {
      query = decodeURIComponent(path.slice(9));
    } catch {
      query = path.slice(9);
    }
  }
  const letter = path.startsWith("#/letter/") ? path.slice(9) : "";
  const level = query
    ? "search"
    : Object.hasOwn(pages, path.slice(2))
      ? path.slice(2)
      : letter || path === "#/"
        ? "brands"
        : "folder";
  search.value = query;
  $("#clear").hidden = !query;
  $("#filter").value = "";
  $("#local").hidden = true;
  main.scrollTop = 0;
  $("#heading").innerHTML = $("#alpha").innerHTML = "";
  content.innerHTML = '<p class="empty">Yükleniyor…</p>';
  try {
    const item = level === "folder" ? await resolve(path) : null;
    if (id !== token) return;
    if (level === "folder" && !item) throw Error("Geçersiz konum");
    const previous = current;
    current = { item, level, letter, query, limit: 120 };
    breadcrumbs();
    if (item) {
      recent = [item.path, ...recent.filter((x) => x !== item.path)].slice(0, 40);
      save("recent", recent);
      for (const ancestor of chain(item)) {
        if (ancestor.kind === "gen") break;
        expanded.add(ancestor.path);
      }
    }
    if (previous?.item || item) drawTree();
    if (item && !$("#brand-query").value) $$("#tree .active").at(-1)?.scrollIntoView({ block: "center" });
    if (level === "brands" && !letter && previous?.item) $("#tree").scrollTop = 0;
    updateCounts();
    if (level === "search") return runSearch();
    if (level === "compare") {
      const versions = await Promise.all(compare.map(resolve));
      if (id === token) {
        updateCounts();
        drawComparison([...new Set(versions.filter(Boolean))]);
      }
      return;
    }
    if (item?.kind === "gear") return renderDetail(item);
    if (level === "favorites" || level === "recent") {
      const rows = await Promise.all((level === "favorites" ? favorites : recent).map(resolve));
      if (id !== token) return;
      current.rows = [...new Set(rows.filter(Boolean))];
      updateCounts();
    } else if (item) current.rows = item.children;
    else
      current.rows = brands.filter(
        (b) => !letter || (letter === "0-9" ? /^\d/.test(b.name) : norm(b.name).startsWith(norm(letter))),
      );
    $("#local").hidden = !item && !["favorites", "recent"].includes(level);
    drawList();
  } catch (err) {
    if (id === token) fail(err);
  }
}

function startWorker() {
  if (worker) return;
  worker = new Worker("search.js");
  worker.onmessage = ({ data }) => {
    if (data.token !== token) return;
    if (data.error) return fail(Error("Arama dizini yüklenemedi"));
    current.count = data.count;
    current.rows = data.matches.map(([path, i, raw, j]) => {
      const g = nodes.get(path);
      if (!raw) return g;
      const [n, code, fuel, gears] = raw;
      const engine =
        nodes.get(path + "/e/" + i) ||
        engineNode(g, i, { n, code, fuel, t: gears.map(([id, n, d, y, title]) => ({ id, n, d, y, title })) });
      return j == null ? engine : engine.children[j];
    });
    drawList();
    if (current.enter) $(".entry a")?.click();
  };
  worker.onerror = () => {
    if (current?.level === "search") fail(Error("Arama başlatılamadı"));
    worker.terminate();
    worker = null;
  };
}
function runSearch() {
  // Route an exact generation search to its folder. Restrict longer queries
  // to that generation before matching body names and powertrains.
  let scope;
  const tokens = norm(current.query.trim()).split(/\s+/);
  for (let i = tokens.length; i > 1; i--) {
    const families = familyQueries.get(tokens.slice(0, i).join(" "));
    if (!families) continue;
    if (i === tokens.length) {
      current.rows = families;
      drawList();
      return;
    }
    scope = {
      ids: families.flatMap((f) => f.data.variants.map((g) => g.id)),
      rest: tokens.slice(i).join(" "),
    };
    break;
  }
  startWorker();
  worker.postMessage({ query: current.query, scope, limit: current.limit, token });
}
search.onfocus = () => {
  startWorker();
  worker.postMessage({});
};
search.oninput = () => {
  const q = search.value;
  const searching = location.hash.startsWith("#/search/");
  if (!q.trim() && !searching) {
    search.value = "";
    return;
  }
  if (!q.trim() && history.state?.fromSearch) return history.back();
  const next = q.trim() ? "#/search/" + encodeURIComponent(q) : "#/";
  if (!searching) {
    lastStep = ++step;
    history.pushState({ step, fromSearch: true }, "", next);
  } else history.replaceState(history.state, "", next);
  if (catalog) render();
};
$("#clear").onclick = () => {
  search.value = "";
  search.oninput();
  search.focus();
};
const labels = {
  featured: "Öne çıkanlar",
  az: "A’dan Z’ye",
  za: "Z’den A’ya",
  size: "Model sayısı",
  latest: "En yeni",
  default: "Varsayılan",
};
const collator = new Intl.Collator("tr", { numeric: true, sensitivity: "base" });
function listHeader(count) {
  const { level, item, letter } = current;
  const isRoot = level === "brands";
  const options = isRoot
    ? ["featured", "az", "za", "size"]
    : !item
      ? []
      : ["default", "az", "za", ...(["brand", "model", "family"].includes(item.kind) ? ["latest"] : [])];
  const title = isRoot ? "Tüm Markalar" : item ? item.name : pages[level];
  const key = item?.kind || level;
  const sort = sorts[key] || options[0];
  const listView =
    view === "list" || (["gen", "engine"].includes(item?.kind) && !localStorage.getItem("catalogView"));
  $("#heading").innerHTML =
    `<div class="title">${item?.kind === "brand" ? thumb(item) : ""}<div><h2>${esc(title)}${item ? star(item) : `<small>${fmt(count)}</small>`}</h2>
    ${item ? `<p>${folders[item.kind]} (${fmt(count)})</p>` : ""}</div></div>
    <div class="controls">${options.length ? `<label class="sort">${icon("sort")}${labels[sort]}${icon("down")}<select aria-label="Sıralama">${options.map((k) => `<option value="${k}" ${k === sort ? "selected" : ""}>${labels[k]}</option>`).join("")}</select></label>` : ""}
    <div class="toggle">${["grid", "list"].map((v, i) => `<button class="square" data-view="${v}" aria-label="${i ? "Liste" : "Izgara"} görünümü" aria-pressed="${!!i === listView}">${icon(v)}</button>`).join("")}</div></div>`;
  if (options.length)
    $("select").onchange = (e) => {
      sorts[key] = e.target.value;
      drawList();
    };
  $$("[data-view]").forEach(
    (b) =>
      (b.onclick = () => {
        view = b.dataset.view;
        localStorage.setItem("catalogView", view);
        drawList();
      }),
  );
  if (isRoot)
    $("#alpha").innerHTML = ["Tümü", ..."ABCDEFGHIJKLMNOPQRSTUVWXYZ", "0-9"]
      .map(
        (a, i) =>
          `<a class="${(i ? a === letter : !letter) ? "selected" : ""}" href="${i ? "#/letter/" + a : "#/"}">${a}</a>`,
      )
      .join("");
  if (isRoot) $("#alpha .selected")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  return { listView, sort };
}
function thumb(x) {
  const src = x.img || (current?.level === "search" && chain(x).find((a) => a.kind === "gen")?.img);
  const kind = x.kind;
  return `<span class="thumb ${kind}">${src ? `<img loading="lazy" src="${src}" alt="" class="img-${x.data.id}">` : icon(kind === "brand" ? "folder" : ["model", "family", "gen"].includes(kind) ? "car" : kind)}</span>`;
}
function entry(x, mixed) {
  const name = mixed ? fullName(x) : x.name;
  let sub = mixed ? join(kinds[x.kind], x.subtitle) : x.subtitle;
  if (x.kind === "gear" && !mixed) {
    const record = x.parent.parent.record;
    sub = join(sub, issuesFor(record, x.data.id).length + " sorun kaydı");
  }
  return `<article class="entry ${x.kind}"><a href="${x.path}" title="${esc(name)}">${thumb(x)}<div class="caption"><strong>${esc(name)}</strong><span>${esc(sub)}</span></div></a>
    ${x.kind === "gear" ? compareButton(x) : ""}${star(x)}</article>`;
}
$("#filter").oninput = () => {
  current.limit = 120;
  drawList();
};
function drawList() {
  const { level, item, limit } = current;
  const terms = norm($("#filter").value.trim()).split(/\s+/).filter(Boolean);
  const rows = terms.length
    ? current.rows.filter((x) => {
        const members =
          x.kind === "family" ? x.children.map((c) => join(c.name, c.data.n, c.data.body)).join(" ") : "";
        const text = norm(join(item ? x.name : fullName(x), x.data.n, x.data.body, x.subtitle, members));
        return terms.every((t) => text.includes(t));
      })
    : current.rows;
  const count = current.count ?? rows.length;
  const { listView, sort } = listHeader(count);
  const sorted = rows.slice();
  if (sort && sort !== "default")
    sorted.sort((a, b) => {
      if (sort === "featured") return a.rank - b.rank;
      if (sort === "size") return b.children.length - a.children.length;
      if (sort === "latest") return (parseInt(b.data.y) || 0) - (parseInt(a.data.y) || 0);
      return (sort === "za" ? -1 : 1) * collator.compare(a.name, b.name);
    });
  if (!count) {
    content.innerHTML = terms.length
      ? empty(
          "Bu klasörde sonuç bulunamadı",
          "Farklı bir kelime deneyin veya üstteki arama kutusundan tüm kataloğu arayın.",
        )
      : level === "favorites"
        ? empty("Henüz favoriniz yok", "Sık kullandığınız klasörleri yıldız simgesiyle kaydedin.", true)
        : level === "recent"
          ? empty("Henüz bir klasör açmadınız", "Gezdiğiniz son 40 öğe burada görünür.", true)
          : empty("Sonuç bulunamadı", "Farklı bir marka, model veya motor kodu deneyin.", true);
    return;
  }
  const mixed = !item && level !== "brands";
  content.innerHTML = `<div class="entries ${listView ? "list" : "grid"} ${mixed ? "mixed" : ""} ${level === "brands" ? "brands" : "vehicles"}">${sorted
    .slice(0, limit)
    .map((x) => entry(x, mixed))
    .join("")}</div>
    ${count > limit ? `<button id="more" class="action">Daha fazla göster (${fmt(count - limit)})</button>` : ""}`;
  if ($("#more"))
    $("#more").onclick = () => {
      current.limit += 120;
      if (level === "search") runSearch();
      else drawList();
    };
}
document.addEventListener("keydown", (e) => {
  if ($("dialog").open) return;
  if (e.key === "Escape") {
    if (document.body.classList.contains("drawer")) return $("#scrim").click();
    if (e.target === $("#filter")) return;
    if (search.value) $("#clear").click();
    search.blur();
    return;
  }
  if (
    (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey)) ||
    (e.key === "/" && e.target.tagName !== "INPUT")
  ) {
    e.preventDefault();
    search.focus();
    search.select();
    return;
  }
  if ((e.target === search || e.target === $("#filter")) && e.key === "Enter") {
    if ($(".entry a")) $(".entry a").click();
    else if (current?.level === "search") current.enter = true;
    return;
  }
  if ((e.target === search || e.target === $("#filter")) && e.key === "ArrowDown") {
    e.preventDefault();
    $(".entry a")?.focus();
    return;
  }
  if (["INPUT", "SELECT"].includes(e.target.tagName) || e.altKey || e.metaKey) return;
  if (e.key === "Backspace") {
    e.preventDefault();
    $("#up").click();
    return;
  }
  const grid = $(".entries");
  if (!grid || !e.key.startsWith("Arrow") || e.target.closest("aside")) return;
  const links = $$(".entry a");
  const cols = grid.classList.contains("list")
    ? 1
    : getComputedStyle(grid).gridTemplateColumns.split(" ").length;
  const inc = { ArrowUp: -cols, ArrowDown: cols, ArrowLeft: -1, ArrowRight: 1 }[e.key];
  const index = links.indexOf(e.target);
  e.preventDefault();
  links[index < 0 ? 0 : Math.min(links.length - 1, Math.max(0, index + inc))]?.focus();
});
function issuesFor(g, modId) {
  return (g.issues || []).filter((x) => !x.mods || x.mods.includes(modId));
}
function notesFor(g, modId) {
  return (g.notes || []).filter((x) => !x.mods || x.mods.includes(modId));
}

/* ---------------- detail ---------------- */

const SEV = { critical: "Kritik", high: "Yüksek", medium: "Orta", low: "Düşük" };
const CAT = {
  motor: "Motor",
  sanziman: "Şanzıman",
  elektronik: "Elektronik",
  sogutma: "Soğutma",
  turbo_enjektor: "Turbo / enjektör",
  yuruyen_suspansiyon: "Yürüyen / süspansiyon",
  ic_mekan: "İç mekân",
  kaporta_boya: "Kaporta / boya",
  fren: "Fren",
  yakit_lpg: "Yakıt / LPG",
  diger: "Diğer",
};
const SCOPE = {
  engine: ["Bu motora özgü", "Kayıtta bu motor (kod, hacim ya da yakıt) açıkça anılıyor."],
  gearbox: ["Bu şanzımana özgü", "Kayıtta bu şanzıman tipi açıkça anılıyor."],
  gen: ["Bu nesil için", "Kayıt bu nesle bağlanmış, belirli bir motor anılmamış."],
  model: ["Model geneli", "Kayıtta nesil belirtilmemiş; modelin tüm nesilleri için anlatılmış olabilir."],
};

function versionInfo(item) {
  const g = item.parent.parent.record,
    e = item.parent.data,
    t = item.data;
  const specs = g.specs[t.id] || [],
    issues = issuesFor(g, t.id),
    notes = notesFor(g, t.id);
  const namedPower = t.title.match(/\((\d+) (?:Hp|HP|bg)\)/);
  const differentPower = namedPower && e.hp && Number(namedPower[1]) !== e.hp;
  const facts = [
    ["Motor kodu", e.code],
    ["Güç", differentPower ? "Kaynak değerleri farklı" : e.hp ? e.hp + " bg" : null],
    ["Yakıt", e.fuel],
    ["Şanzıman", t.n],
    ["Çekiş", t.d],
    ["Üretim", t.review?.reversed_years ? "Kaynak tarihleri çelişkili" : year(t.y)],
  ];
  return { g, e, t, specs, issues, notes, facts };
}
function drawComparison(items) {
  $("#heading").innerHTML = "<h2>Karşılaştır</h2>";
  if (!items.length) {
    content.innerHTML = empty(
      "Karşılaştırma listeniz boş",
      "Bir motorun şanzıman seçeneklerinden en fazla üç versiyon ekleyin.",
      true,
    );
    return;
  }
  const versions = items.map(versionInfo);
  const rows = new Map();
  versions.forEach(({ facts, specs, issues }, i) => {
    for (const [section, pairs] of [["Özet", [...facts, ["Kronik sorun kaydı", issues.length]]], ...specs]) {
      if (!rows.has(section)) rows.set(section, new Map());
      const group = rows.get(section);
      for (const [name, value] of pairs) {
        if (!group.has(name)) group.set(name, Array(items.length).fill(null));
        group.get(name)[i] = value;
      }
    }
  });
  content.innerHTML = `<p>En fazla üç versiyonu karşılaştırabilirsiniz. <a href="#/">Katalogdan ekle</a></p>
    <div class="comparison"><table><thead><tr><th>Versiyon</th>${items.map((x) => `<th><a href="${x.path}">${esc(fullName(x))}</a>${compareButton(x)}</th>`).join("")}</tr></thead>
    <tbody>${[...rows].map(([section, group]) => `<tr><th colspan="${items.length + 1}">${esc(section)}</th></tr>${[...group].map(([name, values]) => `<tr><td>${esc(name)}</td>${values.map((v) => `<td>${esc(v ?? "—")}</td>`).join("")}</tr>`).join("")}`).join("")}</tbody></table></div>`;
}
function renderDetail(item) {
  const { g, e, t, specs, issues, notes, facts } = versionInfo(item);
  content.innerHTML = `<article class="detail">
    <div class="detail-head">
      ${thumb(item.parent.parent)}
      <div><h1>${esc(nameTR(join(g.brand.n + " " + g.n, t.title)))}</h1>
        <p class="sub">${esc(join(year(g.y), g.c))}</p>
        <dl class="facts">${facts
          .filter((f) => f[1])
          .map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`)
          .join("")}</dl>
        <div class="detail-actions">${compareButton(item)}${star(item)}</div>
      </div>
    </div>
    <div class="tabs" role="tablist">
      <button role="tab" data-tab="tech">Teknik bilgiler</button>
      <button role="tab" data-tab="issues">Kronik sorunlar<span class="count">${issues.length}</span></button>
      <button role="tab" data-tab="notes">Motor ve şanzıman notları<span class="count">${notes.length}</span></button>
    </div>
    <section id="tab-body"></section>
  </article>`;

  const body = $("#tab-body");
  const show = (tab) => {
    detailTab = tab;
    main
      .querySelectorAll(".tabs button")
      .forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === tab));
    if (tab === "tech") body.innerHTML = techHTML(specs);
    else if (tab === "issues") drawIssues(body, issues);
    else body.innerHTML = notesHTML(notes);
  };
  main.querySelectorAll(".tabs button").forEach((b) => (b.onclick = () => show(b.dataset.tab)));
  show(detailTab);
}
function techHTML(specs) {
  if (!specs.length)
    return `<div class="empty"><b>Teknik veri yok</b>Bu versiyon için kaynakta teknik bilgi yayımlanmamış.</div>`;
  return `<div class="specs">${specs.map(([sec, rows]) => `<div class="spec-sec"><h3>${esc(sec)}</h3><table>${rows.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join("")}</table></div>`).join("")}</div>`;
}

function drawIssues(body, issues) {
  if (!issues.length) {
    body.innerHTML = `<div class="empty"><b>Kayıtlı kronik sorun yok</b>Yayın arşivinde bu model, nesil ya da motor için bir sorun anlatılmamış. Bu, aracın sorunsuz olduğu anlamına gelmez.</div>`;
    return;
  }
  const cats = [...new Set(issues.map((x) => x.cat))];
  let active = null;
  const draw = () => {
    const list = active ? issues.filter((x) => x.cat === active) : issues;
    const order = ["engine", "gearbox", "gen", "model"];
    const sevRank = { critical: 0, high: 1, medium: 2, low: 3 };
    body.innerHTML =
      `<div class="filters"><button data-c="" class="${active ? "" : "on"}">Tümü (${issues.length})</button>${cats
        .map(
          (c) =>
            `<button data-c="${c}" class="${active === c ? "on" : ""}">${CAT[c] || c} (${issues.filter((x) => x.cat === c).length})</button>`,
        )
        .join("")}</div>` +
      order
        .map((sc) => {
          const g = list
            .filter((x) => x.scope === sc)
            .sort((a, b) => (sevRank[a.sev] ?? 9) - (sevRank[b.sev] ?? 9) || b.cnt - a.cnt);
          if (!g.length) return "";
          return `<div class="issue-group"><h3>${SCOPE[sc][0]}</h3><p>${SCOPE[sc][1]}</p>${g.map(issueHTML).join("")}</div>`;
        })
        .join("");
    body.querySelectorAll(".filters button").forEach(
      (b) =>
        (b.onclick = () => {
          active = b.dataset.c || null;
          draw();
        }),
    );
  };
  draw();
}

function issueHTML(x) {
  const meta = [
    `<span class="sev">${SEV[x.sev] || "Belirsiz"} önem</span>`,
    CAT[x.cat] || x.cat,
    x.km && `Görülme: ${esc(x.km)}`,
    x.gy && `Kayıttaki nesil/yıl: ${esc(x.gy)}`,
    x.et && `Kayıttaki motor/şanzıman: ${esc(x.et)}`,
    x.cnt > 1 && `${x.cnt} yayında anıldı`,
    x.url &&
      `<a href="${esc(x.url)}" target="_blank" rel="noopener">Yayında izle${x.ep ? ` (bölüm ${x.ep})` : ""}</a>`,
  ].filter(Boolean);
  return `<div class="issue ${x.sev || ""}"><span class="bar"></span><div>
    <h4>${esc(x.title)}</h4><p>${esc(x.desc)}</p>
    ${x.cost ? `<div class="fix"><b>Maliyet:</b> ${esc(x.cost)}</div>` : ""}
    ${x.fix ? `<div class="fix"><b>Önlem / çözüm:</b> ${esc(x.fix)}</div>` : ""}
    <div class="meta">${meta.join("<span>·</span>")}</div></div></div>`;
}

const REL = { high: "Güvenilir", medium: "Orta", low: "Sorunlu" };
function notesHTML(notes) {
  if (!notes.length)
    return `<div class="empty"><b>Bu motor ya da şanzıman için not yok</b>Yayın arşivinde bu aktarma organlarıyla eşleşen bir değerlendirme bulunamadı.</div>`;
  const groups = {
    engine: notes.filter((n) => n.type === "engine"),
    transmission: notes.filter((n) => n.type !== "engine"),
  };
  return Object.entries(groups)
    .filter(([, l]) => l.length)
    .map(
      ([k, l]) =>
        `<div class="issue-group"><h3>${k === "engine" ? "Motor" : "Şanzıman"}</h3><p>${
          k === "engine"
            ? "Motor kodu ya da motor adıyla eşleşen değerlendirmeler."
            : "Marka, şanzıman tipi ve vites sayısına göre eşleşen değerlendirmeler. Aynı tipte birden çok şanzıman olabilir."
        }</p>${l
          .map(
            (
              n,
            ) => `<div class="issue ${n.rel === "high" ? "low" : n.rel === "low" ? "critical" : "medium"}"><span class="bar"></span><div>
      <h4>${esc(n.name)}</h4><p>${esc(n.summary)}</p>
      ${n.issues ? `<div class="fix"><b>Bilinen sorunlar:</b> ${esc(n.issues)}</div>` : ""}
      <div class="meta"><span class="sev">${REL[n.rel] || "Değerlendirilmemiş"}</span><span>·</span>${n.cnt} kayıt${
        n.links?.length
          ? `<span>·</span>${n.links.map((u, i) => `<a href="${esc(u[0])}" target="_blank" rel="noopener">Bölüm ${u[1] ?? i + 1}</a>`).join(" ")}`
          : ""
      }</div>
    </div></div>`,
          )
          .join("")}</div>`,
    )
    .join("");
}

load("data/catalog.json").then(initCatalog).catch(fail);
