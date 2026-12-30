const KNOWN_TEAM_TAGS: Array<[RegExp, string]> = [
  [/cloud9/i, "C9"],
  [/team liquid/i, "TL"],
  [/flyquest/i, "FLY"],
  [/100 thieves/i, "100T"],
  [/shopify/i, "SR"],
  [/dignitas/i, "DIG"],
  [/gen\.?g/i, "GEN"],
  [/dplus/i, "DK"],
  [/hanwha/i, "HLE"],
  [/kt rolster/i, "KT"],
  [/karmine/i, "KC"],
  [/fnatic/i, "FNC"],
  [/g2/i, "G2"],
];

/** Return a clean 2-4 char team monogram instead of raw numeric GRID IDs. */
export function formatTeamTag(teamId: string, teamName?: string): string {
  const idClean = (teamId || "").trim();
  if (idClean && !/^\d+$/.test(idClean) && idClean.length <= 5) {
    return idClean;
  }
  const source = (teamName || idClean).replace(/\(.*?\)/g, "").trim();
  if (!source) return idClean || "TEAM";
  for (const [pattern, tag] of KNOWN_TEAM_TAGS) {
    if (pattern.test(source)) return tag;
  }
  const words = source.split(/\s+/).filter(Boolean);
  if (words.length >= 2) {
    return words
      .slice(0, 3)
      .map((w) => w[0].toUpperCase())
      .join("");
  }
  return source.slice(0, 3).toUpperCase();
}
