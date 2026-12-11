// A cell's page: a quote leads to its place in the official text.
//
// Each quote of the rule gets a link. It opens the text the quote is from, brings
// the marked words into view, and darkens the mark for a moment.

function squeeze(text) {
  return text.replace(/\s+/g, " ").trim();
}

function findMark(source, words) {
  return [...source.querySelectorAll("mark")].find((mark) => squeeze(mark.textContent) === words);
}

for (const quote of document.querySelectorAll(".quote[data-cite]")) {
  const key = quote.dataset.cite.replace(/[^A-Za-z0-9]+/g, "-");
  const source = document.getElementById(`source-${key}`);
  const details = source?.querySelector("details");
  if (!details) {
    continue;
  }
  const link = document.createElement("a");
  link.href = `#${source.id}`;
  link.className = "in-text";
  link.textContent = "Find it in the text";
  quote.querySelector("figcaption").append(" · ", link);
  link.addEventListener("click", (event) => {
    event.preventDefault();
    details.open = true;
    const mark = findMark(source, squeeze(quote.querySelector("blockquote").textContent));
    const target = mark ?? source;
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    if (mark) {
      mark.classList.add("is-on");
      window.setTimeout(() => mark.classList.remove("is-on"), 2400);
    }
  });
}
