// Runs before the first paint, so it is small and loads in the head.
//
// It does two things that cannot wait for the other scripts. It hides the map's
// dots for the moment before their opening motion, so they never flash in place
// first. And when the browser carries a dot from one page to the next, it names
// the dot on the page being shown: the map's dot for the jurisdiction just left,
// or a jurisdiction's card for the cell just left.
(() => {
  const root = document.documentElement;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let played = true;
  try {
    played = window.sessionStorage.getItem("owl-opened") === "yes";
  } catch {
    played = true;
  }
  if (!still && !played) {
    root.classList.add("opening");
    // If the map's script never runs, show the dots anyway.
    window.setTimeout(() => root.classList.remove("opening"), 2500);
  }

  window.addEventListener("pagereveal", (event) => {
    const from = window.navigation?.activation?.from?.url;
    if (!event.viewTransition || !from) {
      return;
    }
    const path = new URL(from).pathname;
    const place = path.match(/\/jurisdictions\/(.+?)\/(?:index\.html)?$/);
    const cell = path.match(/\/cells\/(.+)\/([^/]+)\/(?:index\.html)?$/);
    let target = null;
    let name = "";
    if (place) {
      const tile = document.querySelector(`#map .tile[data-id="${CSS.escape(place[1])}"] i`);
      target = tile;
      name = "place-dot";
    } else if (cell) {
      const card = document.getElementById(cell[2]);
      const dot = document.querySelector(`.pt[data-id="${CSS.escape(cell[1])}"]`);
      target = card?.querySelector(".glyph") ?? dot;
      name = "cell-dot";
    }
    if (target) {
      target.style.viewTransitionName = name;
      event.viewTransition.finished.finally(() => {
        target.style.viewTransitionName = "";
      });
    }
  });
})();
