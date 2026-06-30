// Branding / theming configuration (PREMIUM: custom branding).
//
// A client deployment customizes the bot's identity and look here. Colors are
// applied as CSS variables at runtime (see applyTheme), so the whole UI re-skins
// from this single file without touching component code.

export interface BrandTheme {
  brand: string;
  brandContrast: string;
  bg: string;
  surface: string;
  surfaceAlt: string;
  text: string;
  muted: string;
  border: string;
}

export interface BrandConfig {
  productName: string;
  title: string;
  subtitle: string;
  logoEmoji: string;
  placeholder: string;
  apiBaseUrl: string;
  theme: BrandTheme;
}

export const config: BrandConfig = {
  productName: "RAG Citations Chatbot",
  title: "Documentation Assistant",
  subtitle: "Answers grounded in your docs - every claim cited, no hallucinations.",
  logoEmoji: "📚",
  placeholder: "Ask anything about the documentation...",
  // Empty string => same-origin (dev proxy / docker). Override for embeds.
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? "",
  theme: {
    brand: "#6366f1",
    brandContrast: "#ffffff",
    bg: "#0b1120",
    surface: "#111c34",
    surfaceAlt: "#1b2747",
    text: "#e6ecf7",
    muted: "#94a3b8",
    border: "rgba(148, 163, 184, 0.18)",
  },
};

/** Apply the configured theme to the document as CSS custom properties. */
export function applyTheme(theme: BrandTheme = config.theme): void {
  const root = document.documentElement;
  root.style.setProperty("--brand", theme.brand);
  root.style.setProperty("--brand-contrast", theme.brandContrast);
  root.style.setProperty("--bg", theme.bg);
  root.style.setProperty("--surface", theme.surface);
  root.style.setProperty("--surface-alt", theme.surfaceAlt);
  root.style.setProperty("--text", theme.text);
  root.style.setProperty("--muted", theme.muted);
  root.style.setProperty("--border", theme.border);
}
