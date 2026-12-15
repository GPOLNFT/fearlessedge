import React from "react";

interface BrandLogoProps {
  collapsed?: boolean;
}

export const BrandLogo: React.FC<BrandLogoProps> = ({ collapsed = false }) => (
  <div className="brand-lockup">
    <svg
      width="50"
      height="50"
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="brand-svg"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="feBg" x1="6" y1="4" x2="42" y2="44" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#162033" />
          <stop offset="100%" stopColor="#0B0E14" />
        </linearGradient>
        <linearGradient id="feEdge" x1="10" y1="8" x2="38" y2="40" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#38BDF8" />
          <stop offset="60%" stopColor="#0EA5E9" />
          <stop offset="100%" stopColor="#3B82F6" />
        </linearGradient>
        <linearGradient id="feGold" x1="22" y1="14" x2="36" y2="34" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FDE047" />
          <stop offset="100%" stopColor="#EAB308" />
        </linearGradient>
      </defs>
      <path
        d="M24 3L42 11V25.5C42 35.1 34.3 42.1 24 45C13.7 42.1 6 35.1 6 25.5V11L24 3Z"
        fill="url(#feBg)"
        stroke="url(#feEdge)"
        strokeWidth="2.2"
      />
      <path
        d="M16 14H32L28.5 19H21V22.8H27L24.2 27.5H21V34.5L16 31.8V14Z"
        fill="url(#feEdge)"
      />
      <path d="M29.8 22.2L34.8 25.5L28.2 35.5L25.4 32L29.8 22.2Z" fill="url(#feGold)" />
    </svg>
    {!collapsed && (
      <div className="brand-wordmark">
        <div className="brand-name">
          Fearless<span className="brand-accent">Edge</span>
        </div>
        <div className="brand-sub">FEARLESS DRAFT ASSISTANT</div>
      </div>
    )}
  </div>
);
