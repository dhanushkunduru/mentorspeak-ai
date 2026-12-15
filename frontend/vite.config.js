import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig({
  plugins: [react()],
  server: { port: 5174, strictPort: true },
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [{
            name: 'three-vendor',
            test: /node_modules[\\/](three|@react-three|react-reconciler)[\\/]/,
            maxSize: 450 * 1024
          }]
        }
      }
    }
  }
});
