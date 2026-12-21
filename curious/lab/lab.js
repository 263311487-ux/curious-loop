"use strict"

// The two saved proposals and the CSV are checked against examples/pilot.* in CI.
const sampleData = {
  "csv": "group,first_text_s,close_s,corrections\nlive,1,52,2\ncomplete,6,38,0\nlive,2,47,1\ncomplete,7,40,1\nlive,1,60,3\ncomplete,5,49,1\nlive,2,53,2\ncomplete,6,41,0",
  "en": {
    "notes": "# Support desk pilot\nOperators said the live draft felt faster because text appeared right away.\nWith the live draft, an early answer was sometimes revised while the operator was copying it.\nA complete draft arrived all at once. Supervisors care about the time until the ticket is closed.\nThe team has yet to choose which mode to ship.",
    "proposals": [
      {
        "question": "Does the live draft's early feedback actually reduce mean time to close a ticket compared with the complete draft?",
        "line": 4,
        "quote": "Supervisors care about the time until the ticket is closed.",
        "test": {
          "metric": "close_s",
          "left": "live",
          "right": "complete",
          "relation": "lt"
        }
      },
      {
        "question": "Do tickets handled with live drafts have more corrections on average than those handled with complete drafts?",
        "line": 3,
        "quote": "With the live draft, an early answer was sometimes revised while the operator was copying it.",
        "test": {
          "metric": "corrections",
          "left": "live",
          "right": "complete",
          "relation": "gt"
        }
      }
    ]
  },
  "zh": {
    "notes": "# 客服试点\n客服觉得实时草稿更快，因为文字马上就出现了。\n使用实时草稿时，有时客服还在复制，草稿就已经被修改了。\n完整草稿一次显示所有文字。主管关心的是从接单到关单的时间。\n团队还没决定上线哪一种模式。",
    "proposals": [
      {
        "line": 4,
        "test": {
          "metric": "close_s",
          "left": "live",
          "right": "complete",
          "relation": "lt"
        },
        "question": "更早看到草稿，真的能更快关单吗？",
        "quote": "完整草稿一次显示所有文字。主管关心的是从接单到关单的时间。"
      },
      {
        "line": 3,
        "test": {
          "metric": "corrections",
          "left": "live",
          "right": "complete",
          "relation": "gt"
        },
        "question": "实时草稿组平均每张工单的修正次数更多吗？",
        "quote": "使用实时草稿时，有时客服还在复制，草稿就已经被修改了。"
      }
    ]
  }
}
const el = id => document.getElementById(id)
const translations = [...document.querySelectorAll("[data-zh]")].map(n => [n, n.textContent])
let lang = new URLSearchParams(location.search).get("lang") === "zh" ? "zh" : "en"
const t = (en, zh) => lang === "zh" ? zh : en
let example = "", parsed = null, stopped = false, tab = "sample", revision = 0
const checks = []
const copyLabel = () => t("Copy prompt", "复制提示词")
const errorText = e => lang === "zh" && e.zh ? e.zh : e.message
const relation = test => test.relation === "lt" ? "<" : ">"
const comparison = test => [test.left, relation(test), test.right].join(" ")
const origin = kind => ({
  sample: t("Saved example", "示例回放"), agent: t("Pasted reply", "粘贴的预测"),
  manual: t("Your prediction", "你的预测")
})[kind]

function node(tag, text, cls = "") {
  const n = document.createElement(tag)
  n.textContent = text
  n.className = cls
  return n
}

function dropdown(id, options, index = 0) {
  const select = el(id)
  select.replaceChildren(...options.map(([label, value]) => new Option(label, value)))
  select.selectedIndex = index
}

function setChoices() {
  const lines = el("notes").value.replace(/^\uFEFF/, "").split(/\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]/)
  const citations = []
  for (const [i, line] of lines.entries()) {
    // Prefer a short sentence from the note. Keep original line numbers.
    const found = line.match(/[^\p{C}\p{Z} ](?:[^\p{C}\p{Z}]| ){3,399}/u)
    if (found && [...found[0].trim()].length >= 4) citations.push([i + 1 + ". " + found[0], i + 1])
  }
  const labels = xs => xs.map(x => [x, x])
  dropdown("citation", citations, citations.length > 1 && citations[0][0].startsWith("1. #") ? 1 : 0)
  dropdown("left", labels(parsed.groups))
  dropdown("right", labels(parsed.groups), 1)
  dropdown("metric", labels(parsed.columns))
}

function prepare() {
  parsed = null
  el("prompt").textContent = ""
  el("schema").textContent = ""
  el("schema").classList.remove("error")
  for (const id of ["left", "right", "metric", "citation"]) el(id).replaceChildren()
  const notes = el("notes").value
  const csv = el("csv").value
  if (!notes.trim() || !csv.trim()) {
    el("schema").textContent = t("Enter notes and CSV to begin.", "填入笔记和 CSV 后即可开始。")
    return
  }
  try {
    if (notes.includes(csv.replace(/^\uFEFF/, "").trim())) {
      throw new Error(t("Remove the table from the notes before sharing.", "请先把表格从笔记里移除。"))
    }
    const schema = LabCore.parse(csv)
    const prompt = LabInquiry.prompt(notes, schema, checks, lang)
    parsed = schema
    el("prompt").textContent = prompt
    el("schema").textContent = [
      schema.rows + t(" rows", " 行"), schema.groups.length + t(" groups", " 组"),
      schema.columns.length + t(" metrics", " 个指标")
    ].join("　·　")
    setChoices()
  } catch (e) {
    parsed = null
    el("schema").classList.add("error")
    el("schema").textContent = errorText(e)
  }
}

function card({proposal, result, kind}, index) {
  const {question, line, quote, test} = proposal
  const pass = result.status === "measured"
  const item = node("article", "", "result")
  const badge = node("div", "", "row")
  const verdict = result.observed === "=" ? t("Tie · strict prediction failed", "打平，严格预测未成立")
    : pass ? t("Prediction held", "预测符合样本") : t("Prediction failed", "预测被推翻")
  badge.append(node("span", (index + 1) + " / " + origin(kind), "label"), node("strong", verdict, pass ? "" : "miss"))
  item.append(badge, node("h3", question),
    node("blockquote", t("Line " + line, "第 " + line + " 行") + " · “" + quote + "”"),
    node("p", t("Predicted mean", "预测均值") + " · " + test.metric + " · " + comparison(test), "meta"))
  const measure = node("div", "", "measure")
  for (const side of ["left", "right"]) {
    const value = result[side + "Mean"]
    const group = node("div", test[side] + " · n=" + result[side + "Count"])
    group.prepend(node("b", value, value.length > 7 ? "long" : ""))
    if (side === "right") measure.append(node("span", result.observed))
    measure.append(group)
  }
  item.append(measure)
  return item
}

function render() {
  const count = checks.length
  const exhausted = parsed && count >= parsed.columns.length * parsed.groups.length * (parsed.groups.length - 1) / 2
  const done = stopped || exhausted || count === 3
  el("round").textContent = done ? t("Checks complete", "本轮探索结束")
    : t("Prediction " + (count + 1) + " of 3", "第 " + (count + 1) + " 次预测 · 最多 3 次")
  el("mode").textContent = example ? t("Synthetic sample", "模拟数据") : t("Your inputs", "自定义材料")
  el("useOwn").hidden = !example
  el("useExample").hidden = !!example
  el("clear").hidden = !!example || (!el("notes").value && !el("csv").value && !el("reply").value)
  el("restart").hidden = !count && !stopped
  el("archive").hidden = !count
  el("next").hidden = !!done
  el("copy").textContent = copyLabel()
  el("inputHint").textContent = example
    ? t("Do faster drafts help agents close tickets sooner?", "草稿出现得更早，客服就能更快关单吗？")
    : t("Add notes and paste a CSV or choose a local file. Leave outcomes out of the notes.", "写下背景，再粘贴 CSV 或选择本地文件。请把测量结果留在表格里。")
  el("results").replaceChildren(...checks.map(card))
  if (done) {
    const reason = stopped ? t("The reply proposed no new test.", "回复没有提出新问题。")
      : exhausted ? t("All metric and group pairs have been checked.", "所有指标和组别组合都已核对。")
      : t("Three checks reached. Try fresh observations next.", "已验证三次。接下来请用新的观测数据复核。")
    el("results").append(node("p", reason))
    el("prompt").textContent = ""
    return
  }
  const saved = example && count < 2 && checks.every(row => row.kind === "sample")
  if (!saved && tab === "sample") tab = "ai"
  el("sampleTab").hidden = !saved
  for (const [name, id] of [["sample", "sample"], ["manual", "manual"], ["ai", "assistant"]]) {
    el(id).hidden = tab !== name
    el(name + "Tab").setAttribute("aria-pressed", String(tab === name))
  }
  if (saved) {
    const proposal = sampleData[example].proposals[count]
    el("sampleQuestion").textContent = proposal.question
    el("sampleGuess").textContent = count
      ? t("Prediction · Live drafts require more corrections.", "预测 · 实时草稿平均需要更多次修正。")
      : t("Prediction · Live drafts shorten the time to close.", "预测 · 实时草稿让平均关单时间更短。")
    el("replay").textContent = count ? t("Test the follow-up", "验证这次追问") : t("Test the saved prediction", "验证示例预测")
  }
  if (parsed) el("prompt").textContent = LabInquiry.prompt(el("notes").value, parsed, checks, lang)
}

function reset() {
  revision++
  el("fileError").textContent = ""
  checks.length = 0
  stopped = false
  el("reply").value = ""
  el("errors").textContent = ""
  el("preview").open = false
  el("relation").value = "lt"
  prepare()
  render()
}

function inputs(sample) {
  example = sample ? lang : ""
  tab = sample ? "sample" : "ai"
  el("sources").open = !sample || innerWidth > 900
  el("notes").value = sample ? sampleData[lang].notes : ""
  el("csv").value = sample ? sampleData.csv : ""
  el("data").open = !sample
  reset()
}

function manualReply() {
  const line = Number(el("citation").value)
  if (!line) throw new Error(t("Add a note with four printable characters.", "请补充至少四个可打印字符的笔记。"))
  const quote = el("citation").selectedOptions[0].textContent.slice(String(line).length + 2)
  const test = Object.fromEntries(["left", "right", "relation", "metric"].map(key => [key, el(key).value]))
  const question = t("Will the mean for " + test.metric + " satisfy " + comparison(test) + "?",
    test.left + " 的「" + test.metric + "」均值会" + (test.relation === "lt" ? "低于" : "高于") + test.right + " 吗？")
  return JSON.stringify({question, line, quote, test})
}

function validInputs() {
  if (parsed) return true
  el("errors").textContent = el("schema").textContent
  return false
}

function check(kind) {
  el("errors").textContent = ""
  if (!validInputs()) return
  try {
    if (kind !== "agent" && el("reply").value && !confirm(t("Discard the pending AI reply and use this prediction instead?", "放弃待验证的 AI 回复，改用这次预测吗？"))) return
    const raw = kind === "sample" ? JSON.stringify(sampleData[example].proposals[checks.length])
      : kind === "manual" ? manualReply() : el("reply").value
    const proposal = LabInquiry.parse(raw, el("notes").value, parsed, checks, lang)
    revision++
    if (!proposal) stopped = true
    else checks.push({proposal, result: LabCore.check(parsed, proposal.test), kind})
    el("reply").value = ""
    el("preview").open = false
    render()
    const focus = el("results").lastElementChild
    focus.tabIndex = -1
    focus.focus({preventScroll:true})
    focus.scrollIntoView({block:"center"})
  } catch (e) {
    el("errors").textContent = errorText(e)
    el("errors").scrollIntoView({block:"nearest"})
  }
}

function translate() {
  document.documentElement.lang = lang
  document.title = t("Curious Loop · Prediction lab", "Curious Loop · 预测实验台")
  el("home").href = (location.protocol === "file:" ? "https://263311487-ux.github.io/curious-loop/" : "./index.html") + t("", "?lang=zh")
  el("language").textContent = t("中文", "English")
  document.querySelector(".tabs").setAttribute("aria-label", t("Prediction method", "预测方式"))
  for (const [n, en] of translations) n.textContent = t(en, n.dataset.zh)
  for (const n of document.querySelectorAll("[data-hint]")) n.placeholder = t(n.dataset.hint, n.dataset.placeholder)
  el("errors").textContent = ""
}

el("language").onclick = () => {
  lang = t("zh", "en")
  translate()
  if (example && !checks.length && !el("reply").value && !stopped && tab === "sample") inputs(true)
  else {
    if (!parsed) prepare()
    render()
  }
}
for (const id of ["csv", "notes"]) {
  el(id).oninput = () => {
    if (example) el("data").open = true
    example = ""
    reset()
  }
}
el("reply").oninput = () => { if (!example && el("reply").value) el("clear").hidden = false }
el("useOwn").onclick = () => {
  if (el("reply").value && !confirm(t("Discard this reply and start fresh?", "清空现有回复并重新开始吗？"))) return
  inputs(false)
  el("notes").focus()
}
el("clear").onclick = () => {
  if (confirm(t("Clear the inputs, replies and results in this tab?", "清空当前页的输入、回复和验证结果吗？"))) inputs(false)
}
el("useExample").onclick = () => {
  if ((!el("notes").value && !el("csv").value && !el("reply").value) ||
    confirm(t("Replace these inputs and results with the sample?", "载入示例会替换当前输入和结果，继续吗？"))) inputs(true)
}
el("restart").onclick = () => { tab = example ? "sample" : "ai"; reset() }
for (const name of ["sample", "manual", "ai"]) {
  el(name + "Tab").onclick = () => { tab = name; el("errors").textContent = ""; render() }
}
el("fileBtn").onclick = () => el("file").click()
el("file").onchange = async () => {
  const file = el("file").files[0]
  if (!file) return
  el("file").value = ""
  const request = ++revision
  if (file.size > 1048576) {
    el("fileError").textContent = t("Choose a CSV up to 1 MiB. Previous data kept.", "请选择不超过 1 MiB 的 CSV。已保留原表。")
    return
  }
  try {
    const text = new TextDecoder("utf-8", {fatal:true}).decode(await file.arrayBuffer())
    if (request !== revision) return
    el("csv").value = text
    el("csv").dispatchEvent(new Event("input"))
  } catch {
    if (request === revision) el("fileError").textContent = t("Cannot read this UTF-8 file. Previous data kept.", "请检查文件和 UTF-8 编码。已保留原表。")
  }
}
el("check").onclick = () => check("agent")
el("replay").onclick = () => check("sample")
el("predict").onclick = () => check("manual")
el("copy").onclick = async () => {
  if (!validInputs()) return
  el("errors").textContent = ""
  const text = el("prompt").textContent
  try {
    await navigator.clipboard.writeText(text)
    if (el("prompt").textContent === text) el("copy").textContent = t("Copied ✓", "已复制 ✓")
  } catch {
    el("preview").open = true
    const range = document.createRange(), selection = getSelection()
    range.selectNodeContents(el("prompt"))
    selection.removeAllRanges()
    selection.addRange(range)
    el("copy").textContent = t("Copy the selection above", "请复制上方选中的内容")
    el("prompt").scrollIntoView({block:"nearest"})
  }
}
el("save").onclick = () => {
  const data = JSON.stringify({format:"curious-loop-lab/1", checks}, null, 2)
  const url = URL.createObjectURL(new Blob([data], {type:"application/json"}))
  const link = document.createElement("a")
  link.href = url
  link.download = "curious-loop-results.json"
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 5000)
}
translate()
inputs(true)
