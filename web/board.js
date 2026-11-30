export function drawBoard(canvas, grid, path = [], color = "#d5fa6d") {
  if (!canvas || !grid) return;
  const context = canvas.getContext("2d");
  const size = Math.sqrt(grid.length);
  if (!Number.isInteger(size)) return;
  const step = canvas.width / size;
  const center = (i) => [
    ((i % size) + 0.5) * step,
    (Math.floor(i / size) + 0.5) * step,
  ];
  context.fillStyle = "#12171b";
  context.fillRect(0, 0, canvas.width, canvas.height);
  for (let i = 0; i < grid.length; i++) {
    const tile = grid[i];
    const x = (i % size) * step;
    const y = Math.floor(i / size) * step;
    context.fillStyle =
      tile === "#"
        ? "#293036"
        : tile >= "1" && tile <= "9"
          ? "#47372c"
          : "#192027";
    context.fillRect(x + 0.55, y + 0.55, step - 1.1, step - 1.1);
  }
  if (path.length > 1) {
    context.lineCap = "round";
    context.lineJoin = "round";
    context.strokeStyle = color;
    context.beginPath();
    path.forEach((position, index) =>
      index
        ? context.lineTo(...center(position))
        : context.moveTo(...center(position)),
    );
    context.lineWidth = step * 0.72;
    context.globalAlpha = 0.22;
    context.stroke();
    context.lineWidth = step * 0.24;
    context.globalAlpha = 1;
    context.stroke();
  }
  for (const [tile, shade] of [
    ["S", "#8ed4e8"],
    ["G", "#ffc787"],
  ]) {
    const at = grid.indexOf(tile);
    if (at < 0) continue;
    const [x, y] = center(at);
    context.fillStyle = shade;
    context.beginPath();
    context.arc(x, y, step * 0.32, 0, Math.PI * 2);
    context.fill();
  }
}
