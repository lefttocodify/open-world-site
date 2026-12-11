// What every page does: copy the line for an agent, and roll the count.

import { still } from "./lib.js";

const COPIED_FOR = 1800;
const ROLL_AFTER = 500;

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

function selectAll(node) {
  const range = document.createRange();
  range.selectNodeContents(node);
  const selection = window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
}

// The primary button: copy the line beside it. The light floods the button while
// it says so, and where the clipboard is refused the line is selected instead.
for (const button of document.querySelectorAll("[data-copy]")) {
  const line = button.closest("[data-prompt]").querySelector(".prompt-line");
  const label = button.querySelector(".copy-label");
  const words = label.textContent;
  let timer = 0;
  button.addEventListener("click", async () => {
    const copied = await copyText(line.textContent);
    if (!copied) {
      selectAll(line);
    }
    button.classList.add("copied");
    label.textContent = copied ? "Copied" : "Selected: now copy it";
    window.clearTimeout(timer);
    timer = window.setTimeout(() => {
      button.classList.remove("copied");
      label.textContent = words;
    }, COPIED_FOR);
  });
}

for (const button of document.querySelectorAll("[data-copy-text]")) {
  const words = button.textContent;
  let timer = 0;
  button.addEventListener("click", async () => {
    const copied = await copyText(button.dataset.copyText);
    button.classList.toggle("copied", copied);
    button.textContent = copied ? "Copied" : button.dataset.copyText;
    window.clearTimeout(timer);
    timer = window.setTimeout(() => {
      button.classList.remove("copied");
      button.textContent = words;
    }, COPIED_FOR);
  });
}

// The count of cells left comes down from the count of all cells, digit by digit:
// the distance it travels is the work done. With nothing done, nothing moves.
function roll(node) {
  const from = node.dataset.roll;
  const to = node.textContent.trim();
  if (from === to || from.length !== to.length || still.matches) {
    return;
  }
  const spoken = document.createElement("span");
  spoken.className = "sr";
  spoken.textContent = to;
  node.replaceChildren(
    spoken,
    ...[...to].map((character, index) => {
      const slot = document.createElement("span");
      slot.setAttribute("aria-hidden", "true");
      if (character === from[index]) {
        slot.textContent = character;
        return slot;
      }
      slot.className = "roll";
      slot.style.setProperty("--wait", `${ROLL_AFTER + index * 50}ms`);
      const now = document.createElement("span");
      now.className = "roll-new";
      now.textContent = character;
      const before = document.createElement("span");
      before.className = "roll-old";
      before.textContent = from[index];
      slot.append(now, before);
      return slot;
    }),
  );
}

for (const node of document.querySelectorAll("[data-roll]")) {
  roll(node);
}

// The field beside the line, on a page without the map: once the typed name is
// one jurisdiction's, the line names it. The map has a field of its own, which
// also marks the dots.
const picker = document.querySelector(".picker");
if (picker && !document.getElementById("map")) {
  const line = picker.closest("[data-prompt]").querySelector(".prompt-line");
  const places = [...document.querySelectorAll("#places option")];
  picker.addEventListener("input", () => {
    const typed = picker.value.trim().toLowerCase();
    const named = places.filter((place) => place.value.toLowerCase() === typed);
    const begun = places.filter((place) => place.value.toLowerCase().startsWith(typed));
    const chosen = named[0] ?? (typed !== "" && begun.length === 1 ? begun[0] : null);
    line.textContent = chosen
      ? `${line.dataset.base}, for the jurisdiction ${chosen.dataset.id}.`
      : `${line.dataset.base}.`;
  });
}
