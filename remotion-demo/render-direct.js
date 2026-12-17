const { renderMedia } = require("@remotion/renderer");
const path = require("path");

async function main() {
  const bundled = path.resolve(__dirname, "build");
  
  console.log("Rendering from:", bundled);
  
  await renderMedia({
    serveUrlOrWebpackUrl: bundled,
    composition: "DemoShowcaseComposition",
    outputLocation: path.resolve(__dirname, "out/demo-horizontal.mp4"),
    inputProps: {},
    frames: "0-30",
    codec: "h264",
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
