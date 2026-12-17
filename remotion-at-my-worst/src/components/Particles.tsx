import React, { useMemo } from "react";
import { AbsoluteFill } from "remotion";

interface ParticlesProps {
  frame: number;
  width: number;
  height: number;
  density: number;
  config: {
    stars: {
      count: number;
      sizeRange: [number, number];
      color: string;
      opacity: number;
      driftSpeed: number;
      driftDirection: string;
    };
    bokeh: {
      count: number;
      sizeRange: [number, number];
      blur: number;
      opacity: number;
      driftSpeed: number;
      driftDirection: string;
    };
  };
}

interface Particle {
  x: number;
  y: number;
  size: number;
  opacity: number;
  speed: number;
  type: "star" | "bokeh";
  color: string;
  blur: number;
  phase: number;
}

export const Particles: React.FC<ParticlesProps> = ({
  frame,
  width,
  height,
  density,
  config,
}) => {
  const particles = useMemo(() => {
    const result: Particle[] = [];
    const starCount = Math.round(config.stars.count * density);
    const bokehCount = Math.round(config.bokeh.count * density);

    const seededRandom = (seed: number) => {
      let x = Math.sin(seed) * 10000;
      return x - Math.floor(x);
    };

    for (let i = 0; i < starCount; i++) {
      const seed = i * 123.456;
      result.push({
        x: seededRandom(seed) * width,
        y: seededRandom(seed + 1) * height,
        size: config.stars.sizeRange[0] + seededRandom(seed + 2) * (config.stars.sizeRange[1] - config.stars.sizeRange[0]),
        opacity: config.stars.opacity * (0.5 + seededRandom(seed + 3) * 0.5),
        speed: config.stars.driftSpeed * (0.8 + seededRandom(seed + 4) * 0.4),
        type: "star",
        color: config.stars.color,
        blur: 0,
        phase: seededRandom(seed + 5) * Math.PI * 2,
      });
    }

    for (let i = 0; i < bokehCount; i++) {
      const seed = i * 789.012 + 10000;
      result.push({
        x: seededRandom(seed) * width,
        y: seededRandom(seed + 1) * height,
        size: config.bokeh.sizeRange[0] + seededRandom(seed + 2) * (config.bokeh.sizeRange[1] - config.bokeh.sizeRange[0]),
        opacity: config.bokeh.opacity * (0.3 + seededRandom(seed + 3) * 0.7),
        speed: config.bokeh.driftSpeed * (0.7 + seededRandom(seed + 4) * 0.6),
        type: "bokeh",
        color: `rgba(207, 224, 255, ${config.bokeh.opacity})`,
        blur: config.bokeh.blur,
        phase: seededRandom(seed + 5) * Math.PI * 2,
      });
    }

    return result;
  }, [width, height, density, config]);

  return (
    <AbsoluteFill width={width} height={height} style={{ overflow: "hidden" }}>
      <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
        {particles.map((p, i) => {
          const timeSec = frame / 30;
          const driftY = (p.speed * timeSec + p.phase * 50) % (height + p.size * 2) - p.size;
          const driftX = p.x + Math.sin(timeSec * 0.5 + p.phase) * 10;
          const currentOpacity = p.opacity * (0.8 + 0.2 * Math.sin(timeSec * 2 + p.phase));

          return (
            <div
              key={i}
              style={{
                position: "absolute",
                left: `${driftX}px`,
                top: `${driftY}px`,
                width: `${p.size * 2}px`,
                height: `${p.size * 2}px`,
                borderRadius: "50%",
                background: p.color,
                opacity: currentOpacity,
                filter: p.blur > 0 ? `blur(${p.blur}px)` : "none",
                pointerEvents: "none",
                transform: "translate(-50%, -50%)",
              }}
            />
          );
        })}
      </div>
    </AbsoluteFill>
  );
};