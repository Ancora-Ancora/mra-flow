// Run by tests/test_mra_clear.py, which copies it next to the mod: `claude plugin test`.
import type { On } from 'claude-code'
import { expect, mock, test } from 'claude-code/testing'

const CORE = 'the command ran'

type Setup = { agents?: { status: string; description: string }[]; vetoed?: boolean; unstartable?: boolean }

function engine(on: On, { agents = [], vetoed, unstartable }: Setup = {}) {
  const seen = { ran: [] as string[], filled: [] as string[], toasts: [] as string[] }
  let session = 'before'
  const clock = mock.clock(on)
  on('agent.list', () => ({ value: agents }) as never)
  on('session.id', () => ({ value: session }))
  on('command.run', (_, e) => {
    seen.ran.push(`${e.command} ${e.args}`.trim())
    if (e.command === 'clear' && !vetoed) session = 'after'
    if (e.command !== 'clear' && unstartable) throw new Error('not startable')
    return { text: CORE }
  })
  on('prompt.fill', (_, e) => {
    seen.filled.push(e.text)
    return { isFilled: true, text: '', cursor: 0 } as never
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
  test(`"${args}" clears, then runs "${line}"`, async ($, on) => {
    const { seen, clock } = engine(on)
    const { text } = await $.command.run(typed('mra-verify', args))
    expect(text).toContain(line)
    await clock.advance(10)
    expect(seen.ran).toEqual(['clear', line.slice(1)])
    expect(seen.filled).toEqual([])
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
  expect(seen.ran).toEqual(['clear', 'mra-build x'])
})

test('a refused /clear runs nothing and says so', async ($, on) => {
  const { seen, clock } = engine(on, { vetoed: true })
  await $.command.run(typed('mra-build', 'x /c'))
  await clock.advance(10)
  expect(seen.ran).toEqual(['clear'])
  expect(seen.toasts.join()).toContain('Not cleared')
})

test('a command that does not start is left in the prompt box', async ($, on) => {
  const { seen, clock } = engine(on, { unstartable: true })
  await $.command.run(typed('mra-build', 'x /c'))
  await clock.advance(10)
  expect(seen.filled).toEqual(['/mra-build x'])
  expect(seen.toasts.join()).toContain('did not start')
})
