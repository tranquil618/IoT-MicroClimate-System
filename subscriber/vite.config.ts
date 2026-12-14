import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath } from 'node:url'
import react from '@vitejs/plugin-react'
import { viteSingleFile } from 'vite-plugin-singlefile'

export default defineConfig({
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  plugins: [react(), tailwindcss(), viteSingleFile()],
  server: { fs: { allow: ['.', '../shared/zones.json'] } },
  build: { copyPublicDir: false },
  define: {
    __MAP__: JSON.stringify('data:image/svg+xml;base64,' + readFileSync('public/campus_map.svg', 'base64')),
  },
})
