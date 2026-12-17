const { CodemodsInternals } = require("@remotion/codemods");
const fs = require("fs");
const path = require("path");

const entryPoint = "/home/itachi/android-automation/remotion-demo/src/index.tsx";
const sourceDirectories = [path.dirname(entryPoint)];

const compositions = [];
const files = {};

for (const directory of sourceDirectories) {
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const fullPath = path.join(directory, entry.name);
    if (entry.name === 'node_modules' || entry.name.startsWith('.')) {
      continue;
    }
    if (entry.isDirectory()) {
      sourceDirectories.push(fullPath);
      continue;
    }
    if (!entry.isFile() || !/\.(tsx|ts|jsx|js|mjs)$/.test(entry.name)) {
      continue;
    }
    const source = fs.readFileSync(fullPath, 'utf-8');
    files[fullPath] = source;
    if (!/<[\w.]*(Composition|Still)\b/.test(source)) {
      continue;
    }
    try {
      for (const found of CodemodsInternals.getCompositionsInSource(source)) {
        compositions.push({ ...found, file: fullPath });
      }
    } catch (e) {
      console.error("Error parsing", fullPath, e);
    }
  }
}

console.log("Compositions found:", compositions.length);
compositions.forEach(c => console.log(" -", c.id, c.file));
