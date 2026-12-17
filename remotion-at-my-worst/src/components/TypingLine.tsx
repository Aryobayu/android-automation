import React, { useMemo, useRef, useEffect } from "react";
import { AbsoluteFill } from "remotion";
import { LineData, Palette } from "../utils/types";

interface TypingLineProps {
  line: LineData;
  frame: number;
  lineIndex: number;
  fontSize: number;
  lineHeight: number;
  charPitch: number;
  palette: Palette;
  isCurrentLine: boolean;
}

export const TypingLine: React.FC<TypingLineProps> = ({
  line,
  frame,
  lineIndex,
  fontSize,
  lineHeight,
  charPitch,
  palette,
  isCurrentLine,
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const prevFrameRef = useRef<number>(-1);

  const typingProgress = useMemo(() => {
    if (line.isPreWritten) return 1;
    const lineDuration = line.endFrame - line.startFrame;
    if (lineDuration <= 0) return 1;
    const elapsed = frame - line.startFrame;
    if (elapsed <= 0) return 0;
    if (elapsed >= lineDuration) return 1;
    return elapsed / lineDuration;
  }, [line, frame]);

  const visibleChars = useMemo(() => {
    if (line.isPreWritten) return line.code.length;
    const totalChars = line.code.length;
    const charsPerFrame = line.typingSpeed / 30;
    const elapsedFrames = frame - line.startFrame;
    return Math.min(totalChars, Math.floor(elapsedFrames * charsPerFrame));
  }, [line, frame]);

  const cursorPos = useMemo(() => {
    if (line.isPreWritten || typingProgress >= 1) return -1;
    return visibleChars;
  }, [visibleChars, line.isPreWritten, typingProgress]);

  const lineGlowIntensity = line.visual.glowIntensity;

  // Build the visible text with syntax highlighting
  const { textSpans, cursorX } = useMemo(() => {
    let charIndex = 0;
    const spans: Array<{ text: string; color: string; glowColor: string; x: number; glowRadius: number; scale: number; fontWeight: number }> = [];
    let cursorXPos = -1;

    for (const token of line.tokens) {
      const tokenText = token.text;
      const tokenLen = tokenText.length;
      const tokenStart = charIndex;
      const tokenEnd = charIndex + tokenLen;
      charIndex = tokenEnd;

      let visiblePortion = "";
      let showCursor = false;

      if (cursorPos >= tokenEnd) {
        visiblePortion = tokenText;
      } else if (cursorPos > tokenStart) {
        visiblePortion = tokenText.slice(0, cursorPos - tokenStart);
        showCursor = true;
      } else {
        visiblePortion = "";
      }

      if (!visiblePortion && !showCursor) continue;

      const getTokenColor = (type: string) => {
        switch (type) {
          case "keyword": return palette.keyword;
          case "function": return palette.function;
          case "string": return palette.string;
          case "identifier": return palette.identifier;
          case "comment": return palette.comment;
          default: return palette.identifier;
        }
      };

      const getGlowColor = (type: string) => {
        switch (type) {
          case "keyword": return palette.glowKeyword || palette.keyword;
          case "function": return palette.glowFunction || palette.function;
          case "string": return palette.glowString || palette.string;
          case "identifier": return palette.glowIdentifier || palette.identifier;
          case "comment": return palette.comment;
          default: return palette.identifier;
        }
      };

      const tokenColor = getTokenColor(token.type);
      const tokenGlowColor = getGlowColor(token.type);
      const tokenGlowRadius = token.effects?.glowRadius || 0;
      const tokenScale = token.effects?.scale || 1;
      const fontWeight = token.type === "keyword" ? "600" : "400";

      if (visiblePortion) {
        spans.push({
          text: visiblePortion,
          color: tokenColor,
          glowColor: tokenGlowColor,
          x: tokenStart * charPitch,
          glowRadius: tokenGlowRadius,
          scale: tokenScale,
          fontWeight,
        });
      }

      if (showCursor && isCurrentLine) {
        cursorXPos = (tokenStart + visiblePortion.length) * charPitch;
      }
    }

    return { textSpans: spans, cursorX: cursorXPos };
  }, [line, cursorPos, charPitch, palette, isCurrentLine]);

  // Draw on canvas when frame changes
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    // Clear canvas
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Set up font
    ctx.textBaseline = "top";

    let currentX = 0;

    // Draw each span
    for (const span of textSpans) {
      const scaledFontSize = fontSize * span.scale;
      const fontWeight = span.fontWeight;
      ctx.font = `${fontWeight} ${scaledFontSize}px "JetBrains Mono"`;

      // Draw glow layers
      if (span.glowRadius > 0 || lineGlowIntensity > 0.5) {
        const glowRadius = Math.max(span.glowRadius, 8) * lineGlowIntensity;
        ctx.shadowColor = span.glowColor;
        ctx.shadowBlur = glowRadius;
        ctx.shadowOffsetX = 0;
        ctx.shadowOffsetY = 0;
      } else {
        ctx.shadowColor = "transparent";
        ctx.shadowBlur = 0;
      }

      ctx.fillStyle = span.color;
      ctx.fillText(span.text, span.x, 0);

      // Reset shadow
      ctx.shadowColor = "transparent";
      ctx.shadowBlur = 0;

      currentX += span.text.length * charPitch * span.scale;
    }

    // Draw cursor
    if (cursorX >= 0 && isCurrentLine) {
      const pulseOpacity = 0.9 + 0.1 * Math.sin(frame * 0.3);
      ctx.shadowColor = palette.cursor;
      ctx.shadowBlur = 8;
      ctx.fillStyle = palette.cursor;
      ctx.globalAlpha = pulseOpacity;
      ctx.fillRect(cursorX, 2, 2, fontSize * 1.1);
      ctx.globalAlpha = 1.0;
      ctx.shadowColor = "transparent";
      ctx.shadowBlur = 0;
    }

    prevFrameRef.current = frame;
  }, [frame, textSpans, cursorX, lineGlowIntensity, fontSize, charPitch, palette, isCurrentLine]);

  // Canvas size: width based on longest line, height = lineHeight
  const canvasWidth = line.code.length * charPitch + 50;
  const canvasHeight = lineHeight * 1.5;

  return (
    <AbsoluteFill width={1} height={1}>
      <canvas
        ref={canvasRef}
        width={canvasWidth}
        height={canvasHeight}
        style={{
          position: "absolute",
          left: 0,
          top: `${lineIndex * lineHeight}px`,
          transform: `rotate(${line.visual.tiltDeg}deg)`,
          transformOrigin: "left center",
          filter: lineGlowIntensity > 0.7 ? `drop-shadow(0 0 ${20 * lineGlowIntensity}px ${palette.glowKeyword})` : "none",
        }}
      />
    </AbsoluteFill>
  );
};