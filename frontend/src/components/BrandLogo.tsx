import React from "react";

interface BrandLogoProps {
  collapsed?: boolean;
}

export const BrandLogo: React.FC<BrandLogoProps> = ({ collapsed = false }) => (
  <div className="brand-lockup">
    <svg
      width="42"
      height="42"
      viewBox="0 0 44 44"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="brand-svg"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="feBg" x1="4" y1="4" x2="40" y2="40" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#0f172a" />
          <stop offset="100%" stopColor="#060911" />
        </linearGradient>
        <linearGradient id="feEdge" x1="8" y1="6" x2="36" y2="38" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#38bdf8" />
          <stop offset="55%" stopColor="#0ea5e9" />
          <stop offset="100%" stopColor="#2563eb" />
        </linearGradient>
        <linearGradient id="feGold" x1="20" y1="12" x2="34" y2="32" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#fde047" />
          <stop offset="100%" stopColor="#eab308" />
        </linearGradient>
      </defs>
      {/* Outer Hextech Shield */}
      <path
        d="M22 3L38 10V23.5C38 32.2 31.1 38.6 22 41C12.9 38.6 6 32.2 6 23.5V10L22 3Z"
        fill="url(#feBg)"
        stroke="url(#feEdge)"
        strokeWidth="2"
      />
      {/* Sharp Blade / F-Edge Geometry */}
      <path
        d="M15 13H29L26 17.5H19.5V20.8H25L22.5 25H19.5V31.5L15 29V13Z"
        fill="url(#feEdge)"
      />
      {/* Fearless Lock Accent */}
      <path d="M27.5 20.5L32 23.5L26 32.5L23.5 29.5L27.5 20.5Z" fill="url(#feGold)" />
    </svg>
    {!collapsed && (
      <div className="brand-wordmark">
        <div className="brand-name">
          Fearless<span className="brand-accent">Edge</span>
        </div>
        <div className="brand-sub">PRO DRAFT WORKSTATION</div>
      </div>
    )}
  </div>
);
