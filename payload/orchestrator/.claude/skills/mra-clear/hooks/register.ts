// The mod behind the trailing `/c` of the mra-* commands: `/mra-verify <id> /c` runs /clear, then
// leaves `/mra-verify <id>` in the prompt box for the user to press Enter.
// Rules and limits: .mra-flow/docs/agents/orchestrator.md, *Clearing before a command*.
import type { EngineInterface, Register } from 'claude-code'

// Phases that start from files, beads and git. The other mra-* commands often continue the
// current conversation, so /c clears nothing there.
const CLEARS = new Set([
  'mra-roadmap', 'mra-grill', 'mra-propose', 'mra-track', 'mra-build',
  'mra-verify', 'mra-fix', 'mra-archive', 'mra-drift', 'mra-hotfix',
])

const FLAG = /(?:^|\s+)\/c\s*$/

async function clearThenPropose($: EngineInterface, line: string): Promise<void> {
  const before = await $.session.id()
  let reason = ''
  try {
    await $.command.run({ command: 'clear' })
  } catch (error) {
    reason = ` (${String(error)})`
  }

  // A refused /clear keeps the session id: say so instead of proposing the command as if cleared.
  if ((await $.session.id()) === before) {
    $.ui.toast(`Not cleared${reason}. Run /clear, then ${line}`, { timeoutMs: 15000 })
    return
  }

  const { isFilled } = await $.prompt.fill({ text: line })
  if (!isFilled) {
    $.ui.toast(`Cleared. Now run ${line}`, { timeoutMs: 15000 })
  }
}

export const register: Register = on => {
  on('command.run', { command: /^mra-/ }, async ($, e, next) => {
    if (!FLAG.test(e.args)) {
      return next(e)
    }

    const args = e.args.replace(FLAG, '').trim()
    const line = args ? `/${e.command} ${args}` : `/${e.command}`

    if (!CLEARS.has(e.command)) {
      return {
        text: `/c is not available on /${e.command}, which often continues the current conversation. ` +
          `Nothing was cleared or run. Run ${line}, or /clear first if you do want a new conversation.`,
      }
    }

    const running = (await $.agent.list()).filter(a => a.status === 'running' || a.status === 'pending')
    if (running.length > 0) {
      return {
        text: `Not cleared, nothing was run: subagents still running (${running.map(a => a.description).join(', ')}). ` +
          `When they are done, run ${line} /c again.`,
      }
    }

    // The engine runs /clear only once this command is over, so not from inside this hook.
    $.clock.after(1, () => clearThenPropose($, line))

    return { text: `Clearing the conversation, then ${line}` }
  })
}
