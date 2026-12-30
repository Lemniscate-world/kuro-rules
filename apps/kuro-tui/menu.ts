import { resolve } from "node:path"
import { STRINGS, type Lang } from "./i18n"

export interface MenuAction {
  key: string
  command: string[]
}

export interface KuroMenuItem extends MenuAction {
  label: string
}

export const DEFAULT_PYTHON = "python"
export const OUTPUT_LIMIT = 6000
export const RUN_TIMEOUT_MS = 300_000

export function repoRootFrom(moduleDir: string): string {
  return resolve(moduleDir, "..", "..")
}

export function buildActions(
  root: string,
  python: string = process.env.KURO_PYTHON || DEFAULT_PYTHON,
): MenuAction[] {
  const script = (name: string) => resolve(root, "scripts", name)
  const py = (name: string, ...args: string[]) => [python, script(name), ...args]

  return [
    { key: "1", command: py("kuro_doctor.py") },
    { key: "2", command: py("kuro_strategy.py") },
    {
      key: "3",
      command: py("kuro_radar.py", "--epingle", resolve(root, "Epingle_Projets.md")),
    },
    { key: "4", command: py("kuro_security.py") },
    { key: "5", command: py("kuro_finance.py") },
    { key: "6", command: py("kuro_investor_digest.py", "--dry-run") },
    { key: "7", command: py("kuro_strategy.py", "--blockers") },
    { key: "8", command: py("kuro_kpi.py") },
    { key: "9", command: py("kuro_group.py", "--sync", "--dry-run") },
    { key: "10", command: py("kuro_pr_agent.py", "--max-prs", "5") },
    { key: "11", command: py("kuro_proposals.py", "--pending") },
    { key: "12", command: py("kuro_proposals.py", "--vacances", "statut") },
  ]
}

export function localizeAction(action: MenuAction, lang: Lang): KuroMenuItem {
  return {
    key: action.key,
    command: action.command,
    label: STRINGS[lang].labels[action.key] ?? `Action ${action.key}`,
  }
}

export function localizeItems(actions: readonly MenuAction[], lang: Lang): KuroMenuItem[] {
  return actions.map((action) => localizeAction(action, lang))
}

export function buildItems(
  root: string,
  lang: Lang = "fr",
  python: string = process.env.KURO_PYTHON || DEFAULT_PYTHON,
): KuroMenuItem[] {
  return localizeItems(buildActions(root, python), lang)
}

export function truncateOutput(text: string, limit: number = OUTPUT_LIMIT): string {
  const value = text ?? ""
  if (!value) return ""
  return value.length > limit ? value.slice(-limit) : value
}

export function plainMenu(items: readonly KuroMenuItem[], lang: Lang = "fr"): string {
  const lines = [STRINGS[lang].plainHeader]
  for (const item of items) {
    lines.push(` ${item.key}. ${item.label}`)
  }
  lines.push(` q. ${STRINGS[lang].quit}`)
  return lines.join("\n")
}
