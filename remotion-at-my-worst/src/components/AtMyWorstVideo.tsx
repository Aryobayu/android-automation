import React, { useMemo } from "react";
import { Audio, AbsoluteFill, useCurrentFrame, useVideoConfig, interpolate, staticFile } from "remotion";
import { TimelineData, SceneData, LineData } from "../utils/types";
import timeline from "../data/timeline.json";
import { Background } from "./Background";
import { CodeCanvas } from "./CodeCanvas";
import { CameraRig } from "./CameraRig";
import { Particles } from "./Particles";
import { Watermark } from "./Watermark";
import { FadeOut } from "./FadeOut";

const TL = timeline as unknown as TimelineData;
const audioSrc = staticFile("ssstik.io_1797493336645.mp3");

export const AtMyWorstVideo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();

  // Find current scene
  const currentScene = useMemo(() => {
    return TL.scenes.find(s => frame >= s.startFrame && frame < s.endFrame) || TL.scenes[TL.scenes.length - 1];
  }, [frame]);

  // Camera zoom interpolation
  const sceneProgress = currentScene
    ? (frame - currentScene.startFrame) / (currentScene.endFrame - currentScene.startFrame)
    : 0;

  const cameraZoom = useMemo(() => {
    if (!currentScene) return 1;
    const { zoomStart, zoomEnd, pullBackStartFrame } = currentScene;
    if (pullBackStartFrame && frame >= pullBackStartFrame) {
      const pullBackProgress = (frame - pullBackStartFrame) / (currentScene.endFrame - pullBackStartFrame);
      return interpolate(pullBackProgress, [0, 1], [zoomStart, zoomEnd], { easing: (t) => t * t });
    }
    return interpolate(sceneProgress, [0, 1], [zoomStart, zoomEnd], {
      easing: (t) => t * 0.5 + 0.5 * t * t
    });
  }, [frame, currentScene, sceneProgress]);

  // Camera roll (slow noise)
  const cameraRoll = useMemo(() => {
    const { amplitudeDeg, periodSec } = TL.cameraCurves.rollNoise;
    const timeSec = frame / fps;
    return amplitudeDeg * Math.sin((timeSec / periodSec) * Math.PI * 2);
  }, [frame, fps]);

  // Global glow intensity based on scene
  const globalGlowIntensity = useMemo(() => {
    if (!currentScene) return 0.5;
    const sceneGlowMap: Record<string, number> = { S0: 0.3, S1: 0.6, S2: 0.9, S3: 1.0, S4: 0.3 };
    return sceneGlowMap[currentScene.id] || 0.5;
  }, [currentScene]);

  // Particle density
  const particleDensity = currentScene?.particleDensity || 0.15;

  return (
    <>
      <Audio src={audioSrc} />
      {/* Background and Particles inside CameraRig (they work with CSS transform) */}
      <CameraRig
        zoom={cameraZoom}
        roll={cameraRoll}
        width={width}
        height={height}
      >
        <Background
          frame={frame}
          width={width}
          height={height}
          palette={TL.palette}
          globalGlowIntensity={globalGlowIntensity}
        />
        <Particles
          frame={frame}
          width={width}
          height={height}
          density={particleDensity}
          config={TL.particleSystem}
        />
      </CameraRig>
      {/* CodeCanvas OUTSIDE CameraRig - applies camera transform internally */}
      <CodeCanvas
        width={width}
        height={height}
        palette={TL.palette}
        fontSize={TL.meta.fontSize}
        lineHeight={TL.meta.lineHeight}
        charPitch={TL.meta.charPitch}
        showEditorChrome={currentScene?.showEditorChrome || false}
        currentScene={currentScene}
        cameraZoom={cameraZoom}
        cameraRoll={cameraRoll}
      />
      <Watermark
        frame={frame}
        width={width}
        height={height}
        config={TL.watermark}
        fadeOutStartFrame={TL.watermark.fadeOutStartFrame}
      />
      <FadeOut
        frame={frame}
        startFrame={TL.effects.fadeOut.startFrame}
        endFrame={TL.effects.fadeOut.endFrame}
        width={width}
        height={height}
      />
    </>
  );
};