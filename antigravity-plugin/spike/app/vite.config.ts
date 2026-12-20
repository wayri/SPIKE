// SPDX-License-Identifier: Apache-2.0
// Copyright (c) 2026 wayri
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

export default defineConfig({
  cacheDir: "D:/CodexTemp/spike-public-vite-cache",
  plugins: [viteSingleFile()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
    target: "es2022",
    assetsInlineLimit: 100_000_000,
    cssCodeSplit: false,
  },
});
