// Run by tests/test_mra_clear.py, which copies it next to the mod: `claude plugin test`.
import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

const CORE = 'the command ran'

type Setup = { agents?: { status: string; description: string }[]; vetoed?: boolean; noBox?: boolean }

function engine(on: On, { agents = [], vetoed, noBox }: Setup = {}) {
  const seen = { ran: [] as string[], filled: [] as string[], toasts: [] as string[] }
  let session = 'before'
  const clock = mock.clock(on)
  on('agent.list', () => ({ value: agents }) as never)
  on('session.id', () => ({ value: session }))
  on('command.run', (_, e) => {
    seen.ran.push(`${e.command} ${e.args}`.trim())
    if (e.command === 'clear' && !vetoed) session = 'after'
    return { text: CORE }
  })
  on('prompt.fill', (_, e) => {
    seen.filled.push(e.text)
    return { isFilled: !noBox, text: '', cursor: 0 } as never
  })
  on('ui.toast', (_, e) => {
    seen.toasts.push(JSON.stringify(e))
    return { value: undefined } as never
  })
  return { seen, clock }
}

const typed = (command: string, args: string) =>
  ({ command, args, origin: { kind: 'composer' }, presentation: { isFullscreen: false, columns: 120 } }) as never

for (const [args, line] of [
  ['add-x /c', '/mra-verify add-x'],
  ['two words /c ', '/mra-verify two words'],
  ['/c', '/mra-verify'],
] as const) {
  test(`"${args}" clears, then proposes "${line}"`, async ($, on) => {
    const { seen, clock } = engine(on)
    const { text } = await $.command.run(typed('mra-verify', args))
    expect(text).toContain(line)
    await clock.advance(10)
    expect(seen.ran).toEqual(['clear'])
    expect(seen.filled).toEqual([line])
  })
}

for (const args of ['add-x', 'add-x /check', 'a/c', '/c add-x']) {
  test(`"${args}" runs as typed`, async ($, on) => {
    const { seen, clock } = engine(on)
    expect((await $.command.run(typed('mra-verify', args))).text).toBe(CORE)
    await clock.advance(10)
    expect(seen.ran).toEqual([`mra-verify ${args}`])
    expect(seen.filled).toEqual([])
  })
}

test('a command that continues the conversation is neither cleared nor run', async ($, on) => {
  const { seen, clock } = engine(on)
  for (const command of ['mra-update', 'mra-research', 'mra-prototype', 'mra-explore']) {
    expect((await $.command.run(typed(command, 'x /c'))).text).toContain('Nothing was cleared or run')
  }
  await clock.advance(10)
  expect(seen.ran).toEqual([])
})

test('a running subagent stops it, a finished one does not', async ($, on) => {
  const agents = [{ status: 'running', description: 'Review 2.3' }]
  const { seen, clock } = engine(on, { agents })
  expect((await $.command.run(typed('mra-build', 'x /c'))).text).toContain('Review 2.3')
  await clock.advance(10)
  expect(seen.ran).toEqual([])

  agents[0]!.status = 'completed'
  await $.command.run(typed('mra-build', 'x /c'))
  await clock.advance(10)
  expect(seen.ran).toEqual(['clear'])
})

test('a refused /clear proposes nothing and says so', async ($, on) => {
  const { seen, clock } = engine(on, { vetoed: true })
  await $.command.run(typed('mra-build', 'x /c'))
  await clock.advance(10)
  expect(seen.filled).toEqual([])
  expect(seen.toasts.join()).toContain('Not cleared')
})

test('without a prompt box the command to run is told', async ($, on) => {
  const { seen, clock } = engine(on, { noBox: true })
  await $.command.run(typed('mra-build', 'x /c'))
  await clock.advance(10)
  expect(seen.toasts.join()).toContain('Now run /mra-build x')
})
