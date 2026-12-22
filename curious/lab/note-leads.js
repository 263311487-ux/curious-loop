// A cue chooses a passage to question. It cannot establish the claim in it.
globalThis.NoteLeads = (() => {
  'use strict'

  const contrast = /\b(?:but|however|although|despite)\b|,\s*yet\b|(?<!不)但(?!凡)|然而|却|反而|尽管|不过/i
  const causal = /\b(?:because|due to|therefore|causes?|caused|led to|results? in)\b|因为|所以|导致|因此|归因于|得益于/i
  const absolute = /\b(?:always|never|guaranteed|without exception)\b|总是|从不(?!同)|绝不|一定会|必然|无一例外|永远/i
  const open = /\b(?:TODO|FIXME|unverified|untested|open question|not yet tested)\b|待验证|尚未实测|未复测|待核实|还没验证|未解决/i
  const change = /\b(?:rose|fell|dropped|grew|increased|decreased|reduced|improved|faster|slower|more|less|fewer)\b|上升|下降|降到|降至|升至|减少|增加|缩短|提高|提升|翻倍|增长|降低|变快|变慢|→|->/i
  const endpoints = /(?:\b(?:went|moved|changed) from|(?:延迟|等待|耗时|时长|速度|数量|价格)从)\s*\d.{0,20}?(?:\bto\b|到|至)\s*\d/i
  const priority = ['contrast', 'causal', 'absolute', 'open', 'question', 'change']

  function kindOf(text, task) {
    if (contrast.test(text)) return 'contrast'
    if (causal.test(text)) return 'causal'
    if (absolute.test(text)) return 'absolute'
    if (task || open.test(text)) return 'open'
    if (/[?？]["”’)]?$/.test(text)) return 'question'
    if (/\d/.test(text) && (change.test(text) || endpoints.test(text))) return 'change'
  }

  function find(notes) {
    if (typeof notes !== 'string') return []
    const lines = notes.replace(/^\uFEFF/, '').split(/\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]/)
    const found = [], seen = new Set()
    let fence = ''
    for (const [i, raw] of lines.entries()) {
      const mark = raw.match(/^\s*(\x60{3,}|~{3,})/)
      if (fence) {
        if (mark && mark[1].startsWith(fence) && !raw.slice(mark[0].length).trim()) fence = ''
        continue
      }
      if (mark) { fence = mark[1]; continue }
      if (/^(?: {4}|\t|\s*#{1,6}\s)/.test(raw) || /^\s*(?:=+|-+)\s*$/.test(lines[i + 1] || '')) continue
      const body = raw.trim().replace(/^(?:[-*+]|\d+[.)])\s+/, '')
      if (/^\[[xX]\]/.test(body)) continue
      const task = /^\[ \]\s+/.test(body)
      const content = body.replace(/^\[ \]\s+/, '')
      // Preserve original offsets even when an inline code span contains punctuation.
      const hints = content.replace(/\x60[^\x60]*\x60/g, s => ' '.repeat(s.length))
      let start = 0
      for (const boundary of hints.matchAll(/(?<=[。！？]["”’」』）)]?)(?!["”’」』）)])|(?<=[.!?]["”’)]?)\s+|$/g)) {
        const quote = content.slice(start, boundary.index).trim()
        const hint = hints.slice(start, boundary.index).trim()
        const first = start === 0
        start = boundary.index + boundary[0].length
        if (!/^[\p{L}\p{M}\p{N}\p{P}\p{S} ]{4,400}$/u.test(quote)) continue
        // Do not offer to share a URL or an inline code fragment automatically.
        if (!/\p{L}/u.test(hint) || /https?:\/\/|www\.|\x60/i.test(quote)) continue
        const kind = kindOf(hint, task && first)
        if (!kind || seen.has(quote)) continue
        seen.add(quote)
        found.push({line: i + 1, quote, kind})
      }
    }
    return found.sort((a, b) => priority.indexOf(a.kind) - priority.indexOf(b.kind))
  }

  return Object.freeze({find})
})()

if (typeof module !== 'undefined' && module.exports) module.exports = globalThis.NoteLeads
