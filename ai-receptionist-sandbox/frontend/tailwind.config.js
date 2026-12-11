/** @type {import('tailwindcss').Config} */
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`;

export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        paper: v("paper"),
        surface: v("surface"),
        sunk: v("sunk"),
        ink: v("ink"),
        ink2: v("ink2"),
        ink3: v("ink3"),
        accent: v("accent"),
        "on-accent": v("on-accent"),
        ok: v("ok"),
        warn: v("warn"),
        err: v("err"),
        ring: v("ring"),
        // Fixed brand palette, identical in light and dark.
        forest: "#1E3B2F",
        sage: "#7F8C6A",
        sand: "#C8B48A",
        cream: "#F5F0E6",
        // The webhook log is an instrument panel: dark in both themes.
        log: {
          DEFAULT: "#16291F",
          raised: "#1D3428",
          line: "rgb(245 240 230 / 0.1)",
          text: "#F5F0E6",
          mute: "#93A082",
          ok: "#B4CC9F",
          key: "#C8B48A",
        },
      },
      fontFamily: {
        display: ['"Fraunces Variable"', "Georgia", "serif"],
        sans: ['"Hanken Grotesk Variable"', "system-ui", "sans-serif"],
        mono: ['"Geist Mono Variable"', "ui-monospace", "monospace"],
      },
      transitionTimingFunction: {
        out: "cubic-bezier(0.22, 1, 0.36, 1)",
      },
      keyframes: {
        rise: {
          from: { opacity: "0", transform: "translateY(8px)" },
          to: { opacity: "1", transform: "none" },
        },
        dot: {
          "0%, 80%, 100%": { opacity: "0.25" },
          "40%": { opacity: "1" },
        },
      },
      animation: {
        rise: "rise 420ms cubic-bezier(0.22, 1, 0.36, 1) both",
        dot: "dot 1.2s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
