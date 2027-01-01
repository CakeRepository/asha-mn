import { defineConfig } from "@playwright/test";
export default defineConfig({
  timeout: 45000,
  workers: 2,
  reporter: "list",
  use: {
    baseURL: process.env.SITE || "http://127.0.0.1:4173/",
    trace: "retain-on-failure",
  },
  webServer: process.env.SITE
    ? undefined
    : {
        command: "npx vite preview --host 127.0.0.1 --port 4173 --strictPort",
        url: "http://127.0.0.1:4173/",
      },
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 940 } } },
    {
      name: "mobile",
      use: {
        viewport: { width: 375, height: 812 },
        isMobile: true,
        hasTouch: true,
      },
    },
  ],
});
