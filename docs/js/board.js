// The chessboard: draws a position, and reports moves made by dragging or by two clicks.
import { LABELS, badge } from "./labels.js?v=f9132303d4";

const FILES = "abcdefgh";
const NAMES = { p: "pawn", n: "knight", b: "bishop", r: "rook", q: "queen", k: "king" };

export function readFen(fen) {
  const pieces = new Map();
  fen.split(" ")[0].split("/").forEach((row, index) => {
    let file = 0;
    for (const symbol of row) {
      if (/\d/.test(symbol)) file += Number(symbol);
      else pieces.set(FILES[file++] + (8 - index), (symbol < "a" ? "w" : "b") + symbol.toUpperCase());
    }
  });
  return pieces;
}

export class Board {
  constructor(element, onMove) {
    this.element = element;
    this.onMove = onMove;
    this.orientation = "white";
    this.pieces = new Map(); // square -> { code, node }
    this.legal = { moves: {}, promotions: [] };
    element.innerHTML = `<div class="marks"></div><div class="men"></div>
      <svg class="arrows" viewBox="0 0 8 8" aria-hidden="true"></svg><div class="over"></div>`;
    [this.marks, this.men, this.arrows, this.over] = element.children;
    element.addEventListener("pointerdown", (event) => this.press(event));
    element.addEventListener("pointermove", (event) => this.drag(event));
    element.addEventListener("pointerup", (event) => this.release(event));
    element.addEventListener("pointercancel", () => this.letGo());
  }

  place(square) {
    const file = FILES.indexOf(square[0]);
    const rank = Number(square[1]) - 1;
    return this.orientation === "white" ? [file, 7 - rank] : [7 - file, rank];
  }

  squareAt(event) {
    const box = this.element.getBoundingClientRect();
    const x = Math.floor(((event.clientX - box.left) / box.width) * 8);
    const y = Math.floor(((event.clientY - box.top) / box.height) * 8);
    if (x < 0 || x > 7 || y < 0 || y > 7) return null;
    return this.orientation === "white" ? FILES[x] + (8 - y) : FILES[7 - x] + (y + 1);
  }

  // view: { fen, move: {from, to, label}, arrow: uci, check: square }
  show(view) {
    this.letGo();
    this.view = view;
    this.legal = { moves: {}, promotions: [] };
    this.selected = null;
    this.movePieces(readFen(view.fen));
    this.paint();
  }

  allow(legal) {
    this.legal = legal;
    this.paint();
  }

  flip(orientation) {
    this.orientation = orientation;
    if (this.view) this.show(this.view);
  }

  movePieces(next) {
    const spare = [];
    for (const [square, piece] of this.pieces) {
      if (next.get(square) !== piece.code) {
        spare.push({ square, ...piece });
        this.pieces.delete(square);
      }
    }
    for (const [square, code] of next) {
      let piece = this.pieces.get(square);
      if (!piece) {
        // Reuse the same kind of piece that just left another square, so that it slides.
        const index = spare.findIndex((item) => item.code === code);
        const node = index >= 0 ? spare.splice(index, 1)[0].node : this.newPiece(code);
        piece = { code, node };
        this.pieces.set(square, piece);
      }
      const [x, y] = this.place(square);
      piece.node.style.transform = `translate(${x * 100}%, ${y * 100}%)`;
    }
    for (const { node } of spare) node.remove();
  }

  newPiece(code) {
    const node = document.createElement("img");
    node.src = `assets/pieces/${code}.svg`;
    node.alt = `${code[0] === "w" ? "white" : "black"} ${NAMES[code[1].toLowerCase()]}`;
    node.draggable = false;
    this.men.append(node);
    return node;
  }

  paint() {
    if (!this.view) return;
    const mark = (square, kind, color) => {
      const [x, y] = this.place(square);
      return `<i class="${kind}" style="left:${x * 12.5}%;top:${y * 12.5}%${color ? `;--tint:${color}` : ""}"></i>`;
    };
    const { move, arrow, check } = this.view;
    let marks = "";
    if (move) {
      const color = move.label ? LABELS[move.label].color : "#d9b44a";
      marks += mark(move.from, "tint", color) + mark(move.to, "tint", color);
    }
    if (check) marks += mark(check, "check");
    if (this.selected) {
      marks += mark(this.selected, "selected");
      for (const target of this.legal.moves[this.selected] ?? []) {
        marks += mark(target, this.pieces.has(target) ? "take" : "dot");
      }
    }
    const white = this.orientation === "white";
    for (let i = 0; i < 8; i++) {
      marks += `<b class="file ${i % 2 ? "on-light" : "on-dark"}" style="left:${i * 12.5}%">${FILES[white ? i : 7 - i]}</b>`;
      marks += `<b class="rank ${i % 2 ? "on-dark" : "on-light"}" style="top:${i * 12.5}%">${white ? 8 - i : i + 1}</b>`;
    }
    this.marks.innerHTML = marks;

    this.arrows.innerHTML = arrow ? this.drawArrow(arrow) : "";
    if (move?.label) {
      const [x, y] = this.place(move.to);
      this.over.innerHTML = `<span class="on-board" style="left:${(x + 1) * 12.5}%;top:${y * 12.5}%">${badge(move.label)}</span>`;
      this.over.firstChild.classList.toggle("at-right", x === 7);
      this.over.firstChild.classList.toggle("at-top", y === 0);
    } else this.over.innerHTML = "";
  }

  drawArrow(uci) {
    const [x1, y1] = this.place(uci.slice(0, 2)).map((v) => v + 0.5);
    const [x2, y2] = this.place(uci.slice(2, 4)).map((v) => v + 0.5);
    const length = Math.hypot(x2 - x1, y2 - y1);
    const [ux, uy] = [(x2 - x1) / length, (y2 - y1) / length];
    const point = (along, aside) => `${x1 + ux * along - uy * aside},${y1 + uy * along + ux * aside}`;
    const head = length - 0.42;
    return `<polygon points="${[point(0.3, 0.085), point(head, 0.085), point(head, 0.24), point(length - 0.02, 0),
      point(head, -0.24), point(head, -0.085), point(0.3, -0.085)].join(" ")}"/>`;
  }

  press(event) {
    if (event.button !== 0 || this.choosing) return;
    const square = this.squareAt(event);
    if (!square) return;
    if (this.selected && this.legal.moves[this.selected]?.includes(square)) {
      this.attempt(this.selected, square);
      return;
    }
    if (!this.legal.moves[square]) {
      this.selected = null;
      this.paint();
      return;
    }
    event.preventDefault();
    this.held = { square, node: this.pieces.get(square).node, x: event.clientX, y: event.clientY,
      again: this.selected === square, id: event.pointerId };
    this.selected = square;
    this.element.setPointerCapture(event.pointerId);
    this.paint();
  }

  drag(event) {
    const held = this.held;
    if (!held || event.pointerId !== held.id) return;
    if (!held.moving && Math.hypot(event.clientX - held.x, event.clientY - held.y) < 5) return;
    held.moving = true;
    held.node.classList.add("held");
    const box = this.element.getBoundingClientRect();
    const size = box.width / 8;
    held.node.style.transform =
      `translate(${event.clientX - box.left - size / 2}px, ${event.clientY - box.top - size / 2}px) scale(1.12)`;
  }

  release(event) {
    const held = this.held;
    if (!held || event.pointerId !== held.id) return;
    const target = this.squareAt(event);
    this.letGo();
    if (held.moving && target && this.legal.moves[held.square]?.includes(target)) {
      this.attempt(held.square, target);
    } else if (held.again && !held.moving) {
      this.selected = null;
      this.paint();
    }
  }

  letGo() {
    const held = this.held;
    if (!held) return;
    this.held = null;
    held.node.classList.remove("held");
    const [x, y] = this.place(held.square);
    held.node.style.transform = `translate(${x * 100}%, ${y * 100}%)`;
  }

  async attempt(from, to) {
    this.selected = null;
    this.paint();
    let uci = from + to;
    if (this.legal.promotions.includes(uci)) {
      const piece = await this.choosePromotion(from, to);
      if (!piece) return;
      uci += piece;
    }
    this.onMove(uci);
  }

  choosePromotion(from, to) {
    const side = this.pieces.get(from).code[0];
    const [x, y] = this.place(to);
    const menu = document.createElement("div");
    menu.className = "promotion";
    menu.style.left = `${x * 12.5}%`;
    menu.style[y === 0 ? "top" : "bottom"] = "0";
    menu.innerHTML = ["q", "n", "r", "b"].map((piece) =>
      `<button data-piece="${piece}" aria-label="Promote to ${NAMES[piece]}"><img src="assets/pieces/${side}${piece.toUpperCase()}.svg" alt=""></button>`).join("");
    this.element.append(menu);
    this.choosing = true;
    menu.querySelector("button").focus();
    return new Promise((resolve) => {
      const close = (value) => {
        document.removeEventListener("pointerdown", outside, true);
        document.removeEventListener("keydown", escape, true);
        menu.remove();
        this.choosing = false;
        resolve(value);
      };
      const outside = (event) => {
        if (menu.contains(event.target)) return;
        event.stopPropagation();
        close(null);
      };
      const escape = (event) => {
        if (event.key === "Escape") close(null);
        if (event.key !== "Tab" && event.key !== "Enter" && event.key !== " ") event.stopPropagation();
      };
      menu.addEventListener("click", (event) => close(event.target.closest("button")?.dataset.piece ?? null));
      document.addEventListener("pointerdown", outside, true);
      document.addEventListener("keydown", escape, true);
    });
  }
}
