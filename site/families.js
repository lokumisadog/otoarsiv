"use strict";

// A catalog "generation" can represent a body, market, door count or facelift.
// Group within one model only. Keep records without a shared identifier separate.
const romanNesil = "I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX".split(" ");
const bodyBeforeNumber =
  /^(?:(?:Mk|MK|Mark|Sedan|Hatchback|Hatch|Wagon|Station Wagon|Touring Sports|Compact|FX Compact|Coupe|Convertible|Cabriolet|Cabrio|Turnier|Tourer|Sportwagon|Sportback|Sport Combi|SW|Axio|Fielder) )?([IVX]+)(?: |$)/;

function generationLabel(brand, model, g) {
  const prefix = g.n.split("(")[0].trim();
  if (prefix.toLowerCase().startsWith(model.n.toLowerCase() + " ")) {
    const tail = prefix.slice(model.n.length).trim();
    const number = tail.match(bodyBeforeNumber)?.[1];
    if (romanNesil.includes(number)) {
      // The US Escort has a separate generation numbering scheme.
      const region = brand.n === "Ford" && model.n === "Escort" && /\(USA\)/.test(g.n) ? " (USA)" : "";
      return model.n + " " + number + region;
    }
    if (brand.n === "Opel" && /^[A-L](?: |$)/.test(tail)) return model.n + " " + tail[0];
  }
  const code = (g.c || "")
    .split(/[,;]/)[0]
    .replace(/\s+(?:LCI|facelift).*$/i, "")
    .trim();
  // Only recognizable chassis codes, never door counts, standalone years or market names.
  if (!/^(?:[A-Z]{1,3}\d{1,3}[A-Z]?|\d[A-Z]{1,2})(?:\.\d+)?$/i.test(code)) return null;
  if (brand.n === "Mercedes-Benz" && /^[A-Z]{1,2}\d{3}$/.test(code)) {
    return model.n + " " + code.slice(-3);
  }
  return model.n + " " + code;
}

function groupGenerations(brand, model) {
  const groups = new Map();
  for (const g of model.g) {
    const label = generationLabel(brand, model, g);
    const key = label || g.id;
    if (!groups.has(key)) groups.set(key, { id: g.id, n: label || g.n, y: g.y, variants: [] });
    const family = groups.get(key);
    family.variants.push(g);
    family.id = Math.min(family.id, g.id);
  }
  for (const family of groups.values()) {
    if (family.variants.length === 1) {
      family.n = family.variants[0].n;
      continue;
    }
    const ranges = family.variants.map((g) => g.y.match(/^(\d{4})(?:\s*-\s*(\d{4})?)?$/)).filter(Boolean);
    if (ranges.length) {
      const start = Math.min(...ranges.map((r) => +r[1]));
      const open = ranges.some((r) => r[0].trim().endsWith("-"));
      const end = Math.max(...ranges.map((r) => +(r[2] || r[1])));
      family.y = open ? start + " -" : start === end ? "" + start : start + " - " + end;
    }
  }
  return [...groups.values()];
}

if (typeof module !== "undefined") module.exports = { groupGenerations };
