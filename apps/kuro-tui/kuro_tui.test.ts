import { describe, expect, test } from "bun:test"
import { createTestRenderer } from "@opentui/core/testing"
import { createKuroApp, menuGeometry } from "./app"
import {
  detectLang,
  parseLangArg,
  resolveLang,
  STRINGS,
} from "./i18n"
import {
  buildActions,
  buildItems,
  plainMenu,
  truncateOutput,
  type KuroMenuItem,
  type MenuAction,
} from "./menu"
import { runCommand, type RunResult } from "./runner"

const SAMPLE_ACTIONS: MenuAction[] = [
  { key: "1", command: ["python", "un.py"] },
  { key: "2", command: ["python", "deux.py"] },
]

describe("menu", () => {
  test("buildActions reproduit les 12 actions legacy", () => {
    const actions = buildActions("/repo")
    expect(actions).toHaveLength(12)
    expect(actions.map((item) => item.key)).toEqual([
      "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12",
    ])
    expect(actions[0].command[0]).toBe("python")
    expect(actions[0].command[1]).toEndWith("kuro_doctor.py")
    expect(actions[2].command).toContain("--epingle")
    expect(actions[2].command.join(" ")).toContain("Epingle_Projets.md")
    expect(actions[11].command.slice(-2)).toEqual(["--vacances", "statut"])
  })

  test("buildActions respecte KURO_PYTHON", () => {
    const actions = buildActions("/repo", "/usr/bin/python3")
    expect(actions[0].command[0]).toBe("/usr/bin/python3")
  })

  test("buildItems localise FR et EN", () => {
    const fr = buildItems("/repo", "fr")
    const en = buildItems("/repo", "en")
    expect(fr[0].label).toBe("Doctor (santé système)")
    expect(en[0].label).toBe("Doctor (system health)")
    expect(en[11].label).toBe("Vacation on/off/status")
    expect(fr[0].command).toEqual(en[0].command)
  })

  test("truncateOutput garde les 6000 derniers caracteres", () => {
    const text = "a".repeat(6500) + "FIN"
    const out = truncateOutput(text)
    expect(out).toHaveLength(6000)
    expect(out.endsWith("FIN")).toBe(true)
    expect(truncateOutput("")).toBe("")
  })

  test("plainMenu liste les actions dans la langue demandee", () => {
    const fr = plainMenu(buildItems("/repo", "fr"), "fr")
    const en = plainMenu(buildItems("/repo", "en"), "en")
    expect(fr).toContain("=== KURO ===")
    expect(fr).toContain("1. Doctor (santé système)")
    expect(fr).toContain("q. Quitter")
    expect(en).toContain("1. Doctor (system health)")
    expect(en).toContain("q. Quit")
  })
})

describe("i18n", () => {
  test("parseLangArg lit --lang et --lang=", () => {
    expect(parseLangArg(["--lang", "en"])).toBe("en")
    expect(parseLangArg(["--lang=fr"])).toBe("fr")
    expect(parseLangArg(["--lang", "EN"])).toBe("en")
    expect(parseLangArg(["--lang", "de"])).toBeUndefined()
    expect(parseLangArg([])).toBeUndefined()
  })

  test("detectLang respecte KURO_LANG, LC_ALL puis LANG", () => {
    expect(detectLang({ KURO_LANG: "en" })).toBe("en")
    expect(detectLang({ LANG: "fr_FR.UTF-8" })).toBe("fr")
    expect(detectLang({ LC_ALL: "en_US.UTF-8", LANG: "fr_FR.UTF-8" })).toBe("en")
    expect(detectLang({})).toBe("fr")
  })

  test("resolveLang priorite argument puis env", () => {
    expect(resolveLang(["--lang", "en"], { KURO_LANG: "fr" })).toBe("en")
    expect(resolveLang([], { KURO_LANG: "en" })).toBe("en")
  })

  test("les aides tiennent dans 80 colonnes (78 utiles)", () => {
    for (const lang of ["fr", "en"] as const) {
      expect(STRINGS[lang].hintsFull.length).toBeLessThanOrEqual(78)
      expect(STRINGS[lang].hintsCompact.length).toBeLessThanOrEqual(40)
    }
  })

  test("menuGeometry garde sortie et statut visibles en 80x24 et 80x18", () => {
    expect(menuGeometry(24, 12)).toEqual({ boxHeight: 14, selectHeight: 12 })
    expect(menuGeometry(18, 12)).toEqual({ boxHeight: 8, selectHeight: 6 })
    expect(menuGeometry(18, 2)).toEqual({ boxHeight: 4, selectHeight: 2 })
  })
})

describe("runCommand", () => {
  test("capture stdout + stderr et code 0", async () => {
    const result = await runCommand({
      key: "t",
      label: "t",
      command: [process.execPath, "-e", "console.log('out'); console.error('err')"],
    })
    expect(result.ok).toBe(true)
    expect(result.exitCode).toBe(0)
    expect(result.output).toContain("out")
    expect(result.output).toContain("err")
  })

  test("code non nul -> ok false et sortie conservee", async () => {
    const result = await runCommand({
      key: "t",
      label: "t",
      command: [process.execPath, "-e", "console.log('partiel'); process.exit(3)"],
    })
    expect(result.ok).toBe(false)
    expect(result.exitCode).toBe(3)
    expect(result.output).toContain("partiel")
  })

  test("commande introuvable -> Echec sans exception", async () => {
    const result = await runCommand({
      key: "t",
      label: "t",
      command: ["definitely-not-a-real-command-kuro"],
    })
    expect(result.ok).toBe(false)
    expect(result.output).toStartWith("Echec:")
  })
})

describe("createKuroApp", () => {
  test("affiche le menu FR, aides completes et padding sortie en 80x24", async () => {
    const setup = await createTestRenderer({ width: 80, height: 24 })
    try {
      createKuroApp(setup.renderer, {
        actions: buildActions("/repo"),
        run: async () => "ok",
        onQuit: () => {},
      })
      await setup.renderOnce()
      const frame = setup.captureCharFrame()
      expect(frame).toContain("KURO — console d'outils")
      expect(frame).toContain("Doctor (santé système)")
      expect(frame).toContain("q quitter")
      expect(frame).toContain("l langue")
      expect(frame).toContain("│ Sélectionnez une action")
    } finally {
      await setup.dispose()
    }
  })

  test("affiche menu et statut visibles en 80x18 (layout compact)", async () => {
    const setup = await createTestRenderer({ width: 80, height: 18 })
    try {
      createKuroApp(setup.renderer, {
        actions: buildActions("/repo"),
        run: async () => "ok",
        onQuit: () => {},
      })
      await setup.renderOnce()
      const frame = setup.captureCharFrame()
      expect(frame).toContain("Actions")
      expect(frame).toContain("Sortie")
      expect(frame).toContain("Prêt.")
      expect(frame).not.toContain("12. Vacances")
    } finally {
      await setup.dispose()
    }
  })

  test("affiche le menu et execute l'action selectionnee avec Entree", async () => {
    const setup = await createTestRenderer({ width: 80, height: 24 })
    try {
      const calls: KuroMenuItem[] = []
      const run = async (item: KuroMenuItem): Promise<RunResult> => {
        calls.push(item)
        return { output: `SORTIE-${item.key}`, exitCode: 0, ok: true }
      }
      createKuroApp(setup.renderer, { actions: SAMPLE_ACTIONS, run, onQuit: () => {} })
      await setup.renderOnce()

      setup.mockInput.pressArrow("down")
      setup.mockInput.pressEnter()
      const frame = await setup.waitForFrame((value) => value.includes("SORTIE-2"))
      expect(frame).toContain("OK")
      expect(calls).toHaveLength(1)
      expect(calls[0].key).toBe("2")
      expect(calls[0].label).toBe("Stratégie (digest + décisions)")
    } finally {
      await setup.dispose()
    }
  })

  test("raccourci chiffre et touche q", async () => {
    const setup = await createTestRenderer({ width: 80, height: 24 })
    try {
      const calls: string[] = []
      let quit = false
      createKuroApp(setup.renderer, {
        actions: SAMPLE_ACTIONS,
        run: async (item) => {
          calls.push(item.key)
          return { output: `OK-${item.key}`, exitCode: 0, ok: true }
        },
        onQuit: () => {
          quit = true
        },
      })
      await setup.renderOnce()

      setup.mockInput.pressKey("1")
      const frame = await setup.waitForFrame((value) => value.includes("OK-1"))
      expect(frame).toContain("OK-1")
      expect(calls).toEqual(["1"])

      setup.mockInput.pressKey("q")
      expect(quit).toBe(true)
    } finally {
      await setup.dispose()
    }
  })

  test("affiche un echec sans quitter", async () => {
    const setup = await createTestRenderer({ width: 80, height: 24 })
    try {
      createKuroApp(setup.renderer, {
        actions: SAMPLE_ACTIONS,
        run: async () => ({ output: "boom details", exitCode: 2, ok: false }),
        onQuit: () => {},
      })
      await setup.renderOnce()
      setup.mockInput.pressEnter()
      const frame = await setup.waitForFrame((value) => value.includes("boom details"))
      expect(frame).toContain("boom details")
      expect(frame).toContain("ÉCHEC")
    } finally {
      await setup.dispose()
    }
  })

  test("touche l bascule FR <-> EN et retraduit menu, titres et statut", async () => {
    const setup = await createTestRenderer({ width: 80, height: 24 })
    try {
      const app = createKuroApp(setup.renderer, {
        actions: buildActions("/repo"),
        lang: "fr",
        run: async () => ({ output: "done", exitCode: 0, ok: true }),
        onQuit: () => {},
      })
      await setup.renderOnce()

      setup.mockInput.pressKey("l")
      const enFrame = await setup.waitForFrame((value) => value.includes("tools console"))
      expect(enFrame).toContain("Doctor (system health)")
      expect(enFrame).toContain("Output")
      expect(enFrame).toContain("Enter run")
      expect(enFrame).toContain("Ready.")
      expect(app.getLang()).toBe("en")

      setup.mockInput.pressKey("1")
      const afterRun = await setup.waitForFrame((value) => value.includes("done"))
      expect(afterRun).toContain("OK")
      expect(afterRun).toContain("Doctor (system health)")

      setup.mockInput.pressKey("l")
      const backFr = await setup.waitForFrame((value) => value.includes("console d'outils"))
      expect(backFr).toContain("Doctor (santé système)")
      expect(backFr).toContain("Sortie")
      expect(backFr).toContain("q quitter")
      expect(app.getLang()).toBe("fr")
    } finally {
      await setup.dispose()
    }
  })

  test("demarre directement en EN avec lang=en", async () => {
    const setup = await createTestRenderer({ width: 80, height: 24 })
    try {
      createKuroApp(setup.renderer, {
        actions: SAMPLE_ACTIONS,
        lang: "en",
        run: async () => ({ output: "x", exitCode: 2, ok: false }),
        onQuit: () => {},
      })
      await setup.renderOnce()
      const initial = setup.captureCharFrame()
      expect(initial).toContain("KURO — tools console")
      expect(initial).toContain("q quit")

      setup.mockInput.pressEnter()
      const frame = await setup.waitForFrame((value) => value.includes("FAIL"))
      expect(frame).toContain("FAIL (code 2)")
    } finally {
      await setup.dispose()
    }
  })

  test("PgDn defile la sortie longue sans casser la mise en page", async () => {
    const setup = await createTestRenderer({ width: 80, height: 24 })
    try {
      const long = Array.from(
        { length: 40 },
        (_, i) => `ligne ${i + 1} — resultat de test assez long pour verifier le retour a la ligne`,
      ).join("\n")
      const app = createKuroApp(setup.renderer, {
        actions: SAMPLE_ACTIONS,
        run: async () => ({ output: long, exitCode: 0, ok: true }),
        onQuit: () => {},
      })
      await setup.renderOnce()
      setup.mockInput.pressEnter()
      await setup.waitForFrame((value) => value.includes("ligne 1"))
      await setup.renderOnce()
      expect(app.scroll.scrollTop).toBe(0)
      setup.mockInput.pressKey("\x1b[6~") // PageDown (sequence terminal brute)
      await setup.renderOnce()
      expect(app.scroll.scrollTop).toBeGreaterThan(0)
    } finally {
      await setup.dispose()
    }
  })
})
