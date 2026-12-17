import React, { useMemo } from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface WatermarkProps {
  frame: number;
  width: number;
  height: number;
  config: {
    text: string;
    position: { x: number; y: number };
    color: string;
    fontSize: number;
    opacity: number;
    fadeOutStartFrame: number;
  };
  fadeOutStartFrame: number;
}

export const Watermark: React.FC<WatermarkProps> = ({
  frame,
  width,
  height,
  config,
  fadeOutStartFrame,
}) => {
  const opacity = useMemo(() => {
    if (frame < fadeOutStartFrame) return config.opacity;
    const progress = (frame - fadeOutStartFrame) / 30;
    return interpolate(progress, [0, 1], [config.opacity, 0], { extrapolateRight: "clamp" });
  }, [frame, config.opacity, fadeOutStartFrame]);

  return (
    <AbsoluteFill width={width} height={height} style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          left: `${width * config.position.x}px`,
          top: `${height * config.position.y}px`,
          transform: "translate(-50%, -50%)",
          fontSize: `${config.fontSize}px`,
          fontFamily: "JetBrains Mono",
          color: config.color,
          opacity: opacity,
          fontWeight: 400,
          letterSpacing: "0.5px",
          userSelect: "none",
          whiteSpace: "nowrap",
        }}
      >
        {config.text}
      </div>
    </AbsoluteFill>
  );
};