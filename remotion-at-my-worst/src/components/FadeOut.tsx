import React, { useMemo } from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface FadeOutProps {
  frame: number;
  startFrame: number;
  endFrame: number;
  width: number;
  height: number;
}

export const FadeOut: React.FC<FadeOutProps> = ({
  frame,
  startFrame,
  endFrame,
  width,
  height,
}) => {
  const opacity = useMemo(() => {
    if (frame < startFrame) return 0;
    if (frame >= endFrame) return 1;
    const progress = (frame - startFrame) / (endFrame - startFrame);
    return interpolate(progress, [0, 1], [0, 1], { easing: (t) => t * t });
  }, [frame, startFrame, endFrame]);

  if (opacity <= 0) return null;

  return (
    <AbsoluteFill width={width} height={height} style={{ pointerEvents: "none", zIndex: 999 }}>
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: "#000000",
          opacity: opacity,
        }}
      />
    </AbsoluteFill>
  );
};