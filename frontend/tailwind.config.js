/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        otto: {
          purple: '#6E0AD6',
          purpleDark: '#4F069C',
          purpleLight: '#F5EEFF',
          green: '#8CE563',
          greenDark: '#15803D',
          orange: '#F28000',
          orangeLight: '#FFF7ED',
        }
      },
      fontFamily: {
        sans: ['Inter', 'Montserrat', 'system-ui', 'sans-serif'],
      }
    },
  },
  plugins: [],
}
