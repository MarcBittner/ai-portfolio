import { createContext, useContext } from 'react'

const shape = { space: { xs: 4, s: 8, m: 12, l: 16, xl: 24 }, type: { title: 24, heading: 18, body: 15, caption: 12 } }

export const themes = {
  Brand: {
    ...shape,
    radius: 14,
    color: {
      page: '#f7f3ee', card: '#ffffff', ink: '#1f1b16', muted: '#6b6258', line: '#e4dbd0',
      accent: '#8a3b12', onAccent: '#ffffff', good: '#1f6b45', warn: '#8a5a00', bad: '#a42a1d',
    },
  },
  Wireframe: {
    ...shape,
    radius: 2,
    color: {
      page: '#ffffff', card: '#ffffff', ink: '#222222', muted: '#666666', line: '#999999',
      accent: '#555555', onAccent: '#ffffff', good: '#333333', warn: '#555555', bad: '#111111',
    },
  },
}

export type ThemeName = keyof typeof themes
export type Theme = (typeof themes)[ThemeName]
export const ThemeContext = createContext<Theme>(themes.Brand)
export const useTheme = () => useContext(ThemeContext)
