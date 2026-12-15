export function money(paise: number | null | undefined): string {
  if (paise === null || paise === undefined) return "—";
  const rupees = paise / 100;
  return `₹${rupees % 1 === 0 ? rupees.toFixed(0) : rupees.toFixed(2)}`;
}

export function rating(value: number): string {
  return value > 0 ? value.toFixed(1) : "New";
}

export function distance(km: number | null | undefined): string {
  if (km === null || km === undefined) return "";
  return km < 1 ? `${Math.round(km * 1000)} m` : `${km.toFixed(1)} km`;
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0]?.toUpperCase() ?? "")
    .join("");
}

/** A stable warm tint per restaurant, so cards differ without any image upload. */
export function tint(name: string): string {
  const palettes = [
    "from-amber-200 to-orange-300",
    "from-rose-200 to-red-300",
    "from-emerald-200 to-teal-300",
    "from-sky-200 to-indigo-300",
    "from-lime-200 to-green-300",
    "from-fuchsia-200 to-pink-300",
  ];
  let hash = 0;
  for (let index = 0; index < name.length; index += 1) {
    hash = (hash * 31 + name.charCodeAt(index)) % 1000;
  }
  return palettes[hash % palettes.length];
}

/** Image keys are filenames served from the web app's public/images directory. */
export function imageUrl(key: string | null | undefined): string | null {
  return key ? `/images/${key}` : null;
}
