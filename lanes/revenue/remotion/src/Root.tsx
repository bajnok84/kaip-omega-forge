import React from "react";
import { Composition } from "remotion";
import { PromoComposition, PromoProps } from "./PromoComposition";

const defaultProps: PromoProps = {
  title: "Omega Pulse 3D",
  subtitle: "0-P2W Offline 3D Android Arcade",
  aiDisclosure: "EU AI Act Art. 50: AI-generated / AI-assisted promotional media",
  ctaLabel: "Free APK + Optional 4.99 EUR Supporter Pack (MoR)",
  publishExternal: false,
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="OmegaPulse-9x16"
        component={PromoComposition}
        durationInFrames={90}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
      />
      <Composition
        id="OmegaPulse-16x9"
        component={PromoComposition}
        durationInFrames={90}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={defaultProps}
      />
    </>
  );
};
