"""Small offline SVG writer for the measurements in the model lessons."""

from html import escape
from pathlib import Path


def render(title, points):
    labels = list(points[0])
    x, *series = labels
    xs = [p[x] for p in points]
    high = max(p[k] for p in points for k in series) * 1.08 or 1
    left, width, bottom, height = 96, 600, 287, 200
    colors = ["#4253da", "#098573", "#c25b21"]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 750 350" role="img">',
             f"<title>{escape(title)}</title>", '<rect width="750" height="350" rx="15" fill="white"/>',
             '<g font-family="sans-serif" font-size="13" fill="#41485c">']

    def text(px, py, label, more=""):
        parts.append(f'<text x="{px}" y="{py}" {more}>{escape(str(label))}</text>')

    text(32, 35, title, 'font-size="19" font-weight="bold"')
    for i in range(5):
        y = bottom - i * height / 4
        parts.append(f'<path d="M{left} {y}h{width}" stroke="#e5e8ef"/>')
        text(left - 12, y + 4, f"{high * i / 4:.3g}", 'text-anchor="end"')

    def xpos(n):
        return left + width * (n - min(xs)) / (max(xs) - min(xs) or 1)

    prev = -100
    for n in xs:
        px = xpos(n)
        if px - prev >= 45:
            text(px, bottom + 20, n, 'text-anchor="middle"')
            prev = px
    text(left + width / 2, 336, x, 'text-anchor="middle"')
    for j, name in enumerate(series):
        color = colors[j % len(colors)]
        legend = 96 + j * 175
        parts.append(f'<circle cx="{legend}" cy="59" r="5" fill="{color}"/>')
        text(legend + 11, 64, name)
        coords = [(xpos(p[x]), bottom - height * p[name] / high) for p in points]
        line = " ".join(f"{a:.2f},{b:.2f}" for a, b in coords)
        parts.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2.5"/>')
        parts.extend(f'<circle cx="{a}" cy="{b}" r="3.5" fill="{color}"/>' for a, b in coords)
    return "\n".join(parts + ["</g></svg>\n"])


def charts(directory: Path, index, curves):
    directory.mkdir(parents=True, exist_ok=True)
    for j, (title, points) in enumerate(curves.items(), 1):
        (directory / f"lab-{index:02d}-{j}.svg").write_text(render(title, points), encoding="utf-8")
