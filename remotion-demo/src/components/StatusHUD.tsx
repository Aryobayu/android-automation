import React from "react";
import { useCurrentFrame, useVideoConfig, spring } from "remotion";
import { HUD, Theme, Segment } from "../types";
import { calculateOpacity, expoOut } from "../utils/animation";

interface StatusHUDProps {
  /** Current HUD state */
  hud: HUD;
  /** Current segment for timing */
  segment: Segment;
  /** Global theme */
  theme: Theme;
  /** Container dimensions */
  containerWidth: number;
  containerHeight: number;
  /** Position anchor */
  anchor?: "top-left" | "top-right" | "bottom-left" | "bottom-right";
  /** Show progress ring */
  showProgressRing?: boolean;
  /** Compact mode */
  compact?: boolean;
}

/**
 * StatusHUD - Minimal heads-up display for test phase/status
 * Shows phase, step, method, and progress in a clean, non-intrusive way
 */
export const StatusHUD: React.FC<StatusHUDProps> = ({
  hud,
  segment,
  theme,
  containerWidth,
  containerHeight,
  anchor = "top-right",
  showProgressRing = true,
  compact = false,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Only show during segment
  const opacity = calculateOpacity(
    frame,
    fps,
    segment.start,
    segment.end,
    0.3,
    0.3
  );

  if (opacity === 0) return null;

  // Progress ring animation
  const progressSpring = spring({
    frame,
    fps,
    config: { stiffness: 80, damping: 12 },
  });

  const animatedProgress = hud.progress !== undefined
    ? hud.progress * expoOut(Math.min(1, progressSpring * 0.5))
    : 0;

  // Status indicator pulse
  const pulseSpring = spring({
    frame,
    fps,
    config: { stiffness: 60, damping: 8 },
  });

  const statusColors = {
    running: theme.accent,
    pass: theme.success,
    fail: theme.error,
    idle: theme.textMuted,
  };

  const statusBgColors = {
    running: `${theme.accent}20`,
    pass: `${theme.success}20`,
    fail: `${theme.error}20`,
    idle: `${theme.borderSubtle}`,
  };

  const statusBorderColors = {
    running: `${theme.accent}60`,
    pass: `${theme.success}60`,
    fail: `${theme.error}60`,
    idle: `${theme.borderSubtle}`,
  };

  const getAnchorStyle = () => {
    const padding = 16;
    switch (anchor) {
      case "top-left":
        return { top: padding, left: padding };
      case "top-right":
        return { top: padding, right: padding };
      case "bottom-left":
        return { bottom: padding, left: padding };
      case "bottom-right":
        return { bottom: padding, right: padding };
    }
  };

  const anchorStyle = getAnchorStyle();

  return (
    <div
      style={{
        position: "absolute",
        ...anchorStyle,
        opacity,
        zIndex: 20,
        pointerEvents: "none",
        transform: "translateY(0)",
      }}
      data-status-hud="true"
    >
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: compact ? 6 : 10,
          alignItems: "flex-end",
        }}
      >
        {/* Phase Badge */}
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            padding: compact ? "4px 10px" : "6px 12px",
            borderRadius: "9999px",
            background: `linear-gradient(135deg, ${theme.bgCard}EE, ${theme.bgDark}EE)`,
            border: `1px solid ${theme.borderSubtle}`,
            backdropFilter: "blur(8px)",
            boxShadow: `0 4px 16px rgba(0,0,0,0.3)`,
            minWidth: compact ? undefined : 140,
          }}
        >
          <span
            style={{
              width: 6,
              height: 6,
              borderRadius: "50%",
              background: statusColors[hud.status],
              boxShadow: `0 0 8px ${statusColors[hud.status]}, 0 0 16px ${statusColors[hud.status]}60`,
              animation: hud.status === "running" ? "pulse 1.5s ease-in-out infinite" : "none",
            }}
          />
          <span
            style={{
              fontSize: compact ? "0.7rem" : "0.75rem",
              fontWeight: 600,
              color: theme.textPrimary,
              fontFamily: "'JetBrains Mono', monospace",
              textTransform: "uppercase",
              letterSpacing: "0.05em",
              whiteSpace: "nowrap",
            }}
          >
            {hud.phase}
          </span>
          {hud.step && (
            <span
              style={{
                fontSize: compact ? "0.65rem" : "0.7rem",
                color: theme.textMuted,
                fontFamily: "'JetBrains Mono', monospace",
                padding: "1px 6px",
                borderRadius: "4px",
                background: theme.bgDark,
              }}
            >
              {hud.step}
            </span>
          )}
        </div>

        {/* Method Badge */}
        {hud.method && (
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
              padding: compact ? "3px 8px" : "4px 10px",
              borderRadius: "6px",
              background: `linear-gradient(135deg, ${theme.accent}15, ${theme.bgCard}DD)`,
              border: `1px solid ${theme.accent}40`,
              backdropFilter: "blur(6px)",
            }}
          >
            <span
              style={{
                fontSize: compact ? "0.6rem" : "0.65rem",
                fontWeight: 700,
                color: theme.accent,
                fontFamily: "'JetBrains Mono', monospace",
                textTransform: "uppercase",
                letterSpacing: "0.03em",
              }}
            >
              {hud.method}
            </span>
            {hud.stepDuration !== undefined && (
              <span
                style={{
                  fontSize: compact ? "0.6rem" : "0.65rem",
                  color: theme.textMuted,
                  fontFamily: "'JetBrains Mono', monospace",
                }}
              >
                {hud.stepDuration.toFixed(1)}s
              </span>
            )}
          </div>
        )}

        {/* Progress Ring / Bar */}
        {showProgressRing && hud.progress !== undefined && (
          <div style={{ position: "relative", width: compact ? 48 : 56, height: compact ? 48 : 56 }}>
            <svg
              width={compact ? 48 : 56}
              height={compact ? 48 : 56}
              style={{
                transform: "rotate(-90deg)",
                filter: "drop-shadow(0 2px 4px rgba(0,0,0,0.3))",
              }}
            >
              <circle
                cx={compact ? 24 : 28}
                cy={compact ? 24 : 28}
                r={compact ? 20 : 24}
                fill="none"
                stroke={theme.borderSubtle}
                strokeWidth={compact ? 3 : 4}
              />
              <circle
                cx={compact ? 24 : 28}
                cy={compact ? 24 : 28}
                r={compact ? 20 : 24}
                fill="none"
                stroke={statusColors[hud.status]}
                strokeWidth={compact ? 3 : 4}
                strokeLinecap="round"
                strokeDasharray={`${(compact ? 20 : 24) * 2 * Math.PI}`}
                strokeDashoffset={`${(compact ? 20 : 24) * 2 * Math.PI * (1 - animatedProgress)}`}
                style={{
                  transition: "stroke-dashoffset 0.3s ease-out",
                  filter: `drop-shadow(0 0 6px ${statusColors[hud.status]})`,
                }}
              />
            </svg>
            <div
              style={{
                position: "absolute",
                inset: 0,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <span
                style={{
                  fontSize: compact ? "0.65rem" : "0.75rem",
                  fontWeight: 700,
                  color: theme.textPrimary,
                  fontFamily: "'JetBrains Mono', monospace",
                }}
              >
                {Math.round(animatedProgress * 100)}%
              </span>
            </div>
          </div>
        )}

        {/* Pulse animation for running status */}
        <style>{`
          @keyframes pulse {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.6; transform: scale(1.1); }
          }
        `}</style>
      </div>
    </div>
  );
};

/**
 * HUDManager - Creates HUD state from segment and global progress
 */
export interface HUDManagerProps {
  /** All segments */
  segments: Segment[];
  /** Global theme */
  theme: Theme;
  /** Container dimensions */
  containerWidth: number;
  containerHeight: number;
  /** Current method from video analysis (optional) */
  currentMethod?: string;
}

export const HUDManager: React.FC<HUDManagerProps> = ({
  segments,
  theme,
  containerWidth,
  containerHeight,
  currentMethod,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const currentTime = frame / fps;
  const totalDuration = durationInFrames / fps;

  // Find current segment
  const currentSegment = segments.find(
    (s) => currentTime >= s.start && currentTime <= s.end
  ) || segments[segments.length - 1];

  // Calculate overall progress
  const overallProgress = currentTime / totalDuration;

  // Calculate segment progress
  const segmentProgress =
    currentSegment.end > currentSegment.start
      ? (currentTime - currentSegment.start) / (currentSegment.end - currentSegment.start)
      : 0;

  // Determine step info (would come from actual test data in production)
  const stepMatch = currentSegment.hudPhase?.match(/(\d+)\/(\d+)/);
  const step = stepMatch ? `${stepMatch[1]}/${stepMatch[2]}` : undefined;

  // Determine method from segment callouts or prop
  const method = currentMethod || 
    currentSegment.callouts.find(c => c.style === "badge")?.text ||
    undefined;

  // Determine status
  let status: HUD["status"] = "running";
  if (currentTime >= currentSegment.end - 0.5) status = "pass";
  if (currentTime < currentSegment.start + 0.5) status = "idle";

  const hud: HUD = {
    phase: currentSegment.hudPhase || currentSegment.label,
    step,
    method,
    stepDuration: currentSegment.end - currentSegment.start,
    progress: Math.max(overallProgress, segmentProgress),
    status,
  };

  if (!currentSegment.showHud) return null;

  return (
    <StatusHUD
      hud={hud}
      segment={currentSegment}
      theme={theme}
      containerWidth={containerWidth}
      containerHeight={containerHeight}
      anchor="top-right"
      showProgressRing={true}
      compact={containerWidth < 800}
    />
  );
};