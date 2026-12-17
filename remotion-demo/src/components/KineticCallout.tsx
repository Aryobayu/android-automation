import React from "react";
import { useCurrentFrame, useVideoConfig, spring } from "remotion";
import { Callout, Theme } from "../types";
import { calculateOpacity, calculateSlideTransform, expoOut } from "../utils/animation";

interface KineticCalloutProps {
  callout: Callout;
  /** Segment start time for relative timing */
  segmentStart: number;
  /** Segment end time for relative timing */
  segmentEnd: number;
  /** Global theme */
  theme: Theme;
  /** Container width for positioning */
  containerWidth: number;
  /** Container height for positioning */
  containerHeight: number;
  /** Additional className */
  className?: string;
}

/**
 * KineticCallout - Modern animated text overlays with multiple styles
 * 
 * Supports: highlight, badge, lower-third, floating, typewriter
 * All animations are frame-deterministic using remotion's spring/interpolate.
 */
export const KineticCallout: React.FC<KineticCalloutProps> = ({
  callout,
  segmentStart,
  segmentEnd,
  theme,
  containerWidth,
  containerHeight,
  className = "",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Calculate absolute timing
  const absoluteStart = segmentStart + callout.delay;
  const absoluteEnd = callout.duration > 0
    ? absoluteStart + callout.duration
    : segmentEnd;

  // Opacity animation
  const opacity = calculateOpacity(frame, fps, absoluteStart, absoluteEnd, 0.35, 0.25);

  // Slide entrance animation
  const slide = calculateSlideTransform(frame, fps, absoluteStart, absoluteEnd, "up", 40, 0.5);

  // Scale spring for pop-in effect
  const scaleSpring = spring({
    frame: frame - Math.round(absoluteStart * fps),
    fps,
    config: { stiffness: 180, damping: 15, mass: 1 },
  });
  const scale = frame / fps < absoluteStart ? 0.85 : expoOut(Math.min(1, scaleSpring * 1.2));

  // Calculate position
  const position = getPosition(callout, containerWidth, containerHeight);

  // Variant colors
  const variantColors: Record<Callout["variant"], string> = {
    accent: theme.accent,
    warn: theme.accentWarn,
    success: theme.success,
    neutral: theme.textMuted,
  };

  const bgColors: Record<Callout["variant"], string> = {
    accent: `${theme.accent}20`,
    warn: `${theme.accentWarn}20`,
    success: `${theme.success}20`,
    neutral: `${theme.borderSubtle}`,
  };

  const borderColors: Record<Callout["variant"], string> = {
    accent: `${theme.accent}60`,
    warn: `${theme.accentWarn}60`,
    success: `${theme.success}60`,
    neutral: `${theme.borderSubtle}`,
  };

  if (opacity === 0) return null;

  // Render text with highlighted words
  const renderText = () => {
    if (callout.highlightWords.length === 0) {
      return callout.text;
    }

    const parts = callout.text.split(/(\s+)/);
    return parts.map((part: string, i: number) => {
      const isHighlighted = callout.highlightWords.some(
        (word: string) => part.toLowerCase().includes(word.toLowerCase())
      );
      if (isHighlighted) {
        const variant = callout.variant as keyof typeof variantColors;
        return (
          <span
            key={i}
            style={{
              color: variantColors[variant],
              fontWeight: 800,
              background: `linear-gradient(90deg, ${variantColors[variant]}20, transparent)`,
              padding: "0 2px",
              borderRadius: "2px",
            }}
          >
            {part}
          </span>
        );
      }
      return <span key={i}>{part}</span>;
    });
  };

  const baseStyle: React.CSSProperties = {
    position: "absolute",
    ...position,
    transform: `translate(${slide.x}px, ${slide.y}px) scale(${scale})`,
    opacity,
    zIndex: callout.zIndex,
    pointerEvents: "none",
    transition: "none", // We handle all animation via frame
  };

  const contentStyle: React.CSSProperties = {
    fontSize: `${callout.fontSize}rem`,
    fontWeight: callout.fontWeight,
    lineHeight: 1.3,
    fontFamily: "'JetBrains Mono', 'Fira Code', 'Monospace', monospace",
    color: theme.textPrimary,
    textShadow: "0 2px 8px rgba(0,0,0,0.4)",
  };

  switch (callout.style) {
    case "badge":
      return (
        <div
          style={{
            ...baseStyle,
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            padding: "6px 14px",
            borderRadius: "9999px",
            background: `linear-gradient(135deg, ${bgColors[callout.variant]}, ${theme.bgCard})`,
            border: `1px solid ${borderColors[callout.variant]}`,
            boxShadow: `0 4px 24px ${variantColors[callout.variant]}30, inset 0 1px 0 ${variantColors[callout.variant]}20`,
            backdropFilter: "blur(8px)",
          }}
          className={className}
        >
          <span style={{ ...contentStyle, whiteSpace: "nowrap" }}>{renderText()}</span>
        </div>
      );

    case "lower-third":
      return (
        <div
          style={{
            ...baseStyle,
            display: "flex",
            alignItems: "center",
            gap: "12px",
            padding: "10px 18px",
            minWidth: "300px",
            maxWidth: "80%",
            borderRadius: "8px",
            background: `linear-gradient(90deg, ${theme.bgCard}EE, ${theme.bgDark}EE)`,
            border: `1px solid ${borderColors[callout.variant]}`,
            boxShadow: `0 8px 32px rgba(0,0,0,0.4), 0 0 0 1px ${variantColors[callout.variant]}30`,
            backdropFilter: "blur(12px)",
          }}
          className={className}
        >
          <div
            style={{
              width: "4px",
              height: "60%",
              borderRadius: "2px",
              background: `linear-gradient(180deg, ${variantColors[callout.variant]}, ${variantColors[callout.variant]}40)`,
            }}
          />
          <div style={{ ...contentStyle, flex: 1 }}>{renderText()}</div>
        </div>
      );

    case "floating":
      return (
        <div
          style={{
            ...baseStyle,
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            padding: "8px 16px",
            borderRadius: "10px",
            background: `linear-gradient(135deg, ${bgColors[callout.variant]}, ${theme.bgCard}DD)`,
            border: `1px solid ${borderColors[callout.variant]}`,
            boxShadow: `0 8px 32px ${variantColors[callout.variant]}25, 0 0 0 1px ${variantColors[callout.variant]}20`,
            backdropFilter: "blur(10px)",
          }}
          className={className}
        >
          <span style={{ ...contentStyle, whiteSpace: "nowrap" }}>{renderText()}</span>
        </div>
      );

    case "typewriter":
      // Typewriter effect based on frame
      const typewriterProgress = Math.min(1, (frame / fps - absoluteStart) / Math.max(0.05, callout.duration || 2));
      const visibleChars = Math.floor(callout.text.length * typewriterProgress);
      const showCursor = typewriterProgress < 1 && frame % 30 < 15;
      return (
        <div
          style={{
            ...baseStyle,
            display: "inline-block",
            padding: "10px 16px",
            borderRadius: "8px",
            background: `linear-gradient(135deg, ${bgColors[callout.variant]}, ${theme.bgCard}DD)`,
            border: `1px solid ${borderColors[callout.variant]}`,
            boxShadow: `0 8px 32px ${variantColors[callout.variant]}25`,
            backdropFilter: "blur(10px)",
            overflow: "hidden",
            whiteSpace: "pre-wrap",
          }}
          className={className}
        >
          <span style={{ ...contentStyle, fontFamily: "'JetBrains Mono', monospace" }}>
            {callout.text.slice(0, visibleChars)}
            {showCursor && <span style={{ opacity: 1 }}>▌</span>}
          </span>
        </div>
      );

    case "highlight":
    default:
      return (
        <div
          style={{
            ...baseStyle,
            display: "inline-flex",
            alignItems: "center",
            gap: "8px",
            padding: "8px 16px",
            borderRadius: "8px",
            background: `linear-gradient(135deg, ${bgColors[callout.variant]}, ${theme.bgCard}DD)`,
            border: `1px solid ${borderColors[callout.variant]}`,
            boxShadow: `0 8px 32px ${variantColors[callout.variant]}25, 0 0 0 1px ${variantColors[callout.variant]}20`,
            backdropFilter: "blur(10px)",
          }}
          className={className}
        >
          <span style={{ ...contentStyle, whiteSpace: "pre-wrap" }}>{renderText()}</span>
        </div>
      );
  }
};

function getPosition(
  callout: Callout,
  containerWidth: number,
  containerHeight: number
): { left?: number; right?: number; top?: number; bottom?: number; transform?: string } {
  const padding = 24;
  const x = callout.offsetX;
  const y = callout.offsetY;

  switch (callout.anchor) {
    case "top-left":
      return { left: padding + x, top: padding + y };
    case "top-center":
      return { left: containerWidth / 2 + x, top: padding + y, transform: "translateX(-50%)" };
    case "top-right":
      return { right: padding - x, top: padding + y };
    case "center-left":
      return { left: padding + x, top: containerHeight / 2 + y, transform: "translateY(-50%)" };
    case "center":
      return { left: containerWidth / 2 + x, top: containerHeight / 2 + y, transform: "translate(-50%, -50%)" };
    case "center-right":
      return { right: padding - x, top: containerHeight / 2 + y, transform: "translateY(-50%)" };
    case "bottom-left":
      return { left: padding + x, bottom: padding - y };
    case "bottom-center":
      return { left: containerWidth / 2 + x, bottom: padding - y, transform: "translateX(-50%)" };
    case "bottom-right":
      return { right: padding - x, bottom: padding - y };
    default:
      return { left: padding + x, top: padding + y };
  }
}

/**
 * CalloutManager - Renders all callouts for a segment
 */
interface CalloutManagerProps {
  callouts: Callout[];
  segmentStart: number;
  segmentEnd: number;
  theme: Theme;
  containerWidth: number;
  containerHeight: number;
}

export const CalloutManager: React.FC<CalloutManagerProps> = ({
  callouts,
  segmentStart,
  segmentEnd,
  theme,
  containerWidth,
  containerHeight,
}) => {
  if (callouts.length === 0) return null;

  return (
    <div style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 10 }}>
      {callouts.map((callout) => (
        <KineticCallout
          key={callout.id}
          callout={callout}
          segmentStart={segmentStart}
          segmentEnd={segmentEnd}
          theme={theme}
          containerWidth={containerWidth}
          containerHeight={containerHeight}
        />
      ))}
    </div>
  );
};