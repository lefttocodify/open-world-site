// What the page scripts share: whether to move at all, a spring, and the label
// that follows the pointer over a figure of dots.

export const still = window.matchMedia("(prefers-reduced-motion: reduce)");

// The same curves as the style sheet's --spring and --spring-bouncy, read from it
// so that scripts and styles move alike.
const styles = getComputedStyle(document.documentElement);
export const SPRING = styles.getPropertyValue("--spring").trim() || "ease-out";
export const SPRING_BOUNCY = styles.getPropertyValue("--spring-bouncy").trim() || "ease-out";

// A value that follows its target on a damped spring, one step for each frame.
export class Spring {
  constructor(stiffness = 220, damping = 24) {
    this.stiffness = stiffness;
    this.damping = damping;
    this.value = 0;
    this.target = 0;
    this.velocity = 0;
  }

  jump(value) {
    this.value = value;
    this.target = value;
    this.velocity = 0;
  }

  step(seconds) {
    const force = (this.target - this.value) * this.stiffness - this.velocity * this.damping;
    this.velocity += force * seconds;
    this.value += this.velocity * seconds;
  }

  get resting() {
    return Math.abs(this.target - this.value) < 0.05 && Math.abs(this.velocity) < 0.05;
  }
}

// The label over a figure of dots. It is one element that travels from dot to dot
// on a spring, so the eye can follow it. It only ever changes its transform.
export class Label {
  constructor(stage) {
    this.stage = stage;
    this.node = document.createElement("div");
    this.node.className = "world-label";
    this.node.setAttribute("aria-hidden", "true");
    stage.append(this.node);
    this.x = new Spring();
    this.y = new Spring();
    this.shown = false;
    this.frame = 0;
    this.last = 0;
  }

  // Show lines of text over an element of the stage: the first line is the name.
  show(anchor, lines) {
    this.node.replaceChildren(
      ...lines.filter(Boolean).map((line, index) => {
        const part = document.createElement(index === 0 ? "b" : "span");
        part.textContent = line;
        return part;
      }),
    );
    const box = this.stage.getBoundingClientRect();
    const dot = anchor.getBoundingClientRect();
    const width = this.node.offsetWidth;
    const height = this.node.offsetHeight;
    let x = dot.left - box.left + dot.width / 2 - width / 2;
    let y = dot.top - box.top - height - 10;
    x = Math.max(0, Math.min(box.width - width, x));
    if (dot.top - height - 14 < 0) {
      y = dot.bottom - box.top + 10;
    }
    this.x.target = x;
    this.y.target = y;
    if (!this.shown || still.matches) {
      this.x.jump(x);
      this.y.jump(y);
      this.place();
    }
    this.shown = true;
    this.node.classList.add("is-shown");
    this.run();
  }

  hide() {
    this.shown = false;
    this.node.classList.remove("is-shown");
  }

  place() {
    this.node.style.transform = `translate(${this.x.value.toFixed(1)}px, ${this.y.value.toFixed(1)}px)`;
  }

  run() {
    if (this.frame) {
      return;
    }
    this.last = performance.now();
    const tick = (now) => {
      const seconds = Math.min(0.032, (now - this.last) / 1000);
      this.last = now;
      this.x.step(seconds);
      this.y.step(seconds);
      this.place();
      this.frame = this.x.resting && this.y.resting ? 0 : requestAnimationFrame(tick);
    };
    this.frame = requestAnimationFrame(tick);
  }
}

// Call a function once, the first time an element comes into view.
export function onceSeen(element, callback) {
  const watcher = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        watcher.disconnect();
        callback();
      }
    },
    { threshold: 0.25 },
  );
  watcher.observe(element);
}

// Before the browser leaves for a link's page, name the dot that travels there.
export function carry(link, dot, name) {
  link.addEventListener("click", () => {
    for (const other of document.querySelectorAll("[data-carried]")) {
      other.style.viewTransitionName = "";
      other.removeAttribute("data-carried");
    }
    dot.style.viewTransitionName = name;
    dot.setAttribute("data-carried", "");
  });
}
