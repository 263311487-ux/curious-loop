// Compare literal Markdown examples with one explicitly supplied package.json.
// Keep this in sync with curious/docs_probe.py. Never run commands or follow paths.
const ScriptProbe = (() => {
  'use strict'

  const shells = new Set(['sh', 'shell', 'bash', 'zsh', 'console', 'shellsession', 'fish', 'powershell', 'pwsh'])
  const changeDir = /(?:^|&&|\|\||;)[ \t]*(?:\$[ \t]+)?(?:cd|chdir|pushd|popd|set-location|push-location|pop-location|sl)(?=[ \t;|&]|$)/i
  const routing = /^(?:-w.*|-g|--(?:if[-_]?present|ws|workspaces?|include-workspace-root|prefix|global|location)(?:=.*)?)$/i
  const space = /[\p{White_Space}\x1c-\x1f]/u

  function literal(code) {
    const trimmed = code.replace(/^[\p{White_Space}\x1c-\x1f]+/u, '')
    const match = trimmed.match(/^(?:\$[ \t]+)?npm[ \t]+run[ \t]+([A-Za-z0-9_][A-Za-z0-9_.:-]{0,79})(.*)$/)
    if (!match) return
    const [, name, rest] = match
    if (rest && !space.test(rest[0])) return
    let forwarded = false
    for (const [token] of rest.matchAll(/[^\p{White_Space}\x1c-\x1f]+/gu)) {
      if (token.startsWith('#')) break
      if (token === '--') forwarded = true
      else if (!/^[-+a-zA-Z0-9_=./:@,]+$/.test(token) || (!forwarded && routing.test(token))) return
    }
    return name
  }

  function examples(text) {
    const found = new Map()
    function record(code, line) {
      const name = literal(code)
      if (name && !found.has(name)) found.set(name, line)
    }

    const lines = text.split(/\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]/)
    let fence = '', shell = false, continuation = false, comment = false
    for (const [i, line] of lines.entries()) {
      const mark = line.match(/^ {0,3}(\x60{3,}|~{3,})(.*)$/)
      if (fence) {
        if (mark && mark[1].startsWith(fence) && /^[ \t]*$/.test(mark[2])) {
          fence = ''
        } else if (shell) {
          if (changeDir.test(line)) shell = false
          if (shell && !continuation) record(line, i + 1)
          continuation = /(?:\\|\||&&)[\p{White_Space}\x1c-\x1f]*$/u.test(line)
        }
        continue
      }
      if (comment) {
        comment = !line.includes('--\x3e')
        continue
      }
      const start = line.indexOf('\x3c!--')
      if (start !== -1) {
        comment = !line.includes('--\x3e', start + 4)
        continue
      }
      if (mark && !(mark[1][0] === '\x60' && mark[2].includes('\x60'))) {
        fence = mark[1]
        const language = mark[2].match(/[^\p{White_Space}\x1c-\x1f]+/u)
        shell = Boolean(language && shells.has(language[0].toLowerCase()))
        continuation = false
        continue
      }
      if (!line.includes('npm')) continue
      for (const span of line.matchAll(/(?<![\\\x60])(\x60+)(?!\x60)([^\x60]+)\1(?!\x60)/g)) {
        record(span[2], i + 1)
      }
    }
    return Array.from(found, ([name, line]) => ({name, line}))
  }

  function scriptNames(json, t, requireScripts) {
    let pkg
    try {
      pkg = JSON.parse(json)
    } catch {
      throw new Error(t('Use valid JSON in package.json.', '请检查 package.json 的 JSON 格式。'))
    }
    const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
    if (!object(pkg)) throw new Error(t('Expected a package.json object.', 'package.json 顶层应为一个对象。'))
    if (requireScripts && !Object.hasOwn(pkg, 'scripts')) {
      throw new Error(t('Include the scripts field and outer braces, for example {"scripts":{"lint":"eslint ."}}.',
        '请保留 scripts 字段和外层大括号，例如 {"scripts":{"lint":"eslint ."}}。'))
    }
    if (Object.hasOwn(pkg, 'scripts') && (!object(pkg.scripts) ||
        Object.values(pkg.scripts).some(value => typeof value !== 'string'))) {
      throw new Error(t('Use an object with string values for scripts.', 'scripts 应为对象，每个脚本的值都应为字符串。'))
    }

    // JSON.parse validates the syntax but overwrites duplicate keys and reorders
    // integer keys. Scan the validated tokens once to recover the source order.
    const stack = [], names = []
    let rootKey
    for (const [token, colon] of json.matchAll(/"[^"\\]*(?:\\.[^"\\]*)*"(\s*:)?|[{}\[\]]/g)) {
      if (token === '{' || token === '[') {
        if (stack.length >= 1000) throw new Error(t('JSON is nested too deeply.', 'JSON 嵌套层数过多。'))
        stack.push(token === '{' ? new Set() : null)
      } else if (token === '}' || token === ']') {
        stack.pop()
      } else if (colon) {
        const key = JSON.parse(token.slice(0, -1))
        const keys = stack.at(-1)
        if (keys.has(key)) throw new Error(t('Remove duplicate JSON keys.', '请删除重复的 JSON 字段。'))
        keys.add(key)
        if (stack.length === 1) rootKey = key
        if (stack.length === 2 && rootKey === 'scripts') names.push(key)
      }
    }
    return names
  }

  function inspect(text, manifest, lang = 'en', {requireScripts = false} = {}) {
    const t = (en, zh) => lang === 'zh' ? zh : en
    for (const input of [text, manifest]) {
      if (typeof input !== 'string' || input.length > 1048576 || /[\uD800-\uDFFF]/u.test(input) ||
          new TextEncoder().encode(input).length > 1048576) {
        throw new Error(t('Use UTF-8 text up to 1 MiB per file.', '请使用 UTF-8 文本，每个文件最多 1 MiB。'))
      }
    }
    const scripts = scriptNames(manifest.replace(/^\uFEFF/, ''), t, requireScripts)
    const declared = new Set(scripts)
    const rows = examples(text.replace(/^\uFEFF/, ''))
    if (rows.filter(row => !declared.has(row.name)).length > 128) {
      throw new Error(t('More than 128 missing names. Try a smaller excerpt.', '缺少的脚本名超过 128 个，请缩短文档后重试。'))
    }
    return {examples: rows, scripts}
  }

  return Object.freeze({inspect})
})()

if (typeof module !== 'undefined' && module.exports) module.exports = ScriptProbe
