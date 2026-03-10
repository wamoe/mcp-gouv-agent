import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  // Ensure GLSL shader files are imported as raw strings
  assetsInclude: ['**/*.glsl'],
})
