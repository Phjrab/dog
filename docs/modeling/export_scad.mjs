// Run with Node and openscad-wasm@0.0.4 installed locally. See README.ko.md.
import { createRequire } from "node:module";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { resolve, join } from "node:path";
import { pathToFileURL, fileURLToPath } from "node:url";

if (!process.argv[2]) throw Error("Provide output directory");
const out = resolve(process.argv[2]);
mkdirSync(out, {recursive:true});
const root = fileURLToPath(new URL("../../", import.meta.url));
const require = createRequire(join(out, "package.json"));
const { createOpenSCAD } = await import(pathToFileURL(require.resolve("openscad-wasm")));
function member(archive, path) {
  return execFileSync("unzip", ["-p", join(root, "artifacts", archive), path]);
}
const v3 = file => member("v3/Felt-Maltese-V3-CAD-and-Checks.zip", "felt-maltese-v3/engineering/" + file);
const torso = v3("maltese-v3-packaging.scad");
const tail = v3("tail-cassette.scad");
const old = member("v2/felt-maltese-v2-validation.zip", "felt-maltese-v2/motion/felt-maltese-v2-neck.scad");
const head = readFileSync(join(root, "engineering/neck-interface-v4/head-relief-v4.scad"));
async function render(name, file, part, board="jetson") {
  const cad = (await createOpenSCAD()).getInstance();
  cad.FS.writeFile("/input.scad", file);
  cad.FS.writeFile("/tail-cassette.scad", tail);
  const status = cad.callMain(["/input.scad", "-D", 'view="assembled"', "-D", 'part="'+part+'"',
    "-D", 'board="'+board+'"', "-D", "v2_offset=true", "--export-format", "binstl", "-o", "/out.stl"]);
  if (status) throw Error(name + " export failed");
  writeFileSync(join(out, name+".stl"), cad.FS.readFile("/out.stl"));
}
for (const part of ["skin", "base", "rail", "tray", "ducts"]) await render("jetson-"+part, torso, part);
await render("pi-skin", torso, "skin", "pi");
for (const part of ["pitch", "roll", "camera"]) await render("neck-"+part, old, part);
await render("neck-head", head, "head");
await render("neck-tail", "use <tail-cassette.scad>\ntail_assembly(0,false,false);", "tail");
