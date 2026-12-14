import React from "react";
import { Role } from "../types";

interface RoleIconProps {
  role: Role | string;
  size?: number;
  className?: string;
}

export const RoleIcon: React.FC<RoleIconProps> = ({ role, size = 14, className = "" }) => {
  const r = role.toUpperCase();
  const common = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    className,
    "aria-hidden": true as const,
  };

  if (r === "TOP") {
    return (
      <svg {...common}>
        <path d="M4 4h13l-3 3H7v7l-3 3V4z" fill="currentColor" />
        <path d="M20 20H10l2.5-2.5h5v-5L20 10v10z" fill="currentColor" fillOpacity="0.32" />
        <rect x="10.5" y="10.5" width="3" height="3" rx="0.5" fill="currentColor" fillOpacity="0.55" />
      </svg>
    );
  }
  if (r === "JGL") {
    return (
      <svg {...common}>
        <path
          d="M12 3c-1.8 4.2-4.8 7.5-7 9.5 2.6.5 4.7 2.4 5.8 5.5 0-3.2 1.2-6.5 3.7-9.2C13.3 6.8 12.4 4.8 12 3z"
          fill="currentColor"
        />
        <path
          d="M19 10.5c-2.2 2.4-3.7 5.2-4.2 8.5 1.8-1.4 3.5-3.2 4.2-8.5z"
          fill="currentColor"
          fillOpacity="0.65"
        />
      </svg>
    );
  }
  if (r === "MID") {
    return (
      <svg {...common}>
        <path d="M4 17.5L17.5 4H20v2.5L6.5 20H4v-2.5z" fill="currentColor" />
        <path d="M4 4h7L4 11V4z" fill="currentColor" fillOpacity="0.3" />
        <path d="M20 20h-7l7-7v7z" fill="currentColor" fillOpacity="0.3" />
      </svg>
    );
  }
  if (r === "BOT") {
    return (
      <svg {...common}>
        <path d="M20 20H7l3-3h7v-7l3-3v13z" fill="currentColor" />
        <path d="M4 4h10l-2.5 2.5h-5v5L4 14V4z" fill="currentColor" fillOpacity="0.32" />
        <rect x="10.5" y="10.5" width="3" height="3" rx="0.5" fill="currentColor" fillOpacity="0.55" />
      </svg>
    );
  }
  return (
    <svg {...common}>
      <path
        d="M12 4l4 3.2-2.2 3.3h4.2l-6 9.5-6-9.5h4.2L8 7.2 12 4z"
        fill="currentColor"
      />
    </svg>
  );
};
