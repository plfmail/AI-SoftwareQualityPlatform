import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:5000',
        changeOrigin: true
      },
      '/socket.io': {
        target: 'http://localhost:5000',
        changeOrigin: true,
        ws: true
      }
    }
  },
  build: {
    rollupOptions: {
      treeshake: {
        // @ant-design/icons 声明了 sideEffects:false，
        // 但 Rollup 的静态分析在 JSX 场景下会误删实际使用的图标。
        moduleSideEffects: (id) => {
          if (id.includes('@ant-design/icons')) return true
        }
      }
    }
  }
})
