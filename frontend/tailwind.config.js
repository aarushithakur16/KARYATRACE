/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        graphite: "#343B38",
        forest: {
          DEFAULT: "#315B48",
          hover: "#274939",
          light: "#EBF1ED",
        },
        sage: {
          DEFAULT: "#779782",
          soft: "#E4EBE6",
          muted: "#A6BCB0",
        },
        warmgrey: "#EAE8E0",
        cream: "#F7F6F1",
        secondary: "#68736D",
        border: "#DDE2DC",
      },
      fontFamily: {
        sans: ["Inter", "Manrope", "system-ui", "sans-serif"],
        display: ["Manrope", "Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(52, 59, 56, 0.04)",
      },
    },
  },
  plugins: [],
};
