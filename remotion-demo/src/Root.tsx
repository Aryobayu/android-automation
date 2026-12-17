import React from "react";
import { registerRoot, Composition } from "remotion";
import { DemoShowcaseComposition, DemoShowcaseCompositionVertical } from "./compositions/DemoShowcase";

registerRoot(() => <></>);

export const Root: React.FC = () => {
  return (
    <>
      <Composition
        id="DemoShowcaseComposition"
        component={DemoShowcaseComposition}
        width={1920}
        height={1080}
        fps={30}
        durationInFrames={4533}
        defaultProps={{}}
      />
      <Composition
        id="DemoShowcaseCompositionVertical"
        component={DemoShowcaseCompositionVertical}
        width={1080}
        height={1920}
        fps={30}
        durationInFrames={4533}
        defaultProps={{}}
      />
    </>
  );
};

export default Root;