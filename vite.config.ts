import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// 算法后端（algo/server.py）地址：默认本机 8765，可用环境变量 ALGO_API 覆盖
const algoApi = process.env.ALGO_API || 'http://127.0.0.1:8765'

const proxy = {
  '/api': {
    target: algoApi,
    changeOrigin: true,
  },
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: { proxy },
  preview: { proxy },
  build: {
    rolldownOptions: { input: ['index.html', 'monitor/yonglian/index.html', 'building-study/index.html', 'yonglian/index.html'] },
  },
})
