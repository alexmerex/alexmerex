#!/usr/bin/env python3
"""
ALEXMEREX // Cyber-Arcane Holographic SVG Asset Generator
Generates 100% self-contained, XML-validated animated SVGs (SMIL + CSS @keyframes + SVG glow filters)
for https://github.com/alexmerex. Zero external font/image imports so GitHub's <img> CSP renders every
frame and animation at 60fps across all browsers.
"""

from __future__ import annotations

import json
import math
import os
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
CARDS_DIR = ASSETS_DIR / "cards"

FONT_DISPLAY = "'Orbitron', 'Rajdhani', 'Bahnschrift', 'Segoe UI', system-ui, -apple-system, sans-serif"
FONT_MONO = "'JetBrains Mono', 'Cascadia Code', 'Fira Code', 'Consolas', 'SFMono-Regular', ui-monospace, monospace"
FONT_SANS = "'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif"


def fetch_github_stats(username: str = "alexmerex") -> dict:
    """Fetch live public metadata from GitHub REST API (with deterministic fallback)."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "alexmerex-cyber-arcane-generator",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    fallback = {
        "public_repos": 10,
        "created_year": 2015,
        "years_active": max(11, datetime.now(timezone.utc).year - 2015),
        "total_stars": 0,
        "languages": [
            ("Python • Systems & AI", 54.2, "#00f0ff", "#0088ff"),
            ("JavaScript • Web & API", 18.6, "#ffd166", "#ff9f1c"),
            ("TypeScript • Mobile/Expo", 15.8, "#c77dff", "#7b2cbf"),
            ("PyTorch / Jupyter • Quant", 6.4, "#ff007f", "#9d4edd"),
            ("C# / .NET 8 • Enterprise", 3.4, "#00f5d4", "#00bbf9"),
            ("Java & Docker • NLP/Infra", 1.6, "#ff6b6b", "#c9184a"),
        ],
    }

    try:
        req = urllib.request.Request(f"https://api.github.com/users/{username}", headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            user_data = json.loads(resp.read().decode("utf-8"))

        req_repos = urllib.request.Request(
            f"https://api.github.com/users/{username}/repos?per_page=100&type=owner",
            headers=headers,
        )
        with urllib.request.urlopen(req_repos, timeout=10) as resp:
            repos_data = [r for r in json.loads(resp.read().decode("utf-8")) if not r.get("private")]

        created_year = int(user_data.get("created_at", "2015")[:4])
        years_active = max(11, datetime.now(timezone.utc).year - created_year)
        total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos_data)
        public_repos = max(len(repos_data), int(user_data.get("public_repos", 10)))

        lang_bytes: dict[str, float] = {}
        for r in repos_data:
            if r.get("name", "").lower() == username.lower():
                continue
            lang_url = r.get("languages_url")
            if not lang_url:
                continue
            try:
                lreq = urllib.request.Request(lang_url, headers=headers)
                with urllib.request.urlopen(lreq, timeout=8) as lresp:
                    ldata = json.loads(lresp.read().decode("utf-8"))
                for lname, bcount in ldata.items():
                    # Normalize Jupyter JSON output bloat so source languages stay accurate
                    weight = 0.14 if lname == "Jupyter Notebook" else 1.0
                    lang_bytes[lname] = lang_bytes.get(lname, 0.0) + float(bcount) * weight
            except Exception:
                continue

        if sum(lang_bytes.values()) > 0:
            total_b = sum(lang_bytes.values())
            label_map = {
                "Python": ("Python • Systems & AI", "#00f0ff", "#0088ff"),
                "JavaScript": ("JavaScript • Web & API", "#ffd166", "#ff9f1c"),
                "TypeScript": ("TypeScript • Mobile/Expo", "#c77dff", "#7b2cbf"),
                "Jupyter Notebook": ("PyTorch / Jupyter • Quant", "#ff007f", "#9d4edd"),
                "C#": ("C# / .NET 8 • Enterprise", "#00f5d4", "#00bbf9"),
                "CSS": ("HTML/CSS • UI Styling", "#38bdf8", "#6366f1"),
                "Java": ("Java • CoreNLP Pipeline", "#ff6b6b", "#c9184a"),
            }
            ranked = []
            for lname, bval in sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True):
                if lname in ("HTML", "Batchfile", "Dockerfile"):
                    continue
                disp, c1, c2 = label_map.get(lname, (lname, "#00f0ff", "#9d4edd"))
                pct = (bval / total_b) * 100.0
                ranked.append((disp, pct, c1, c2))
            top6 = ranked[:6]
            # Re-normalize top 6 to 100% for clean spectrum display
            s6 = sum(x[1] for x in top6) or 1.0
            norm6 = [(d, round(p * 100.0 / s6, 1), c1, c2) for d, p, c1, c2 in top6]
            return {
                "public_repos": public_repos,
                "created_year": created_year,
                "years_active": years_active,
                "total_stars": total_stars,
                "languages": norm6,
            }
    except Exception:
        pass

    return fallback


def polygon_points(cx: float, cy: float, r: float, sides: int, rotation_deg: float = -90.0) -> str:
    pts = []
    for i in range(sides):
        angle = math.radians(rotation_deg + (360.0 / sides) * i)
        x = cx + r * math.cos(angle)
        y = cy + r * math.sin(angle)
        pts.append(f"{x:.2f},{y:.2f}")
    return " ".join(pts)


def validate_and_write(path: Path, svg_content: str) -> None:
    """Strictly parse XML with ElementTree before writing to guarantee 100% valid SVG."""
    try:
        ET.fromstring(svg_content.encode("utf-8"))
    except ET.ParseError as exc:
        raise RuntimeError(f"Invalid XML in {path.name}: {exc}") from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg_content, encoding="utf-8")
    print(f"[OK] Generated & XML-verified: {path.relative_to(ROOT)} ({len(svg_content):,} bytes)")


def build_hero_svg(stats: dict) -> str:
    cx, cy = 218, 230
    hex_a = polygon_points(cx, cy, 132, 3, -90)
    hex_b = polygon_points(cx, cy, 132, 3, 90)
    octa = polygon_points(cx, cy, 98, 8, 22.5)
    dodec = polygon_points(cx, cy, 158, 12, 0)

    # Starfield particles
    stars = []
    for idx in range(44):
        sx = (idx * 173 + 47) % 1160 + 20
        sy = (idx * 97 + 31) % 420 + 20
        sr = 0.8 + (idx % 3) * 0.55
        scol = ["#00f0ff", "#c77dff", "#ffd166", "#ffffff", "#ff007f"][idx % 5]
        dur = 2.4 + (idx % 7) * 0.65
        delay = (idx % 9) * 0.35
        stars.append(
            f'<circle cx="{sx}" cy="{sy}" r="{sr:.2f}" fill="{scol}" opacity="0.2">'
            f'<animate attributeName="opacity" values="0.12;0.92;0.12" dur="{dur:.2f}s" begin="{delay:.2f}s" repeatCount="indefinite"/>'
            f"</circle>"
        )

    # Rising arcane embers
    embers = []
    for idx in range(14):
        ex = 70 + (idx * 83) % 1060
        ey = 390 - (idx * 23) % 120
        ecol = ["#00f0ff", "#c77dff", "#ffd166", "#ff007f"][idx % 4]
        edur = 5.0 + (idx % 5) * 1.3
        edelay = idx * 0.45
        embers.append(
            f'<circle cx="{ex}" cy="{ey}" r="1.8" fill="{ecol}" filter="url(#softGlow)">'
            f'<animateTransform attributeName="transform" type="translate" values="0 20; 0 -95" dur="{edur:.1f}s" begin="{edelay:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;0.85;0" dur="{edur:.1f}s" begin="{edelay:.2f}s" repeatCount="indefinite"/>'
            f"</circle>"
        )

    # Astrolabe degree ticks
    ticks = []
    for deg in range(0, 360, 10):
        rad = math.radians(deg)
        r1 = 166
        r2 = 176 if deg % 30 == 0 else 171
        x1, y1 = cx + r1 * math.cos(rad), cy + r1 * math.sin(rad)
        x2, y2 = cx + r2 * math.cos(rad), cy + r2 * math.sin(rad)
        col = "#ffd166" if deg % 60 == 0 else ("#00f0ff" if deg % 30 == 0 else "#7b2cbf")
        sw = "1.8" if deg % 30 == 0 else "0.9"
        ticks.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{col}" stroke-width="{sw}" opacity="0.85"/>')

    # Sacred vertex nodes on hexagram
    vertices = []
    for base_deg, vcol in [(-90, "#00f0ff"), (90, "#ffd166")]:
        for i in range(3):
            ang = math.radians(base_deg + i * 120)
            vx = cx + 132 * math.cos(ang)
            vy = cy + 132 * math.sin(ang)
            vertices.append(
                f'<circle cx="{vx:.2f}" cy="{vy:.2f}" r="4.2" fill="{vcol}" filter="url(#neonGlow)">'
                f'<animate attributeName="r" values="3.2;5.6;3.2" dur="2.8s" repeatCount="indefinite"/>'
                f"</circle>"
            )

    # Perspective cyber grid floor
    grid_lines = []
    for gx in range(-200, 1450, 95):
        grid_lines.append(
            f'<line x1="600" y1="245" x2="{gx}" y2="460" stroke="#7b2cbf" stroke-width="0.8" opacity="0.22"/>'
        )
    for gy in [315, 342, 372, 406, 442]:
        grid_lines.append(
            f'<line x1="0" y1="{gy}" x2="1200" y2="{gy}" stroke="#00f0ff" stroke-width="0.7" opacity="0.14"/>'
        )

    # Neural audio/telemetry spectrum bars
    eq_bars = []
    for idx in range(28):
        bx = 444 + idx * 10
        h_min = 4 + (idx % 3) * 2
        h_max = 12 + ((idx * 7) % 15)
        bdur = 0.9 + (idx % 6) * 0.22
        bcol = "#00f0ff" if idx % 3 == 0 else ("#c77dff" if idx % 3 == 1 else "#ff007f")
        eq_bars.append(
            f'<rect x="{bx}" y="{416 - h_min}" width="5" height="{h_min}" rx="1.5" fill="{bcol}" opacity="0.85">'
            f'<animate attributeName="height" values="{h_min};{h_max};{h_min}" dur="{bdur:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="y" values="{416 - h_min};{416 - h_max};{416 - h_min}" dur="{bdur:.2f}s" repeatCount="indefinite"/>'
            f"</rect>"
        )

    years_active = stats["years_active"]
    created_year = stats["created_year"]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 460" width="100%" height="100%" role="img" aria-label="ALEXMEREX Cyber-Arcane Command Portal">
  <defs>
    <linearGradient id="bgVoid" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#03040a"/>
      <stop offset="45%" stop-color="#080b1c"/>
      <stop offset="80%" stop-color="#130726"/>
      <stop offset="100%" stop-color="#040711"/>
    </linearGradient>
    <radialGradient id="arcaneNebulaA" cx="20%" cy="50%" r="48%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0.22"/>
      <stop offset="45%" stop-color="#7b2cbf" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#03040a" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="arcaneNebulaB" cx="78%" cy="32%" r="50%">
      <stop offset="0%" stop-color="#ff007f" stop-opacity="0.14"/>
      <stop offset="50%" stop-color="#5a189a" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="#03040a" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="coreSingularity" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="30%" stop-color="#00f0ff"/>
      <stop offset="68%" stop-color="#9d4edd"/>
      <stop offset="100%" stop-color="#9d4edd" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="titleHolo" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00f0ff">
        <animate attributeName="stop-color" values="#00f0ff;#c77dff;#00f5d4;#00f0ff" dur="7s" repeatCount="indefinite"/>
      </stop>
      <stop offset="50%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#ffd166">
        <animate attributeName="stop-color" values="#ffd166;#ff007f;#00f0ff;#ffd166" dur="7s" repeatCount="indefinite"/>
      </stop>
    </linearGradient>
    <linearGradient id="frameBorder" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0.85"/>
      <stop offset="50%" stop-color="#9d4edd" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#ff007f" stop-opacity="0.85"/>
    </linearGradient>
    <linearGradient id="laserScan" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#00f0ff" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#00f0ff" stop-opacity="0"/>
    </linearGradient>
    <filter id="neonGlow" x="-35%" y="-35%" width="170%" height="170%">
      <feGaussianBlur stdDeviation="4" result="blur1"/>
      <feGaussianBlur stdDeviation="9" result="blur2"/>
      <feMerge>
        <feMergeNode in="blur2"/>
        <feMergeNode in="blur1"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <filter id="softGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <clipPath id="heroClip">
      <rect x="2" y="2" width="1196" height="456" rx="18"/>
    </clipPath>
    <style>
      .hud-mono {{ font-family: {FONT_MONO}; }}
      .hud-disp {{ font-family: {FONT_DISPLAY}; }}
      .hud-sans {{ font-family: {FONT_SANS}; }}
      @keyframes cursorBlink {{
        0%, 48% {{ opacity: 1; }}
        50%, 100% {{ opacity: 0.1; }}
      }}
      @keyframes pulseBorder {{
        0%, 100% {{ stroke-opacity: 0.55; }}
        50% {{ stroke-opacity: 1; }}
      }}
      .cursor-blink {{ animation: cursorBlink 1.05s infinite; }}
      .pulse-stroke {{ animation: pulseBorder 3.5s ease-in-out infinite; }}
    </style>
  </defs>

  <g clip-path="url(#heroClip)">
    <!-- Void Canvas & Nebulae -->
    <rect x="0" y="0" width="1200" height="460" fill="url(#bgVoid)"/>
    <rect x="0" y="0" width="1200" height="460" fill="url(#arcaneNebulaA)"/>
    <rect x="0" y="0" width="1200" height="460" fill="url(#arcaneNebulaB)"/>

    <!-- Perspective Horizon Cyber Grid -->
    <g>{"".join(grid_lines)}</g>

    <!-- Twinkling Starfield & Rising Arcane Embers -->
    <g>{"".join(stars)}</g>
    <g>{"".join(embers)}</g>

    <!-- ================= LEFT: CYBER-ARCANE ASTROLABE REACTOR ================= -->
    <g>
      <!-- Ambient Halo Rings -->
      <circle cx="{cx}" cy="{cy}" r="186" fill="none" stroke="#7b2cbf" stroke-width="1" stroke-dasharray="3 9" opacity="0.45"/>
      <circle cx="{cx}" cy="{cy}" r="172" fill="none" stroke="#00f0ff" stroke-width="1.2" opacity="0.3"/>

      <!-- Outer Clockwise Runic Ring (38s) -->
      <g>
        <animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="38s" repeatCount="indefinite"/>
        {"".join(ticks)}
        <polygon points="{dodec}" fill="none" stroke="#9d4edd" stroke-width="1" stroke-dasharray="8 6" opacity="0.55"/>
        <circle cx="{cx}" cy="{cy - 172}" r="4.5" fill="#00f0ff" filter="url(#neonGlow)"/>
        <circle cx="{cx}" cy="{cy + 172}" r="4.5" fill="#ff007f" filter="url(#neonGlow)"/>
        <circle cx="{cx - 172}" cy="{cy}" r="4.5" fill="#ffd166" filter="url(#neonGlow)"/>
        <circle cx="{cx + 172}" cy="{cy}" r="4.5" fill="#00f5d4" filter="url(#neonGlow)"/>
      </g>

      <!-- Counter-Rotating Sacred Hexagram Seal (24s) -->
      <g>
        <animateTransform attributeName="transform" type="rotate" from="360 {cx} {cy}" to="0 {cx} {cy}" dur="24s" repeatCount="indefinite"/>
        <circle cx="{cx}" cy="{cy}" r="132" fill="none" stroke="#00f0ff" stroke-width="1.2" stroke-dasharray="18 10" opacity="0.65"/>
        <polygon points="{hex_a}" fill="none" stroke="#00f0ff" stroke-width="1.8" opacity="0.88" filter="url(#softGlow)"/>
        <polygon points="{hex_b}" fill="none" stroke="#ffd166" stroke-width="1.6" opacity="0.82" filter="url(#softGlow)"/>
        {"".join(vertices)}
      </g>

      <!-- Fast Inner HUD Reactor & Octagram (14s) -->
      <g>
        <animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="14s" repeatCount="indefinite"/>
        <polygon points="{octa}" fill="none" stroke="#ff007f" stroke-width="1.3" opacity="0.72"/>
        <circle cx="{cx}" cy="{cy}" r="74" fill="none" stroke="#00f5d4" stroke-width="2.6" stroke-dasharray="38 18 12 18" opacity="0.85"/>
        <circle cx="{cx}" cy="{cy}" r="54" fill="none" stroke="#ffd166" stroke-width="1.2" stroke-dasharray="6 6" opacity="0.8"/>
      </g>

      <!-- Elliptical Electron Orbits -->
      <g transform="rotate(-28 {cx} {cy})">
        <ellipse cx="{cx}" cy="{cy}" rx="152" ry="52" fill="none" stroke="#00f0ff" stroke-width="0.9" opacity="0.35"/>
        <circle r="3.8" fill="#00f0ff" filter="url(#neonGlow)">
          <animateMotion dur="5.4s" repeatCount="indefinite" path="M {cx - 152},{cy} A 152,52 0 1,0 {cx + 152},{cy} A 152,52 0 1,0 {cx - 152},{cy}"/>
        </circle>
      </g>
      <g transform="rotate(34 {cx} {cy})">
        <ellipse cx="{cx}" cy="{cy}" rx="152" ry="52" fill="none" stroke="#ff007f" stroke-width="0.9" opacity="0.35"/>
        <circle r="3.6" fill="#ff007f" filter="url(#neonGlow)">
          <animateMotion dur="6.8s" repeatCount="indefinite" path="M {cx + 152},{cy} A 152,52 0 1,0 {cx - 152},{cy} A 152,52 0 1,0 {cx + 152},{cy}"/>
        </circle>
      </g>

      <!-- Pulsing Singularity Core -->
      <circle cx="{cx}" cy="{cy}" r="36" fill="url(#coreSingularity)" filter="url(#neonGlow)">
        <animate attributeName="r" values="30;42;30" dur="3.2s" repeatCount="indefinite"/>
      </circle>
      <text x="{cx}" y="{cy + 5}" text-anchor="middle" fill="#03040a" font-size="14" font-weight="900" class="hud-mono" letter-spacing="1">AX</text>
      <text x="{cx}" y="434" text-anchor="middle" fill="#8b9bb4" font-size="10.5" class="hud-mono" letter-spacing="2.5">AETHER REACTOR // MK-XI</text>
    </g>

    <!-- ================= RIGHT: HOLOGRAPHIC SOVEREIGN COMMAND HUD ================= -->
    <!-- Top Classification Telemetry Strip -->
    <g>
      <rect x="435" y="32" width="725" height="30" rx="6" fill="#0b1026" fill-opacity="0.78" stroke="#00f0ff" stroke-opacity="0.4" stroke-width="1"/>
      <circle cx="453" cy="47" r="4.5" fill="#00f5d4" filter="url(#softGlow)">
        <animate attributeName="opacity" values="1;0.25;1" dur="1.6s" repeatCount="indefinite"/>
      </circle>
      <text x="468" y="51" fill="#00f5d4" font-size="11.5" font-weight="700" class="hud-mono" letter-spacing="1.8">NEURAL UPLINK ACTIVE</text>
      <text x="1144" y="51" text-anchor="end" fill="#c77dff" font-size="11.5" font-weight="600" class="hud-mono" letter-spacing="1.6">NODE: VN-SGN // EST. {created_year} ({years_active}+ YRS)</text>
    </g>

    <!-- Chromatic Hologram Title: ALEXMEREX -->
    <g>
      <!-- Magenta & Cyan subtle chromatic offset -->
      <text x="439" y="132" fill="#ff007f" opacity="0.38" font-size="60" font-weight="900" class="hud-disp" letter-spacing="9">ALEXMEREX</text>
      <text x="433" y="128" fill="#00f0ff" opacity="0.38" font-size="60" font-weight="900" class="hud-disp" letter-spacing="9">ALEXMEREX</text>
      <text x="436" y="130" fill="url(#titleHolo)" font-size="60" font-weight="900" class="hud-disp" letter-spacing="9" filter="url(#softGlow)">ALEXMEREX</text>

      <!-- Subtitle Identity Line -->
      <text x="438" y="160" fill="#e2e8f0" font-size="13" font-weight="700" class="hud-sans" letter-spacing="2.2">
        KHOA PHAM  <tspan fill="#00f0ff">//</tspan>  CYBER-ARCANE SYSTEMS  <tspan fill="#ff007f">×</tspan>  QUANTITATIVE AI  <tspan fill="#ffd166">×</tspan>  FULL-STACK
      </text>
      <line x1="436" y1="175" x2="1160" y2="175" stroke="url(#frameBorder)" stroke-width="1.4" opacity="0.8"/>
    </g>

    <!-- Glassmorphic Holographic Terminal Console -->
    <g>
      <rect x="436" y="192" width="724" height="156" rx="12" fill="#070b1d" fill-opacity="0.84" stroke="url(#frameBorder)" stroke-width="1.3" class="pulse-stroke"/>
      <!-- Terminal Header Dots & Title -->
      <circle cx="456" cy="211" r="4" fill="#ff007f"/>
      <circle cx="470" cy="211" r="4" fill="#ffd166"/>
      <circle cx="484" cy="211" r="4" fill="#00f5d4"/>
      <text x="502" y="215" fill="#7c8ba1" font-size="11" class="hud-mono" letter-spacing="1.4">root@alexmerex:~/aether-grimoire# ./manifest --sovereign</text>
      <line x1="436" y1="225" x2="1160" y2="225" stroke="#1e293b" stroke-width="1"/>

      <!-- Console Telemetry Lines -->
      <text x="456" y="250" font-size="12.2" class="hud-mono" xml:space="preserve"><tspan fill="#00f0ff" font-weight="700">▸ [ARCHETYPE]  </tspan><tspan fill="#cbd5e1">Architect of Hardened Networks, Quant AI &amp; Cross-Platform Systems</tspan></text>
      <text x="456" y="275" font-size="12.2" class="hud-mono" xml:space="preserve"><tspan fill="#c77dff" font-weight="700">▸ [STEALTH]    </tspan><tspan fill="#cbd5e1">0ms /64 IPv6 Proxy Rotation • Strict DoH/ECH • Fail-Closed WARP</tspan></text>
      <text x="456" y="300" font-size="12.2" class="hud-mono" xml:space="preserve"><tspan fill="#ffd166" font-weight="700">▸ [NEURAL_AI]  </tspan><tspan fill="#cbd5e1">PyTorch Intraday Quant LSTM • YOLOv5/ONNX Audit • Hybrid NLP/KG</tspan></text>
      <text x="456" y="325" font-size="12.2" class="hud-mono" xml:space="preserve"><tspan fill="#00f5d4" font-weight="700">▸ [LOCATION]   </tspan><tspan fill="#cbd5e1">Ho Chi Minh City, VN [10.82° N, 106.63° E] • STATUS: SOVEREIGN </tspan><tspan fill="#00f0ff" class="cursor-blink">█</tspan></text>

      <!-- Animated Horizontal Hologram Scan Bar across Terminal -->
      <rect x="438" y="194" width="720" height="22" fill="url(#laserScan)" opacity="0.55">
        <animate attributeName="y" values="194;326;194" dur="6.5s" repeatCount="indefinite"/>
      </rect>
    </g>

    <!-- Bottom Domain Pillars + Live Neural Spectrum -->
    <g>
      {"".join(eq_bars)}
      <!-- 3 Tactical Pillar Pills -->
      <g transform="translate(742, 384)">
        <rect x="0" y="0" width="132" height="34" rx="7" fill="#09132c" stroke="#00f0ff" stroke-width="1" stroke-opacity="0.7"/>
        <text x="66" y="15" text-anchor="middle" fill="#00f0ff" font-size="9.5" font-weight="700" class="hud-mono" letter-spacing="1">CYBER STEALTH</text>
        <text x="66" y="27" text-anchor="middle" fill="#94a3b8" font-size="9" class="hud-mono">IPv6 • ECH • WARP</text>
      </g>
      <g transform="translate(886, 384)">
        <rect x="0" y="0" width="132" height="34" rx="7" fill="#160a2c" stroke="#c77dff" stroke-width="1" stroke-opacity="0.7"/>
        <text x="66" y="15" text-anchor="middle" fill="#c77dff" font-size="9.5" font-weight="700" class="hud-mono" letter-spacing="1">NEURAL &amp; QUANT</text>
        <text x="66" y="27" text-anchor="middle" fill="#94a3b8" font-size="9" class="hud-mono">LSTM • ONNX • NLP</text>
      </g>
      <g transform="translate(1030, 384)">
        <rect x="0" y="0" width="130" height="34" rx="7" fill="#1c0d24" stroke="#ffd166" stroke-width="1" stroke-opacity="0.7"/>
        <text x="65" y="15" text-anchor="middle" fill="#ffd166" font-size="9.5" font-weight="700" class="hud-mono" letter-spacing="1">OMNI-PLATFORM</text>
        <text x="65" y="27" text-anchor="middle" fill="#94a3b8" font-size="9" class="hud-mono">.NET 8 • EXPO • TS</text>
      </g>
      <text x="444" y="434" fill="#64748b" font-size="10" class="hud-mono" letter-spacing="2">NEURAL HARMONICS // 60FPS HOLO-STREAM</text>
    </g>

    <!-- Outer Sci-Fi Frame & Glowing Corner Brackets -->
    <rect x="3" y="3" width="1194" height="454" rx="17" fill="none" stroke="url(#frameBorder)" stroke-width="1.6"/>
    <path d="M 3 36 L 3 18 Q 3 3 18 3 L 44 3" fill="none" stroke="#00f0ff" stroke-width="3" filter="url(#softGlow)"/>
    <path d="M 1197 36 L 1197 18 Q 1197 3 1182 3 L 1156 3" fill="none" stroke="#ff007f" stroke-width="3" filter="url(#softGlow)"/>
    <path d="M 3 424 L 3 442 Q 3 457 18 457 L 44 457" fill="none" stroke="#c77dff" stroke-width="3" filter="url(#softGlow)"/>
    <path d="M 1197 424 L 1197 442 Q 1197 457 1182 457 L 1156 457" fill="none" stroke="#ffd166" stroke-width="3" filter="url(#softGlow)"/>
  </g>
</svg>
"""


def build_divider_svg() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 34" width="100%" height="34" role="presentation">
  <defs>
    <linearGradient id="divLineL" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0"/>
      <stop offset="60%" stop-color="#9d4edd" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#00f0ff" stop-opacity="0.95"/>
    </linearGradient>
    <linearGradient id="divLineR" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0.95"/>
      <stop offset="40%" stop-color="#ff007f" stop-opacity="0.65"/>
      <stop offset="100%" stop-color="#00f0ff" stop-opacity="0"/>
    </linearGradient>
    <filter id="dGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <line x1="30" y1="17" x2="568" y2="17" stroke="url(#divLineL)" stroke-width="1.5"/>
  <line x1="632" y1="17" x2="1170" y2="17" stroke="url(#divLineR)" stroke-width="1.5"/>
  <!-- Energy Pulses Shooting Outward -->
  <circle cx="568" cy="17" r="2.6" fill="#00f0ff" filter="url(#dGlow)">
    <animate attributeName="cx" values="568;80" dur="3.2s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="1;0" dur="3.2s" repeatCount="indefinite"/>
  </circle>
  <circle cx="632" cy="17" r="2.6" fill="#ff007f" filter="url(#dGlow)">
    <animate attributeName="cx" values="632;1120" dur="3.2s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="1;0" dur="3.2s" repeatCount="indefinite"/>
  </circle>
  <!-- Center Arcane Diamond Sigil -->
  <polygon points="600,4 614,17 600,30 586,17" fill="#070b1d" stroke="#00f0ff" stroke-width="1.6" filter="url(#dGlow)"/>
  <polygon points="600,9 608,17 600,25 592,17" fill="#ffd166">
    <animate attributeName="opacity" values="0.45;1;0.45" dur="2.2s" repeatCount="indefinite"/>
  </polygon>
  <circle cx="574" cy="17" r="2.2" fill="#c77dff"/>
  <circle cx="626" cy="17" r="2.2" fill="#c77dff"/>
</svg>
"""


def build_telemetry_hud_svg(stats: dict) -> str:
    years_active = stats["years_active"]
    created_year = stats["created_year"]
    public_repos = stats["public_repos"]
    languages = stats["languages"]

    # Language spectrum bars in center panel (x=426..774)
    lang_rows = []
    gradients = []
    for idx, (label, pct, c1, c2) in enumerate(languages[:6]):
        gid = f"lgBar{idx}"
        gradients.append(
            f'<linearGradient id="{gid}" x1="0%" y1="0%" x2="100%" y2="0%">'
            f'<stop offset="0%" stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/>'
            f"</linearGradient>"
        )
        ry = 104 + idx * 40
        max_w = 336.0
        bar_w = max(18.0, min(max_w, (pct / 65.0) * max_w))
        dur = 2.8 + idx * 0.35
        lang_rows.append(
            f'<g>'
            f'<text x="432" y="{ry}" fill="#e2e8f0" font-size="11.5" font-weight="600" class="mono">{escape(label)}</text>'
            f'<text x="768" y="{ry}" text-anchor="end" fill="{c1}" font-size="11.5" font-weight="700" class="mono">{pct:.1f}%</text>'
            f'<rect x="432" y="{ry + 7}" width="{max_w:.0f}" height="8" rx="4" fill="#111832" stroke="#1e293b" stroke-width="0.8"/>'
            f'<rect x="432" y="{ry + 7}" width="{bar_w:.1f}" height="8" rx="4" fill="url(#{gid})" filter="url(#barGlow)">'
            f'<animate attributeName="opacity" values="0.78;1;0.78" dur="{dur:.2f}s" repeatCount="indefinite"/>'
            f"</rect>"
            f"</g>"
        )

    # 6-axis Hex Radar in right panel (center = 992, 205, radius = 82)
    rcx, rcy, rmax = 992.0, 205.0, 82.0
    radar_axes = [
        ("NET STEALTH", 0.96, "#00f0ff"),
        ("QUANT / ML", 0.92, "#ff007f"),
        ("NLP & KG", 0.90, "#c77dff"),
        ("CV / ONNX", 0.88, "#ffd166"),
        (".NET / API", 0.90, "#00f5d4"),
        ("MOBILE / TS", 0.93, "#38bdf8"),
    ]
    radar_webs = []
    for ring_scale in (0.33, 0.66, 1.0):
        pts = polygon_points(rcx, rcy, rmax * ring_scale, 6, -90)
        radar_webs.append(
            f'<polygon points="{pts}" fill="none" stroke="#283558" stroke-width="1" stroke-dasharray="{"none" if ring_scale == 1.0 else "3 3"}"/>'
        )

    axis_lines = []
    skill_pts = []
    vertex_dots = []
    axis_labels = []
    for i, (alabel, score, acol) in enumerate(radar_axes):
        ang = math.radians(-90 + i * 60)
        ax_x = rcx + rmax * math.cos(ang)
        ax_y = rcy + rmax * math.sin(ang)
        axis_lines.append(f'<line x1="{rcx}" y1="{rcy}" x2="{ax_x:.2f}" y2="{ax_y:.2f}" stroke="#233052" stroke-width="1"/>')

        sx = rcx + rmax * score * math.cos(ang)
        sy = rcy + rmax * score * math.sin(ang)
        skill_pts.append(f"{sx:.2f},{sy:.2f}")
        vertex_dots.append(
            f'<circle cx="{sx:.2f}" cy="{sy:.2f}" r="4" fill="{acol}" filter="url(#barGlow)">'
            f'<animate attributeName="r" values="3.2;5.2;3.2" dur="{2.2 + i * 0.25:.2f}s" repeatCount="indefinite"/>'
            f"</circle>"
        )

        lx = rcx + (rmax + 24) * math.cos(ang)
        ly = rcy + (rmax + 19) * math.sin(ang) + 4
        anchor = "middle" if i in (0, 3) else ("start" if i in (1, 2) else "end")
        axis_labels.append(
            f'<text x="{lx:.2f}" y="{ly:.2f}" text-anchor="{anchor}" fill="{acol}" font-size="9.5" font-weight="700" class="mono">{escape(alabel)}</text>'
        )

    skill_poly = " ".join(skill_pts)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 370" width="100%" height="100%" role="img" aria-label="ALEXMEREX Live Cyber-Arcane Telemetry Console">
  <defs>
    <linearGradient id="hudBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#050713"/>
      <stop offset="50%" stop-color="#0a0e24"/>
      <stop offset="100%" stop-color="#0e0620"/>
    </linearGradient>
    <linearGradient id="panelStroke" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0.55"/>
      <stop offset="50%" stop-color="#7b2cbf" stop-opacity="0.4"/>
      <stop offset="100%" stop-color="#ff007f" stop-opacity="0.55"/>
    </linearGradient>
    <linearGradient id="radarFill" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#ff007f" stop-opacity="0.28"/>
    </linearGradient>
    {"".join(gradients)}
    <filter id="barGlow" x="-35%" y="-35%" width="170%" height="170%">
      <feGaussianBlur stdDeviation="2.8" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <style>
      .mono {{ font-family: {FONT_MONO}; }}
      .disp {{ font-family: {FONT_DISPLAY}; }}
    </style>
  </defs>

  <!-- Outer Console Chassis -->
  <rect x="2" y="2" width="1196" height="366" rx="16" fill="url(#hudBg)" stroke="url(#panelStroke)" stroke-width="1.5"/>

  <!-- Top Telemetry Title Bar -->
  <rect x="22" y="16" width="1156" height="30" rx="6" fill="#090f26" stroke="#1e293b" stroke-width="1"/>
  <text x="38" y="35" fill="#00f0ff" font-size="11.5" font-weight="700" class="mono" letter-spacing="2">◈ AETHER-TELEMETRY // LIVE SYSTEM DIAGNOSTICS &amp; ELEMENTAL MATRIX</text>
  <text x="1162" y="35" text-anchor="end" fill="#ffd166" font-size="11" class="mono" letter-spacing="1.5">SYNC: GITHUB-API // AUTO-REFRESH</text>

  <!-- ================= PANEL 1: CHRONO-CORE & VETERAN RANK ================= -->
  <rect x="22" y="58" width="372" height="292" rx="12" fill="#070b1c" fill-opacity="0.88" stroke="#00f0ff" stroke-opacity="0.35" stroke-width="1"/>
  <text x="42" y="83" fill="#00f0ff" font-size="12" font-weight="700" class="mono" letter-spacing="1.6">01 // CHRONO-IDENTITY</text>
  <line x1="42" y1="93" x2="374" y2="93" stroke="#1e293b" stroke-width="1"/>

  <!-- Circular Veteran Reactor Gauge -->
  <g transform="translate(110, 166)">
    <circle cx="0" cy="0" r="52" fill="none" stroke="#16203d" stroke-width="6"/>
    <circle cx="0" cy="0" r="52" fill="none" stroke="#00f0ff" stroke-width="5" stroke-dasharray="275 60" stroke-linecap="round" filter="url(#barGlow)">
      <animateTransform attributeName="transform" type="rotate" from="0 0 0" to="360 0 0" dur="16s" repeatCount="indefinite"/>
    </circle>
    <circle cx="0" cy="0" r="40" fill="none" stroke="#c77dff" stroke-width="1.5" stroke-dasharray="8 6">
      <animateTransform attributeName="transform" type="rotate" from="360 0 0" to="0 0 0" dur="11s" repeatCount="indefinite"/>
    </circle>
    <text x="0" y="-2" text-anchor="middle" fill="#ffffff" font-size="22" font-weight="900" class="disp">{years_active}+</text>
    <text x="0" y="15" text-anchor="middle" fill="#00f0ff" font-size="9" font-weight="700" class="mono" letter-spacing="1.2">YRS MATRIX</text>
  </g>

  <!-- Right of Gauge Metadata -->
  <text x="182" y="132" fill="#94a3b8" font-size="10" class="mono" letter-spacing="1">CLASSIFICATION</text>
  <text x="182" y="150" fill="#ffd166" font-size="14" font-weight="800" class="disp" letter-spacing="1">ELDER ARCHITECT</text>
  <text x="182" y="176" fill="#94a3b8" font-size="10" class="mono" letter-spacing="1">GENESIS EPOCH</text>
  <text x="182" y="194" fill="#e2e8f0" font-size="13.5" font-weight="700" class="mono">{created_year}.06.26 → PRESENT</text>

  <!-- 4 Tactical Stat Tiles -->
  <g transform="translate(40, 234)">
    <rect x="0" y="0" width="160" height="46" rx="7" fill="#0c132b" stroke="#1e293b"/>
    <text x="12" y="18" fill="#64748b" font-size="9.5" class="mono">PUBLIC GRIMOIRES</text>
    <text x="12" y="36" fill="#00f5d4" font-size="15" font-weight="800" class="mono">{public_repos} SYSTEMS</text>

    <rect x="174" y="0" width="160" height="46" rx="7" fill="#0c132b" stroke="#1e293b"/>
    <text x="186" y="18" fill="#64748b" font-size="9.5" class="mono">TECH RUNTIMES</text>
    <text x="186" y="36" fill="#c77dff" font-size="15" font-weight="800" class="mono">8 LANGUAGES</text>

    <rect x="0" y="56" width="160" height="46" rx="7" fill="#0c132b" stroke="#1e293b"/>
    <text x="12" y="74" fill="#64748b" font-size="9.5" class="mono">SECURITY POSTURE</text>
    <text x="12" y="92" fill="#00f0ff" font-size="13.5" font-weight="800" class="mono">ZERO-TRUST</text>

    <rect x="174" y="56" width="160" height="46" rx="7" fill="#0c132b" stroke="#1e293b"/>
    <text x="186" y="74" fill="#64748b" font-size="9.5" class="mono">HOME CITADEL</text>
    <text x="186" y="92" fill="#ffd166" font-size="13.5" font-weight="800" class="mono">SAIGON, VN</text>
  </g>

  <!-- ================= PANEL 2: ELEMENTAL CODE SPECTRUM ================= -->
  <rect x="410" y="58" width="380" height="292" rx="12" fill="#070b1c" fill-opacity="0.88" stroke="#c77dff" stroke-opacity="0.35" stroke-width="1"/>
  <text x="432" y="83" fill="#c77dff" font-size="12" font-weight="700" class="mono" letter-spacing="1.6">02 // ELEMENTAL CODE SPECTRUM</text>
  <line x1="432" y1="93" x2="768" y2="93" stroke="#1e293b" stroke-width="1"/>
  <g transform="translate(0, 8)">
    {"".join(lang_rows)}
  </g>

  <!-- ================= PANEL 3: HEX-DOMAIN RESONANCE RADAR ================= -->
  <rect x="806" y="58" width="372" height="292" rx="12" fill="#070b1c" fill-opacity="0.88" stroke="#ff007f" stroke-opacity="0.35" stroke-width="1"/>
  <text x="826" y="83" fill="#ff007f" font-size="12" font-weight="700" class="mono" letter-spacing="1.6">03 // TRI-REALM RESONANCE</text>
  <line x1="826" y1="93" x2="1158" y2="93" stroke="#1e293b" stroke-width="1"/>

  <g>
    {"".join(radar_webs)}
    {"".join(axis_lines)}
    <polygon points="{skill_poly}" fill="url(#radarFill)" stroke="#00f0ff" stroke-width="2" filter="url(#barGlow)">
      <animate attributeName="stroke-opacity" values="0.65;1;0.65" dur="3s" repeatCount="indefinite"/>
    </polygon>
    {"".join(vertex_dots)}
    {"".join(axis_labels)}
  </g>
  <text x="992" y="336" text-anchor="middle" fill="#64748b" font-size="10" class="mono" letter-spacing="1.4">MULTI-DOMAIN SYNERGY INDEX: 98.4%</text>
</svg>
"""


def build_project_card_svg(
    card_id: str,
    codename: str,
    repo_name: str,
    tagline_1: str,
    tagline_2: str,
    tags: list[str],
    accent_a: str,
    accent_b: str,
    icon_svg: str,
    tier_label: str,
) -> str:
    tag_pills = []
    tx = 26
    for t in tags:
        tw = len(t) * 7.4 + 20
        tag_pills.append(
            f'<rect x="{tx:.1f}" y="182" width="{tw:.1f}" height="24" rx="6" fill="#0c132b" stroke="{accent_a}" stroke-opacity="0.55" stroke-width="1"/>'
            f'<text x="{tx + tw / 2:.1f}" y="198" text-anchor="middle" fill="{accent_a}" font-size="10.5" font-weight="600" class="mono">{escape(t)}</text>'
        )
        tx += tw + 8

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 580 232" width="100%" height="100%" role="img" aria-label="{escape(repo_name)} Holographic Card">
  <defs>
    <linearGradient id="cbg-{card_id}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#060919"/>
      <stop offset="60%" stop-color="#0b1026"/>
      <stop offset="100%" stop-color="#120824"/>
    </linearGradient>
    <linearGradient id="cbr-{card_id}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{accent_a}" stop-opacity="0.9"/>
      <stop offset="50%" stop-color="{accent_b}" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="{accent_a}" stop-opacity="0.85"/>
    </linearGradient>
    <radialGradient id="caura-{card_id}" cx="88%" cy="18%" r="55%">
      <stop offset="0%" stop-color="{accent_a}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#060919" stop-opacity="0"/>
    </radialGradient>
    <filter id="cglow-{card_id}" x="-35%" y="-35%" width="170%" height="170%">
      <feGaussianBlur stdDeviation="3" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <style>
      .mono {{ font-family: {FONT_MONO}; }}
      .disp {{ font-family: {FONT_DISPLAY}; }}
      .sans {{ font-family: {FONT_SANS}; }}
    </style>
  </defs>

  <!-- Card Chassis -->
  <rect x="2" y="2" width="576" height="228" rx="14" fill="url(#cbg-{card_id})" stroke="url(#cbr-{card_id})" stroke-width="1.5"/>
  <rect x="2" y="2" width="576" height="228" rx="14" fill="url(#caura-{card_id})"/>

  <!-- Corner HUD Accents -->
  <path d="M 2 26 L 2 14 Q 2 2 14 2 L 32 2" fill="none" stroke="{accent_a}" stroke-width="2.6" filter="url(#cglow-{card_id})"/>
  <path d="M 578 206 L 578 218 Q 578 230 566 230 L 548 230" fill="none" stroke="{accent_b}" stroke-width="2.6" filter="url(#cglow-{card_id})"/>

  <!-- Top Codename & Tier Badge -->
  <circle cx="32" cy="30" r="4" fill="{accent_a}" filter="url(#cglow-{card_id})">
    <animate attributeName="opacity" values="1;0.3;1" dur="2s" repeatCount="indefinite"/>
  </circle>
  <text x="44" y="34" fill="{accent_a}" font-size="10.5" font-weight="700" class="mono" letter-spacing="1.8">{escape(codename)}</text>

  <rect x="424" y="17" width="132" height="24" rx="12" fill="#0d1530" stroke="{accent_b}" stroke-opacity="0.6" stroke-width="1"/>
  <text x="490" y="33" text-anchor="middle" fill="{accent_b}" font-size="9.5" font-weight="700" class="mono" letter-spacing="1.2">{escape(tier_label)}</text>

  <!-- Icon Sigil + Repo Title -->
  <g transform="translate(26, 54)">
    <rect x="0" y="0" width="44" height="44" rx="10" fill="#0d142e" stroke="{accent_a}" stroke-opacity="0.65" stroke-width="1.2"/>
    {icon_svg}
  </g>
  <text x="84" y="76" fill="#ffffff" font-size="20" font-weight="800" class="disp" letter-spacing="0.8">{escape(repo_name)}</text>
  <text x="84" y="96" fill="#94a3b8" font-size="11" class="mono">github.com/alexmerex/{escape(repo_name)} ↗</text>

  <!-- Architecture Highlights -->
  <text x="26" y="130" fill="#cbd5e1" font-size="12.5" class="sans">{escape(tagline_1)}</text>
  <text x="26" y="152" fill="#cbd5e1" font-size="12.5" class="sans">{escape(tagline_2)}</text>

  <line x1="26" y1="168" x2="554" y2="168" stroke="#1e293b" stroke-width="1"/>

  <!-- Tech Stack Pills -->
  <g>{"".join(tag_pills)}</g>

  <!-- Animated Energy Pulse on Bottom Rail -->
  <rect x="30" y="228.5" width="90" height="2" rx="1" fill="{accent_a}" filter="url(#cglow-{card_id})">
    <animate attributeName="x" values="24;466;24" dur="5.5s" repeatCount="indefinite"/>
  </rect>
</svg>
"""


def build_circuit_stack_svg() -> str:
    rows = [
        (
            "TIER I // STEALTH & NETWORK",
            "#00f0ff",
            78,
            ["IPv6 /64 Routing", "SOCKS5 & HTTP", "Cloudflare WARP", "DoH TRR-3 & ECH", "RBAC & PBKDF2"],
        ),
        (
            "TIER II // NEURAL & QUANT AI",
            "#ff007f",
            142,
            ["PyTorch & LSTM", "YOLOv5 & ONNX", "XGBoost / Sklearn", "FAISS Vector DB", "CoreNLP & MinIE"],
        ),
        (
            "TIER III // BACKEND & CORE",
            "#c77dff",
            206,
            ["Python 3.11+", "FastAPI & Async", "ASP.NET Core 8", "Node.js / Express", "Java & C#"],
        ),
        (
            "TIER IV // CLIENT & INFRA",
            "#ffd166",
            270,
            ["TypeScript", "React Native Expo", "Redux Toolkit", "MongoDB", "PyQt6 & Docker"],
        ),
    ]

    conduits = []
    for idx, (rtitle, col, cy, items) in enumerate(rows):
        dur = 4.2 + idx * 0.7
        conduits.append(
            f'<g>'
            f'<text x="34" y="{cy + 4}" fill="{col}" font-size="11" font-weight="700" class="mono" letter-spacing="1.3">{escape(rtitle)}</text>'
            f'<line x1="278" y1="{cy}" x2="1164" y2="{cy}" stroke="{col}" stroke-opacity="0.28" stroke-width="1.6" stroke-dasharray="6 4"/>'
            f'<circle r="3.6" fill="{col}" filter="url(#cktGlow)">'
            f'<animateMotion dur="{dur:.1f}s" repeatCount="indefinite" path="M 278,{cy} L 1164,{cy}"/>'
            f"</circle>"
        )
        for j, item in enumerate(items):
            nx = 290 + j * 176
            conduits.append(
                f'<rect x="{nx}" y="{cy - 18}" width="162" height="36" rx="8" fill="#090f26" stroke="{col}" stroke-opacity="0.6" stroke-width="1.1"/>'
                f'<circle cx="{nx + 14}" cy="{cy}" r="3" fill="{col}"/>'
                f'<text x="{nx + 24}" y="{cy + 4}" fill="#e2e8f0" font-size="11" font-weight="600" class="mono">{escape(item)}</text>'
            )
        conduits.append("</g>")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 326" width="100%" height="100%" role="img" aria-label="ALEXMEREX Cybernetic Tech Circuit Matrix">
  <defs>
    <linearGradient id="cktBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#040611"/>
      <stop offset="50%" stop-color="#090d22"/>
      <stop offset="100%" stop-color="#110622"/>
    </linearGradient>
    <linearGradient id="cktBorder" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0.65"/>
      <stop offset="50%" stop-color="#c77dff" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="#ffd166" stop-opacity="0.65"/>
    </linearGradient>
    <filter id="cktGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="3" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <style>
      .mono {{ font-family: {FONT_MONO}; }}
    </style>
  </defs>

  <rect x="2" y="2" width="1196" height="322" rx="16" fill="url(#cktBg)" stroke="url(#cktBorder)" stroke-width="1.5"/>
  <text x="34" y="34" fill="#00f0ff" font-size="12" font-weight="700" class="mono" letter-spacing="2">◈ ARCANE LEY-LINES // FULL-SPECTRUM ENGINEERING CONDUITS</text>
  <text x="1166" y="34" text-anchor="end" fill="#94a3b8" font-size="11" class="mono" letter-spacing="1.4">20 ACTIVE MODULES // LOCKED</text>
  <line x1="34" y1="46" x2="1166" y2="46" stroke="#1e293b" stroke-width="1"/>

  {"".join(conduits)}
</svg>
"""


def build_footer_svg() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 150" width="100%" height="100%" role="img" aria-label="ALEXMEREX Singularity Horizon Footer">
  <defs>
    <linearGradient id="ftBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#04050d"/>
      <stop offset="50%" stop-color="#0b0820"/>
      <stop offset="100%" stop-color="#040712"/>
    </linearGradient>
    <linearGradient id="waveCyan" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00f0ff" stop-opacity="0.28"/>
      <stop offset="50%" stop-color="#9d4edd" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#ff007f" stop-opacity="0.28"/>
    </linearGradient>
    <linearGradient id="waveViolet" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ff007f" stop-opacity="0.22"/>
      <stop offset="50%" stop-color="#00f5d4" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#ffd166" stop-opacity="0.22"/>
    </linearGradient>
    <filter id="ftGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="2.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="ftClip">
      <rect x="2" y="2" width="1196" height="146" rx="16"/>
    </clipPath>
    <style>
      .mono {{ font-family: {FONT_MONO}; }}
      .disp {{ font-family: {FONT_DISPLAY}; }}
    </style>
  </defs>

  <g clip-path="url(#ftClip)">
    <rect x="0" y="0" width="1200" height="150" fill="url(#ftBg)"/>

    <!-- Animated Astral Plasma Waves -->
    <g>
      <path d="M -600 102 Q -300 68 0 102 T 600 102 T 1200 102 T 1800 102 L 1800 160 L -600 160 Z" fill="url(#waveCyan)">
        <animateTransform attributeName="transform" type="translate" from="0 0" to="600 0" dur="10s" repeatCount="indefinite"/>
      </path>
      <path d="M -600 116 Q -300 144 0 116 T 600 116 T 1200 116 T 1800 116 L 1800 160 L -600 160 Z" fill="url(#waveViolet)">
        <animateTransform attributeName="transform" type="translate" from="600 0" to="0 0" dur="13s" repeatCount="indefinite"/>
      </path>
    </g>

    <!-- Arcane Quote & Signature -->
    <text x="600" y="48" text-anchor="middle" fill="#e2e8f0" font-size="13.5" font-weight="700" class="disp" letter-spacing="2.6" filter="url(#ftGlow)">
      “ANY SUFFICIENTLY ADVANCED ARCHITECTURE IS INDISTINGUISHABLE FROM ARCANE MAGIC.”
    </text>
    <text x="600" y="78" text-anchor="middle" fill="#00f0ff" font-size="11" class="mono" letter-spacing="2.4">
      ◈  END OF TRANSMISSION  //  ALEXMEREX  ·  KHOA PHAM  ·  SAIGON  ◈
    </text>

    <rect x="3" y="3" width="1194" height="144" rx="15" fill="none" stroke="#9d4edd" stroke-opacity="0.45" stroke-width="1.4"/>
  </g>
</svg>
"""


def main() -> None:
    stats = fetch_github_stats("alexmerex")

    validate_and_write(ASSETS_DIR / "hero-arcane-portal.svg", build_hero_svg(stats))
    validate_and_write(ASSETS_DIR / "arcane-divider.svg", build_divider_svg())
    validate_and_write(ASSETS_DIR / "arcane-telemetry-hud.svg", build_telemetry_hud_svg(stats))
    validate_and_write(ASSETS_DIR / "arcane-circuit-stack.svg", build_circuit_stack_svg())
    validate_and_write(ASSETS_DIR / "footer-singularity.svg", build_footer_svg())

    cards_spec = [
        {
            "card_id": "ipv6",
            "codename": "SIGIL-01 // PHANTOM NETWORK CLOAK",
            "repo_name": "ipv6-shield-rotator",
            "tagline_1": "Zero-downtime Windows IPv6 /64 residential proxy rotator with 5s 0ms hot-swap.",
            "tagline_2": "Single-port HTTP/SOCKS5, Smart Drain, Cloudflare WARP IPv4 cloak & 60fps UI.",
            "tags": ["Python", "FastAPI", "IPv6 /64", "SOCKS5", "WARP"],
            "accent_a": "#00f0ff",
            "accent_b": "#00bbf9",
            "tier_label": "NETWORK STEALTH",
            "icon_svg": '<polygon points="22,7 36,14 36,28 22,37 8,28 8,14" fill="none" stroke="#00f0ff" stroke-width="2"/><circle cx="22" cy="22" r="5" fill="#00f0ff"/>',
        },
        {
            "card_id": "firefox",
            "codename": "SIGIL-02 // ZERO-TRACE AEGIS",
            "repo_name": "Secure-Firefox",
            "tagline_1": "One-click PyQt6 & CLI launcher for hardened, ephemeral zero-persistence sessions.",
            "tagline_2": "Strict DoH (TRR Mode 3), TLS 1.3 ECH + HTTP/3, WebRTC shield & fail-closed WARP.",
            "tags": ["Python", "PyQt6", "TLS 1.3 ECH", "Strict DoH", "OpSec"],
            "accent_a": "#00f5d4",
            "accent_b": "#00f0ff",
            "tier_label": "BROWSER HARDENING",
            "icon_svg": '<rect x="12" y="19" width="20" height="16" rx="3" fill="none" stroke="#00f5d4" stroke-width="2"/><path d="M 16 19 L 16 14 A 6 6 0 0 1 28 14 L 28 19" fill="none" stroke="#00f5d4" stroke-width="2"/><circle cx="22" cy="27" r="2.3" fill="#00f5d4"/>',
        },
        {
            "card_id": "quant",
            "codename": "SIGIL-03 // CHRONOS QUANT ORACLE",
            "repo_name": "Stock-Prediction",
            "tagline_1": "Leak-free intraday price movement forecasting on VN30 blue-chips (FPT, MSN, PNJ, VIC).",
            "tagline_2": "Combines temporal PyTorch LSTM sequence models with gradient-boosted tree ensembles.",
            "tags": ["PyTorch", "LSTM", "XGBoost", "Scikit-Learn", "Quant"],
            "accent_a": "#ff007f",
            "accent_b": "#ffd166",
            "tier_label": "QUANTITATIVE ML",
            "icon_svg": '<polyline points="8,32 17,23 24,27 36,11" fill="none" stroke="#ff007f" stroke-width="2.4" stroke-linecap="round"/><circle cx="36" cy="11" r="3" fill="#ffd166"/>',
        },
        {
            "card_id": "vision",
            "codename": "SIGIL-04 // VISION AUDIT ENGINE",
            "repo_name": "ObjectDetection",
            "tagline_1": "Reproducible, auditable 156-class YOLOv5s & ONNX opset-17 Vietnamese food detector.",
            "tagline_2": "SHA-256 checkpoint lock, allowlisted model loader, process isolation & parity suite.",
            "tags": ["YOLOv5s", "ONNX 17", "Docker", "SHA-256 Lock", "Python"],
            "accent_a": "#ffd166",
            "accent_b": "#c77dff",
            "tier_label": "COMPUTER VISION",
            "icon_svg": '<path d="M 9 15 L 9 9 L 15 9 M 29 9 L 35 9 L 35 15 M 35 29 L 35 35 L 29 35 M 15 35 L 9 35 L 9 29" fill="none" stroke="#ffd166" stroke-width="2"/><circle cx="22" cy="22" r="5.5" fill="none" stroke="#c77dff" stroke-width="2"/>',
        },
        {
            "card_id": "nlp",
            "codename": "SIGIL-05 // KNOWLEDGE ALCHEMIST",
            "repo_name": "TextExtraction",
            "tagline_1": "Hybrid Java + Python NLP pipeline for bilingual EN/VI coreference resolution.",
            "tagline_2": "Extracts structured relational triples & knowledge graphs via Stanford CoreNLP & MinIE.",
            "tags": ["Python", "Java", "CoreNLP", "MinIE", "Knowledge Graph"],
            "accent_a": "#c77dff",
            "accent_b": "#00f0ff",
            "tier_label": "NLP & GRAPHS",
            "icon_svg": '<circle cx="13" cy="14" r="3.5" fill="#c77dff"/><circle cx="32" cy="14" r="3.5" fill="#00f0ff"/><circle cx="22" cy="31" r="3.5" fill="#c77dff"/><line x1="16" y1="15" x2="29" y2="15" stroke="#c77dff" stroke-width="1.6"/><line x1="14" y1="17" x2="20" y2="28" stroke="#c77dff" stroke-width="1.6"/><line x1="30" y1="17" x2="24" y2="28" stroke="#00f0ff" stroke-width="1.6"/>',
        },
        {
            "card_id": "ecommerce",
            "codename": "SIGIL-06 // OMNI-PLATFORM NEXUS",
            "repo_name": "EcommerceProject",
            "tagline_1": "Full-stack cross-platform commerce ecosystem running across iOS, Android & Web.",
            "tagline_2": "Engineered with Expo React Native, TypeScript, Redux Toolkit, Node/Express & MongoDB.",
            "tags": ["TypeScript", "React Native", "Expo", "Redux", "MongoDB"],
            "accent_a": "#38bdf8",
            "accent_b": "#c77dff",
            "tier_label": "FULL-STACK & MOBILE",
            "icon_svg": '<rect x="10" y="10" width="24" height="24" rx="5" fill="none" stroke="#38bdf8" stroke-width="2"/><circle cx="22" cy="22" r="4" fill="#c77dff"/>',
        },
    ]

    for spec in cards_spec:
        svg_str = build_project_card_svg(**spec)
        validate_and_write(CARDS_DIR / f"card-{spec['card_id']}.svg", svg_str)


if __name__ == "__main__":
    main()
