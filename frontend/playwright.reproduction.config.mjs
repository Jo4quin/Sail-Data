import { defineConfig } from '@playwright/test';
const port=Number(process.env.SAIL_TEST_PORT||5188);
if(!Number.isInteger(port)||port<1024||port>65535)throw new Error('Invalid SAIL_TEST_PORT');
export default defineConfig({
  testDir:'./tests',testMatch:'reproduction.e2e.mjs',workers:1,timeout:60000,
  use:{baseURL:`http://127.0.0.1:${port}`,channel:'chrome',viewport:{width:1440,height:1000}},
  // Never reuse another checkout's server: this check must exercise this clone.
  webServer:{command:`node scripts/serve.mjs --dist --port ${port}`,url:`http://127.0.0.1:${port}`,reuseExistingServer:false},
});
