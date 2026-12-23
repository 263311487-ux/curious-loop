// Node.js 20+  |  node examples/drive.mjs /absolute/path/to/curious-loop
import { spawnSync } from 'node:child_process'
import { isAbsolute } from 'node:path'
import { pathToFileURL } from 'node:url'

// The host supplies a trusted executable. Records travel as data on stdin.
function invoke(command, input, executable, limit) {
  if (typeof executable !== 'string' || !isAbsolute(executable)) {
    throw new TypeError('Supply the absolute path to the curious-loop executable')
  }
  const payload = JSON.stringify(input)
  if (!payload || Buffer.byteLength(payload, 'utf8') > limit) {
    throw new RangeError(`Supply a JSON request of at most ${limit / 1024} KiB`)
  }
  const result = spawnSync(executable, [command], {
    input: payload,
    encoding: 'utf8',
    shell: false,
    windowsHide: true,
    timeout: 10_000,
    maxBuffer: 256 * 1024,
  })
  if (result.error) throw result.error
  if (result.status !== 0) {
    throw new Error(`curious-loop ${command} failed (${result.signal ?? result.status})`)
  }
  return JSON.parse(result.stdout)
}

export function curiosityGap(input, executable) {
  const result = invoke('gap', input, executable, 1024 * 1024)
  if (result?.action === 'stop' && typeof result.reason === 'string') return result
  if (result?.action === 'propose' && typeof result.question === 'string'
      && typeof result.target === 'string' && Array.isArray(result.contrast)
      && result.conditions && typeof result.conditions === 'object'
      && !Array.isArray(result.conditions)) return result
  throw new Error('Unexpected curious-loop gap response')
}

// Replay a complete project history. Report each turn number at most once.
export function curiosityTrail(input, executable) {
  const result = invoke('trail', input, executable, 2 * 1024 * 1024)
  if (Array.isArray(input?.turns) && result?.at === input.turns.length
      && Array.isArray(result.map) && Array.isArray(result.dismissed)
      && ['ask', 'follow', 'quiet', 'review', 'dismissed'].includes(result.action)) return result
  throw new Error('Unexpected curious-loop trail response')
}

export function curiosityWatch(input, executable) {
  const result = invoke('watch', input, executable, 1024 * 1024)
  if (Number.isInteger(result?.seen) && Array.isArray(result.updates)
      && typeof result.status === 'string') return result
  throw new Error('Unexpected curious-loop watch response')
}

// A review and a new question can share the same position. Deduplicate by (action, at).
export function curiosityGoals(input, executable) {
  const result = invoke('goals', input, executable, 1024 * 1024)
  if (Number.isInteger(result?.seen) && result.seen >= 0 && result.seen <= 512
      && ['learning', 'waiting', 'quiet', 'complete'].includes(result.status)
      && Array.isArray(result.updates) && result.updates.every(update =>
        Number.isInteger(update?.at) && update.at > 0 && update.at <= result.seen
        && typeof update.source === 'string' && typeof update.target === 'string'
        && ((update.action === 'ask' && typeof update.question === 'string')
          || (update.action === 'review' && ['supported', 'rejected', 'inconclusive'].includes(update.verdict))))
  ) return result
  throw new Error('Unexpected curious-loop goals response')
}

export function curiosityNotice(input, executable) {
  const result = invoke('notice', input, executable, 2 * 1024 * 1024)
  if (result?.action === 'stop' && typeof result.reason === 'string') return result
  if (typeof result?.question === 'string') {
    if (result.action === 'ask' && !('holdout' in input)) return result
    if (result.action === 'review' && 'holdout' in input &&
        ['repeated', 'not_repeated', 'distinguished', 'insufficient'].includes(result.verdict)) return result
  }
  throw new Error('Unexpected curious-loop notice response')
}

export function curiosityNext(input, executable) {
  const decision = invoke('drive', input, executable, 256 * 1024)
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
