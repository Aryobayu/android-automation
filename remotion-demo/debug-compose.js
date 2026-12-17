const { getCompositions } = require("@remotion/renderer");

async function main() {
  const compositions = await getCompositions({
    serveUrl: "http://localhost:3000",
    indent: false,
    logLevel: "verbose",
    headless: true,
  });
  
  console.log("Compositions found:", compositions.length);
  compositions.forEach(c => console.log(" -", c.id, c.width, "x", c.height));
}

main().catch(console.error);
