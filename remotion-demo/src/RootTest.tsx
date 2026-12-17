import React from "react";
import { registerRoot, Composition } from "remotion";
import { TestNoVideo } from "./compositions/TestNoVideo";

registerRoot(() => <></>);

export const RootTest: React.FC = () => {
  return (
    <>
      <Composition
        id="TestNoVideo"
        component={TestNoVideo}
        width={1920}
        height={1080}
        fps={30}
        durationInFrames={30}
        defaultProps={{}}
      />
    </>
  );
};

export default RootTest;
