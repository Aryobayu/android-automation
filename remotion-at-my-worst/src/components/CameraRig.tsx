import React from "react";
import { AbsoluteFill } from "remotion";

interface CameraRigProps {
  children: React.ReactNode;
  zoom: number;
  roll: number;
  width: number;
  height: number;
}

export const CameraRig: React.FC<CameraRigProps> = ({
  children,
  zoom,
  roll,
  width,
  height,
}) => {
  const centerX = width / 2;
  const centerY = height / 2;

  return (
    <AbsoluteFill width={width} height={height} style={{ overflow: "hidden" }}>
      <div
        style={{
          transformOrigin: `${centerX}px ${centerY}px`,
          transform: `translate(${centerX}px, ${centerY}px) rotate(${roll}deg) scale(${zoom}) translate(${-centerX}px, ${-centerY}px)`,
          willChange: "transform",
        }}
      >
        {children}
      </div>
    </AbsoluteFill>
  );
};