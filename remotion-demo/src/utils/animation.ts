import { interpolate, spring } from "remotion";
import { SpringConfig } from "../types";

/**
 * Easing functions (camelCase to match remotion)
 */
const easings = {
  linear: (t: number) => t,
  easeIn: (t: number) => t * t,
  easeOut: (t: number) => 1 - (1 - t) * (1 - t),
  easeInOut: (t: number) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2),
} as const;

/**
 * Interpolate a value between keyframes with configurable easing
 */
export function interpolateKeyframes(
  frame: number,
  fps: number,
  keyframes: Array<{ time: number; value: number; easing?: keyof typeof easings }>,
  defaultValue: number
): number {
  if (keyframes.length === 0) return defaultValue;
  if (keyframes.length === 1) return keyframes[0].value;

  const currentTime = frame / fps;

  // Before first keyframe
  if (currentTime <= keyframes[0].time) {
    return keyframes[0].value;
  }

  // After last keyframe
  if (currentTime >= keyframes[keyframes.length - 1].time) {
    return keyframes[keyframes.length - 1].value;
  }

  // Find surrounding keyframes
  for (let i = 0; i < keyframes.length - 1; i++) {
    const kf0 = keyframes[i];
    const kf1 = keyframes[i + 1];

    if (currentTime >= kf0.time && currentTime <= kf1.time) {
      const localProgress = (currentTime - kf0.time) / (kf1.time - kf0.time);
      const easingFn = kf0.easing ? easings[kf0.easing] : easings.easeInOut;
      const easedProgress = easingFn(localProgress);
      return interpolate(easedProgress, [0, 1], [kf0.value, kf1.value]);
    }
  }

  return defaultValue;
}

/**
 * Spring-based interpolation for organic motion
 */
export function springInterpolate(
  frame: number,
  fps: number,
  keyframes: Array<{ time: number; value: number }>,
  config: SpringConfig,
  defaultValue: number
): number {
  if (keyframes.length === 0) return defaultValue;
  if (keyframes.length === 1) return keyframes[0].value;

  const currentTime = frame / fps;

  if (currentTime <= keyframes[0].time) return keyframes[0].value;
  if (currentTime >= keyframes[keyframes.length - 1].time) {
    return keyframes[keyframes.length - 1].value;
  }

  // Use remotion's spring for the current segment
  for (let i = 0; i < keyframes.length - 1; i++) {
    const kf0 = keyframes[i];
    const kf1 = keyframes[i + 1];

    if (currentTime >= kf0.time && currentTime <= kf1.time) {
      const segmentDuration = kf1.time - kf0.time;
      const localTime = currentTime - kf0.time;
      const progress = localTime / segmentDuration;

      return spring({
        frame: progress * segmentDuration * fps,
        fps,
        config,
        // We map the spring output to our value range
      }) * (kf1.value - kf0.value) + kf0.value;
    }
  }

  return defaultValue;
}

/**
 * Smooth step interpolation (ease in-out cubic)
 */
export function smoothStep(t: number): number {
  return t * t * (3 - 2 * t);
}

/**
 * Exponential ease out for snappy entrance
 */
export function expoOut(t: number): number {
  return t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
}

/**
 * Elastic ease out for playful bounce
 */
export function elasticOut(t: number): number {
  const c4 = (2 * Math.PI) / 3;
  return t === 0
    ? 0
    : t === 1
    ? 1
    : Math.pow(2, -10 * t) * Math.sin((t * 10 - 0.75) * c4) + 1;
}

/**
 * Calculate opacity for entrance/exit animations
 */
export function calculateOpacity(
  frame: number,
  fps: number,
  startTime: number,
  endTime: number,
  fadeInDuration: number = 0.3,
  fadeOutDuration: number = 0.3
): number {
  const currentTime = frame / fps;

  if (currentTime < startTime) return 0;
  if (currentTime > endTime) return 0;

  const timeSinceStart = currentTime - startTime;
  const timeUntilEnd = endTime - currentTime;

  let opacity = 1;

  if (timeSinceStart < fadeInDuration) {
    opacity *= expoOut(timeSinceStart / fadeInDuration);
  }

  if (timeUntilEnd < fadeOutDuration) {
    opacity *= expoOut(timeUntilEnd / fadeOutDuration);
  }

  return Math.max(0, Math.min(1, opacity));
}

/**
 * Calculate transform for slide entrance
 */
export function calculateSlideTransform(
  frame: number,
  fps: number,
  startTime: number,
  endTime: number,
  direction: "up" | "down" | "left" | "right" = "up",
  distance: number = 30,
  duration: number = 0.4
): { x: number; y: number } {
  const currentTime = frame / fps;
  const timeSinceStart = currentTime - startTime;

  if (timeSinceStart <= 0) {
    switch (direction) {
      case "up":
        return { x: 0, y: distance };
      case "down":
        return { x: 0, y: -distance };
      case "left":
        return { x: distance, y: 0 };
      case "right":
        return { x: -distance, y: 0 };
    }
  }

  if (timeSinceStart >= duration) return { x: 0, y: 0 };

  const progress = expoOut(timeSinceStart / duration);
  const offset = distance * (1 - progress);

  switch (direction) {
    case "up":
      return { x: 0, y: offset };
    case "down":
      return { x: 0, y: -offset };
    case "left":
      return { x: offset, y: 0 };
    case "right":
      return { x: -offset, y: 0 };
  }
}

/**
 * Stagger delay calculator for sequential animations
 */
export function staggerDelay(index: number, baseDelay: number = 0, stagger: number = 0.08): number {
  return baseDelay + index * stagger;
}