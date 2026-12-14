/** Force-view geometry is separate from the indexed dependency positions and routes. */
export function networkGraph(graph, positions) {
  const nodes = graph.nodes.map((node, i) => ({ ...node, ...positions[i] }));
  const lookup = new Map(nodes.map(node => [node.id, node]));
  const edges = graph.edges.map(edge => ({ ...edge, start: lookup.get(edge.from), end: lookup.get(edge.to) }));
  const pairs = new Set(edges.map(edge => JSON.stringify([edge.from, edge.to])));
  for (const edge of edges) edge.reciprocal = pairs.has(JSON.stringify([edge.to, edge.from]));
  const network = { nodes, edges, focus: graph.focus, network: true };
  updateNetwork(network);
  return network;
}

function route({ start: a, end: b, reciprocal }) {
  if (a === b) {
    const r = a.radius, x = a.x, y = a.y;
    return [[x, y - r], [x, y - r - 20], [x + r + 20, y - r - 20], [x + r + 20, y], [x + r, y]];
  }
  const dx = b.x - a.x, dy = b.y - a.y;
  const distance = Math.hypot(dx, dy) || 1;
  // Opposite arrows need separate paths for both drawing and selection.
  const bend = reciprocal ? Math.min(32, distance * .25) : 0;
  const mid = [(a.x + b.x) / 2 - dy / distance * bend, (a.y + b.y) / 2 + dx / distance * bend];
  function boundary(node) {
    const angle = Math.atan2(mid[1] - node.y, mid[0] - node.x);
    return [node.x + node.radius * Math.cos(angle), node.y + node.radius * Math.sin(angle)];
  }
  return [boundary(a), mid, boundary(b)];
}

export function updateNetwork(graph, moved) {
  let left = Infinity, top = Infinity, right = -Infinity, bottom = -Infinity;
  for (const node of graph.nodes) {
    left = Math.min(left, node.x - 55);
    top = Math.min(top, node.y - 55);
    right = Math.max(right, node.x + 55);
    bottom = Math.max(bottom, node.y + 55);
  }
  Object.assign(graph, { left, top, width: right - left, height: bottom - top });
  for (const edge of graph.edges) {
    if (!moved || edge.start === moved || edge.end === moved) edge.points = route(edge);
  }
}

export function drawNetwork(context, graph, color, scale, viewport, selected, hover) {
  const { left, top, right, bottom } = viewport;
  const labels = [];
  const occupied = [];
  const selectedEdge = graph.edges.find(edge => edge.id === selected?.edge);
  for (const node of graph.nodes) {
    const { x, y, radius, id } = node;
    if (x + radius < left || x - radius > right || y + radius < top || y - radius > bottom) continue;
    const active = selected?.node === id || graph.focus === id || hover === node ||
      selectedEdge?.start === node || selectedEdge?.end === node;
    context.beginPath();
    context.arc(x, y, radius, 0, 2 * Math.PI);
    context.fillStyle = color(active ? "--mint" : node.path.startsWith("tests/") ? "--amber" : "--blue");
    context.fill();
    context.strokeStyle = color("--page");
    context.lineWidth = 1 / scale;
    context.stroke();
    if (active) {
      context.beginPath();
      context.arc(x, y, radius + 3 / scale, 0, 2 * Math.PI);
      context.strokeStyle = color("--mint");
      context.stroke();
    }
    occupied.push({ x, y, w: radius, h: radius });
    if (active || scale >= .55 || radius >= 14 || graph.nodes.length <= 20)
      labels.push({ node, active, priority: hover === node ? 100 : active ? 50 : radius });
  }

  // Keep text legible at overview scale. Reserve space for hubs and the pointed node first.
  context.font = `${12 / scale}px system-ui`;
  context.textAlign = "center";
  context.textBaseline = "middle";
  const placed = [];
  for (const { node, active } of labels.sort((a, b) => b.priority - a.priority)) {
    const name = node.kind === "module" ? node.label.split(".").at(-1) : node.label;
    const w = Math.min(context.measureText(name).width / 2 + 5 / scale, (right - left) / 2);
    const h = 9 / scale;
    const x = Math.max(left + w, Math.min(right - w, node.x));
    const offset = node.radius + h + 5 / scale;
    const candidates = [node.y + offset, node.y - offset].filter(y => y - h >= top && y + h <= bottom);
    const clear = (y, boxes) => !boxes.some(item => Math.abs(x - item.x) < w + item.w &&
      Math.abs(y - item.y) < h + item.h);
    const y = candidates.find(y => clear(y, occupied) && clear(y, placed)) ??
      (active || node.radius >= 20 ? candidates.find(y => clear(y, placed)) : undefined);
    if (y === undefined) continue;
    placed.push({ x, y, w, h });
    context.fillStyle = color(active ? "--mint-fill" : "--page");
    context.fillRect(x - w, y - h, 2 * w, 2 * h);
    context.fillStyle = color(active ? "--mint-ink" : "--ink");
    context.fillText(name, x, y, Math.max(1, 2 * w - 10 / scale));
  }
  context.textAlign = "start";
}
