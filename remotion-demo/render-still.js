const { renderStill } = require("@remotion/renderer");
const path = require("path");

async function main() {
  const bundled = path.resolve(__dirname, "build");
  
  console.log("Rendering still from:", bundled);
  
  await renderStill({
    serveUrlOrWebpackUrl: bundled,
    composition: "DemoShowcaseComposition",
    outputLocation: path.resolve(__dirname, "out/still.png"),
    inputProps: {},
    frame: 0,
    codec: "png",
  });
  
  console.log("Still render complete!");
}

main().catch(console.error);
