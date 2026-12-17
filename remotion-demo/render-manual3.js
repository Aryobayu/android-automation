const { renderMedia } = require("@remotion/renderer");
const path = require("path");

// Manually define the composition metadata from the build output
const composition = {
  id: "DemoShowcaseComposition",
  width: 1920,
  height: 1080,
  fps: 30,
  durationInFrames: 4533,
  defaultProps: {},
  defaultCodec: "h264",
  defaultOutName: "demo-horizontal.mp4",
  defaultVideoImageFormat: "jpeg",
  defaultPixelFormat: "yuv420p",
  defaultProResProfile: null,
  defaultSampleRate: 48000,
  // These are required by renderMedia
  props: {},
  serializedResolvedPropsWithCustomSchema: "{}",
  serializedDefaultPropsWithCustomSchema: "{}",
};

async function main() {
  const bundled = path.resolve(__dirname, "build");
  
  console.log("Rendering:", composition.id);
  
  await renderMedia({
    serveUrl: bundled,
    composition: composition,
    outputLocation: path.resolve(__dirname, "out/demo-horizontal.mp4"),
    inputProps: {},
    frames: "0-30",
    codec: "h264",
    timeoutInMilliseconds: 120000,  // Increase timeout to 2 minutes
    onStart: ({ frames }) => console.log(`Rendering ${frames} frames...`),
    onProgress: ({ progress, frame, totalFrames }) => {
      if (frame % 10 === 0) {
        console.log(`Progress: ${(progress * 100).toFixed(1)}% (${frame}/${totalFrames})`);
      }
    },
  });
  
  console.log("Render complete!");
}

main().catch(console.error);
