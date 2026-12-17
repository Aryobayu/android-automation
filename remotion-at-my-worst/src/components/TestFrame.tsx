import React from "react";
import { AbsoluteFill } from "remotion";

export const TestFrame: React.FC = () => (
  <AbsoluteFill width={576} height={1024}>
    <div style={{ position: "absolute", inset: 0, background: "#010407" }} />
    <div
      style={{
        position: "absolute",
        left: "50%",
        top: "50%",
        transform: "translate(-50%, -50%)",
        fontFamily: "JetBrains Mono",
        fontSize: "60px",
        color: "#ff7eb2",
        fontWeight: 600,
        textShadow: "0 0 20px #ff7eb2",
        whiteSpace: "pre",
      }}
    >
      TEST TEXT RENDERING
    </div>
    <div
      style={{
        position: "absolute",
        left: "50%",
        top: "60%",
        transform: "translate(-50%, -50%)",
        fontFamily: "JetBrains Mono",
        fontSize: "30px",
        color: "#a5c0fa",
        textShadow: "0 0 10px #a5c0fa",
      }}
    >
      can_i_call_you_baby()
    </div>
  </AbsoluteFill>
);