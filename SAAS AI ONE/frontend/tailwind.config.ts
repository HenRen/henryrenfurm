import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // AI ONE brand palette — adjust to your branding
        brand: {
          50:  "#f0f4ff",
          100: "#e0e9ff",
          200: "#c0d2ff",
          300: "#91aaff",
          400: "#5c7aff",
          500: "#3355ff", // primary
          600: "#1e3de0",
          700: "#162db8",
          800: "#162696",
          900: "#16257a",
          950: "#0e164d",
        },
        // Neutral grays for UI
        surface: {
          DEFAULT: "#ffffff",
          muted:   "#f8f9fb",
          subtle:  "#f1f3f7",
          border:  "#e4e7ed",
        },
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      borderRadius: {
        DEFAULT: "0.5rem",
        lg: "0.75rem",
        xl: "1rem",
      },
      boxShadow: {
        card: "0 1px 3px 0 rgb(0 0 0 / 0.07), 0 1px 2px -1px rgb(0 0 0 / 0.07)",
        "card-hover": "0 4px 12px 0 rgb(0 0 0 / 0.10)",
      },
    },
  },
  plugins: [],
};

export default config;
