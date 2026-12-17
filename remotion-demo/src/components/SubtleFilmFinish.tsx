import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../types";

interface SubtleFilmFinishProps {
  /** Enable film grain */
  grain?: boolean;
  /** Grain intensity 0-1 */
  grainIntensity?: number;
  /** Enable vignette */
  vignette?: boolean;
  /** Vignette intensity 0-1 */
  vignetteIntensity?: number;
  /** Enable color grade LUT simulation */
  colorGrade?: boolean;
  /** Color temperature shift (-100 to 100) */
  temperature?: number;
  /** Tint shift (-100 to 100) */
  tint?: number;
  /** Contrast boost (1 = normal) */
  contrast?: number;
  /** Saturation (1 = normal) */
  saturation?: number;
  /** Global theme for color consistency */
  theme: Theme;
  /** Container dimensions */
  width: number;
  height: number;
  /** Children to apply effects to */
  children: React.ReactNode;
}

/**
 * SubtleFilmFinish - Professional film emulation effects
 * 
 * All effects are CSS-based for performance and deterministic rendering.
 * Includes: film grain, vignette, color grading, subtle halation.
 */
export const SubtleFilmFinish: React.FC<SubtleFilmFinishProps> = ({
  grain = true,
  grainIntensity = 0.03,
  vignette = true,
  vignetteIntensity = 0.35,
  colorGrade = true,
  temperature = 10,
  tint = -5,
  contrast = 1.08,
  saturation = 1.05,
  theme,
  width,
  height,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Animated grain offset for organic feel
  const grainOffsetX = (frame * 7) % width;
  const grainOffsetY = (frame * 11) % height;

  // Subtle breathing vignette
  const vignettePulse = 1 + Math.sin(frame / fps * 0.5) * 0.02;

  const filterStyle: React.CSSProperties = {
    filter: `
      contrast(${contrast})
      saturate(${saturation})
      sepia(${Math.abs(temperature) * 0.005})
      hue-rotate(${tint * 0.5}deg)
      brightness(1.02)
    `,
  };

  return (
    <div
      style={{
        position: "relative",
        width,
        height,
        overflow: "hidden",
        ...filterStyle,
      }}
      data-film-finish="true"
    >
      {children}

      {/* Film Grain Overlay */}
      {grain && (
        <div
          style={{
            position: "absolute",
            inset: `-${grainOffsetX}px -${grainOffsetY}px`,
            width: width + grainOffsetX * 2,
            height: height + grainOffsetY * 2,
            opacity: grainIntensity,
            pointerEvents: "none",
            zIndex: 100,
            backgroundImage: `
              url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='noise'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='4' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23noise)'/%3E%3C/svg%3E"),
              url("data:image/svg+xml,%3Csvg viewBox='0 0 512 512' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='grain'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.7' numOctaves='3'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23grain)'/%3E%3C/svg%3E")
            `,
            backgroundSize: "256px 256px, 512px 512px",
            mixBlendMode: "overlay",
            animation: `grainShift 8s linear infinite`,
          }}
        >
          <style>{`
            @keyframes grainShift {
              0% { transform: translate(0, 0); }
              25% { transform: translate(2px, 1px); }
              50% { transform: translate(-1px, -2px); }
              75% { transform: translate(-2px, 1px); }
              100% { transform: translate(0, 0); }
            }
          `}</style>
        </div>
      )}

      {/* Vignette Overlay */}
      {vignette && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            pointerEvents: "none",
            zIndex: 101,
            background: `radial-gradient(ellipse 120% 120% at 50% 50%, transparent 40%, ${theme.bgDark}${Math.round(vignetteIntensity * 255 * vignettePulse).toString(16).padStart(2, "0")} 100%)`,
            mixBlendMode: "multiply",
          }}
        />
      )}

      {/* Subtle Scanlines for terminal aesthetic */}
      {colorGrade && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            pointerEvents: "none",
            zIndex: 102,
            opacity: 0.02,
            background: `repeating-linear-gradient(
              0deg,
              transparent,
              transparent 1px,
              ${theme.bgDark}40 1px,
              ${theme.bgDark}40 3px
            )`,
            mixBlendMode: "overlay",
          }}
        />
      )}

      {/* Chromatic Aberration (very subtle) */}
      {colorGrade && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            pointerEvents: "none",
            zIndex: 103,
            opacity: 0.015,
            background: `linear-gradient(90deg, ${theme.accent}20 0%, transparent 50%, ${theme.accentWarn}20 100%)`,
            mixBlendMode: "screen",
            animation: "chromaShift 4s ease-in-out infinite",
          }}
        >
          <style>{`
            @keyframes chromaShift {
              0%, 100% { transform: translateX(-0.5px); }
              50% { transform: translateX(0.5px); }
            }
          `}</style>
        </div>
      )}
    </div>
  );
};

/**
 * Letterbox/Pillarbox for aspect ratio correction
 */
export interface LetterboxProps {
  /** Target aspect ratio (width/height) */
  targetAspect: number;
  /** Source aspect ratio */
  sourceAspect: number;
  /** Theme for bar color */
  theme: Theme;
  /** Children */
  children: React.ReactNode;
}

export const Letterbox: React.FC<LetterboxProps> = ({
  targetAspect,
  sourceAspect,
  theme,
  children,
}) => {
  const isWider = sourceAspect > targetAspect;
  const barSize = isWider
    ? `calc((100% - 100% / ${sourceAspect / targetAspect}) / 2)`
    : `calc((100% - 100% * ${targetAspect / sourceAspect}) / 2)`;

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        height: "100%",
        background: theme.bgDark,
        overflow: "hidden",
      }}
    >
      {isWider ? (
        <>
          <div style={{ width: barSize, height: "100%", background: theme.bgDark, flexShrink: 0 }} />
          <div style={{ flex: 1, position: "relative" }}>{children}</div>
          <div style={{ width: barSize, height: "100%", background: theme.bgDark, flexShrink: 0 }} />
        </>
      ) : (
        <>
          <div style={{ height: barSize, width: "100%", background: theme.bgDark, flexShrink: 0 }} />
          <div style={{ flex: 1, position: "relative" }}>{children}</div>
          <div style={{ height: barSize, width: "100%", background: theme.bgDark, flexShrink: 0 }} />
        </>
      )}
    </div>
  );
};

/**
 * CRT/Terminal screen curvature effect
 */
export interface CRTEffectProps {
  /** Curvature intensity 0-1 */
  curvature?: number;
  /** Scanline intensity 0-1 */
  scanlines?: number;
  /** Phosphor glow */
  phosphorGlow?: boolean;
  /** Theme */
  theme: Theme;
  /** Children */
  children: React.ReactNode;
}

export const CRTEffect: React.FC<CRTEffectProps> = ({
  curvature = 0.08,
  scanlines = 0.06,
  phosphorGlow = true,
  theme,
  children,
}) => {
  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        height: "100%",
        overflow: "hidden",
        borderRadius: `${curvature * 100}% / ${curvature * 50}%`,
        boxShadow: phosphorGlow
          ? `inset 0 0 60px ${theme.accent}10, inset 0 0 100px ${theme.bgDark}, 0 0 40px ${theme.accent}08`
          : `inset 0 0 100px ${theme.bgDark}`,
        background: theme.bgDark,
      }}
    >
      {children}
      {scanlines > 0 && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            pointerEvents: "none",
            opacity: scanlines,
            background: `repeating-linear-gradient(
              0deg,
              transparent,
              transparent 1px,
              ${theme.bgDark}30 1px,
              ${theme.bgDark}30 2px
            )`,
            mixBlendMode: "multiply",
          }}
        />
      )}
    </div>
  );
};