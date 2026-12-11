// Compare: the same answers as a map, as charts of dots and as a table.
//
// - One jurisdiction is one dot in every view. Pointing at it in any view marks it
//   in all of them, and a label names it.
// - The first time a chart comes into view, its dots travel down from their
//   places on the map, so the reader sees that they are the same dots.
// - The map can show any one part of the answer: a quantity by the size of the
//   dot, a choice by its shape.
// - The table sorts by any column and filters by name.

import { carry, Label, onceSeen, SPRING, still } from "./lib.js";

const world = document.getElementById("answers-map");
const mapTiles = new Map(
  [...world.querySelectorAll(".tile")].map((tile) => [tile.dataset.id, tile]),
);
const charts = [...document.querySelectorAll(".chart[data-facet], .chart[data-form='timeline']")];
const table = document.querySelector(".answers");
const mapLabel = new Label(world.parentElement);
world.parentElement.style.position = "relative";

// Marking one jurisdiction everywhere.
function mark(id, on) {
  for (const node of document.querySelectorAll(`[data-id="${CSS.escape(id)}"]`)) {
    node.classList.toggle("is-on", on);
  }
  world.classList.toggle("is-linked", on && mapTiles.get(id)?.classList.contains("has"));
}

for (const tile of mapTiles.values()) {
  const on = () => {
    mapLabel.show(tile, tile.dataset.tip.split(" · "));
    mark(tile.dataset.id, true);
  };
  const off = () => {
    mapLabel.hide();
    mark(tile.dataset.id, false);
  };
  tile.addEventListener("pointerenter", on);
  tile.addEventListener("pointerleave", off);
  tile.addEventListener("focus", on);
  tile.addEventListener("blur", off);
  if (tile.classList.contains("has")) {
    carry(tile, tile.firstElementChild, "cell-dot");
  }
}

for (const chart of charts) {
  chart.style.position = "relative";
  const label = new Label(chart);
  for (const point of chart.querySelectorAll(".pt")) {
    const on = () => {
      label.show(point, point.dataset.tip.split(" · "));
      chart.classList.add("is-linked");
      mark(point.dataset.id, true);
    };
    const off = () => {
      label.hide();
      chart.classList.remove("is-linked");
      mark(point.dataset.id, false);
    };
    point.addEventListener("pointerenter", on);
    point.addEventListener("pointerleave", off);
    point.addEventListener("focus", on);
    point.addEventListener("blur", off);
    carry(point, point, "cell-dot");
  }

  // The dots come down from the map.
  if (!still.matches) {
    onceSeen(chart, () => {
      const points = [...chart.querySelectorAll(".pt")];
      points.forEach((point, index) => {
        const tile = mapTiles.get(point.dataset.id)?.firstElementChild;
        if (!tile) {
          return;
        }
        const from = tile.getBoundingClientRect();
        const to = point.getBoundingClientRect();
        const dx = from.left + from.width / 2 - (to.left + to.width / 2);
        const dy = from.top + from.height / 2 - (to.top + to.height / 2);
        point.animate(
          [
            { transform: `translate(${dx}px, ${dy}px)`, opacity: 0 },
            { opacity: 1, offset: 0.2 },
            { transform: "translate(0, 0)", opacity: 1 },
          ],
          { duration: 1600, delay: 120 + index * 22, easing: SPRING, fill: "backwards" },
        );
      });
    });
  }
}

if (table) {
  for (const row of table.tBodies[0].rows) {
    row.addEventListener("pointerenter", () => mark(row.dataset.id, true));
    row.addEventListener("pointerleave", () => mark(row.dataset.id, false));
  }
}

// A deep answer opens to its tree. The tree is on the cell's own page, and is
// read from there when the answer is first opened, so that the table does not
// carry the tree of every jurisdiction. If the page cannot be read, the link to
// it stays.
const cellPages = new Map();

function cellPage(address) {
  if (!cellPages.has(address)) {
    cellPages.set(
      address,
      fetch(address)
        .then((response) => (response.ok ? response.text() : Promise.reject(response.status)))
        .then((text) => new DOMParser().parseFromString(text, "text/html")),
    );
  }
  return cellPages.get(address);
}

function unfold(folded) {
  const more = folded.querySelector(".folded-more");
  const link = new URL(more.querySelector("a").href);
  cellPage(link.origin + link.pathname)
    .then((page) => {
      const part = page.getElementById(link.hash.slice(1));
      const tree = (part?.querySelector(":scope > dd") ?? part)?.firstElementChild;
      if (tree) {
        more.before(document.importNode(tree, true));
      }
    })
    .catch(() => {
      delete folded.dataset.read;
    });
}

table?.addEventListener(
  "toggle",
  (event) => {
    const folded = event.target;
    if (folded.matches?.(".folded") && folded.open && !folded.dataset.read) {
      folded.dataset.read = "yes";
      unfold(folded);
    }
  },
  true,
);

// The map shows one part of the answer at a time.
function showOnMap(chart) {
  for (const tile of mapTiles.values()) {
    tile.style.removeProperty("--m");
    tile.className = tile.className.replace(/\bc-\d\b|\bis-out\b/g, "").trim();
  }
  if (!chart) {
    return;
  }
  const shown = new Set();
  for (const point of chart.querySelectorAll(".pt")) {
    const tile = mapTiles.get(point.dataset.id);
    if (!tile) {
      continue;
    }
    if (point.dataset.m !== undefined) {
      tile.style.setProperty("--m", point.dataset.m);
      shown.add(tile);
    } else if (point.dataset.c !== undefined) {
      tile.classList.add(`c-${Math.min(5, Number(point.dataset.c))}`);
      shown.add(tile);
    }
  }
  for (const tile of mapTiles.values()) {
    if (tile.classList.contains("has") && !shown.has(tile)) {
      tile.classList.add("is-out");
    }
  }
}

const mapTools = document.querySelector("[data-map-tools]");
const faceted = charts.filter((chart) => chart.dataset.facet);
if (mapTools && faceted.length > 0) {
  const lead = document.createElement("span");
  lead.className = "label";
  lead.textContent = "Show on the map";
  const buttons = [null, ...faceted].map((chart) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "chip";
    button.textContent = chart
      ? chart.querySelector(".chart-title").textContent
      : "The kind of answer";
    button.setAttribute("aria-pressed", String(chart === null));
    button.addEventListener("click", () => {
      for (const other of buttons) {
        other.setAttribute("aria-pressed", String(other === button));
      }
      showOnMap(chart);
    });
    return button;
  });
  mapTools.append(lead, ...buttons);
  mapTools.hidden = false;
}

// The table: sort by a column, and filter by name.
if (table) {
  const body = table.tBodies[0];
  const heads = [...table.tHead.rows[0].cells];
  heads.forEach((head, column) => {
    head.tabIndex = 0;
    const sort = () => {
      const down = head.getAttribute("aria-sort") === "ascending";
      for (const other of heads) {
        other.removeAttribute("aria-sort");
      }
      head.setAttribute("aria-sort", down ? "descending" : "ascending");
      const rows = [...body.rows].sort((a, b) =>
        a.cells[column].dataset.key.localeCompare(b.cells[column].dataset.key, "en", {
          numeric: true,
        }),
      );
      body.append(...(down ? rows.reverse() : rows));
    };
    head.addEventListener("click", sort);
    head.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        sort();
      }
    });
  });

  const slot = document.querySelector("[data-table-filter]");
  const field = document.createElement("input");
  field.type = "search";
  field.className = "picker";
  field.placeholder = "Filter by name";
  field.setAttribute("aria-label", "Filter the table by the name of a jurisdiction");
  field.addEventListener("input", () => {
    const typed = field.value.trim().toLowerCase();
    for (const row of body.rows) {
      row.hidden = !row.cells[0].dataset.key.toLowerCase().includes(typed);
    }
  });
  slot?.append(field);
}
