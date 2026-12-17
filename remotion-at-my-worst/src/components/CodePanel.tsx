import React, { useMemo } from "react";
import { AbsoluteFill, interpolate } from "remotion";
import { LineData, Palette } from "../utils/types";
import { TypingLine } from "./TypingLine";

interface CodePanelProps {
  frame: number;
  width: number;
  height: number;
  lines: LineData[];
  currentLine: LineData | null;
  currentScene: { id: string; showEditorChrome: boolean } | null;
  palette: Palette;
  fontSize: number;
  lineHeight: number;
  charPitch: number;
  showEditorChrome: boolean;
}

const EDITOR_LEFT = 40;
const EDITOR_TOP = 60;
const EDITOR_WIDTH = 500;
const EDITOR_HEIGHT = 900;
const GUTTER_WIDTH = 35;

export const CodePanel: React.FC<CodePanelProps> = ({
  frame,
  width,
  height,
  lines,
  currentLine,
  currentScene,
  palette,
  fontSize,
  lineHeight,
  charPitch,
  showEditorChrome,
}) => {
  const visibleLines = useMemo(() => {
    if (!currentLine || !lines.length) return lines.slice(-8);
    const currentIndex = lines.findIndex(l => l.id === currentLine.id);
    if (currentIndex === -1) return lines.slice(-8);
    const start = Math.max(0, currentIndex - 3);
    const end = Math.min(lines.length, currentIndex + 5);
    return lines.slice(start, end);
  }, [lines, currentLine]);

  const activeLineYRatio = 0.47;
  const activeLineScreenY = height * activeLineYRatio;

  const scrollOffset = useMemo(() => {
    if (!currentLine || !lines.length) return 0;
    const currentIndex = lines.findIndex(l => l.id === currentLine.id);
    if (currentIndex === -1) return 0;
    return currentIndex * lineHeight - activeLineScreenY + EDITOR_TOP + lineHeight / 2;
  }, [lines, currentLine, height, lineHeight]);

  const visibleStartIndex = useMemo(() => {
    if (!currentLine || !lines.length) return Math.max(0, lines.length - 8);
    const currentIndex = lines.findIndex(l => l.id === currentLine.id);
    return Math.max(0, currentIndex - 3);
  }, [lines, currentLine]);

  const safeVisibleLines = Array.isArray(visibleLines) ? visibleLines : [];

  return (
    <AbsoluteFill width={width} height={height}>
      <div
        style={{
          transform: `translate(0, ${-scrollOffset}px)`,
          transformOrigin: "top left",
        }}
      >
        {/* Editor chrome (tab bar, breadcrumb) - only in S0 */}
        {showEditorChrome && (
          <EditorChrome
            width={width}
            palette={palette}
            fontSize={fontSize}
          />
        )}

        {/* Editor background panel */}
        <div
          style={{
            position: "absolute",
            left: `${EDITOR_LEFT - 20}px`,
            top: `${EDITOR_TOP - 20}px`,
            width: `${EDITOR_WIDTH + 40}px`,
            height: `${EDITOR_HEIGHT + 40}px`,
            borderRadius: "16px",
            background: palette.backgroundHaze,
            opacity: 0.95,
            border: "1px solid rgba(165, 192, 250, 0.3)",
            boxShadow: "0 20px 60px rgba(0,0,0,0.7), inset 0 1px 0 rgba(165,192,250,0.1)",
          }}
        />

        {/* Gutter (line numbers) */}
        <Gutter
          lines={safeVisibleLines}
          startLineNumber={visibleStartIndex + 1}
          fontSize={fontSize * 0.7}
          lineHeight={lineHeight}
          palette={palette}
          x={EDITOR_LEFT - GUTTER_WIDTH}
          y={EDITOR_TOP}
        />

        {/* Active line highlight strip */}
        {currentLine && (
          <ActiveLineStrip
            frame={frame}
            line={currentLine}
            width={EDITOR_WIDTH}
            lineHeight={lineHeight}
            palette={palette}
            x={EDITOR_LEFT}
            y={EDITOR_TOP}
            lineIndex={safeVisibleLines.findIndex(l => l.id === currentLine.id)}
          />
        )}

        {/* Code lines */}
        <div style={{ position: "absolute", left: `${EDITOR_LEFT}px`, top: `${EDITOR_TOP}px` }}>
          {safeVisibleLines.map((line, idx) => (
            <TypingLine
              key={line.id}
              line={line}
              frame={frame}
              lineIndex={idx}
              fontSize={fontSize}
              lineHeight={lineHeight}
              charPitch={charPitch}
              palette={palette}
              isCurrentLine={line.id === currentLine?.id}
            />
          ))}
        </div>

        {/* Reflection of active line */}
        {currentLine && (
          <ActiveLineReflection
            frame={frame}
            line={currentLine}
            width={EDITOR_WIDTH}
            lineHeight={lineHeight}
            palette={palette}
            x={EDITOR_LEFT}
            y={EDITOR_TOP}
            scrollOffset={0}
            lineIndex={safeVisibleLines.findIndex(l => l.id === currentLine.id)}
          />
        )}
      </div>
    </AbsoluteFill>
  );
};

// Sub-components
const EditorChrome: React.FC<{
  width: number;
  palette: Palette;
  fontSize: number;
}> = ({ width, palette, fontSize }) => (
  <div style={{ position: "absolute", left: "40px", top: "20px" }}>
    {/* Tab bar */}
    <div
      style={{
        position: "absolute",
        left: 0,
        top: 0,
        width: "180px",
        height: "32px",
        borderRadius: "8px",
        background: palette.backgroundHaze,
        opacity: 0.95,
        borderBottom: "1px solid rgba(165,192,250,0.3)",
        display: "flex",
        alignItems: "center",
        paddingLeft: "12px",
        boxShadow: "0 2px 8px rgba(0,0,0,0.5)",
      }}
    >
      <span
        style={{
          fontSize: `${fontSize * 0.6}px`,
          fontFamily: "JetBrains Mono",
          color: palette.identifier,
          fontWeight: 500,
          textShadow: `0 0 4px ${palette.glowIdentifier}, 0 0 8px ${palette.glowIdentifier}`,
        }}
      >
        multo.py
      </span>
      <span
        style={{
          marginLeft: "auto",
          marginRight: "12px",
          fontSize: `${fontSize * 0.6}px`,
          fontFamily: "JetBrains Mono",
          color: palette.comment,
          opacity: 0.8,
        }}
      >
        ×
      </span>
    </div>

    {/* Breadcrumb */}
    <div
      style={{
        position: "absolute",
        left: 0,
        top: "50px",
        fontSize: `${fontSize * 0.5}px`,
        fontFamily: "JetBrains Mono",
        color: palette.comment,
        opacity: 0.8,
        textShadow: `0 0 2px ${palette.comment}`,
      }}
    >
      src › multo.py › / multo
    </div>
  </div>
);

const Gutter: React.FC<{
  lines: LineData[];
  startLineNumber: number;
  fontSize: number;
  lineHeight: number;
  palette: Palette;
  x: number;
  y: number;
}> = ({ lines, startLineNumber, fontSize, lineHeight, palette, x, y }) => (
  <div style={{ position: "absolute", left: `${x}px`, top: `${y}px`, width: `${GUTTER_WIDTH}px`, textAlign: "right", paddingRight: "5px" }}>
    {lines.map((line, idx) => (
      <div
        key={line.id}
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: `${idx * lineHeight + lineHeight * 0.7}px`,
          fontSize: `${fontSize}px`,
          fontFamily: "JetBrains Mono",
          color: palette.identifier,
          opacity: 0.6,
          userSelect: "none",
          whiteSpace: "pre",
          textShadow: `0 0 4px ${palette.glowIdentifier}`,
        }}
      >
        {String(startLineNumber + idx).padStart(3, " ")}
      </div>
    ))}
  </div>
);

const ActiveLineStrip: React.FC<{
  frame: number;
  line: LineData;
  width: number;
  lineHeight: number;
  palette: Palette;
  x: number;
  y: number;
  lineIndex: number;
}> = ({ frame, line, width, lineHeight, palette, x, y, lineIndex }) => {
  const stripY = y + lineIndex * lineHeight - line.visual.bandThickness / 2 + lineHeight / 2;

  const stripWidth = interpolate(
    (frame - line.startFrame) / Math.max(1, line.endFrame - line.startFrame),
    [0, 0.5, 1],
    [width * 0.3, width * 1.0, width * 1.0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <div
      style={{
        position: "absolute",
        left: `${x}px`,
        top: `${stripY}px`,
        width: `${stripWidth}px`,
        height: `${line.visual.bandThickness}px`,
        background: palette.activeLineStrip,
        filter: "blur(4px)",
        boxShadow: `0 0 12px ${palette.glowIdentifier}, 0 0 24px ${palette.glowIdentifier}`,
        transformOrigin: "center",
        transform: `rotate(${line.visual.tiltDeg}deg)`,
        pointerEvents: "none",
      }}
    />
  );
};

const ActiveLineReflection: React.FC<{
  frame: number;
  line: LineData;
  width: number;
  lineHeight: number;
  palette: Palette;
  x: number;
  y: number;
  scrollOffset: number;
  lineIndex: number;
}> = ({ frame, line, width, lineHeight, palette, x, y, lineIndex }) => {
  const reflectionY = y + (lineIndex + 1) * lineHeight + 12;
  const progress = (frame - line.startFrame) / Math.max(1, line.endFrame - line.startFrame);
  const opacity = line.visual.reflectionOpacity * Math.min(1, progress * 2) * (1 - progress * 0.3);

  return (
    <div
      style={{
        position: "absolute",
        left: `${x}px`,
        top: `${reflectionY}px`,
        width: `${width}px`,
        height: `${lineHeight}px`,
        background: `linear-gradient(180deg, ${palette.glowIdentifier}80 0%, transparent 100%)`,
        opacity: opacity,
        filter: "blur(4px)",
        pointerEvents: "none",
        transform: "scaleY(-1)",
        transformOrigin: "top",
      }}
    />
  );
};