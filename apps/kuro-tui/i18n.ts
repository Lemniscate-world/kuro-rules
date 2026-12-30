export type Lang = "fr" | "en"

export interface UiStrings {
  title: string
  hintsFull: string
  hintsCompact: string
  actionsTitle: string
  outputTitle: string
  initialOutput: string
  ready: string
  running: (label: string) => string
  ok: (stamp: string, label: string) => string
  fail: (code: string, stamp: string, label: string) => string
  failNoCode: (stamp: string, label: string) => string
  emptyOutput: string
  quit: string
  plainHeader: string
  labels: Record<string, string>
}

const LABELS_FR: Record<string, string> = {
  "1": "Doctor (santé système)",
  "2": "Stratégie (digest + décisions)",
  "3": "Radar (veille hebdo)",
  "4": "Sécurité (durcissement, retry inclus)",
  "5": "Finance (burn/MRR/runway)",
  "6": "Investisseurs (dry-run)",
  "7": "Blocages stratégiques (1 par projet)",
  "8": "KPI groupe startup (dry-run)",
  "9": "Groupe startup (ingestion messages)",
  "10": "Agent PR (revue dry-run)",
  "11": "Propositions en attente",
  "12": "Vacances on/off/statut",
}

const LABELS_EN: Record<string, string> = {
  "1": "Doctor (system health)",
  "2": "Strategy (digest + decisions)",
  "3": "Radar (weekly watch)",
  "4": "Security (hardening, retry included)",
  "5": "Finance (burn/MRR/runway)",
  "6": "Investors (dry-run)",
  "7": "Strategic blockers (1 per project)",
  "8": "Startup group KPI (dry-run)",
  "9": "Startup group (messages ingestion)",
  "10": "PR agent (dry-run review)",
  "11": "Pending proposals",
  "12": "Vacation on/off/status",
}

export const STRINGS: Record<Lang, UiStrings> = {
  fr: {
    title: "KURO — console d'outils",
    hintsFull: "↑↓ · Entrée exécuter · 1-9 direct · PgUp/PgDn défiler · l langue · q quitter",
    hintsCompact: "↑↓ · Entrée · 1-9 · l · q",
    actionsTitle: " Actions ",
    outputTitle: " Sortie ",
    initialOutput: "Sélectionnez une action puis Entrée pour l'exécuter.",
    ready: "Prêt.",
    running: (label) => `Exécution : ${label}…`,
    ok: (stamp, label) => `OK  ${stamp}  ${label}`,
    fail: (code, stamp, label) => `ÉCHEC (code ${code})  ${stamp}  ${label}`,
    failNoCode: (stamp, label) => `ÉCHEC  ${stamp}  ${label}`,
    emptyOutput: "(vide)",
    quit: "Quitter",
    plainHeader: "=== KURO ===",
    labels: LABELS_FR,
  },
  en: {
    title: "KURO — tools console",
    hintsFull: "↑↓ · Enter run · 1-9 direct · PgUp/PgDn scroll · l language · q quit",
    hintsCompact: "↑↓ · Enter · 1-9 · l · q",
    actionsTitle: " Actions ",
    outputTitle: " Output ",
    initialOutput: "Select an action then press Enter to run it.",
    ready: "Ready.",
    running: (label) => `Running: ${label}…`,
    ok: (stamp, label) => `OK  ${stamp}  ${label}`,
    fail: (code, stamp, label) => `FAIL (code ${code})  ${stamp}  ${label}`,
    failNoCode: (stamp, label) => `FAIL  ${stamp}  ${label}`,
    emptyOutput: "(empty)",
    quit: "Quit",
    plainHeader: "=== KURO ===",
    labels: LABELS_EN,
  },
}

export function nextLang(lang: Lang): Lang {
  return lang === "fr" ? "en" : "fr"
}

export function parseLangArg(argv: readonly string[]): Lang | undefined {
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i] ?? ""
    if (arg === "--lang" && argv[i + 1]) {
      const value = String(argv[i + 1]).toLowerCase()
      if (value === "fr" || value === "en") return value
    } else if (arg.startsWith("--lang=")) {
      const value = arg.slice("--lang=".length).toLowerCase()
      if (value === "fr" || value === "en") return value
    }
  }
  return undefined
}

export function detectLang(env: Record<string, string | undefined> = process.env): Lang {
  const raw = String(env.KURO_LANG || env.LC_ALL || env.LANG || "").toLowerCase()
  if (raw.startsWith("en")) return "en"
  if (raw.startsWith("fr")) return "fr"
  return "fr"
}

export function resolveLang(
  argv: readonly string[] = process.argv.slice(2),
  env: Record<string, string | undefined> = process.env,
): Lang {
  return parseLangArg(argv) ?? detectLang(env)
}
