export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        mocha: "#5B4632",
        "mocha-dark": "#3E2F21",
        espresso: "#2B2018",
        "espresso-deep": "#1E1610",
        champagne: "#F4D9A0",
        "amber-burnt": "#C8792C",
        cream: "#FBF3E2",
        sage: "#7A9A6B",
        crimson: "#A63D2F",
      },
      fontFamily: {
        display: ['"Cormorant Garamond"', "Georgia", "serif"],
        sans: ['"DM Sans"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
