// Node.js 20+  |  node examples/drive.mjs /absolute/path/to/curious-loop
import { spawnSync } from 'node:child_process'
import { isAbsolute } from 'node:path'
import { pathToFileURL } from 'node:url'

// The host supplies a trusted executable. Only observations and offers go on stdin.
export function curiosityNext(input, executable) {
  if (typeof executable !== 'string' || !isAbsolute(executable)) {
    throw new TypeError('Supply the absolute path to the curious-loop executable')
  }
  const payload = JSON.stringify(input)
  if (!payload || Buffer.byteLength(payload, 'utf8') > 256 * 1024) {
    throw new RangeError('Supply a JSON request of at most 256 KiB')
  }
  const result = spawnSync(executable, ['drive'], {
    input: payload,
    encoding: 'utf8',
    shell: false,
    windowsHide: true,
    timeout: 10_000,
    maxBuffer: 256 * 1024,
  })
  if (result.error) throw result.error
  if (result.status !== 0) {
    throw new Error(`curious-loop drive failed (${result.signal ?? result.status})`)
  }
  const decision = JSON.parse(result.stdout)
  if (decision?.action === 'stop' && typeof decision.reason === 'string') return decision
  if (decision?.action !== 'check' || !Number.isInteger(decision.index)
      || decision.index < 0 || decision.index >= input.candidates.length) {
    throw new Error('Unexpected curious-loop drive response')
  }
  // The host decides whether it may run this check.
  return decision
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const input = {
    observations: [true, true, false, false].map(value => ({
      topic: 'fast', context: { cache: value, batch: value }, outcome: value,
    })),
    candidates: [
      { topic: 'fast', context: { cache: true, batch: true }, cost: 0.04 },
      { topic: 'fast', context: { cache: true, batch: false }, cost: 0.04 },
    ],
    budget: 0.08,
  }
  try {
    console.log(JSON.stringify(curiosityNext(input, process.argv[2]), null, 2))
  } catch (error) {
    console.error(error.message)
    process.exitCode = 1
  }
}
