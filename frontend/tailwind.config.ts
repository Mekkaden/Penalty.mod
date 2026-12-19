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
        pitch: {
          black: "#000000",
          surface: "#0A0A0A",
          border: "#1F1F1F",
          lime: "#A3E635",
          cyan: "#22D3EE",
        },
      },
    },
  },
  plugins: [],
};

export default config;
