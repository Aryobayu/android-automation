import React, { useEffect, useRef } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";

export const TestCanvas: React.FC = () => {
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
    ctx.font = "bold 60px JetBrains Mono";
    ctx.textBaseline = "top";
    ctx.fillStyle = "#ffffff";
    ctx.shadowColor = "#ff7eb2";
    ctx.shadowBlur = 20;
    ctx.fillText("BRIGHT WHITE TEXT", 50, 50);

    // Draw another with different color
    ctx.font = "bold 40px JetBrains Mono";
    ctx.fillStyle = "#fff8e0";
    ctx.shadowColor = "#fbd68f";
    ctx.shadowBlur = 15;
    ctx.fillText("AMBER TEXT", 50, 150);

    // Draw identifier color
    ctx.font = "40px JetBrains Mono";
    ctx.fillStyle = "#e8f0ff";
    ctx.shadowColor = "#a5c0fa";
    ctx.shadowBlur = 15;
    ctx.fillText("IDENTIFIER TEXT", 50, 250);
  }, [frame]);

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