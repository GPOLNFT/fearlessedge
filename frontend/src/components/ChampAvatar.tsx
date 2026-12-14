import React, { useState } from "react";

interface ChampAvatarProps {
  name: string;
  ddragon?: string;
  size?: number;
  locked?: boolean;
  banned?: boolean;
}

const DDRAGON_OVERRIDES: Record<string, string> = {
  "K'Sante": "KSante",
  "Lee Sin": "LeeSin",
  "Xin Zhao": "XinZhao",
  "Aurelion Sol": "AurelionSol",
  "Kai'Sa": "Kaisa",
  "LeBlanc": "Leblanc",
  "Tahm Kench": "TahmKench",
  "Renata Glasc": "Renata",
  "Wukong": "MonkeyKing",
  "Jarvan IV": "JarvanIV",
  "Bel'Veth": "Belveth",
  "Cho'Gath": "Chogath",
  "Kog'Maw": "KogMaw",
  "Rek'Sai": "RekSai",
  "Twisted Fate": "TwistedFate",
  "Miss Fortune": "MissFortune",
  "Dr. Mundo": "DrMundo",
  "Kha'Zix": "Khazix",
};

export function toDDragonKey(name: string, hint?: string): string {
  if (hint && hint.trim()) return hint.trim();
  if (DDRAGON_OVERRIDES[name]) return DDRAGON_OVERRIDES[name];
  return name.replace(/[^a-zA-Z0-9]/g, "");
}

export function getChampSplashUrl(name: string, hint?: string): string {
  const key = toDDragonKey(name, hint);
  return `https://ddragon.leagueoflegends.com/cdn/img/champion/splash/${key}_0.jpg`;
}

export const ChampAvatar: React.FC<ChampAvatarProps> = ({
  name,
  ddragon,
  size = 28,
  locked = false,
  banned = false,
}) => {
  const [imgFailed, setImgFailed] = useState(false);
  const key = toDDragonKey(name, ddragon);
  const url = `https://ddragon.leagueoflegends.com/cdn/14.24.1/img/champion/${key}.png`;
  const initials = name
    .split(/\s+/)
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <span
      className={`champ-avatar ${locked ? "is-locked" : ""} ${banned ? "is-banned" : ""}`}
      style={{ width: size, height: size, fontSize: Math.max(9, Math.round(size * 0.36)) }}
      title={name}
    >
      {!imgFailed ? (
        <img
          src={url}
          alt={name}
          onError={() => setImgFailed(true)}
          loading="lazy"
          style={{ width: "100%", height: "100%", objectFit: "cover", borderRadius: "inherit" }}
        />
      ) : (
        <span>{initials}</span>
      )}
    </span>
  );
};
