import { rmSync, existsSync } from "node:fs";
import { resolve } from "node:path";
import { execSync } from "node:child_process";

const root = process.cwd();
const targets = [".next", ".next-dev"];

for (const dir of targets) {
  const full = resolve(root, dir);
  if (!existsSync(full)) {
    continue;
  }
  let removed = false;
  for (let attempt = 1; attempt <= 3 && !removed; attempt += 1) {
    try {
      rmSync(full, { recursive: true, force: true });
      removed = true;
      console.log(`[predev] removed ${dir}`);
    } catch (error) {
      if (attempt === 3 && process.platform === "win32") {
        try {
          execSync(`cmd /c rmdir /s /q "${full}"`, { stdio: "ignore" });
          removed = true;
          console.log(`[predev] removed ${dir} with rmdir fallback`);
        } catch (fallbackError) {
          console.warn(
            `[predev] failed to remove ${dir}:`,
            fallbackError?.message ?? fallbackError
          );
        }
      }
    }
  }
}
