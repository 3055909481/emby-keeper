import { ref } from 'vue'

export type EkTheme = 'light' | 'dark'

const STORAGE_KEY = 'ek_theme'
const theme = ref<EkTheme>('light')
let initialized = false

function apply(next: EkTheme) {
  theme.value = next
  document.documentElement.setAttribute('data-theme', next)
}

export function useTheme() {
  if (!initialized && typeof window !== 'undefined') {
    initialized = true
    const saved = localStorage.getItem(STORAGE_KEY)
    const prefersDark = window.matchMedia?.('(prefers-color-scheme: dark)').matches
    apply(saved === 'dark' || saved === 'light' ? (saved as EkTheme) : prefersDark ? 'dark' : 'light')
  }

  const setTheme = (next: EkTheme) => {
    apply(next)
    localStorage.setItem(STORAGE_KEY, next)
  }

  const toggleTheme = () => setTheme(theme.value === 'dark' ? 'light' : 'dark')

  return { theme, setTheme, toggleTheme }
}
