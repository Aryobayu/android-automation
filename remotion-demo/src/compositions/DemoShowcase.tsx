import React from "react";
import { Video, useCurrentFrame, useVideoConfig, AbsoluteFill, staticFile } from "remotion";
import { EditConfig, Segment, Theme, defaultTheme } from "../types";
import { CameraRig, SplitCameraRig } from "../components/CameraRig";
import { CalloutManager } from "../components/KineticCallout";
import { HUDManager } from "../components/StatusHUD";
import { SubtleFilmFinish, Letterbox } from "../components/SubtleFilmFinish";

/**
 * DemoShowcaseComposition - Main horizontal composition (1920x1080)
 * 
 * Layout: Terminal (left) | Device scrcpy (right)
 * Source video: 1366x768, split roughly 50/50
 */

interface DemoShowcaseCompositionProps {
  /** Edit configuration (optional, uses default if not provided) */
  config?: Partial<EditConfig>;
}

export const DemoShowcaseComposition: React.FC<DemoShowcaseCompositionProps> = ({
  config = {},
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();

  // Merge default config with provided config
  const editConfig: EditConfig = React.useMemo(() => ({
    videoSrc: staticFile("Demo.mp4"),
    duration: 151.0885,
    fps: 30,
    sourceWidth: 1366,
    sourceHeight: 768,
    width: 1920,
    height: 1080,
    theme: defaultTheme,
    segments: getDefaultSegments(),
    cameraKeyframes: getDefaultCameraKeyframes(),
    audioSrc: undefined,
    audioVolume: 0.3,
    filmFinish: true,
    ...config,
  }), [config]);

  const { videoSrc, duration, sourceWidth, sourceHeight, segments, cameraKeyframes, filmFinish, theme } = editConfig;

  // Calculate source video positioning for split screen
  // Source is 1366x768, we split at ~683px for terminal/device
  const terminalSourceX = 0;
  const terminalSourceWidth = 683;
  const deviceSourceX = 683;
  const deviceSourceWidth = 683;

  // Current time
  const currentTime = frame / fps;

  // Find active segment
  const activeSegment = segments.find(
    (s) => currentTime >= s.start && currentTime <= s.end
  ) || segments[segments.length - 1];

  return (
    <SubtleFilmFinish
      theme={theme}
      width={width}
      height={height}
      grain={filmFinish}
      vignette={filmFinish}
      colorGrade={filmFinish}
    >
      <Letterbox targetAspect={width / height} sourceAspect={sourceWidth / sourceHeight} theme={theme}>
        <div style={{ width: "100%", height: "100%", position: "relative" }}>
          {/* Source Video - Terminal Panel */}
          <div
            style={{
              position: "absolute",
              left: 0,
              top: 0,
              width: "50%",
              height: "100%",
              overflow: "hidden",
            }}
          >
            <Video
              src={videoSrc}
              style={{
                position: "absolute",
                left: `-${(terminalSourceX / sourceWidth) * 100}%`,
                top: 0,
                width: `${(sourceWidth / terminalSourceWidth) * 50}%`,
                height: "100%",
                objectFit: "cover",
              }}
            />
          </div>

          {/* Source Video - Device Panel */}
          <div
            style={{
              position: "absolute",
              right: 0,
              top: 0,
              width: "50%",
              height: "100%",
              overflow: "hidden",
            }}
          >
            <Video
              src={videoSrc}
              style={{
                position: "absolute",
                left: `-${(deviceSourceX / sourceWidth) * 100}%`,
                top: 0,
                width: `${(sourceWidth / deviceSourceWidth) * 50}%`,
                height: "100%",
                objectFit: "cover",
              }}
            />
          </div>

          {/* Camera Rig with Callouts and HUD */}
          <SplitCameraRig
            terminalSegment={activeSegment}
            deviceSegment={activeSegment}
            globalKeyframes={cameraKeyframes}
            terminalChildren={
              <>
                <CalloutManager
                  callouts={activeSegment.callouts}
                  segmentStart={activeSegment.start}
                  segmentEnd={activeSegment.end}
                  theme={theme}
                  containerWidth={width / 2}
                  containerHeight={height}
                />
              </>
            }
            deviceChildren={
              <>
                {/* Device panel callouts (can be different) */}
              </>
            }
            direction="row"
            splitRatio={0.5}
          />

          {/* Global HUD */}
          <HUDManager
            segments={segments}
            theme={theme}
            containerWidth={width}
            containerHeight={height}
          />

          {/* Timestamp indicator (debug) */}
          <div
            style={{
              position: "absolute",
              bottom: 12,
              left: 12,
              fontSize: "0.65rem",
              fontFamily: "'JetBrains Mono', monospace",
              color: theme.textMuted,
              opacity: 0.6,
              pointerEvents: "none",
              zIndex: 50,
            }}
          >
            {formatTime(currentTime)} / {formatTime(duration)} • {Math.round(currentTime * fps)}f
          </div>
        </div>
      </Letterbox>
    </SubtleFilmFinish>
  );
};

/**
 * Vertical composition for Shorts/Reels/TikTok (1080x1920)
 * Stacks terminal on top, device on bottom with dynamic focus switching
 */
export const DemoShowcaseCompositionVertical: React.FC<DemoShowcaseCompositionProps> = ({
  config = {},
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();

  const editConfig: EditConfig = React.useMemo(() => ({
    videoSrc: "Demo.mp4",
    duration: 151.0885,
    fps: 30,
    sourceWidth: 1366,
    sourceHeight: 768,
    width: 1080,
    height: 1920,
    theme: defaultTheme,
    segments: getDefaultSegments(),
    cameraKeyframes: getDefaultCameraKeyframes(),
    audioSrc: undefined,
    audioVolume: 0.3,
    filmFinish: true,
    ...config,
  }), [config]);

  const { videoSrc, duration, sourceWidth, sourceHeight, segments, cameraKeyframes, filmFinish, theme } = editConfig;

  const currentTime = frame / fps;
  const activeSegment = segments.find(
    (s) => currentTime >= s.start && currentTime <= s.end
  ) || segments[segments.length - 1];

  // For vertical, we focus on one panel at a time based on segment.focus
  const showTerminal = activeSegment.focus !== "device";
  const showDevice = activeSegment.focus !== "terminal";

  return (
    <SubtleFilmFinish
      theme={theme}
      width={width}
      height={height}
      grain={filmFinish}
      vignette={filmFinish}
      colorGrade={filmFinish}
    >
      <Letterbox targetAspect={width / height} sourceAspect={sourceWidth / sourceHeight} theme={theme}>
        <div style={{ width: "100%", height: "100%", position: "relative", display: "flex", flexDirection: "column" }}>
          {/* Terminal Panel (Top) */}
          <div
            style={{
              flex: showTerminal ? 1 : 0,
              minHeight: showTerminal ? 0 : "100px",
              overflow: "hidden",
              position: "relative",
              opacity: showTerminal ? 1 : 0.3,
              transition: "opacity 0.3s ease",
            }}
          >
            <Video
              src={videoSrc}
              style={{
                position: "absolute",
                left: `-${(0 / sourceWidth) * 100}%`,
                top: 0,
                width: `${(sourceWidth / (sourceWidth / 2)) * 100}%`,
                height: "100%",
                objectFit: "cover",
              }}
            />
            <CameraRig segment={activeSegment} globalKeyframes={cameraKeyframes}>
              <CalloutManager
                callouts={activeSegment.callouts}
                segmentStart={activeSegment.start}
                segmentEnd={activeSegment.end}
                theme={theme}
                containerWidth={width}
                containerHeight={height / 2}
              />
            </CameraRig>
          </div>

          {/* Device Panel (Bottom) */}
          <div
            style={{
              flex: showDevice ? 1 : 0,
              minHeight: showDevice ? 0 : "100px",
              overflow: "hidden",
              position: "relative",
              opacity: showDevice ? 1 : 0.3,
              transition: "opacity 0.3s ease",
            }}
          >
            <Video
              src={videoSrc}
              style={{
                position: "absolute",
                left: `-${(683 / sourceWidth) * 100}%`,
                top: 0,
                width: `${(sourceWidth / (sourceWidth / 2)) * 100}%`,
                height: "100%",
                objectFit: "cover",
              }}
            />
            <CameraRig segment={activeSegment} globalKeyframes={cameraKeyframes}>
              <>
                {/* Device callouts */}
              </>
            </CameraRig>
          </div>

          {/* HUD */}
          <HUDManager
            segments={segments}
            theme={theme}
            containerWidth={width}
            containerHeight={height}
          />

          {/* Timestamp */}
          <div
            style={{
              position: "absolute",
              bottom: 20,
              left: 20,
              fontSize: "0.7rem",
              fontFamily: "'JetBrains Mono', monospace",
              color: theme.textMuted,
              opacity: 0.6,
              pointerEvents: "none",
              zIndex: 50,
            }}
          >
            {formatTime(currentTime)} / {formatTime(duration)}
          </div>
        </div>
      </Letterbox>
    </SubtleFilmFinish>
  );
};

function formatTime(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  const ms = Math.floor((seconds % 1) * 100);
  return `${mins}:${secs.toString().padStart(2, "0")}.${ms.toString().padStart(2, "0")}`;
}

/**
 * Default timeline segments based on Demo.mp4 analysis
 * 
 * Video timeline (151s total):
 * 0-10s: Setup - OpenCode chat, instructions
 * 10-30s: Device check - adb devices, profile list
 * 30-34s: Profile validation
 * 34-151s: Main test run - Mihon app automation
 */
function getDefaultSegments(): Segment[] {
  return [
    {
      id: "setup",
      label: "Setup & Context",
      start: 0,
      end: 10,
      focus: "terminal",
      zoom: 1.1,
      panX: -0.1,
      panY: 0,
      hudPhase: "INIT",
      showHud: true,
      callouts: [
        {
          id: "setup-title",
          text: "Mobile QA Agent Demo",
          anchor: "top-center",
          offsetX: 0,
          offsetY: 0,
          style: "highlight",
          variant: "accent",
          fontSize: 1.5,
          fontWeight: 800,
          delay: 0.5,
          duration: 5,
          highlightWords: ["Mobile QA", "Agent"],
          zIndex: 10,
        },
        {
          id: "setup-desc",
          text: "Automated testing with self-healing selectors",
          anchor: "top-center",
          offsetX: 0,
          offsetY: 60,
          style: "floating",
          variant: "neutral",
          fontSize: 0.9,
          fontWeight: 400,
          delay: 1.5,
          duration: 4,
          highlightWords: [],
          zIndex: 10,
        },
      ],
    },
    {
      id: "device-check",
      label: "Device Connection",
      start: 10,
      end: 30,
      focus: "terminal",
      zoom: 1.15,
      panX: -0.15,
      panY: -0.05,
      hudPhase: "DEVICE CHECK",
      showHud: true,
      callouts: [
        {
          id: "adb-command",
          text: "adb devices → 192.168.1.3:40139 device",
          anchor: "bottom-center",
          offsetX: 0,
          offsetY: -40,
          style: "badge",
          variant: "success",
          fontSize: 0.85,
          fontWeight: 600,
          delay: 2,
          duration: 4,
          highlightWords: ["device", "connected"],
          zIndex: 10,
        },
        {
          id: "profile-list",
          text: "qa.profile_list → 2 profiles found",
          anchor: "bottom-center",
          offsetX: 0,
          offsetY: -40,
          style: "badge",
          variant: "accent",
          fontSize: 0.85,
          fontWeight: 600,
          delay: 10,
          duration: 4,
          highlightWords: ["Mihon", "Wikipedia"],
          zIndex: 10,
        },
      ],
    },
    {
      id: "validation",
      label: "Profile Validation",
      start: 30,
      end: 34,
      focus: "terminal",
      zoom: 1.2,
      panX: -0.15,
      panY: -0.05,
      hudPhase: "VALIDATE",
      showHud: true,
      callouts: [
        {
          id: "validate-cmd",
          text: "qa.profile_validate → valid: true (17 steps)",
          anchor: "center",
          offsetX: 0,
          offsetY: 0,
          style: "lower-third",
          variant: "success",
          fontSize: 1,
          fontWeight: 600,
          delay: 0.5,
          duration: 3,
          highlightWords: ["valid", "17 steps"],
          zIndex: 10,
        },
      ],
    },
    {
      id: "launch",
      label: "Launch Mihon App",
      start: 34,
      end: 50,
      focus: "device",
      zoom: 1.3,
      panX: 0.1,
      panY: -0.1,
      hudPhase: "LAUNCH",
      showHud: true,
      callouts: [
        {
          id: "launch-app",
          text: "📱 Launching app.mihon",
          anchor: "top-center",
          offsetX: 0,
          offsetY: 0,
          style: "floating",
          variant: "accent",
          fontSize: 1.1,
          fontWeight: 700,
          delay: 1,
          duration: 4,
          highlightWords: ["Launching", "Mihon"],
          zIndex: 10,
        },
        {
          id: "method-xml",
          text: "Method: 📋 XML Selector",
          anchor: "bottom-center",
          offsetX: 0,
          offsetY: -30,
          style: "badge",
          variant: "accent",
          fontSize: 0.8,
          fontWeight: 600,
          delay: 3,
          duration: 8,
          highlightWords: ["XML"],
          zIndex: 10,
        },
      ],
    },
    {
      id: "verify-empty",
      label: "Verify Empty Library",
      start: 50,
      end: 65,
      focus: "device",
      zoom: 1.2,
      panX: 0.05,
      panY: 0,
      hudPhase: "VERIFY EMPTY",
      showHud: true,
      callouts: [
        {
          id: "verify-empty",
          text: "✓ Library empty state confirmed",
          anchor: "bottom-center",
          offsetX: 0,
          offsetY: -30,
          style: "badge",
          variant: "success",
          fontSize: 0.85,
          fontWeight: 600,
          delay: 1,
          duration: 4,
          highlightWords: ["confirmed"],
          zIndex: 10,
        },
      ],
    },
    {
      id: "discover",
      label: "Discover Tab Navigation",
      start: 65,
      end: 85,
      focus: "device",
      zoom: 1.25,
      panX: 0.1,
      panY: -0.05,
      hudPhase: "DISCOVER",
      showHud: true,
      callouts: [
        {
          id: "tap-discover",
          text: "👆 Tap Discover → Source List",
          anchor: "top-center",
          offsetX: 0,
          offsetY: 0,
          style: "floating",
          variant: "accent",
          fontSize: 1,
          fontWeight: 700,
          delay: 1,
          duration: 4,
          highlightWords: ["Discover"],
          zIndex: 10,
        },
        {
          id: "method-semantic",
          text: "Method: 🎯 Semantic Search",
          anchor: "bottom-center",
          offsetX: 0,
          offsetY: -30,
          style: "badge",
          variant: "warn",
          fontSize: 0.8,
          fontWeight: 600,
          delay: 5,
          duration: 10,
          highlightWords: ["Semantic"],
          zIndex: 10,
        },
      ],
    },
    {
      id: "add-source",
      label: "Add Source (Komiku)",
      start: 85,
      end: 105,
      focus: "both",
      zoom: 1.15,
      panX: 0,
      panY: 0,
      hudPhase: "ADD SOURCE",
      showHud: true,
      callouts: [
        {
          id: "select-komiku",
          text: "📖 Select Komiku Source",
          anchor: "top-center",
          offsetX: 0,
          offsetY: 0,
          style: "highlight",
          variant: "accent",
          fontSize: 1.1,
          fontWeight: 700,
          delay: 1,
          duration: 4,
          highlightWords: ["Komiku"],
          zIndex: 10,
        },
        {
          id: "cache-hit",
          text: "⚡ Cache Hit → Instant Select",
          anchor: "bottom-center",
          offsetX: 0,
          offsetY: -30,
          style: "badge",
          variant: "success",
          fontSize: 0.8,
          fontWeight: 600,
          delay: 8,
          duration: 6,
          highlightWords: ["Cache Hit"],
          zIndex: 10,
        },
      ],
    },
    {
      id: "browse-manga",
      label: "Browse Manga (One Piece)",
      start: 105,
      end: 125,
      focus: "device",
      zoom: 1.2,
      panX: 0.05,
      panY: -0.05,
      hudPhase: "BROWSE",
      showHud: true,
      callouts: [
        {
          id: "one-piece",
          text: "🏴‍☠️ One Piece • 1091 Chapters",
          anchor: "top-center",
          offsetX: 0,
          offsetY: 0,
          style: "floating",
          variant: "accent",
          fontSize: 1.1,
          fontWeight: 700,
          delay: 1,
          duration: 5,
          highlightWords: ["One Piece", "1091"],
          zIndex: 10,
        },
        {
          id: "tap-chapter",
          text: "📖 Tap Chapter 1091",
          anchor: "bottom-center",
          offsetX: 0,
          offsetY: -30,
          style: "badge",
          variant: "accent",
          fontSize: 0.85,
          fontWeight: 600,
          delay: 8,
          duration: 6,
          highlightWords: ["Chapter 1091"],
          zIndex: 10,
        },
      ],
    },
    {
      id: "reader-nav",
      label: "Reader Navigation",
      start: 125,
      end: 145,
      focus: "device",
      zoom: 1.3,
      panX: 0.05,
      panY: 0,
      hudPhase: "READER",
      showHud: true,
      callouts: [
        {
          id: "reader-open",
          text: "📖 Reader Opened",
          anchor: "top-center",
          offsetX: 0,
          offsetY: 0,
          style: "highlight",
          variant: "accent",
          fontSize: 1.2,
          fontWeight: 800,
          delay: 0.5,
          duration: 3,
          highlightWords: ["Reader"],
          zIndex: 10,
        },
        {
          id: "swipe-nav",
          text: "↔️ Swipe Navigation → Prev/Next",
          anchor: "bottom-center",
          offsetX: 0,
          offsetY: -30,
          style: "floating",
          variant: "neutral",
          fontSize: 0.9,
          fontWeight: 500,
          delay: 5,
          duration: 8,
          highlightWords: ["Swipe", "Prev", "Next"],
          zIndex: 10,
        },
      ],
    },
    {
      id: "report",
      label: "Report Generation",
      start: 145,
      end: 151,
      focus: "terminal",
      zoom: 1.2,
      panX: -0.15,
      panY: -0.05,
      hudPhase: "REPORT",
      showHud: true,
      callouts: [
        {
          id: "report-done",
          text: "✅ Professional Report Generated",
          anchor: "center",
          offsetX: 0,
          offsetY: 0,
          style: "lower-third",
          variant: "success",
          fontSize: 1.1,
          fontWeight: 700,
          delay: 0.5,
          duration: 4,
          highlightWords: ["Report", "Generated"],
          zIndex: 10,
        },
        {
          id: "report-path",
          text: "report_professional.html + screenrecord.mp4",
          anchor: "center",
          offsetX: 0,
          offsetY: 50,
          style: "badge",
          variant: "accent",
          fontSize: 0.8,
          fontWeight: 500,
          delay: 2,
          duration: 3,
          highlightWords: ["professional", "screenrecord"],
          zIndex: 10,
        },
      ],
    },
  ];
}

function getDefaultCameraKeyframes(): Array<{
  time: number;
  zoom: number;
  panX: number;
  panY: number;
  easing: "linear" | "easeIn" | "easeOut" | "easeInOut" | "spring";
}> {
  return [
    { time: 0, zoom: 1, panX: 0, panY: 0, easing: "easeInOut" },
    { time: 10, zoom: 1.1, panX: -0.1, panY: 0, easing: "easeInOut" },
    { time: 34, zoom: 1.15, panX: -0.15, panY: -0.05, easing: "easeInOut" },
    { time: 34, zoom: 1.3, panX: 0.1, panY: -0.1, easing: "spring" }, // Switch to device
    { time: 65, zoom: 1.25, panX: 0.1, panY: -0.05, easing: "easeInOut" },
    { time: 85, zoom: 1.15, panX: 0, panY: 0, easing: "easeInOut" },
    { time: 105, zoom: 1.2, panX: 0.05, panY: -0.05, easing: "easeInOut" },
    { time: 125, zoom: 1.3, panX: 0.05, panY: 0, easing: "spring" },
    { time: 145, zoom: 1.2, panX: -0.15, panY: -0.05, easing: "easeInOut" }, // Back to terminal
    { time: 151, zoom: 1, panX: 0, panY: 0, easing: "easeInOut" },
  ];
}