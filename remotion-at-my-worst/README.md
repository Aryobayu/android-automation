# At My Worst - Typo Lyric Video (Remotion)

A code-style typography lyric video for "At My Worst" built with Remotion, based on the MiMo visual style specification.

## 🎬 Project Overview

- **Style**: Code editor aesthetic (monospace, syntax highlighting, typing animation)
- **Format**: 9:16 vertical (576×1024 @ 30fps, scalable to 1080×1920)
- **Duration**: 27.64 seconds (829 frames)
- **Audio**: TikTok/Reels clip of "At My Worst" by Pink Sweat$

## 📁 Project Structure

```
remotion-at-my-worst/
├── public/
│   └── ssstik.io_1797493336645.mp3    # Audio file
├── src/
│   ├── components/
│   │   ├── AtMyWorstVideo.tsx         # Main composition
│   │   ├── Background.tsx             # Background with haze, glow, vignette
│   │   ├── CameraRig.tsx              # Camera zoom/roll transforms
│   │   ├── CodePanel.tsx              # Editor panel with gutter, lines
│   │   ├── TypingLine.tsx             # Character-by-character typing
│   │   ├── Particles.tsx              # Starfield + bokeh particles
│   │   ├── Watermark.tsx              # @fendycode watermark
│   │   └── FadeOut.tsx                # Fade to black
│   ├── data/
│   │   └── timeline.json              # Frame-accurate timeline data
│   ├── utils/
│   │   └── types.ts                   # TypeScript interfaces
│   ├── index.ts                       # Composition registration
│   └── styles/                        # (reserved for global styles)
├── package.json
├── tsconfig.json
├── remotion.config.ts
└── README.md
```

## 🚀 Quick Start

### Prerequisites
- Node.js 18+
- npm or yarn

### Installation
```bash
cd /home/itachi/android-automation/remotion-at-my-worst
npm install
```

### Development (Remotion Studio)
```bash
npm start
# Opens Remotion Studio at http://localhost:3000
# - Scrub through timeline
# - Inspect components
# - Preview render
```

### Production Render
```bash
# High quality (2x scale = 1152x2048)
npm run build
# Output: out/video.mp4

# Quick preview (1x scale = 576x1024)
npm run build:preview
# Output: out/preview.mp4
```

## 🎨 Visual Style Spec (from MiMo Analysis)

### Canvas
- **Resolution**: 576×1024 (9:16)
- **FPS**: 30
- **Font**: JetBrains Mono, 30px, line-height 78px (2.6×)

### Color Palette
| Token | Hex | Usage |
|-------|-----|-------|
| Keyword | `#ff7eb2` | `def`, `if`, `return`, `worst`, `love` |
| Function | `#fbd68f` | `multo()`, `can_i_call_you_baby()` |
| String | `#8ce5cd` | `"Pasindi na ng ilaw"`, `lover`, `friend` |
| Identifier | `#a5c0fa` | Variables, parentheses, default text |
| Comment | `#6f86c9` | `# from hati import kamu` |
| Cursor | `#9ae2d9` | Typing cursor (solid, no blink) |

### Camera Phases
1. **Phase 1 (0–3.4s)**: Zoom-in from full card to active line (1.0→1.8×)
2. **Phase 2 (3.4–17.4s)**: Follow typing + gentle zoom-out (1.8→1.0×)
3. **Phase 3 (17.4–27.6s)**: Accelerated pull-back + fade (1.0→0.5×)

### Effects
- **Glow**: 18–32px radius, follows token color
- **DOF Blur**: Inactive lines blurred (4-8px), stronger below
- **Reflection**: Vertical flip, 20px offset, 35-60% opacity
- **Squiggle**: Amber wavy underline on emotional keywords
- **Particles**: 60 stars + 30 bokeh, slow downward drift

## 📊 Timeline Data Structure

The `src/data/timeline.json` contains all frame-accurate data:

```json
{
  "meta": { "durationSec": 27.64, "totalFrames": 829, ... },
  "palette": { "keyword": "#ff7eb2", ... },
  "scenes": [ { "id": "S0", "startFrame": 0, "endFrame": 102, ... }, ... ],
  "lines": [ { "id": "S0-L01", "startFrame": 0, "code": "# from hati import kamu", ... }, ... ],
  "cameraCurves": { ... },
  "particleSystem": { ... },
  "effects": { ... }
}
```

Each line includes:
- Frame-accurate start/end timing
- Token-level syntax highlighting with effects (glow, squiggle, scale)
- Visual properties (band thickness, tilt, glow intensity, reflection)
- Typing speed (chars/sec) and pause duration

## 🔧 Customization

### Modify Lyrics/Timing
Edit `src/data/timeline.json`:
- Adjust `startFrame`/`endFrame` per line
- Modify `code` text and `tokens` array
- Change `typingSpeed` for different pacing

### Change Visual Style
- Edit `palette` colors in `timeline.json`
- Modify camera curves in `cameraCurves`
- Adjust particle density in `particleSystem.densityByScene`

### Font
Default: **JetBrains Mono** (via Google Fonts / local TTF)
To change: Update `fontFamily` in `timeline.json` and ensure font is available.

## 📝 Scene Breakdown (27.64s Clip)

| Scene | Time | Frames | Content |
|-------|------|--------|---------|
| **S0 Cold Open** | 0–3.4s | 0–102 | Pre-written header: `# import`, `def multo`, `ilaw = "..."`, comment |
| **S1 Verse** | 3.4–11.7s | 102–351 | 4 lines typing: `can_i_call_you_baby()`, `friend`, `lover`, `end` |
| **S2 Pre-Chorus** | 11.7–12.6s | 351–378 | 2 fast lines: `i_will_be_there()`, `when_you_need_me()` |
| **S3 Chorus** | 12.6–27.0s | 378–810 | **9 lines** - 4× `at_my_worst()` motif + `love`, `best`, `stay`, `storm` |
| **S4 Fade Out** | 27.0–27.64s | 810–829 | `return hati`, `end`, fade to black |

## 🎯 Key Implementation Notes

1. **Sequential frame rendering** - All timing based on 30fps frame counts
2. **No seek-based extraction** - Timeline derived from audio RMS/onset analysis
3. **Cursor behavior** - Solid bar, no blink, pulse only (matches reference)
4. **Active line strip** - Follows typing line, kept at 47% viewport height
5. **Perspective tilt** - -6° to 0° roll, slow noise fluctuation
6. **Reflection** - Vertical mirror below active line, fades with distance

## 🐛 Troubleshooting

### Font not rendering
```bash
# Ensure JetBrains Mono is available
# Or install locally in public/fonts/
```

### Audio out of sync
- Verify `timeline.json` frame counts match audio duration
- Check `fps` setting in `meta` and `remotion.config.ts`

### Render fails
```bash
# Clear cache
rm -rf node_modules/.cache
npm run build
```

## 📄 License

MIT - Based on MiMo visual analysis specification.

---

**Generated from MiMo Visual Style Spec v1** | Audio: 27.64s clip | Remotion 4.x