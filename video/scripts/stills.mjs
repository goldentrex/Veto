// Exports key frames as PNG stills for the submission deck.
import { execFileSync } from "node:child_process";
import fs from "node:fs";

fs.mkdirSync("out/stills", { recursive: true });
const FRAMES = [
  [90, "b0-hook"],
  [288, "b1-account"],
  [549, "b2-flow"],
  [861, "b3-agents"],
  [1128, "b4-risk"],
  [1431, "b5-honesty"],
  [1719, "b6-results"],
  [1926, "b7-market"],
  [2106, "b8-cloud"],
  [2349, "b9-why"],
  [2619, "b10-reuse"],
];
for (const [frame, name] of FRAMES) {
  execFileSync(
    "npx",
    ["remotion", "still", "src/index.ts", "SubmissionDemo", `out/stills/${name}.png`, `--frame=${frame}`],
    { stdio: "inherit" }
  );
}
console.log("stills done");