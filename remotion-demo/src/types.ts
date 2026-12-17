import { z } from "zod";

/**
 * Brand color palette inspired by ssstik.io aesthetic with professional motion graphics standards
 */
export const themeSchema = z.object({
  /** Primary accent color for highlights and callouts */
  accent: z.string().default("#00E5A0"),
  /** Secondary accent for warnings/errors */
  accentWarn: z.string().default("#FF6B4A"),
  /** Background dark */
  bgDark: z.string().default("#0A0F1A"),
  /** Background card */
  bgCard: z.string().default("#111827"),
  /** Text primary */
  textPrimary: z.string().default("#F1F5F9"),
  /** Text muted */
  textMuted: z.string().default("#94A3B8"),
  /** Border subtle */
  borderSubtle: z.string().default("#1E293B"),
  /** Success green */
  success: z.string().default("#22C55E"),
  /** Warning amber */
  warning: z.string().default("#F59E0B"),
  /** Error red */
  error: z.string().default("#EF4444"),
});

export type Theme = z.infer<typeof themeSchema>;

export const defaultTheme: Theme = {
  accent: "#00E5A0",
  accentWarn: "#FF6B4A",
  bgDark: "#0A0F1A",
  bgCard: "#111827",
  textPrimary: "#F1F5F9",
  textMuted: "#94A3B8",
  borderSubtle: "#1E293B",
  success: "#22C55E",
  warning: "#F59E0B",
  error: "#EF4444",
};

/**
 * Kinetic callout/text overlay definition
 */
export const calloutSchema = z.object({
  /** Unique identifier */
  id: z.string(),
  /** Text content (supports \n for line breaks) */
  text: z.string(),
  /** Position anchor */
  anchor: z.enum([
    "top-left",
    "top-center",
    "top-right",
    "center-left",
    "center",
    "center-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
  ]).default("top-center"),
  /** Offset from anchor in pixels */
  offsetX: z.number().default(0),
  offsetY: z.number().default(0),
  /** Animation style */
  style: z.enum(["highlight", "badge", "lower-third", "floating", "typewriter"]).default("highlight"),
  /** Color variant */
  variant: z.enum(["accent", "warn", "success", "neutral"]).default("accent"),
  /** Font size in rem */
  fontSize: z.number().default(1.25),
  /** Font weight */
  fontWeight: z.number().min(100).max(900).default(700),
  /** Entrance delay in seconds */
  delay: z.number().default(0),
  /** Duration in seconds (0 = full segment) */
  duration: z.number().default(0),
  /** Whether to highlight specific words with accent color */
  highlightWords: z.array(z.string()).default([]),
  /** Z-index */
  zIndex: z.number().default(10),
});

export type Callout = z.infer<typeof calloutSchema>;

/**
 * Segment definition for timeline-based editing
 */
export const segmentSchema = z.object({
  /** Unique identifier */
  id: z.string(),
  /** Human-readable label */
  label: z.string(),
  /** Start time in seconds */
  start: z.number().min(0),
  /** End time in seconds */
  end: z.number().min(0),
  /** Which panel to focus: "terminal" | "device" | "both" */
  focus: z.enum(["terminal", "device", "both"]).default("both"),
  /** Camera zoom level (1 = normal, >1 = zoom in) */
  zoom: z.number().min(1).max(4).default(1),
  /** Pan offset as fraction of panel size [-1, 1] */
  panX: z.number().min(-1).max(1).default(0),
  panY: z.number().min(-1).max(1).default(0),
  /** Callouts to show during this segment */
  callouts: z.array(calloutSchema).default([]),
  /** Whether to show status HUD */
  showHud: z.boolean().default(true),
  /** HUD phase label override */
  hudPhase: z.string().optional(),
});

export type Segment = z.infer<typeof segmentSchema>;

/**
 * Camera keyframe for smooth pan/zoom
 */
export const cameraKeyframeSchema = z.object({
  /** Time in seconds */
  time: z.number().min(0),
  /** Zoom level */
  zoom: z.number().min(1).max(4),
  /** Pan X [-1, 1] */
  panX: z.number().min(-1).max(1),
  /** Pan Y [-1, 1] */
  panY: z.number().min(-1).max(1),
  /** Easing function (camelCase to match remotion) */
  easing: z.enum(["linear", "easeIn", "easeOut", "easeInOut", "spring"]).default("easeInOut"),
});

export type CameraKeyframe = z.infer<typeof cameraKeyframeSchema>;

/**
 * Status HUD configuration
 */
export const hudSchema = z.object({
  /** Current phase label */
  phase: z.string(),
  /** Step number (e.g., "3/17") */
  step: z.string().optional(),
  /** Current method badge */
  method: z.string().optional(),
  /** Duration elapsed in current step (seconds) */
  stepDuration: z.number().optional(),
  /** Overall progress 0-1 */
  progress: z.number().min(0).max(1).optional(),
  /** Status indicator */
  status: z.enum(["running", "pass", "fail", "idle"]).default("running"),
});

export type HUD = z.infer<typeof hudSchema>;

/**
 * Complete video edit configuration
 */
export const editConfigSchema = z.object({
  /** Source video path (relative to public/) */
  videoSrc: z.string(),
  /** Video duration in seconds */
  duration: z.number().positive(),
  /** Video FPS */
  fps: z.number().positive(),
  /** Source video dimensions */
  sourceWidth: z.number().positive(),
  sourceHeight: z.number().positive(),
  /** Output composition width */
  width: z.number().positive(),
  /** Output composition height */
  height: z.number().positive(),
  /** Theme */
  theme: themeSchema.default(defaultTheme),
  /** Timeline segments */
  segments: z.array(segmentSchema),
  /** Global camera keyframes (overrides segment zoom/pan) */
  cameraKeyframes: z.array(cameraKeyframeSchema).default([]),
  /** Audio track path (optional) */
  audioSrc: z.string().optional(),
  /** Audio volume 0-1 */
  audioVolume: z.number().min(0).max(1).default(0.3),
  /** Enable film finish effects */
  filmFinish: z.boolean().default(true),
});

export type EditConfig = z.infer<typeof editConfigSchema>;

/**
 * Spring animation config
 */
export const springConfigSchema = z.object({
  stiffness: z.number().default(120),
  damping: z.number().default(18),
  mass: z.number().default(1),
});

export type SpringConfig = z.infer<typeof springConfigSchema>;

export const defaultSpringConfig: SpringConfig = {
  stiffness: 120,
  damping: 18,
  mass: 1,
};