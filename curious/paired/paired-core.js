// Browser counterpart of curious/paired.py. All input stays in this call.
globalThis.CuriousPaired = (() => {
  'use strict'

  function fail(message, zh, line) {
    const error = new Error(line ? 'Line ' + line + '. ' + message : message)
    error.zh = line ? '第 ' + line + ' 行。' + zh : zh
    throw error
  }

  // No legal field can include a newline. Honor doubled quotes and quoted commas.
  function fields(row, line) {
    const cells = []
    let start = 0
    while (true) {
      if (cells.length === 4) fail('Expected four fields.', '每行应有四个字段。', line)
      let end, value
      if (row[start] === '"') {
        end = start
        do {
          end = row.indexOf('"', end + 1)
          if (end < 0) fail('Close the quoted field on this line.', '请在本行闭合双引号。', line)
          end++
        } while (row[end] === '"')
        if (end < row.length && row[end] !== ',')
          fail('Expected a comma after the closing quote.', '闭合双引号后请使用逗号分隔。', line)
        value = row.slice(start + 1, end - 1).replace(/""/g, '"')
      } else {
        end = row.indexOf(',', start)
        if (end < 0) end = row.length
        value = row.slice(start, end)
      }
      if (value.length > 131072 && [...value].length > 131072)
        fail('CSV field exceeds 131072 characters.', 'CSV 字段超过 131072 个字符。', line)
      cells.push(value)
      if (end === row.length) break
      start = end + 1
    }
    if (cells.length !== 4) fail('Expected four fields.', '每行应有四个字段。', line)
    return cells
  }

  function label(value, line) {
    let first = 0, last = value.length
    while (value[first] === ' ') first++
    while (last > first && value[last - 1] === ' ') last--
    const name = value.slice(first, last)
    if (!/^[\p{L}\p{M}\p{N}\p{P}\p{S} ]{1,120}$/u.test(name))
      fail('Use 1–120 printable characters for task and group.', '任务名和组名须为 1 至 120 个可打印字符。', line)
    return name
  }

  // Use code point order like Python, including for supplementary characters.
  function compare(a, b) {
    const x = [...a], y = [...b]
    for (let i = 0; i < Math.min(x.length, y.length); i++) {
      const diff = x[i].codePointAt(0) - y[i].codePointAt(0)
      if (diff) return diff
    }
    return x.length - y.length
  }

  function counts({both, neither, gained, lost}) {
    return {total: both + neither + gained + lost, before: both + lost, after: both + gained,
            both, neither, gained, lost, net: gained - lost}
  }

  function checkSize(text) {
    if (typeof text !== 'string' || text.length > 1048576 || new TextEncoder().encode(text).length > 1048576)
      fail('Use a UTF-8 CSV up to 1 MiB.', '请使用不超过 1 MiB 的 UTF-8 CSV。')
  }

  function analyze(text) {
    checkSize(text)
    const empty = () => ({both: 0, neither: 0, gained: 0, lost: 0})
    const tasks = new Set(), groups = new Map(), totals = empty(), changes = []
    const lines = text.replace(/^\uFEFF/, '').split(/\r\n?|\n/)
    const header = lines.findIndex(row => row.length > 0)
    const names = ['task', 'group', 'before', 'after']
    if (header < 0 || fields(lines[header], header + 1).some((cell, i) => cell !== names[i]))
      fail('Expected task,group,before,after in that order.', '表头须依次为 task,group,before,after。')

    for (let i = header + 1; i < lines.length; i++) {
      if (!lines[i]) continue
      const line = i + 1
      const [id, name, a, b] = fields(lines[i], line)
      const task = label(id, line), group = label(name, line)
      if (tasks.has(task)) fail('Duplicate task. Use one row per task.', '任务重复。每个任务只能有一行。', line)
      if ((a !== '0' && a !== '1') || (b !== '0' && b !== '1'))
        fail('Use 0 or 1 for before and after.', 'before 和 after 两列只能填 0 或 1。', line)
      tasks.add(task)
      if (!groups.has(group)) groups.set(group, empty())
      if (tasks.size > 10000 || groups.size > 100)
        fail('Use at most 10,000 tasks and 100 groups.', '最多可使用 10000 个任务和 100 个组。', line)
      const before = Number(a), after = Number(b)
      const outcome = before ? (after ? 'both' : 'lost') : (after ? 'gained' : 'neither')
      totals[outcome]++
      groups.get(group)[outcome]++
      if (before !== after) changes.push({task, group, before, after})
    }
    if (!tasks.size) fail('Include at least one paired task.', '至少需要一行配对任务。')
    const byGroup = [...groups.keys()].sort(compare).map(group => ({group, ...counts(groups.get(group))}))
    return {...counts(totals), groups: byGroup, changes}
  }

  return Object.freeze({analyze, checkSize})
})()

if (typeof module !== 'undefined' && module.exports) module.exports = globalThis.CuriousPaired
