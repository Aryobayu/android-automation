import { registerRoot, Composition } from "remotion";
import { AtMyWorstVideo } from "./components/AtMyWorstVideo";
import { TestFrame } from "./components/TestFrame";
import { TestCanvas } from "./components/TestCanvas";
import { TestCodeCanvas } from "./components/TestCodeCanvas";

registerRoot(() => (
  <>
    <Composition
      id="at-my-worst"
      component={AtMyWorstVideo}
      durationInFrames={829}
      fps={30}
      width={576}
      height={1024}
      defaultProps={{}}
    />
    <Composition
      id="test-frame"
      component={TestFrame}
      durationInFrames={30}
      fps={30}
      width={576}
      height={1024}
      defaultProps={{}}
    />
    <Composition
      id="test-canvas"
      component={TestCanvas}
      durationInFrames={30}
      fps={30}
      width={576}
      height={1024}
      defaultProps={{}}
    />
    <Composition
      id="test-code-canvas"
      component={TestCodeCanvas}
      durationInFrames={30}
      fps={30}
      width={576}
      height={1024}
      defaultProps={{}}
    />
  </>
));