// Runs Benny Lin's transliterator (https://bennylin.github.io/transliterasijawa/) under Node,
// unchanged, for tools/compare_bennylin.py: its scripts are fetched by that tool into a cache
// directory and loaded here, each in its own context, with the page's options stubbed.
//
//     node harness.js <cache dir>   reads JSON lines {"dir": "latin"|"aksara", "text": ...,
//                                   "mode": "kopas"|"ketik", "spasi": "with"|"without"}
//                                   and writes JSON lines {"out": ...}
//
// latin: Latin to aksara (trans.js, DoTransliterate); aksara: aksara to Latin
// (transliterator-jawa.js, transliterate(java2latn)). The options are the page's radio buttons:
// mode (ketik: e is taling, x pepet; kopas: e is pepet, è and é taling), murda (not used: the
// page's default), diftong (not used: the default) and spasi (with: a space becomes U+200B and no
// pasangan form across it; without: none).
"use strict";
const fs = require("fs");
const path = require("path");
const readline = require("readline");
const vm = require("vm");

const dir = process.argv[2];
const options = {mode: "kopas", murda: "tidak", diftong: "tidak", spasi: "with"};

function radios(name) {
  // document.getElementsByName on the page: one radio per value, the chosen one checked
  const values = {mode: ["ketik", "kopas"], murda: ["pakai", "tidak"], diftong: ["pakai", "tidak"],
                  spasi: ["without", "with"]}[name] || [];
  return values.map((value) => ({value, checked: options[name] === value}));
}

const latin = vm.createContext({document: {getElementsByName: radios}, console});
vm.runInContext(fs.readFileSync(path.join(dir, "trans.js"), "utf8"), latin);

const form = {editSrc: {value: ""}};
const aksara = vm.createContext({navigator: {userAgent: "node"}, window: {document: {formText: form}}});
vm.runInContext(fs.readFileSync(path.join(dir, "transliterator-jawa.js"), "utf8"), aksara);

const rl = readline.createInterface({input: process.stdin, crlfDelay: Infinity});
rl.on("line", (line) => {
  const req = JSON.parse(line);
  let out;
  try {
    if (req.dir === "latin") {
      options.mode = req.mode || "kopas";
      options.spasi = req.spasi || "with";
      out = vm.runInContext("DoTransliterate", latin)(req.text);
    } else {
      form.editSrc.value = req.text;
      vm.runInContext("transliterate(java2latn)", aksara);
      out = form.editSrc.value;
    }
  } catch (e) {
    out = null;
  }
  process.stdout.write(JSON.stringify({out}) + "\n");
});
