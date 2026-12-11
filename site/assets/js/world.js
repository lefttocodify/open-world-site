// The home page's map: the world of dots.
//
// - It opens from the logo's round world: the dots start packed into a disc, as
//   in the mark, and travel to their places on the map.
// - A label names the dot under the pointer, and travels with it.
// - The dots near the pointer swell, like a lens, so a crowded region can be read.
// - The field above fills the line to copy, and marks its matches on the map.
// - A dot that is opened travels to the page of its jurisdiction.

import { carry, Label, SPRING, still } from "./lib.js";

const world = document.getElementById("map");
const tiles = [...world.querySelectorAll(".tile")];
const label = new Label(world.parentElement);
const LENS_REACH = 2.6;

function describe(tile) {
  const { name, native, done, of, state, merged } = tile.dataset;
  const count = merged ? `${merged} merged` : null;
  return [name, native, `${done} of ${of} done`, count, state];
}

function centre(tile) {
  const [row, column] = tile.style.gridArea.split("/").map((part) => Number.parseInt(part, 10));
  return { column: column - 0.5, row: row - 0.5 };
}

const places = new Map(tiles.map((tile) => [tile, centre(tile)]));

// The opening: from the logo's disc to the map.
function open() {
  const columns = Number(world.style.getPropertyValue("--cols"));
  const rows = Number(world.style.getPropertyValue("--rows"));
  const step = world.clientWidth / columns;
  const middle = { column: columns / 2, row: rows / 2 };
  const reach = Math.ceil(Math.sqrt(tiles.length));
  const disc = [];
  for (let column = -reach; column <= reach; column++) {
    for (let row = -reach; row <= reach; row++) {
      disc.push({ column, row, far: Math.hypot(column + 0.5, row + 0.5) });
    }
  }
  disc.sort((a, b) => a.far - b.far);
  // Pair the dots with the disc's places from left to right, so that each dot
  // moves mostly sideways and the world unfolds without crossing itself.
  const seats = disc.slice(0, tiles.length).sort((a, b) => a.column - b.column || a.row - b.row);
  const order = [...tiles].sort((a, b) => {
    const p = places.get(a);
    const q = places.get(b);
    return p.column - q.column || p.row - q.row;
  });
  order.forEach((tile, index) => {
    const from = seats[index];
    const to = places.get(tile);
    const dx = (middle.column + from.column + 0.5 - to.column) * step;
    const dy = (middle.row + from.row + 0.5 - to.row) * step;
    tile.firstElementChild.animate(
      [{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "translate(0, 0)" }],
      { duration: 1500, delay: 700 + from.far * 34, easing: SPRING, fill: "backwards" },
    );
  });
  document.documentElement.classList.remove("opening");
  try {
    window.sessionStorage.setItem("owl-opened", "yes");
  } catch {
    // Without storage, the opening plays on each visit.
  }
}

if (document.documentElement.classList.contains("opening")) {
  open();
}

// The lens: dots near the pointer swell, the nearer the more.
let swollen = [];

function lens(event) {
  const box = world.getBoundingClientRect();
  const step = box.width / Number(world.style.getPropertyValue("--cols"));
  const column = (event.clientX - box.left) / step;
  const row = (event.clientY - box.top) / step;
  const next = [];
  for (const [tile, place] of places) {
    const far = Math.hypot(place.column - column, place.row - row);
    if (far < LENS_REACH) {
      tile.style.setProperty("--lens", ((1 - far / LENS_REACH) ** 2).toFixed(3));
      next.push(tile);
    }
  }
  for (const tile of swollen) {
    if (!next.includes(tile)) {
      tile.style.removeProperty("--lens");
    }
  }
  swollen = next;
}

function rest() {
  for (const tile of swollen) {
    tile.style.removeProperty("--lens");
  }
  swollen = [];
  label.hide();
}

if (window.matchMedia("(hover: hover)").matches) {
  world.addEventListener("pointermove", (event) => {
    if (!still.matches) {
      lens(event);
    }
    const tile = event.target.closest(".tile");
    if (tile) {
      label.show(tile, describe(tile));
    }
  });
  world.addEventListener("pointerleave", rest);
}

for (const tile of tiles) {
  tile.addEventListener("focus", () => label.show(tile, describe(tile)));
  tile.addEventListener("blur", () => label.hide());
  carry(tile, tile.firstElementChild, "place-dot");
}

// On a touch screen a dot is too small to hit: a touch picks the nearest dot and
// names it, and a second touch on it opens it.
let picked = null;

world.addEventListener("click", (event) => {
  if (event.pointerType !== "touch") {
    return;
  }
  const box = world.getBoundingClientRect();
  const step = box.width / Number(world.style.getPropertyValue("--cols"));
  const column = (event.clientX - box.left) / step;
  const row = (event.clientY - box.top) / step;
  let nearest = null;
  let least = 2.5;
  for (const [tile, place] of places) {
    const far = Math.hypot(place.column - column, place.row - row);
    if (far < least) {
      least = far;
      nearest = tile;
    }
  }
  if (nearest && nearest === picked) {
    if (event.target.closest(".tile") !== nearest) {
      nearest.click();
    }
    return;
  }
  event.preventDefault();
  picked?.classList.remove("is-on");
  picked = nearest;
  if (nearest) {
    nearest.classList.add("is-on");
    label.show(nearest, [...describe(nearest), "Touch again to open"]);
  } else {
    label.hide();
  }
});

// The field: it marks the jurisdictions whose names match, and fills the line to
// copy once one name is chosen. Enter opens the one that is chosen.
const picker = document.querySelector(".picker");
const line = document.querySelector(".prompt-line");

function search() {
  const typed = picker.value.trim().toLowerCase();
  let chosen = null;
  let matches = 0;
  for (const tile of tiles) {
    const name = tile.dataset.name.toLowerCase();
    const native = (tile.dataset.native ?? "").toLowerCase();
    const hit =
      typed !== "" &&
      (name.includes(typed) || native.includes(typed) || tile.dataset.id.toLowerCase() === typed);
    tile.classList.toggle("is-on", hit);
    if (hit) {
      matches += 1;
      if (name === typed || matches === 1) {
        chosen = name === typed || !chosen ? tile : chosen;
      }
    }
  }
  if (matches !== 1 && chosen?.dataset.name.toLowerCase() !== typed) {
    chosen = null;
  }
  world.classList.toggle("is-searching", typed !== "");
  line.textContent = chosen
    ? `${line.dataset.base}, for the jurisdiction ${chosen.dataset.id}.`
    : `${line.dataset.base}.`;
  if (chosen) {
    label.show(chosen, describe(chosen));
  } else {
    label.hide();
  }
  return chosen;
}

if (picker) {
  picker.addEventListener("input", search);
  picker.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      search()?.click();
    }
  });
}
