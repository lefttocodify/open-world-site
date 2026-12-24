// The findings of an audit, as fields of dots.
//
// A program read the laws one after another, so the dots of a field arrive one
// after another, in reading order, the first time the field is seen. Without this
// script, or with reduced motion, every dot is in its place from the start.

import { onceSeen, SPRING_BOUNCY, still } from "./lib.js";

const SWEEP = 1100;

function arrive(field) {
  const dots = [...field.children];
  field.classList.remove("is-waiting");
  dots.forEach((dot, index) => {
    dot.animate([{ transform: "scale(0)" }, { transform: "scale(1)" }], {
      duration: 620,
      delay: (index / dots.length) * SWEEP,
      easing: SPRING_BOUNCY,
      fill: "backwards",
    });
  });
}

if (!still.matches) {
  for (const field of document.querySelectorAll("[data-field]")) {
    field.classList.add("is-waiting");
    onceSeen(field, () => arrive(field));
  }
}
