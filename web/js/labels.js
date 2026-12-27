// The eleven move labels: name, colour, sentence, meaning and badge drawing.
const text = (glyph, size = 15) =>
  `<text x="12" y="${12 + size * 0.34}" text-anchor="middle" font-size="${size}" font-weight="800" fill="#fff" letter-spacing="-.5">${glyph}</text>`;
const stroke = (d, width = 2.6) =>
  `<path d="${d}" fill="none" stroke="#fff" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"/>`;

export const LABELS = {
  brilliant: { name: "Brilliant", color: "#14a89d", says: "is brilliant", means: "A piece sacrifice that is the best move or nearly so, in a game that wasn't already won",
    badge: text("!!", 16) },
  great: { name: "Great", color: "#4a86c5", says: "is a great move", means: "The only good move when the game hangs on it",
    badge: text("!", 17) },
  tricky: { name: "Tricky", color: "#7d5fe0", says: "is tricky", means: "A Good move or an Inaccuracy that sets a trap with one good way out",
    badge: text("!?") },
  best: { name: "Best", color: "#5f9e3a", says: "is the best move", means: "Stockfish's first choice",
    badge: '<path d="M12 5.2l2 4.5 4.9.5-3.7 3.3 1.1 4.8L12 15.8l-4.3 2.5 1.1-4.8-3.7-3.3 4.9-.5z" fill="#fff"/>' },
  excellent: { name: "Excellent", color: "#5f9e3a", says: "is excellent", means: "Costs up to 2% of your winning chances",
    badge: '<path d="M6 11.2h2.6V18H6zM9.8 11l2.7-5.6c1.3 0 2 .9 1.8 2.1l-.4 2.4h3.3c1 0 1.7.9 1.5 1.9l-.9 4.6c-.2.9-.9 1.6-1.9 1.6H9.8z" fill="#fff"/>' },
  good: { name: "Good", color: "#6f9a75", says: "is good", means: "Costs 2 to 5%",
    badge: stroke("M7 12.6l3.4 3.4L17 8.6") },
  book: { name: "Book", color: "#a27a52", says: "is a book move", means: "A known opening move",
    badge: '<path d="M11.4 8.2C9.8 7 7.8 6.700 5.600 6.900v9.300c2.200-.2 4.200.1 5.800 1.300zM12.600 8.200c1.600-1.200 3.600-1.500 5.800-1.300v9.300c-2.200-.2-4.200.1-5.800 1.300z" fill="#fff"/>' },
  inaccuracy: { name: "Inaccuracy", color: "#d79a12", says: "is an inaccuracy", means: "Costs 5 to 10%",
    badge: text("?!") },
  mistake: { name: "Mistake", color: "#dd7a2c", says: "is a mistake", means: "Costs 10 to 20%, or makes a lost position much worse",
    badge: text("?", 17) },
  miss: { name: "Miss", color: "#e0665c", says: "is a missed chance", means: "Lets a chance slip away: an opponent's mistake, a winning tactic or a mate in three",
    badge: stroke("M8 8l8 8M16 8l-8 8", 2.9) },
  blunder: { name: "Blunder", color: "#c9302c", says: "is a blunder", means: "Costs more than 20%",
    badge: text("??") },
};

export const badge = (label) =>
  `<svg class="badge" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="12" fill="${LABELS[label].color}"/>${LABELS[label].badge}</svg>`;
