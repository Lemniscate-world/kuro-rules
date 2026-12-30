import { spawn } from "node:child_process"
import { RUN_TIMEOUT_MS, truncateOutput, type KuroMenuItem } from "./menu"

export interface RunResult {
  output: string
  exitCode: number | null
  ok: boolean
  timedOut?: boolean
}

function errorMessage(err: unknown): string {
  return err instanceof Error ? err.message : String(err)
}

export function runCommand(
  item: KuroMenuItem,
  opts: { cwd?: string; timeoutMs?: number } = {},
): Promise<RunResult> {
  const timeoutMs = opts.timeoutMs ?? RUN_TIMEOUT_MS
  return new Promise((resolve) => {
    let stdout = ""
    let stderr = ""
    let settled = false
    let timedOut = false
    let child: ReturnType<typeof spawn>

    const settle = (result: RunResult) => {
      if (settled) return
      settled = true
      clearTimeout(timer)
      resolve(result)
    }

    try {
      child = spawn(item.command[0], item.command.slice(1), {
        cwd: opts.cwd,
        shell: false,
        windowsHide: true,
      })
    } catch (err) {
      resolve({ output: `Echec: ${errorMessage(err)}`, exitCode: null, ok: false })
      return
    }

    const timer = setTimeout(() => {
      timedOut = true
      child.kill()
    }, timeoutMs)

    child.stdout?.on("data", (chunk) => {
      stdout += String(chunk)
    })
    child.stderr?.on("data", (chunk) => {
      stderr += String(chunk)
    })
    child.on("error", (err) => {
      settle({ output: `Echec: ${err.message}`, exitCode: null, ok: false })
    })
    child.on("close", (code) => {
      const combined = stdout + (stderr ? "\n" + stderr : "")
      let output = truncateOutput(combined)
      if (timedOut) {
        output = `Timeout (${Math.round(timeoutMs / 1000)}s)\n${output}`
      }
      settle({
        output,
        exitCode: code,
        ok: code === 0 && !timedOut,
        timedOut,
      })
    })
  })
}
