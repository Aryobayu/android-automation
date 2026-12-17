const { renderMedia } = require("@remotion/renderer");
const path = require("path");

async function main() {
  const bundled = path.resolve(__dirname, "build-test2");
  
  console.log("Rendering test from:", bundled);
  
  await renderMedia({
    serveUrl: bundled,
    composition: {
      id: "TestNoVideo",
      width: 1920,
      height: 1080,
      fps: 30,
      durationInFrames: 30,
      defaultProps: {},
      defaultCodec: "h264",
      defaultOutName: "test.mp4",
      defaultVideoImageFormat: "jpeg",
      defaultPixelFormat: "yuv420p",
      defaultProResProfile: null,
      defaultSampleRate: 48000,
      props: {},
      serializedResolvedPropsWithCustomSchema: "{}",
      serializedDefaultPropsWithCustomSchema: "{}",
    },
    outputLocation: path.resolve(__dirname, "out/test-no-video.mp4"),
    inputProps: {},
    frames: "0-30",
    codec: "h264",
    timeoutInMilliseconds: 120000,
    onStart: ({ frames }) => console.log(`Rendering ${frames} frames...`),
    onProgress: ({ progress, frame, totalFrames }) => {
      console.log(`Progress: ${(progress * 100).toFixed(1)}% (${frame}/${totalFrames})`);
    },
  });
  
  console.log("Render complete!");
}

main().catch(console.error);
