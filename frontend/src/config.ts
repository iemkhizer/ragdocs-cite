// Branding configuration. Colors/theme now live in index.css (light + dark via
// the `data-theme` attribute); this file only holds product identity + defaults.

export interface BrandConfig {
  productName: string;
  title: string;
  subtitle: string;
  placeholder: string;
  apiBaseUrl: string;
  plans: string[];
}

export const config: BrandConfig = {
  productName: "DocPilot",
  title: "Documentation Assistant",
  subtitle: "Answers grounded in your docs — every claim cited, no hallucinations.",
  placeholder: "Ask or search anything about the documentation…",
  // Empty string => same-origin (dev proxy / docker). Override for embeds.
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? "",
  plans: ["Free", "Pro", "Team", "Enterprise"],
};
