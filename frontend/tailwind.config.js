/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#f0f4f8',
          100: '#d9e2ec',
          200: '#bcccdc',
          300: '#9fb3c8',
          400: '#829ab1',
          500: '#627d98',
          600: '#486581',
          700: '#334e68',
          800: '#102a43',
          900: '#0a192f',
          950: '#060d17',
        },
        gold: {
          50: '#fbf9f1',
          100: '#f5f0db',
          200: '#eadcb3',
          300: '#dec487',
          400: '#d1ad5e',
          500: '#b8903c',
          600: '#9d742e',
          700: '#7e5727',
          800: '#674624',
          900: '#563a22',
        },
        paper: {
          50: '#ffffff',
          100: '#fcfcfb',
          200: '#f8f9fa',
          300: '#f1f3f5',
          400: '#e9ecef',
          500: '#dee2e6',
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        serif: ['Merriweather', 'Georgia', 'serif'],
      }
    },
  },
  plugins: [],
}
