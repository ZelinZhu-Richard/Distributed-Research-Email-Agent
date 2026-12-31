// Textures for the dashboard, from Canvas UI (https://canvasui.dev). Each one is optional:
// without WebGL2 the page keeps its plain colors.

import { createCanvas, type CanvasOptions } from "./canvasui/CanvasVanilla";

// Shadows are a cool ink grey, so grain and fibers sit in the page's blue palette.
const LETTER: CanvasOptions = {
  preset: "paper",
  layer: "background",
  color: "#fefefe",
  shadow: "#a7afc2",
  roughness: 0.24,
  fiber: 0.26,
  fiberSize: 0.45,
  wrinkles: 0.05,
  angle: 130,
  interactive: true,
  radius: 520,
  glow: 0.5,
};

const DESK: CanvasOptions = {
  preset: "linen",
  layer: "background",
  color: "#e7ecf3",
  shadow: "#a3acbf",
  weave: 0.35,
  weaveSize: 2.2,
  slub: 0.25,
  roughness: 0.12,
  fiber: 0.08,
  angle: 130,
  interactive: false,
};

function backdrop(host: HTMLElement, className: string, options: CanvasOptions): (() => void) | null {
  const output = document.createElement("canvas");
  output.className = className;
  output.setAttribute("aria-hidden", "true");
  host.prepend(output);
  const texture = createCanvas({ output }, options);
  if (!texture) {
    output.remove();
    return null;
  }
  return () => {
    texture.destroy();
    output.remove();
  };
}

/** Lays letter paper behind an email. Returns a function that removes it. */
export function paperSheet(sheet: HTMLElement): () => void {
  const remove = backdrop(sheet, "paper", LETTER);
  if (!remove) return () => {};
  sheet.classList.add("on-paper");
  return () => {
    remove();
    sheet.classList.remove("on-paper");
  };
}

/** Covers the desk behind the whole page with a fine linen weave. */
export function linenDesk(): void {
  if (backdrop(document.body, "linen", DESK)) document.body.classList.add("on-linen");
}
