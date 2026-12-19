import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        ivory: "#FAF9F6",
        navy: {
          DEFAULT: "#1B2A4A",
          light: "#243556",
          dark: "#152238",
        },
        charcoal: "#2D3748",
        warmgray: {
          DEFAULT: "#6B7280",
          border: "#E5E2DB",
          light: "#F5F4F1",
        },
        accent: {
          DEFAULT: "#4F5D8A",
          hover: "#3E4A73",
          light: "#F0F0F8",
        },
        amber: {
          DEFAULT: "#C68B36",
          light: "#FDF6EC",
          border: "#E8D5B0",
        },
        sage: "#4A7C59",
        muted_red: "#B84040",
      },
      fontFamily: {
        serif: ["var(--font-source-serif)", "Georgia", "serif"],
        sans: ["var(--font-source-sans)", "system-ui", "sans-serif"],
      },
      backgroundImage: {
        "gradient-radial": "radial-gradient(var(--tw-gradient-stops))",
        "gradient-conic":
          "conic-gradient(from 180deg at 50% 50%, var(--tw-gradient-stops))",
      },
    },
  },
  plugins: [],
};
export default config;
