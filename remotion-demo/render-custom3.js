const { renderMedia, getCompositions } = require("@remotion/renderer");
const path = require("path");

async function main() {
  const bundled = path.resolve(__dirname, "build");
  
  console.log("Getting compositions from:", bundled);
  
  // Use getCompositions API - pass as options object with serveUrl
  const compositions = await getCompositions({
    serveUrl: bundled,
    indent: false,
    logLevel: "info",
    headless: true,
  });
  
  console.log("Compositions found:", compositions.length);
  compositions.forEach(c => console.log(" -", c.id, c.width, "x", c.height, "fps:", c.fps, "frames:", c.durationInFrames));
  
  // Find our target composition
  const targetComp = compositions.find(c => c.id === "DemoShowcaseComposition");
  if (!targetComp) {
    throw new Error("DemoShowcaseComposition not found");
  }
  
  console.log("Rendering:", targetComp.id);
  
  await renderMedia({
    serveUrlOrWebpackUrl: bundled,
    composition: targetComp,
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
