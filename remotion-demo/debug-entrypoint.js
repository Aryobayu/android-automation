const { CliInternals } = require("@remotion/cli");
const { findEntryPoint } = CliInternals;

const result = findEntryPoint({
  args: [],
  remotionRoot: "/home/itachi/android-automation/remotion-demo",
  logLevel: "verbose",
  allowDirectory: false,
  firstArgCanBeCompositionId: false,
});

console.log("Entry point:", result);
