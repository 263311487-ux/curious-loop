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

// Check raw keys before JSON.stringify can silently omit an undefined field.
const record = value => value !== null && typeof value === 'object'
  && [null, Object.prototype].includes(Object.getPrototypeOf(value))
const exact = (value, ...keys) => record(value) && Reflect.ownKeys(value).length === keys.length
  && keys.every(key => Object.hasOwn(value, key))

function resumeInput(input) {
  const event = row => exact(row, 'id', 'facts') && typeof row.id === 'string' && record(row.facts)
    && Object.values(row.facts).every(flag => typeof flag === 'boolean')
  const turn = row => (exact(row, 'dismiss') && typeof row.dismiss === 'string')
    || (exact(row, 'events') && Array.isArray(row.events) && row.events.every(event))
  return exact(input, 'turns') && Array.isArray(input.turns) && input.turns.every(turn)
}

// Replay the full history. Report final-turn updates only once per (action, at, target).
export function curiosityResume(input, executable) {
  if (!resumeInput(input)) throw new TypeError('Supply only turns of events or explicit dismissals')
  const result = invoke('resume', input, executable, 2 * 1024 * 1024)
  const valid = update => {
    if (!Number.isInteger(update?.at) || update.at < 1 || update.at > result.seen
        || typeof update.target !== 'string') return false
    if (update.action === 'dismissed') return true
    if (typeof update.source !== 'string') return false
    if (update.action === 'ask') return typeof update.question === 'string'
    return update.action === 'review' && ['supported', 'rejected', 'inconclusive'].includes(update.verdict)
  }
  if (Number.isInteger(result?.seen) && result.seen >= 0 && result.seen <= 2048
      && ['learning', 'waiting', 'quiet', 'complete'].includes(result.status)
      && Array.isArray(result.updates) && result.updates.every(valid)
      && (result.pending === null || (result.pending?.action === 'ask' && valid(result.pending)))
      && Array.isArray(result.dismissed) && result.dismissed.every(name => typeof name === 'string')
  ) return result
  throw new Error('Unexpected curious-loop resume response')
}

function discoverInput(input) {
  // JSON.stringify would turn a NaN into null, creating a hidden result by accident.
  const flags = (values, partial) => record(values) && Reflect.ownKeys(values).every(key =>
    typeof key === 'string' && (typeof values[key] === 'boolean' || (partial && values[key] === null)))
  const row = item => exact(item, 'id', 'conditions', 'results') && typeof item.id === 'string'
    && flags(item.conditions, false) && flags(item.results, true)
  const answer = item => exact(item, 'id', 'target', 'value') && typeof item.id === 'string'
    && typeof item.target === 'string' && typeof item.value === 'boolean'
  return record(input) && Reflect.ownKeys(input).every(key => ['records', 'budget', 'answers'].includes(key))
    && Array.isArray(input.records) && input.records.every(row)
    && (!Object.hasOwn(input, 'budget') || (Number.isInteger(input.budget) && input.budget >= 0 && input.budget <= 8))
    && (!Object.hasOwn(input, 'answers') || (Array.isArray(input.answers) && input.answers.every(answer)))
}

// Preserve the original records and budget. Append only outcomes the host verified.
export function curiosityDiscover(input, executable) {
  if (!discoverInput(input)) throw new TypeError('Supply records and optional budget and answers')
  const result = invoke('discover', input, executable, 2 * 1024 * 1024)
  const remaining = (input.budget ?? 1) - (input.answers?.length ?? 0)
  if (Array.isArray(result?.trace) && result.remaining === remaining && remaining >= 0) {
    if (result.action === 'stop' && typeof result.reason === 'string') return result
    if (result.action === 'ask' && remaining > 0 && typeof result.question === 'string'
        && typeof result.id === 'string' && typeof result.target === 'string'
        && Number.isFinite(result.p_true) && result.p_true >= 0 && result.p_true <= 1
        && Number.isFinite(result.gain) && result.gain > 0
        && input.records.some(row => row.id === result.id && row.results[result.target] === null)
        && !input.answers?.some(a => a.id === result.id && a.target === result.target)) return result
  }
  throw new Error('Unexpected curious-loop discover response')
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
