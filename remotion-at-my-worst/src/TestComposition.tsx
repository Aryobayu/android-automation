import { Composition, registerRoot } from "remotion";
import { TestCanvas } from "./components/TestCanvas";
import { TestCodeCanvas } from "./components/TestCodeCanvas";

registerRoot(() => (
  <>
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