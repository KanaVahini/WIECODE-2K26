import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// host:true lets the phone on the same Wi-Fi open http://<laptop-ip>:5173
export default defineConfig({
  plugins: [react()],
  server: { host: true, port: 5173 },
});
