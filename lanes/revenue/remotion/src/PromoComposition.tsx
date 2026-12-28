import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

export interface PromoProps {
  title: string;
  subtitle: string;
  aiDisclosure: string;
  ctaLabel: string;
  publishExternal: boolean;
}

export const PromoComposition: React.FC<PromoProps> = ({
  title,
  subtitle,
  aiDisclosure,
  ctaLabel,
}) => {
  const frame = useCurrentFrame();
  const { width, height } = useVideoConfig();
  const isPortrait = height > width;

  const pulseScale = interpolate(frame % 30, [0, 15, 30], [1, 1.06, 1]);
  const fadeIn = interpolate(frame, [0, 15], [0, 1], { extrapolateRight: "clamp" });

  const captions = [
    "HOOK: Pure 3D skill. Zero paywalls.",
    "PROOF: Godot 4.7.2 | MIT | 0-P2W.",
    "CTA: Play free offline. Support optional.",
  ];
  const captionIndex = Math.min(2, Math.floor(frame / 30));

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 30% 20%, #1d2d5c 0%, #0b1020 70%)",
        color: "#eef2ff",
        fontFamily: "system-ui, sans-serif",
        justifyContent: "space-between",
        padding: isPortrait ? "84px 64px" : "56px 84px",
        opacity: fadeIn,
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          borderBottom: "2px solid #253257",
          paddingBottom: 20,
        }}
      >
        <span style={{ color: "#22c55e", fontWeight: 700, fontSize: isPortrait ? 30 : 24 }}>
          0-P2W | FEHER-UZEM v2.0
        </span>
        <span
          style={{
            backgroundColor: "rgba(0, 229, 255, 0.14)",
            border: "1px solid #00e5ff",
            borderRadius: 999,
            padding: "8px 18px",
            color: "#00e5ff",
            fontSize: isPortrait ? 24 : 20,
            fontWeight: 600,
          }}
        >
          {aiDisclosure}
        </span>
      </div>

      <div style={{ textAlign: "center", transform: `scale(${pulseScale})` }}>
        <h1 style={{ fontSize: isPortrait ? 92 : 76, margin: 0, color: "#00e5ff" }}>{title}</h1>
        <p style={{ fontSize: isPortrait ? 40 : 32, color: "#a6b3d0", marginTop: 18 }}>
          {subtitle}
        </p>
        <div
          style={{
            marginTop: 48,
            display: "inline-block",
            padding: "20px 34px",
            borderRadius: 16,
            backgroundColor: "#131b33",
            border: "2px solid #7c4dff",
            fontSize: isPortrait ? 34 : 28,
            fontWeight: 700,
          }}
        >
          {captions[captionIndex]}
        </div>
      </div>

      <div
        style={{
          borderTop: "2px solid #253257",
          paddingTop: 20,
          display: "flex",
          justifyContent: "space-between",
          fontSize: isPortrait ? 26 : 22,
          color: "#a6b3d0",
        }}
      >
        <span>{ctaLabel}</span>
        <span>EU AI Act Art. 50 Disclosed</span>
      </div>
    </AbsoluteFill>
  );
};
