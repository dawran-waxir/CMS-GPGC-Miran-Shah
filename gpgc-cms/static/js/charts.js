// Small dependency-free charts.
const COLORS = ['#0f766e', '#4f46e5', '#0284c7', '#7c3aed', '#059669'];

document.querySelectorAll('[data-bars]').forEach((box) => {
  const rows = JSON.parse(box.dataset.bars);
  if (!rows.length) { box.innerHTML = '<p class="muted">The chart appears once attendance is recorded.</p>'; return; }
  rows.sort((a, b) => b.value - a.value).forEach((row, i) => {
    const line = document.createElement('div');
    line.className = 'bar';
    line.title = `${row.label}: ${row.value}% present`;
    line.innerHTML = '<span></span><div><i></i></div><b></b>';
    line.querySelector('span').textContent = row.label;   // textContent: names are never read as HTML
    line.querySelector('b').textContent = `${row.value}%`;
    const fill = line.querySelector('i');
    fill.style.background = row.value < 75 ? '#f43f5e' : COLORS[i % COLORS.length];
    box.appendChild(line);
    requestAnimationFrame(() => requestAnimationFrame(() => { fill.style.width = `${row.value}%`; }));
  });
});

document.querySelectorAll('[data-line]').forEach((box) => {
  const rows = JSON.parse(box.dataset.line);
  if (!rows.length) { box.innerHTML = '<p class="muted">No attendance in the last 7 days.</p>'; return; }
  const W = 420, H = 260, L = 38, B = 28;
  const low = Math.min(65, ...rows.map((r) => Math.floor(r.value / 5) * 5));
  const x = (i) => L + (rows.length === 1 ? (W - L - 12) / 2 : (i * (W - L - 12)) / (rows.length - 1));
  const y = (v) => 8 + (1 - (v - low) / (100 - low)) * (H - B - 8);
  const step = 100 - low > 40 ? 20 : 5;
  let grid = '';
  for (let v = low; v <= 100; v += step) grid += `<line x1="${L}" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="#eef2f7"/><text x="0" y="${y(v) + 4}">${v}%</text>`;
  let path = `M${x(0)},${y(rows[0].value)}`;
  for (let i = 1; i < rows.length; i++) {
    const mid = (x(i - 1) + x(i)) / 2;
    path += ` C${mid},${y(rows[i - 1].value)} ${mid},${y(rows[i].value)} ${x(i)},${y(rows[i].value)}`;
  }
  const dots = rows.map((r, i) => `<circle cx="${x(i)}" cy="${y(r.value)}" r="5" fill="#fff" stroke="#4f46e5" stroke-width="3"><title>${r.label}: ${r.value}%</title></circle><text x="${x(i)}" y="${H - 6}" text-anchor="middle">${r.label}</text>`).join('');
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Weekly attendance"><defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4f46e5" stop-opacity=".18"/><stop offset="1" stop-color="#4f46e5" stop-opacity="0"/></linearGradient></defs>${grid}<path d="${path} L${x(rows.length - 1)},${H - B} L${x(0)},${H - B} Z" fill="url(#fade)"/><path d="${path}" fill="none" stroke="#4f46e5" stroke-width="3"/>${dots}</svg>`;
});
