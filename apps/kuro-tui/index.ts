#!/usr/bin/env bun
import { createCliRenderer } from "@opentui/core"
import { createKuroApp } from "./app"
import { resolveLang } from "./i18n"
import { buildActions, localizeItems, plainMenu, repoRootFrom } from "./menu"
import { runCommand } from "./runner"

function isInteractive(): boolean {
  return Boolean(process.stdout.isTTY && process.stdin.isTTY)
}

export async function main(argv: string[] = process.argv.slice(2)): Promise<number> {
  const lang = resolveLang(argv)
  const root = repoRootFrom(import.meta.dir)
  const actions = buildActions(root)

  if (!isInteractive()) {
    console.log(plainMenu(localizeItems(actions, lang), lang))
    return 0
  }

  const renderer = await createCliRenderer({ exitOnCtrlC: true })
  try {
    createKuroApp(renderer, {
      actions,
      lang,
      run: (item) => runCommand(item, { cwd: root }),
      onQuit: () => renderer.destroy(),
    })
    await new Promise<void>((resolve) => renderer.once("destroy", () => resolve()))
  } finally {
    if (!renderer.isDestroyed) renderer.destroy()
    await renderer.closed
  }
  return 0
}

if (import.meta.main) {
  process.exit(await main())
}
