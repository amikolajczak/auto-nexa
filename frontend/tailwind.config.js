/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["DM Sans", "system-ui", "sans-serif"],
        display: ["Syne", "system-ui", "sans-serif"],
      },
      colors: {
        ink: "#0f172a",
        mist: "#e2e8f0",
        accent: "#0d9488",
        panel: "#f8fafc",
      },
    },
  },
  plugins: [],
};
