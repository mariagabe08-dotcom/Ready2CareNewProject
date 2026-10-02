function fitTextarea(area) {
  if (!area.value.trim()) { area.style.removeProperty('height'); return; }
  area.style.height = 'auto';
  area.style.height = Math.max(area.scrollHeight, 58) + 'px';
}
document.querySelectorAll('textarea').forEach(area => {
  area.addEventListener('input', () => fitTextarea(area));
});
document.getElementById('print-sheet').addEventListener('click', () => {
  document.querySelectorAll('textarea').forEach(fitTextarea);
  window.print();
});
window.addEventListener('beforeprint', () => document.querySelectorAll('textarea').forEach(fitTextarea));
