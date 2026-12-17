const { renderStill } = require("@remotion/renderer");
const path = require("path");

async function main() {
  const bundled = path.resolve(__dirname, "build");
  
  console.log("Rendering still from:", bundled);
  
  await renderStill({
    serveUrl: bundled,
    composition: {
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
      props: {},
      serializedResolvedPropsWithCustomSchema: "{}",
      serializedDefaultPropsWithCustomSchema: "{}",
    },
    outputLocation: path.resolve(__dirname, "out/still-test.png"),
    frame: 0,
    codec: "png",
    timeoutInMilliseconds: 60000,
  });
  
  console.log("Still render complete!");
}

main().catch(console.error);
