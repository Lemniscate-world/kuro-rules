import {
  BoxRenderable,
  ScrollBoxRenderable,
  SelectRenderable,
  SelectRenderableEvents,
  TextRenderable,
  type CliRenderer,
  type KeyEvent,
} from "@opentui/core"
import { nextLang, STRINGS, type Lang } from "./i18n"
import { localizeAction, localizeItems, type KuroMenuItem, type MenuAction } from "./menu"
import type { RunResult } from "./runner"

export interface KuroAppOptions {
  actions: readonly (MenuAction | KuroMenuItem)[]
  run: (item: KuroMenuItem) => Promise<RunResult | string>
  onQuit: () => void
  lang?: Lang
}

export interface KuroApp {
  select: SelectRenderable
  outputText: TextRenderable
  statusText: TextRenderable
  scroll: ScrollBoxRenderable
  runIndex: (index: number) => Promise<void>
  getLang: () => Lang
  dispose: () => void
}

const COLORS = {
  background: "#0b1020",
  panel: "#111a33",
  border: "#2a3a6a",
  text: "#dbe4ff",
  dim: "#7f8db8",
  accent: "#8fb4ff",
  ok: "#4ade80",
  error: "#f87171",
  selectionBg: "#1f2a56",
}

const CHROME_ROWS = 5 // padding haut/bas (2) + header (1) + hints (1) + status (1)
const OUTPUT_MIN_ROWS = 5
const MENU_MIN_BOX_ROWS = 4
const HINTS_FULL_MIN_WIDTH = 80

interface LastRun {
  key: string
  ok: boolean
  code: string
  stamp: string
}

function stamp(): string {
  return new Date().toTimeString().slice(0, 8)
}

export function menuGeometry(
  terminalHeight: number,
  itemCount: number,
): { boxHeight: number; selectHeight: number } {
  const fullBox = itemCount + 2
  const available = Math.max(0, terminalHeight - CHROME_ROWS)
  const maxMenuBox = Math.max(MENU_MIN_BOX_ROWS, available - OUTPUT_MIN_ROWS)
  const boxHeight = Math.max(MENU_MIN_BOX_ROWS, Math.min(fullBox, maxMenuBox))
  return { boxHeight, selectHeight: Math.max(1, boxHeight - 2) }
}

export function createKuroApp(renderer: CliRenderer, options: KuroAppOptions): KuroApp {
  const { actions, run, onQuit } = options
  let lang: Lang = options.lang ?? "fr"
  let running = false
  let disposed = false
  let lastRun: LastRun | null = null

  const page = new BoxRenderable(renderer, {
    id: "page",
    width: "100%",
    height: "100%",
    flexDirection: "column",
    padding: 1,
    backgroundColor: COLORS.background,
  })

  const header = new TextRenderable(renderer, {
    id: "header",
    height: 1,
    content: STRINGS[lang].title,
    fg: COLORS.accent,
  })

  const hints = new TextRenderable(renderer, {
    id: "hints",
    height: 1,
    content: STRINGS[lang].hintsFull,
    fg: COLORS.dim,
  })

  const menuBox = new BoxRenderable(renderer, {
    id: "menu-box",
    border: true,
    borderStyle: "rounded",
    borderColor: COLORS.border,
    title: STRINGS[lang].actionsTitle,
    titleColor: COLORS.accent,
    backgroundColor: COLORS.panel,
    height: actions.length + 2,
  })

  const select = new SelectRenderable(renderer, {
    id: "menu",
    width: "100%",
    height: actions.length,
    options: localizeItems(actions, lang).map((item) => ({
      name: `${item.key.padStart(2, " ")}. ${item.label}`,
      description: item.command.slice(1).join(" "),
    })),
    showDescription: false,
    showScrollIndicator: true,
    wrapSelection: true,
    backgroundColor: COLORS.panel,
    focusedBackgroundColor: COLORS.panel,
    textColor: COLORS.text,
    focusedTextColor: "#ffffff",
    selectedBackgroundColor: COLORS.selectionBg,
    selectedTextColor: "#ffffff",
  })
  menuBox.add(select)

  const outputBox = new BoxRenderable(renderer, {
    id: "output-box",
    flexGrow: 1,
    minHeight: OUTPUT_MIN_ROWS,
    border: true,
    borderStyle: "rounded",
    borderColor: COLORS.border,
    title: STRINGS[lang].outputTitle,
    titleColor: COLORS.accent,
    backgroundColor: COLORS.panel,
    paddingLeft: 1,
    paddingRight: 1,
  })

  const scroll = new ScrollBoxRenderable(renderer, {
    id: "output-scroll",
    width: "100%",
    height: "100%",
    scrollY: true,
    scrollX: false,
    backgroundColor: COLORS.panel,
  })

  const outputText = new TextRenderable(renderer, {
    id: "output",
    width: "100%",
    content: STRINGS[lang].initialOutput,
    fg: COLORS.text,
    wrapMode: "word",
    selectable: false,
  })
  scroll.add(outputText)
  outputBox.add(scroll)

  const statusText = new TextRenderable(renderer, {
    id: "status",
    height: 1,
    content: STRINGS[lang].ready,
    fg: COLORS.dim,
  })

  page.add(header)
  page.add(hints)
  page.add(menuBox)
  page.add(outputBox)
  page.add(statusText)
  renderer.root.add(page)

  const setStatus = (content: string, color: string) => {
    statusText.content = content
    statusText.fg = color
  }

  const statusForLastRun = () => {
    const s = STRINGS[lang]
    if (!lastRun) {
      setStatus(s.ready, COLORS.dim)
      return
    }
    const label = s.labels[lastRun.key] ?? `Action ${lastRun.key}`
    if (lastRun.ok) {
      setStatus(s.ok(lastRun.stamp, label), COLORS.ok)
    } else if (lastRun.code === "?") {
      setStatus(s.failNoCode(lastRun.stamp, label), COLORS.error)
    } else {
      setStatus(s.fail(lastRun.code, lastRun.stamp, label), COLORS.error)
    }
  }

  const applyLayout = () => {
    const width = renderer.terminalWidth
    const height = renderer.terminalHeight
    const { boxHeight, selectHeight } = menuGeometry(height, actions.length)
    menuBox.height = boxHeight
    select.height = selectHeight
    select.showScrollIndicator = selectHeight < actions.length
    hints.content =
      width >= HINTS_FULL_MIN_WIDTH ? STRINGS[lang].hintsFull : STRINGS[lang].hintsCompact
  }

  const applyLanguage = (next: Lang) => {
    lang = next
    const s = STRINGS[lang]
    const previousIndex = select.getSelectedIndex()
    header.content = s.title
    menuBox.title = s.actionsTitle
    outputBox.title = s.outputTitle
    select.options = localizeItems(actions, lang).map((item) => ({
      name: `${item.key.padStart(2, " ")}. ${item.label}`,
      description: item.command.slice(1).join(" "),
    }))
    select.setSelectedIndex(Math.min(Math.max(previousIndex, 0), Math.max(actions.length - 1, 0)))
    if (!lastRun && !running) {
      outputText.content = s.initialOutput
    }
    statusForLastRun()
    applyLayout()
  }

  const runIndex = async (index: number): Promise<void> => {
    if (running || disposed) return
    const action = actions[index]
    if (!action) return
    const item = localizeAction(action, lang)
    const s = STRINGS[lang]
    running = true
    setStatus(s.running(item.label), COLORS.accent)
    outputText.content = `> ${item.command.slice(1).join(" ")}\n…`
    scroll.scrollTo(0)
    try {
      const raw = await run(item)
      const result: RunResult =
        typeof raw === "string" ? { output: raw, exitCode: 0, ok: true } : raw
      if (disposed) return
      const at = stamp()
      lastRun = { key: item.key, ok: result.ok, code: String(result.exitCode ?? "?"), stamp: at }
      outputText.content = result.output || STRINGS[lang].emptyOutput
      scroll.scrollTo(0)
      statusForLastRun()
    } catch (err) {
      if (disposed) return
      const message = err instanceof Error ? err.message : String(err)
      lastRun = { key: item.key, ok: false, code: "?", stamp: stamp() }
      outputText.content = `Échec: ${message}`
      statusForLastRun()
    } finally {
      running = false
    }
  }

  const onItemSelected = (index: number) => {
    void runIndex(index)
  }

  const onResize = () => {
    applyLayout()
  }

  const onKeyPress = (key: KeyEvent) => {
    if (key.name === "q" && !key.ctrl && !key.meta) {
      onQuit()
      return
    }
    if (key.name === "l" && !key.ctrl && !key.meta) {
      applyLanguage(nextLang(lang))
      return
    }
    if (key.name === "pageup") {
      scroll.scrollBy(-1, "viewport")
      return
    }
    if (key.name === "pagedown") {
      scroll.scrollBy(1, "viewport")
      return
    }
    if (key.ctrl || key.meta || key.shift) return
    if (!/^[1-9]$/.test(key.name)) return
    const target = actions.findIndex((action) => action.key === key.name)
    if (target >= 0) void runIndex(target)
  }

  const dispose = () => {
    if (disposed) return
    disposed = true
    renderer.keyInput.off("keypress", onKeyPress)
    renderer.off("resize", onResize)
    select.off(SelectRenderableEvents.ITEM_SELECTED, onItemSelected)
  }

  select.on(SelectRenderableEvents.ITEM_SELECTED, onItemSelected)
  renderer.keyInput.on("keypress", onKeyPress)
  renderer.on("resize", onResize)
  renderer.once("destroy", dispose)

  applyLayout()
  select.focus()

  return {
    select,
    outputText,
    statusText,
    scroll,
    runIndex,
    getLang: () => lang,
    dispose,
  }
}
