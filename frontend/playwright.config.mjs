import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir:'./tests',testMatch:'**/*.spec.mjs',workers:1,timeout:30000,
  use:{baseURL:'http://127.0.0.1:5174',channel:'chrome',viewport:{width:1440,height:1000}},
  webServer:{command:'node scripts/serve.mjs --port 5174',url:'http://127.0.0.1:5174',reuseExistingServer:!process.env.CI},
});
