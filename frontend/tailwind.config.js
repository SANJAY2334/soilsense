/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        soil: {
          50: "#f4f7f2",
          100: "#e3ece0",
          200: "#c7d9c2",
          500: "#3d7a3e",
          600: "#2e6230",
          700: "#234c25",
          800: "#1b3a1d",
          900: "#132914"
        },
        earth: {
          50: "#faf7f2",
          100: "#f2eadf",
          600: "#8c5a2b",
          700: "#6e441e"
        }
      }
    }
  },
  plugins: []
};
