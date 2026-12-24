import fs from "node:fs";
import path from "node:path";
import esbuild from "esbuild";

const outDir = path.resolve("dist");
fs.mkdirSync(outDir, { recursive: true });

const result = await esbuild.build({
  entryPoints: ["src/app.js"],
  bundle: true,
  format: "esm",
  minify: true,
  write: false,
  target: "es2022",
});

const jsBundle = result.outputFiles[0].text;
const template = fs.readFileSync("src/template.html", "utf8");
const finalHtml = template.replace("/*__BUNDLE__*/", () => jsBundle);
fs.writeFileSync(path.join(outDir, "index.html"), finalHtml, "utf8");
console.log("Built single-file MCP App UI:", path.join(outDir, "index.html"), finalHtml.length, "bytes");
