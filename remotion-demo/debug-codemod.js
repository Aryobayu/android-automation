const { CodemodsInternals } = require("@remotion/codemods");

const source = `
import React from "react";
import { registerRoot, Composition } from "remotion";

registerRoot(() => <></>);

export const Root = () => (
  <>
    <Composition
      id="TestComposition"
      component={() => <div>Test</div>}
      compositionName="Test"
      width={1920}
      height={1080}
      fps={30}
      durationInFrames={30}
      defaultProps={{}}
    />
  </>
);
`;

console.log("Source:", source);
const result = CodemodsInternals.getCompositionsInSource(source);
console.log("Result:", JSON.stringify(result, null, 2));
