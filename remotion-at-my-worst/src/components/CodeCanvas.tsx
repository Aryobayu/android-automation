import React, { useEffect, useRef, useMemo } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { LineData, Palette, TimelineData } from "../utils/types";
import timeline from "../data/timeline.json";

const TL = timeline as unknown as TimelineData;

const EDITOR_LEFT = 40;
const EDITOR_TOP = 60;
const EDITOR_WIDTH = 500;
const EDITOR_HEIGHT = 900;
const GUTTER_WIDTH = 35;

interface CodeCanvasProps {
  width: number;
  height: number;
  palette: Palette;
  fontSize: number;
  lineHeight: number;
  charPitch: number;
  showEditorChrome: boolean;
  currentScene: { id: string; showEditorChrome: boolean } | null;
  cameraZoom: number;
  cameraRoll: number;
}

export const CodeCanvas: React.FC<CodeCanvasProps> = ({
  width,
  height,
  palette,
  fontSize,
  lineHeight,
  charPitch,
  showEditorChrome,
  currentScene,
  cameraZoom,
  cameraRoll,
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const frame = useCurrentFrame();

  // --- ALL useMemo hooks at the very top ---
  const currentLine = useMemo(() => TL.lines.find(l => frame >= l.startFrame && frame <= l.endFrame) || null, [frame]);
  const activeLines = useMemo(() => TL.lines.filter(l => frame >= l.startFrame), [frame]);
  const visibleLines = useMemo(() => {
    const cl = currentLine;
    const al = activeLines;
    if (!cl || !al.length) return al.slice(-8);
    const currentIndex = al.findIndex(l => l.id === cl.id);
    if (currentIndex === -1) return al.slice(-8);
    const start = Math.max(0, currentIndex - 3);
    const end = Math.min(al.length, currentIndex + 5);
    return al.slice(start, end);
  }, [activeLines, currentLine]);

  const scrollOffset = useMemo(() => {
    const cl = currentLine;
    const al = activeLines;
    if (!cl || !al.length) return 0;
    const currentIndex = al.findIndex(l => l.id === currentLine?.id);
    if (currentIndex === -1) return 0;
    return currentIndex * lineHeight - (height * 0.47) + EDITOR_TOP + lineHeight / 2;
  }, [activeLines, currentLine, height, lineHeight]);

  const visibleStartIndex = useMemo(() => {
    const cl = currentLine;
    const al = activeLines;
    if (!cl || !al.length) return Math.max(0, al.length - 8);
    const currentIndex = al.findIndex(l => l.id === cl.id);
    return Math.max(0, currentIndex - 3);
  }, [activeLines, currentLine]);

  const visibleLines = useMemo(() => {
    const cl = currentLine;
    const al = activeLines;
    if (!cl || !al.length) return al.slice(-8);
    const currentIndex = al.findIndex(l => l.id === cl.id);
    if (currentIndex === -1) return al.slice(-8);
    const start = Math.max(0, currentIndex - 3);
    const end = Math.min(al.length, currentIndex + 5);
    return al.slice(start, end);
  }, [activeLines, currentLine]);

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const frame = useCurrentFrame();

  // --- Drawing effect ---
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    ctx.save();
    ctx.translate(width / 2, height / 2);
    ctx.rotate((cameraRoll * Math.PI) / 180);
    ctx.scale(cameraZoom, cameraZoom);
    ctx.translate(-width / 2, -height / 2);

    ctx.translate(0, -scrollOffset);

    // Editor background
    ctx.fillStyle = palette.backgroundHaze;
    ctx.globalAlpha = 0.95;
    ctx.fillRect(EDITOR_LEFT - 20, EDITOR_TOP - 20, EDITOR_WIDTH + 40, EDITOR_HEIGHT + 40);
    ctx.globalAlpha = 1.0;

    ctx.strokeStyle = "rgba(165, 192, 250, 0.3)";
    ctx.lineWidth = 1;
    ctx.strokeRect(EDITOR_LEFT - 20, EDITOR_TOP - 20, EDITOR_WIDTH + 40, EDITOR_HEIGHT + 40);

    if (showEditorChrome) {
      ctx.fillStyle = palette.backgroundHaze;
      ctx.globalAlpha = 0.95;
      ctx.fillRect(40, 20, 180, 32);
      ctx.globalAlpha = 1.0;

      ctx.font = `500 ${Math.round(fontSize * 0.6)}px "JetBrains Mono"`;
      ctx.fillStyle = palette.identifier;
      ctx.shadowColor = palette.glowIdentifier;
      ctx.shadowBlur = 4;
      ctx.fillText("multo.py", 52, 42);
      ctx.shadowBlur = 0;

      ctx.font = `${Math.round(fontSize * 0.6)}px "JetBrains Mono"`;
      ctx.fillStyle = palette.comment;
      ctx.globalAlpha = 0.6;
      ctx.fillText("×", 200, 42);
      ctx.globalAlpha = 1.0;

      ctx.font = `${Math.round(fontSize * 0.5)}px "JetBrains Mono"`;
      ctx.fillStyle = palette.comment;
      ctx.globalAlpha = 0.7;
      ctx.fillText("src › multo.py › / multo", 40, 70);
      ctx.globalAlpha = 1.0;
    )

    const safeVisibleLines = Array.isArray(visibleLines) ? visibleLines : [];
    ctx.font = `${Math.round(fontSize * 0.7)}px "JetBrains Mono"`;
    ctx.fillStyle = palette.identifier;
    ctx.globalAlpha = 0.6;
    safeVisibleLines.forEach((line, idx) => {
      const lineNum = String(visibleStartIndex + idx + 1).padStart(3, " ");
      ctx.fillText(lineNum, EDITOR_LEFT - GUTTER_WIDTH + 5, EDITOR_TOP + idx * lineHeight + lineHeight * 0.7);
    });
    ctx.globalAlpha = 1.0;

    if (currentLine) {
      const lineIndex = visibleLines.findIndex(l => l.id === currentLine.id);
      if (lineIndex >= 0) {
        const stripY = EDITOR_TOP + lineIndex * lineHeight - currentLine.visual.bandThickness / 2 + lineHeight / 2;
        const lineDuration = currentLine.endFrame - currentLine.startFrame;
        const progress = lineDuration > 0 ? (frame - currentLine.startFrame) / lineDuration : 1;
        const stripWidth = EDITOR_WIDTH * Math.min(1, Math.max(0.3, progress));

        ctx.fillStyle = palette.activeLineStrip;
        ctx.filter = "blur(4px)";
        ctx.translate(EDITOR_LEFT + stripWidth / 2, stripY + currentLine.visual.bandThickness / 2);
        ctx.rotate((currentLine.visual.tiltDeg * Math.PI) / 180);
        ctx.fillRect(-stripWidth / 2, -currentLine.visual.bandThickness / 2, stripWidth, currentLine.visual.bandThickness);
        ctx.filter = "none";
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.translate(width / 2, height / 2);
        ctx.rotate((cameraRoll * Math.PI) / 180);
        ctx.scale(cameraZoom, cameraZoom);
        ctx.translate(-width / 2, -height / 2);
        ctx.translate(0, -scrollOffset);
      }
    )

    const visibleLinesArr = Array.isArray(visibleLines) ? visibleLines : [];

    visibleLinesArr.forEach((line, idx) => {
      const typingProgress = line.isPreWritten ? 1 : Math.min(1, Math.max(0, (frame - line.startFrame) / Math.max(1, line.endFrame - line.startFrame)));
      const visibleChars = line.isPreWritten ? line.code.length : Math.min(line.code.length, Math.floor(line.code.length * typingProgress));
      const cursorPos = line.isPreWritten || typingProgress >= 1 ? -1 : visibleChars;

      let currentX = 0;
      let charIndex = 0;

      for (const token of line.tokens) {
        const tokenText = token.text;
        const tokenLen = token.text.length;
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
          const scaledFontSize = fontSize * tokenScale;
          const baseFontSize = Math.max(1, Math.round(scaledFontSize));
          ctx.font = `${fontWeight} ${baseFontSize}px "JetBrains Mono"`;

          const baseGlowRadius = Math.max(tokenGlowRadius, 12) * line.visual.glowIntensity;
          const glowColor = tokenGlowColor;

          ctx.shadowColor = glowColor;
          ctx.shadowBlur = baseGlowRadius * 3;
          ctx.shadowOffsetX = 0;
          ctx.shadowOffsetY = 0;
          ctx.fillStyle = tokenColor;
          ctx.fillText(visiblePortion, EDITOR_LEFT + currentX, EDITOR_TOP + idx * lineHeight);

          ctx.shadowBlur = baseGlowRadius * 1.5;
          ctx.fillText(visiblePortion, EDITOR_LEFT + currentX, EDITOR_TOP + idx * lineHeight);

          ctx.shadowBlur = baseGlowRadius;
          ctx.fillText(visiblePortion, EDITOR_LEFT + currentX, EDITOR_TOP + idx * lineHeight);

          ctx.shadowColor = "transparent";
          ctx.shadowBlur = 0;
          ctx.fillStyle = tokenColor;
          ctx.fillText(visiblePortion, EDITOR_LEFT + currentX, EDITOR_TOP + idx * lineHeight);

          currentX += visiblePortion.length * charPitch * tokenScale;
        }
      }

      if (cursorPos >= 0 && line.id === currentLine?.id) {
        let cursorX = 0;
        let charIndex = 0;
        for (const token of line.tokens) {
          const tokenLen = token.text.length;
          if (cursorPos >= charIndex + tokenLen) {
            cursorX += tokenLen * charPitch * (token.effects?.scale || 1);
          } else if (cursorPos > charIndex) {
            cursorX += (cursorPos - charIndex) * charPitch * (token.effects?.scale || 1);
            break;
          }
          charIndex += tokenLen;
        }

        ctx.shadowColor = palette.cursor;
        ctx.shadowBlur = 12;
        ctx.fillStyle = palette.cursor;
        ctx.globalAlpha = 0.9 + 0.1 * Math.sin(frame * 0.3);
        ctx.fillRect(EDITOR_LEFT + cursorX, EDITOR_TOP + idx * lineHeight + 2, 2, fontSize * 1.1);
        ctx.globalAlpha = 1.0;
        ctx.shadowColor = "transparent";
        ctx.shadowBlur = 0;
      }
    });

    ctx.restore();
  }, [frame, visibleLines, currentLine, scrollOffset, showEditorChrome, palette, fontSize, lineHeight, charPitch, cameraZoom, cameraRoll]);

  // --- ALL hooks at the very top ---
  const currentLine = useMemo(() => TL.lines.find(l => frame >= l.startFrame && frame <= l.endFrame) || null, [frame]);
  const activeLines = useMemo(() => TL.lines.filter(l => frame >= l.startFrame), [frame]);
  const visibleLines = useMemo(() => {
    const cl = currentLine;
    const al = activeLines;
    if (!cl || !al.length) return al.slice(-8);
    const currentIndex = al.findIndex(l => l.id === cl.id);
    if (currentIndex === -1) return al.slice(-8);
    const start = Math.max(0, currentIndex - 3);
    const end = Math.min(al.length, currentIndex + 5);
    return al.slice(start, end);
  }, [activeLines, currentLine]);

  const scrollOffset = useMemo(() => {
    const cl = currentLine;
    const al = activeLines;
    if (!cl || !al.length) return 0;
    const currentIndex = al.findIndex(l => l.id === currentLine?.id);
    if (currentIndex === -1) return 0;
    return currentIndex * lineHeight - (height * 0.47) + EDITOR_TOP + lineHeight / 2;
  }, [activeLines, currentLine, height, lineHeight]);

  const visibleStartIndex = useMemo(() => {
    const cl = currentLine;
    const al = activeLines;
    if (!cl || !al.length) return Math.max(0, al.length - 8);
    const currentIndex = al.findIndex(l => l.id === cl.id);
    return Math.max(0, currentIndex - 3);
  }, [activeLines, currentLine]);

  const visibleLines = useMemo(() => {
    const cl = currentLine;
    const al = activeLines;
    if (!cl || !al.length) return al.slice(-8);
    const currentIndex = al.findIndex(l => l.id === cl.id);
    if (currentIndex === -1) return al.slice(-8);
    const start = Math.max(0, currentIndex - 3);
    const end = Math.min(al.length, currentIndex + 5);
    return al.slice(start, end);
  }, [activeLines, currentLine]);

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const frame = useCurrentFrame();

  return (
    <AbsoluteFill width={width} height={height}>
      <canvas
        ref={canvasRef}
        width={width}
        height={height}
        style={{ position: "absolute", inset: 0 }}
      />
    </AbsoluteFill>
  );
};