import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { Theme, defaultTheme } from "../types";
import { CameraRig } from "../components/CameraRig";
import { CalloutManager } from "../components/KineticCallout";
import { HUDManager } from "../components/StatusHUD";
import { SubtleFilmFinish, Letterbox } from "../components/SubtleFilmFinish";

interface TestNoVideoProps {}

export const TestNoVideo: React.FC<TestNoVideoProps> = () => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  
  const currentTime = frame / fps;
  
  return (
    <SubtleFilmFinish
      theme={defaultTheme}
      width={width}
      height={height}
      grain={true}
      vignette={true}
      colorGrade={true}
    >
      <div style={{ width: "100%", height: "100%", background: defaultTheme.bgDark, display: "flex", alignItems: "center", justifyContent: "center", color: defaultTheme.textPrimary, fontSize: 48 }}>
        Test No Video - Frame {frame}
      </div>
    </SubtleFilmFinish>
  );
};
