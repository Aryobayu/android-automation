import React, { useEffect, useRef } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";

export const TestCodeCanvas: React.FC = () => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const frame = useCurrentFrame();

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    // Clear
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Draw bright white text
    ctx.font = "bold 30px JetBrains Mono";
    ctx.textBaseline = "top";
    ctx.fillStyle = "#ffffff";
    ctx.shadowColor = "#ff7eb2";
    ctx.shadowBlur = 20;
    ctx.fillText("TEST WHITE TEXT", 40, 100);

    // Draw amber
    ctx.font = "30px JetBrains Mono";
    ctx.fillStyle = "#fff8e0";
    ctx.shadowColor = "#fbd68f";
    ctx.shadowBlur = 15;
    ctx.fillText("AMBER FUNCTION", 40, 160);

    // Draw mint
    ctx.font = "30px JetBrains Mono";
    ctx.fillStyle = "#e0fff8";
    ctx.shadowColor = "#8ce5cd";
    ctx.shadowBlur = 15;
    ctx.fillText("MINT STRING", 40, 220);

    // Draw identifier
    ctx.font = "30px JetBrains Mono";
    ctx.fillStyle = "#e8f0ff";
    ctx.shadowColor = "#a5c0fa";
    ctx.shadowBlur = 15;
    ctx.fillText("IDENTIFIER TEXT", 40, 280);

    // Draw cursor
    ctx.shadowColor = "#00ffff";
    ctx.shadowBlur = 8;
    ctx.fillStyle = "#00ffff";
    ctx.globalAlpha = 0.9;
    ctx.fillRect(40 + 200, 340 + 2, 2, 33);
    ctx.globalAlpha = 1.0;
    ctx.shadowBlur = 0;
  }, []);

  return (
    <AbsoluteFill width={576} height={1024}>
      <canvas
        ref={canvasRef}
        width={576}
        height={1024}
        style={{ position: "absolute", inset: 0 }}
      />
    </AbsoluteFill>
  );
};