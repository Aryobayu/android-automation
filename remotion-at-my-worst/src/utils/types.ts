export interface TokenSpan {
  text: string;
  type: "keyword" | "function" | "string" | "identifier" | "comment" | "cursor";
  startChar: number;
  endChar: number;
  effects?: {
    squiggle?: boolean;
    glowRadius?: number;
    scale?: number;
  };
}

export interface LineVisualProps {
  activeLineY: number;
  bandThickness: number;
  tiltDeg: number;
  glowIntensity: number;
  squiggle: boolean;
  reflectionOpacity: number;
  cameraZoom: number;
  cameraPhase: 1 | 2 | 3;
  particleDensity: number;
  badge?: { text: string; appearFrame: number };
}

export interface LineData {
  id: string;
  scene: string;
  startFrame: number;
  endFrame: number;
  startSec: number;
  endSec: number;
  code: string;
  tokens: TokenSpan[];
  typingSpeed: number;
  pauseAfter: number;
  isPreWritten: boolean;
  visual: LineVisualProps;
}

export interface SceneData {
  id: string;
  name: string;
  startFrame: number;
  endFrame: number;
  cameraPhase: 1 | 2 | 3;
  zoomStart: number;
  zoomEnd: number;
  pullBackStartFrame?: number;
  fadeOutStartFrame?: number;
  particleDensity: number;
  showEditorChrome: boolean;
}

export interface Palette {
  keyword: string;
  function: string;
  string: string;
  identifier: string;
  comment: string;
  cursor: string;
  activeLineStrip: string;
  backgroundBase: string;
  backgroundHaze: string;
  warmGlow: string;
  watermark: string;
  squiggle: string;
  badge: string;
}

export interface CameraCurves {
  phase1: { easing: string; description: string };
  phase2: { easing: string; description: string };
  phase3: { easing: string; description: string };
  rollNoise: { amplitudeDeg: number; periodSec: number; description: string };
}

export interface ParticleSystem {
  stars: {
    count: number;
    sizeRange: [number, number];
    color: string;
    opacity: number;
    driftSpeed: number;
    driftDirection: string;
  };
  bokeh: {
    count: number;
    sizeRange: [number, number];
    blur: number;
    opacity: number;
    driftSpeed: number;
    driftDirection: string;
  };
  densityByScene: Record<string, number>;
}

export interface Effects {
  glow: { baseRadius: number; maxRadius: number; intensityCurve: string };
  dofBlur: { activeLineSharpness: number; inactiveBlur: number; strongerBelow: boolean };
  reflection: { offset: number; maxOpacity: number; flip: string; blur: number };
  squiggle: { color: string; amplitude: number; frequency: number };
  activeLineStrip: { thickness: number; color: string; animateWidth: boolean };
  fadeOut: { startFrame: number; endFrame: number; curve: string };
}

export interface WatermarkConfig {
  text: string;
  position: { x: number; y: number };
  color: string;
  fontSize: number;
  opacity: number;
  fadeOutStartFrame: number;
}

export interface TimelineMeta {
  title: string;
  audioPath: string;
  durationSec: number;
  totalFrames: number;
  fps: number;
  canvas: { width: number; height: number };
  styleSpecVersion: string;
  fontFamily: string;
  fontSize: number;
  lineHeight: number;
  charPitch: number;
}

export interface TimelineData {
  meta: TimelineMeta;
  palette: Palette;
  scenes: SceneData[];
  lines: LineData[];
  cameraCurves: CameraCurves;
  particleSystem: ParticleSystem;
  effects: Effects;
  watermark: WatermarkConfig;
}