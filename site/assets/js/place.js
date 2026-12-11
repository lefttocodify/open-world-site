// A jurisdiction's page: its world of cells.
//
// - The world unfolds from the jurisdiction's own dot: the one dot that travelled
//   here from the map becomes its cells.
// - A dot and its card light together, and a label names the dot under the pointer.
// - A card that is opened sends its dot on to the page of its cell.

import { carry, Label, SPRING, still } from "./lib.js";

const world = document.querySelector(".world-place");
const tiles = [...world.querySelectorAll(".tile")];
const label = new Label(world.parentElement);
world.parentElement.style.position = "relative";

function cardOf(tile) {
  return document.getElementById(decodeURIComponent(tile.hash.slice(1)));
}

function unfold() {
  const origin = document.querySelector(".place-dot i").getBoundingClientRect();
  tiles.forEach((tile, index) => {
    const glyph = tile.firstElementChild;
    const box = glyph.getBoundingClientRect();
    const dx = origin.left + origin.width / 2 - (box.left + box.width / 2);
    const dy = origin.top + origin.height / 2 - (box.top + box.height / 2);
    glyph.animate(
      [
        { transform: `translate(${dx}px, ${dy}px) scale(0.4)`, opacity: 0 },
        { opacity: 1, offset: 0.25 },
        { transform: "translate(0, 0) scale(1)", opacity: 1 },
      ],
      { duration: 1000, delay: 120 + index * 14, easing: SPRING, fill: "backwards" },
    );
  });
}

if (!still.matches) {
  unfold();
}

for (const tile of tiles) {
  const card = cardOf(tile);
  const on = () => {
    label.show(tile, [tile.dataset.name, tile.dataset.state]);
    card?.classList.add("is-on");
  };
  const off = () => {
    label.hide();
    card?.classList.remove("is-on");
  };
  tile.addEventListener("pointerenter", on);
  tile.addEventListener("pointerleave", off);
  tile.addEventListener("focus", on);
  tile.addEventListener("blur", off);
  if (card) {
    card.addEventListener("pointerenter", () => tile.classList.add("is-on"));
    card.addEventListener("pointerleave", () => tile.classList.remove("is-on"));
    const link = card.querySelector(".card-act a");
    if (link) {
      carry(link, card.querySelector(".glyph"), "cell-dot");
    }
  }
}
