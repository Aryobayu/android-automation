import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { interpolate } from "remotion";
import { CameraKeyframe, Segment } from "../types";
import { interpolateKeyframes } from "../utils/animation";

interface CameraRigProps {
  /** The segment currently active */
  segment: Segment;
  /** Global camera keyframes (optional override) */
  globalKeyframes?: CameraKeyframe[];
  /** Children to apply camera transform to */
  children: React.ReactNode;
  /** Whether to apply transform (for debugging) */
  enabled?: boolean;
}

interface TransformValues {
  scale: number;
  translateX: number;
  translateY: number;
}

/**
 * CameraRig - Smooth pan/zoom camera for screen recordings
 * 
 * Uses deterministic frame-based interpolation for consistent renders.
 * Supports both segment-level zoom/pan and global keyframe animations.
 */
export const CameraRig: React.FC<CameraRigProps> = ({
  segment,
  globalKeyframes = [],
  children,
  enabled = true,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Calculate transform values
  const transform = React.useMemo((): TransformValues => {
    if (!enabled) return { scale: 1, translateX: 0, translateY: 0 };

    // Priority: global keyframes > segment zoom/pan
    if (globalKeyframes.length > 0) {
      const keyframes = globalKeyframes.map(k => ({
        time: k.time,
        value: k.zoom,
        easing: k.easing === "spring" ? "easeInOut" : k.easing,
      }));
      const zoom = interpolateKeyframes(frame, fps, keyframes, 1);

      const panXKeyframes = globalKeyframes.map(k => ({
        time: k.time,
        value: k.panX,
        easing: k.easing === "spring" ? "easeInOut" : k.easing,
      }));
      const panX = interpolateKeyframes(frame, fps, panXKeyframes, 0);

      const panYKeyframes = globalKeyframes.map(k => ({
        time: k.time,
        value: k.panY,
        easing: k.easing === "spring" ? "easeInOut" : k.easing,
      }));
      const panY = interpolateKeyframes(frame, fps, panYKeyframes, 0);

      return { scale: zoom, translateX: panX, translateY: panY };
    }

    // Segment-based transform (static for segment duration)
    return {
      scale: segment.zoom,
      translateX: segment.panX,
      translateY: segment.panY,
    };
  }, [frame, fps, segment, globalKeyframes, enabled]);

  // Convert pan fractions to pixels (will be scaled by parent container)
  const style: React.CSSProperties = {
    transform: `scale(${transform.scale}) translate(${transform.translateX * 100}%, ${transform.translateY * 100}%)`,
    transformOrigin: "center center",
    willChange: "transform",
  };

  return (
    <div style={style} data-camera-rig="true">
      {children}
    </div>
  );
};

/**
 * Hook to get camera transform values for external use
 */
export function useCameraTransform(
  segment: Segment,
  globalKeyframes: CameraKeyframe[] = []
): TransformValues {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return React.useMemo(() => {
    if (globalKeyframes.length > 0) {
      const keyframes = globalKeyframes.map(k => ({
        time: k.time,
        value: k.zoom,
        easing: k.easing === "spring" ? "easeInOut" : k.easing,
      }));
      const zoom = interpolateKeyframes(frame, fps, keyframes, 1);

      const panXKeyframes = globalKeyframes.map(k => ({
        time: k.time,
        value: k.panX,
        easing: k.easing === "spring" ? "easeInOut" : k.easing,
      }));
      const panX = interpolateKeyframes(frame, fps, panXKeyframes, 0);

      const panYKeyframes = globalKeyframes.map(k => ({
        time: k.time,
        value: k.panY,
        easing: k.easing === "spring" ? "easeInOut" : k.easing,
      }));
      const panY = interpolateKeyframes(frame, fps, panYKeyframes, 0);

      return { scale: zoom, translateX: panX, translateY: panY };
    }

    return {
      scale: segment.zoom,
      translateX: segment.panX,
      translateY: segment.panY,
    };
  }, [frame, fps, segment, globalKeyframes]);
}

/**
 * Split-screen camera rig for dual-panel layout (terminal | device)
 */
export interface SplitCameraRigProps {
  /** Terminal panel segment config */
  terminalSegment: Segment;
  /** Device panel segment config */
  deviceSegment: Segment;
  /** Global keyframes */
  globalKeyframes?: CameraKeyframe[];
  /** Terminal panel content */
  terminalChildren: React.ReactNode;
  /** Device panel content */
  deviceChildren: React.ReactNode;
  /** Layout direction */
  direction?: "row" | "column";
  /** Split ratio (0-1, terminal portion) */
  splitRatio?: number;
}

export const SplitCameraRig: React.FC<SplitCameraRigProps> = ({
  terminalSegment,
  deviceSegment,
  globalKeyframes = [],
  terminalChildren,
  deviceChildren,
  direction = "row",
  splitRatio = 0.5,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const getTransform = (segment: Segment) => {
    if (globalKeyframes.length > 0) {
      const keyframes = globalKeyframes.map(k => ({
        time: k.time,
        value: k.zoom,
        easing: k.easing === "spring" ? "easeInOut" : k.easing,
      }));
      const zoom = interpolateKeyframes(frame, fps, keyframes, 1);

      const panXKeyframes = globalKeyframes.map(k => ({
        time: k.time,
        value: k.panX,
        easing: k.easing === "spring" ? "easeInOut" : k.easing,
      }));
      const panX = interpolateKeyframes(frame, fps, panXKeyframes, 0);

      const panYKeyframes = globalKeyframes.map(k => ({
        time: k.time,
        value: k.panY,
        easing: k.easing === "spring" ? "easeInOut" : k.easing,
      }));
      const panY = interpolateKeyframes(frame, fps, panYKeyframes, 0);

      return { scale: zoom, translateX: panX, translateY: panY };
    }
    return { scale: segment.zoom, translateX: segment.panX, translateY: segment.panY };
  };

  const terminalTransform = getTransform(terminalSegment);
  const deviceTransform = getTransform(deviceSegment);

  const containerStyle: React.CSSProperties = {
    display: "flex",
    width: "100%",
    height: "100%",
    overflow: "hidden",
    flexDirection: direction,
  };

  const panelStyle: React.CSSProperties = {
    flex: direction === "row" ? splitRatio : 1,
    height: direction === "row" ? "100%" : splitRatio,
    overflow: "hidden",
    position: "relative",
  };

  return (
    <div style={containerStyle} data-split-camera-rig="true">
      <div style={panelStyle} data-panel="terminal">
        <CameraRig segment={terminalSegment} globalKeyframes={globalKeyframes}>
          {terminalChildren}
        </CameraRig>
      </div>
      <div style={panelStyle} data-panel="device">
        <CameraRig segment={deviceSegment} globalKeyframes={globalKeyframes}>
          {deviceChildren}
        </CameraRig>
      </div>
    </div>
  );
};