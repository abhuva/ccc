/** Settle a repeatable force layout off the UI thread. Only graph identities cross this boundary. */

self.onmessage = ({ data: { ids, links } }) => {
  // A golden-angle spiral gives disconnected nodes distinct, reproducible starting points.
  const nodes = ids.map((id, i) => {
    const angle = i * Math.PI * (3 - Math.sqrt(5));
    const radius = 44 * Math.sqrt(i);
    return { id, x: radius * Math.cos(angle), y: radius * Math.sin(angle), dx: 0, dy: 0, degree: 0 };
  });
  const lookup = new Map(nodes.map(node => [node.id, node]));
  const springs = links.map(([from, to]) => {
    const a = lookup.get(from), b = lookup.get(to);
    a.degree++;
    b.degree++;
    return { a, b };
  });
  for (const node of nodes) node.radius = Math.min(24, 7 + 1.5 * Math.sqrt(node.degree));

  // Fruchterman-Reingold with weak centering for isolated components and a cooling step limit.
  const spacing = 86;
  for (let step = 0; step < 160; step++) {
    const limit = 36 * (1 - step / 160) ** 2;
    for (const node of nodes) {
      node.dx = -node.x * .35;
      node.dy = -node.y * .35;
    }
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (let j = 0; j < i; j++) {
        const b = nodes[j];
        const x = a.x - b.x, y = a.y - b.y;
        const force = spacing ** 2 / Math.max(1, x * x + y * y);
        a.dx += x * force;
        a.dy += y * force;
        b.dx -= x * force;
        b.dy -= y * force;
      }
    }
    for (const { a, b } of springs) {
      const x = a.x - b.x, y = a.y - b.y;
      const force = Math.hypot(x, y) / spacing;
      a.dx -= x * force;
      a.dy -= y * force;
      b.dx += x * force;
      b.dy += y * force;
    }
    for (const node of nodes) {
      const factor = Math.min(.25, limit / (Math.hypot(node.dx, node.dy) || 1));
      node.x += node.dx * factor;
      node.y += node.dy * factor;
    }
  }
  // Dense hubs can pull their neighbors closer than the circles allow.
  for (let pass = 0; pass < 12; pass++) {
    let separated = true;
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (let j = 0; j < i; j++) {
        const b = nodes[j];
        const dy = a.y - b.y;
        const dx = a.x === b.x && dy === 0 ? .001 : a.x - b.x;
        const gap = a.radius + b.radius + 9;
        if (dx * dx + dy * dy >= gap * gap) continue;
        const shift = (gap / Math.hypot(dx, dy) - 1) / 2;
        a.x += dx * shift;
        a.y += dy * shift;
        b.x -= dx * shift;
        b.y -= dy * shift;
        separated = false;
      }
    }
    if (separated) break;
  }
  self.postMessage(nodes.map(({ x, y, radius }) => ({ x, y, radius })));
};
