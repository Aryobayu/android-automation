import React, { useMemo } from "react";
import { AbsoluteFill } from "remotion";

interface BackgroundProps {
  frame: number;
  width: number;
  height: number;
  palette: {
    backgroundBase: string;
    backgroundHaze: string;
    warmGlow: string;
  };
  globalGlowIntensity: number;
}

export const Background: React.FC<BackgroundProps> = ({
  frame,
  width,
  height,
  palette,
  globalGlowIntensity,
}) => {
  const hazeOpacity = useMemo(() => 0.4 + 0.3 * globalGlowIntensity, [globalGlowIntensity]);
  const warmGlowOpacity = useMemo(() => 0.08 + 0.07 * globalGlowIntensity, [globalGlowIntensity]);

  return (
    <AbsoluteFill width={width} height={height}>
      {/* Base background */}
      <div style={{ position: "absolute", inset: 0, background: palette.backgroundBase }} />

      {/* Haze gradient - radial from center-top */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: `radial-gradient(ellipse at 50% 0%, ${palette.backgroundHaze}80 0%, transparent 70%)`,
          opacity: hazeOpacity,
        }}
      />

      {/* Warm glow bottom-left */}
      <div
        style={{
          position: "absolute",
          left: 0,
          bottom: 0,
          width: "80%",
          height: "50%",
          background: `rgba(255, 140, 60, ${warmGlowOpacity})`,
          filter: "blur(200px)",
          transformOrigin: "bottom left",
          borderRadius: "50%",
        }}
      />

      {/* Subtle vignette */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          boxShadow: `inset 0 0 ${Math.min(width, height) * 0.8}px rgba(0,0,0,0.5)`,
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};