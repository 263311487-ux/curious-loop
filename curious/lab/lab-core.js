// Browser counterpart of curious/holdout.py. Only the schema leaves parse().
const LabCore = (() => {
  "use strict"
  const tables = new WeakMap()
  const scale = 10n ** 18n

  function fail(code, message, zh, line) {
    const error = new Error(line ? "Line " + line + ". " + message : message)
    error.code = code
    error.zh = line ? "第 " + line + " 行。" + zh : zh
    if (line) error.line = line
    throw error
  }

  // Neither a label nor a decimal can contain a newline, even in a quoted field.
  function fields(row, line) {
    const cells = []
    let i = 0
    while (true) {
      if (cells.length === 17) fail("columns", "Use at most 16 numeric columns.", "最多使用 16 个数值列。", line)
      let value
      const start = i
      if (row[i] === '"') {
        do {
          i = row.indexOf('"', i + 1)
          if (i < 0) fail("csv", "Close the quoted field on this line.", "请在本行闭合字段的双引号。", line)
          i++
        } while (row[i] === '"')
        if (i < row.length && row[i] !== ',')
          fail("csv", "Expected a comma after the closing quote.", "闭合双引号后请使用逗号分隔。", line)
        value = row.slice(start + 1, i - 1).replace(/""/g, '"')
      } else {
        i = row.indexOf(',', start)
        if (i < 0) i = row.length
        value = row.slice(start, i)
      }
      if (value.length > 131072 && [...value].length > 131072)
        fail("csv", "CSV field exceeds 131072 characters.", "CSV 字段超过 131072 个字符。", line)
      let a = 0, b = value.length
      while (value[a] === ' ') a++
      while (b > a && value[b - 1] === ' ') b--
      cells.push(value.slice(a, b))
      if (i === row.length) return cells
      i++
    }
  }

  const validLabel = name => /^[\p{L}\p{M}\p{N}\p{P}\p{S} ]{1,80}$/u.test(name)

  // All accepted decimals are integer multiples of 10^-18.
  function decimal(value, line) {
    const m = value.length <= 37 && /^([+-]?)(\d+(?:\.\d*)?|\.\d+)(?:[eE]([+-]?\d{1,3}))?$/.exec(value)
    if (!m) fail("number", "Use a finite decimal in every numeric cell.", "每个数值单元格都应填写有限十进制数。", line)
    const exponent = Number(m[3] || 0)
    const [whole, fraction = ""] = m[2].split(".")
    const digits = whole + fraction
    const power = 18 + exponent - fraction.length
    if (digits.length > 30 || Math.abs(exponent) > 18 || power < 0)
      fail("precision", "Use up to 30 digits, 18 decimal places and exponents from −18 to 18.",
           "最多 30 位数字、18 位小数，指数范围为 −18 至 18。", line)
    return BigInt(m[1] + digits) * 10n ** BigInt(power)
  }

  // Python sorts by Unicode code point. Default JS sort compares UTF-16 units.
  function compare(a, b) {
    const x = [...a], y = [...b]
    for (let i = 0; i < Math.min(x.length, y.length); i++) {
      const diff = x[i].codePointAt(0) - y[i].codePointAt(0)
      if (diff) return diff
    }
    return x.length - y.length
  }

  function parse(text) {
    if (typeof text !== "string" || text.length > 1048576 || new TextEncoder().encode(text).length > 1048576)
      fail("size", "Use a UTF-8 CSV up to 1 MiB.", "请使用不超过 1 MiB 的 UTF-8 CSV。")
    const data = new Map()
    let columns, groupIndex, rows = 0
    const lines = text.replace(/^\uFEFF/, "").split(/\r\n?|\n/)
    for (let i = 0; i < lines.length; i++) {
      if (!lines[i]) continue
      const line = i + 1
      const values = fields(lines[i], line)
      if (!columns) {
        groupIndex = values.indexOf("group")
        if (groupIndex < 0 || values.length < 2)
          fail("header", "Add a group column and at least one numeric column.", "需要 group 列和至少一个数值列。", line)
        if (new Set(values).size !== values.length || !values.every(validLabel))
          fail("labels", "Use unique column names with 1–80 printable characters.", "列名不能重复，须为 1 至 80 个可打印字符。", line)
        columns = values.filter(name => name !== "group")
        continue
      }
      if (++rows > 10000) fail("rows", "Use at most 10000 data rows.", "最多使用 10000 行数据。", line)
      if (values.length !== columns.length + 1)
        fail("width", "Match the number of fields in the header.", "字段数应与表头一致。", line)
      const group = values.splice(groupIndex, 1)[0]
      if (!validLabel(group)) fail("group", "Group names need 1–80 printable characters.", "组名须为 1 至 80 个可打印字符。", line)
      if (!data.has(group)) data.set(group, {count: 0, sums: columns.map(() => 0n)})
      if (data.size > 64) fail("groups", "Use at most 64 groups.", "最多使用 64 个组。", line)
      const entry = data.get(group)
      entry.count++
      values.forEach((value, j) => { entry.sums[j] += decimal(value, line) })
    }
    if (!columns) fail("header", "Paste a CSV with a group column and numeric data.", "请粘贴包含 group 列和数值数据的 CSV。")
    if (data.size < 2) fail("groups", "Use at least two groups.", "至少需要两个组。")
    if ([...data.values()].some(entry => entry.count < 2))
      fail("observations", "Include at least two rows in each group.", "每组至少需要两行数据。")
    const schema = Object.freeze({columns: Object.freeze(columns), groups: Object.freeze([...data.keys()].sort(compare)), rows})
    tables.set(schema, data)
    return schema
  }

  // Compare two already validated CSVs. Keep complete rows together, including
  // repeats, so equal group means or equal column totals cannot hide differences.
  function sameSample(aCsv, bCsv) {
    function records(csv) {
      const lines = csv.replace(/^\uFEFF/, "").split(/\r\n?|\n/).filter(Boolean)
      const header = fields(lines.shift(), 1)
      const group = header.indexOf("group")
      const columns = header.filter(name => name !== "group").sort()
      const order = columns.map(name => header.indexOf(name))
      const rows = lines.map((line, i) => {
        const values = fields(line, i + 2)
        const numbers = order.map(j => decimal(values[j], i + 2).toString())
        return JSON.stringify([values[group], ...numbers])
      })
      return {columns, rows: rows.sort()}
    }
    const a = records(aCsv), b = records(bCsv)
    const equal = (x, y) => x.length === y.length && x.every((entry, i) => entry === y[i])
    return equal(a.columns, b.columns) && equal(a.rows, b.rows)
  }

  function mean(sum, count) {
    const n = sum < 0n ? -sum : sum
    const d = scale * BigInt(count)
    let result = (sum < 0n ? "-" : "") + (n / d)
    let remainder = n % d
    for (let i = 0; remainder && i < 32; i++) {
      remainder *= 10n
      result += (i === 0 ? "." : "") + (remainder / d)
      remainder %= d
    }
    if (!remainder) return result
    // Non-terminating means use a reduced fraction just like the CLI.
    let a = n, b = d
    while (b) [a, b] = [b, a % b]
    return (sum / a) + "/" + (d / a)
  }

  function check(schema, test) {
    const data = tables.get(schema)
    if (!data) fail("table", "Parse the table before testing.", "请先解析表格。")
    const keys = ["metric", "left", "right", "relation"]
    if (!test || typeof test !== "object" || Array.isArray(test) || Object.keys(test).length !== 4 ||
        keys.some(key => !Object.prototype.hasOwnProperty.call(test, key) || typeof test[key] !== "string"))
      fail("test", "Supply exactly metric, left, right and relation as strings.", "只需填写 metric、left、right、relation 四个字符串。")
    const {metric, left, right, relation} = test
    if (left === right) fail("distinct", "Choose two different groups.", "请选择两个不同的组。")
    if (!["lt", "gt"].includes(relation)) fail("relation", "Choose lt or gt.", "请选择 lt 或 gt。")
    const j = schema.columns.indexOf(metric)
    if (j < 0) fail("metric", "Choose a numeric column in the table.", "请选择表里的一个数值列。")
    const a = data.get(left), b = data.get(right)
    if (!a || !b) fail("pair", "Choose two groups present in the table.", "请选择表里已有的两个组。")
    const delta = a.sums[j] * BigInt(b.count) - b.sums[j] * BigInt(a.count)
    const observed = delta > 0n ? ">" : delta < 0n ? "<" : "="
    return {
      status: observed === (relation === "gt" ? ">" : "<") ? "measured" : "counterexample",
      leftMean: mean(a.sums[j], a.count), rightMean: mean(b.sums[j], b.count),
      leftCount: a.count, rightCount: b.count, observed
    }
  }

  return Object.freeze({parse, check, sameSample})
})()

if (typeof module !== "undefined" && module.exports) module.exports = LabCore
