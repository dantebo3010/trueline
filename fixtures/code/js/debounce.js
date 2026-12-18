// Debounce a function by a fixed window.
const DEFAULT_WINDOW_MS = 250;

export function debounce(fn, windowMs = DEFAULT_WINDOW_MS) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), windowMs);
  };
}
