import { execSync, spawn } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import path from "node:path";
import process from "node:process";

const PORT = Number.parseInt(process.env.PORT ?? "3000", 10);
const CLEAN_PORT_RANGE = 6;
const cwd = process.cwd();

function listListeningPidsWindows(port) {
  try {
    const output = execSync(`netstat -ano -p tcp | findstr :${port}`, {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
    });
    const pids = new Set();
    for (const rawLine of output.split(/\r?\n/)) {
      const line = rawLine.trim();
      if (!line || !line.includes("LISTENING")) continue;
      const parts = line.split(/\s+/);
      const pid = Number.parseInt(parts[parts.length - 1] ?? "", 10);
      if (Number.isInteger(pid) && pid > 0) {
        pids.add(pid);
      }
    }
    return [...pids];
  } catch {
    return [];
  }
}

function isNodeProcessWindows(pid) {
  try {
    const output = execSync(`tasklist /FI "PID eq ${pid}" /FO CSV /NH`, {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
    }).trim();
    return output.toLowerCase().startsWith("\"node.exe\"");
  } catch {
    return false;
  }
}

function killPidWindows(pid) {
  try {
    execSync(`taskkill /PID ${pid} /F`, { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

function clearTraceFile() {
  const tracePath = path.join(cwd, ".next", "trace");
  if (!existsSync(tracePath)) return;
  try {
    rmSync(tracePath, { force: true });
  } catch {
    // Ignore if Windows still holds a short-lived lock.
  }
}

function ensurePortReady(port) {
  if (process.platform !== "win32") return;
  const portsToCheck = Array.from({ length: CLEAN_PORT_RANGE }, (_, idx) => port + idx);
  const nodePids = new Set();

  for (const candidatePort of portsToCheck) {
    const pids = listListeningPidsWindows(candidatePort);
    if (pids.length === 0) continue;

    const nonNodePids = pids.filter((pid) => !isNodeProcessWindows(pid));
    if (candidatePort === port && nonNodePids.length > 0) {
      console.error(
        `[dev] Port ${port} is used by non-Node process(es): ${nonNodePids.join(", ")}.`
      );
      console.error("[dev] Free the port manually, then run npm run dev again.");
      process.exit(1);
    }

    for (const pid of pids) {
      if (isNodeProcessWindows(pid)) {
        nodePids.add(pid);
      }
    }
  }

  for (const pid of nodePids) {
    const ok = killPidWindows(pid);
    if (ok) {
      console.log(`[dev] Stopped existing Node dev process (PID ${pid}).`);
    }
  }
}

function runNextDev(port) {
  const nextBin = path.join(cwd, "node_modules", "next", "dist", "bin", "next");
  const child = spawn(process.execPath, [nextBin, "dev", "-p", String(port)], {
    stdio: "inherit",
    env: process.env,
    cwd,
  });

  child.on("exit", (code, signal) => {
    if (signal) {
      process.kill(process.pid, signal);
      return;
    }
    process.exit(code ?? 0);
  });
}

if (process.platform === "win32") {
  // Kill stale node listeners first to avoid EPERM on .next/trace when multiple instances race.
  ensurePortReady(PORT);
  // Also clear stale trace after we release the port.
  clearTraceFile();
} else {
  clearTraceFile();
}

runNextDev(PORT);
