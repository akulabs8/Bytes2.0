import React from "react";
import { CalculateMetadataFunction, Composition } from "remotion";
import { Reel } from "./Reel";
import { Storyboard } from "./types";
import { FPS, HEIGHT, WIDTH } from "./theme";
import { totalFrames } from "./timing";
import sample from "../../examples/consistent-hashing/storyboard.json";

const calculateMetadata: CalculateMetadataFunction<{ storyboard: Storyboard }> = ({ props }) => ({
  durationInFrames: Math.max(1, totalFrames(props.storyboard)),
});

export const RemotionRoot: React.FC = () => (
  <Composition
    id="Reel"
    component={Reel}
    width={WIDTH}
    height={HEIGHT}
    fps={FPS}
    durationInFrames={300}
    defaultProps={{ storyboard: sample as unknown as Storyboard }}
    calculateMetadata={calculateMetadata}
  />
);
