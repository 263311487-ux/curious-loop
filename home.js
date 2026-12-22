// Saved agent replies to individual synthetic passages. No measurements were run.
const examples = {
  "en": {
    "notes": "The preview now opens in 1 second instead of 4, but saving still takes 9 seconds.\nSupport tickets fell 30% after the help link was moved, but fewer people opened the help page.\nNo-shows fell from 12% to 8% because we sent reminders earlier.",
    "proposals": [
      {
        "question": "Does the faster preview leave work running in the background that delays an immediate save?",
        "line": 1,
        "quote": "The preview now opens in 1 second instead of 4, but saving still takes 9 seconds.",
        "prediction": "Waiting 3 seconds after the preview opens will shorten the time from clicking Save to completion by about 3 seconds.",
        "falsifier": "Saving still takes about 9 seconds after the 3-second wait.",
        "next": "Use identical copies of the same photo and the same settings. Save one immediately when the preview opens and the other 3 seconds later. Time each save from click to completion."
      },
      {
        "question": "Did moving the help link leave more users with unresolved problems even as ticket volume fell?",
        "line": 2,
        "quote": "Support tickets fell 30% after the help link was moved, but fewer people opened the help page.",
        "prediction": "Users shown the new link position will report more unresolved problems per 100 task attempts than users shown the original position.",
        "falsifier": "Users shown the new position report an equal or lower rate of unresolved problems at the same follow-up time.",
        "next": "Randomly show a small sample of users either link position, keeping everything else fixed. Ask both groups the same follow-up question, including users who never opened help."
      },
      {
        "question": "Did earlier reminders fill more appointment slots, or did they mainly turn no-shows into cancellations?",
        "line": 3,
        "quote": "No-shows fell from 12% to 8% because we sent reminders earlier.",
        "prediction": "Earlier reminders will increase advance cancellations but leave the share of originally booked slots that someone attends about the same.",
        "falsifier": "A consistently higher share of originally booked slots is used in the earlier-reminder group, counting replacement attendees.",
        "next": "Randomly assign comparable bookings to the old or earlier reminder time. Keep the message and channel identical. Track no-shows, cancellations and attendance for every original slot, including refills."
      }
    ]
  },
  "zh": {
    "notes": "预览首帧从 4 秒降到 1 秒，但用户仍然要等 9 秒才能保存。\n移动帮助入口后，客服工单减少了 30%，但打开帮助页的人也更少了。\n因为提前发送提醒，预约的爽约率从 12% 降到了 8%。",
    "proposals": [
      {
        "question": "首帧提前出现，会不会让更多用户误以为已经可以保存，反而增加无效点击？",
        "line": 1,
        "quote": "预览首帧从 4 秒降到 1 秒，但用户仍然要等 9 秒才能保存。",
        "prediction": "首帧在第 1 秒出现时，第 9 秒前尝试点击保存的用户占比高于首帧在第 4 秒出现时。",
        "falsifier": "首帧在第 1 秒出现时，第 9 秒前尝试点击保存的用户占比与第 4 秒出现时相同或更低。",
        "next": "用同一份可点击原型，随机让两组用户完成相同的保存任务。只改变首帧出现时间，分别为第 1 秒和第 4 秒，两组都在第 9 秒开放保存，记录此前点击保存区域的用户占比。"
      },
      {
        "question": "工单减少的背后，会不会有更多人遇到问题却找不到帮助入口，只好放弃求助？",
        "line": 2,
        "quote": "客服工单减少了 30%，但打开帮助页的人也更少了。",
        "prediction": "使用新入口位置的用户中，24 小时后问题仍未解决且没有提交工单的人占比更高。",
        "falsifier": "新位置组中，24 小时后问题仍未解决且没有提交工单的人占比与原位置组持平或更低。",
        "next": "从进入同一操作流程的用户中随机抽取两组，只改变帮助入口的位置。24 小时后向两组发送相同的简短问卷，询问是否遇到问题及是否解决，再核对工单记录，比较两组中问题未解决且未提交工单的人占比。"
      },
      {
        "question": "爽约率下降，是因为更多人按时到场，还是因为更多人提前取消或改期？",
        "line": 3,
        "quote": "预约的爽约率从 12% 降到了 8%",
        "prediction": "与提前两小时提醒相比，提前一天提醒会降低爽约率，但按原预约总数计算的原时段到场率不会提高。",
        "falsifier": "提前一天提醒组的原时段到场率高于提前两小时提醒组，且差值的 95% 置信区间下限大于零。",
        "next": "把同一批预约随机分成两组，仅改变提醒时间，一组提前一天发，另一组提前两小时发。保留取消和改期的记录，按各组原预约总数计算到场、取消、改期和爽约的比例。"
      }
    ]
  }
}

;(() => {
  'use strict'
  const $ = id => document.getElementById(id)
  const translations = [...document.querySelectorAll('[data-zh]')].map(el => [el, el.textContent])
  const paths = [...document.querySelectorAll('a[href$=".html"]')].map(a => [a, a.getAttribute('href')])
  const root = location.protocol === 'file:' ? 'https://263311487-ux.github.io/curious-loop/' : ''
  const query = new URLSearchParams(location.search)
  const cases = ['preview', 'support', 'reminders']
  let lang = query.get('lang') === 'zh' ? 'zh' : 'en'
  const t = (en, zh) => lang === 'zh' ? zh : en
  const text = (id, value) => { $(id).textContent = value }
  let custom = false, scanned = false, index = Math.max(0, cases.indexOf(query.get('sample'))), leads = [], revision = 0
  const notes = () => custom ? $('notes').value : examples[lang].notes
  const lineLabel = n => t('Line ' + n, '第 ' + n + ' 行')

  function ideas() {
    return {
      selected: [t('Your selection', '手动选取'), t('What would change your mind about this passage?', '什么证据会改变你对这句话的判断？'),
        t('Ask your AI to name one prediction and a counterexample. Check the quote before testing.', '请 AI 提出一个预测和反例。先核对引文，再决定怎么验证。')],
      contrast: [t('Contrast', '转折'), t('Do both sides of this contrast describe the same outcome?', '转折前后，说的是同一个结果吗？'),
        t('Track both observations on the same cases. Does one change while the other stays put?', '对同一批对象同时记录前后两个现象。一个变了，另一个是否原地不动？')],
      causal: [t('Possible cause', '因果解释'), t('What else changed at the same time?', '同一时间，还有什么也变了？'),
        t('Compare similar cases with and without the proposed cause. Would the outcome change either way?', '找两组条件相近的对象，只让其中一组出现这个因素。另一组的结果也会变吗？')],
      absolute: [t('Absolute claim', '绝对判断'), t('Which single exception would break this claim?', '哪一个例外就足以推翻这句话？'),
        t('Try one edge case alongside an ordinary case. Keep the success criterion the same.', '选一个边界情况和一个常见情况，用相同的标准判断。')],
      open: [t('Unfinished check', '待核实'), t('What observation would let you close this item?', '看到什么结果，才能把这件事打勾？'),
        t('Name the expected result first. Try a case known to fail to make sure the check can catch it.', '先写下预期，再用一个已知会失败的例子检验这套方法能否发现问题。')],
      question: [t('Open question', '开放问题'), t('Which two answers would lead you to different decisions?', '哪两种答案会让你做出不同的决定？'),
        t('Write down one observable difference between those answers. Check that first.', '写下两种答案会带来的一个可观察差别，优先检查它。')],
      change: [t('Reported change', '数值变化'), t('Did the same cases change, or did the mix of cases change?', '同一批对象真的变了，还是两次选的样本不同？'),
        t('Use the same units and time window. Compare only cases present in both groups.', '统一单位和观察时长，只保留两轮都出现的对象，重新比较。')]
    }
  }

  function translate() {
    document.documentElement.lang = lang
    document.title = t('Curious Loop · Give your AI a mind that wonders.', 'Curious Loop · 让你的 AI 拥有自己的好奇心。')
    for (const [el, en] of translations) el.textContent = t(en, el.dataset.zh)
    for (const [el, path] of paths) el.href = root + path + t('', '?lang=zh')
    $('guide').href = 'https://github.com/263311487-ux/curious-loop/' + t('#quick-start','blob/main/README.zh-CN.md#快速开始')
    $('feedback').href = 'https://github.com/263311487-ux/curious-loop/issues/new?template=' + t('feedback.yml', 'feedback-zh.yml')
    text('language', t('中文', 'English'))
    text('sheetTitle', custom ? t('Your note', '你的笔记') : t('Three sample notes', '三条模拟笔记'))
    text('mode', custom ? t('Show sample', '看示例') : t('Use my note', '粘贴我的笔记'))
    text('leadLabel', custom ? t('Local rule', '本地规则') : t('Saved AI question', 'AI 追问回放'))
    $('notes').placeholder = t('Paste a note with a change, assumption or open question.', '粘贴一段含变化、假设或未解问题的笔记。')
    $('reply').placeholder = t('Paste one JSON object or {}', '粘贴一个 JSON 对象或 {}')
    $('prev').ariaLabel = t('Previous lead', '上一条线索')
    $('next').ariaLabel = t('Next lead', '下一条线索')
    document.querySelector('.routes').ariaLabel = t('More ways to explore', '更多探索方式')
  }

  function resetReply() {
    revision++
    $('reply').value = ''
    $('prompt').value = ''
    text('disclosure', '')
    clearOutcome()
    for (const id of ['replyError','status','proposalQuestion','quote','prediction','falsifier','control','copied']) text(id,'')
  }

  function close() {
    $('agent').hidden = true
    $('ask').setAttribute('aria-expanded', 'false')
  }

  function showLead() {
    const choice = leads[index]
    // Only fixed samples have public URLs. Never encode user input or the current URL.
    $('permalink').hidden = custom || !choice
    if (custom || !choice) $('permalink').removeAttribute('href')
    else $('permalink').href = 'https://263311487-ux.github.io/curious-loop/?sample=' + cases[index] + t('', '&lang=zh')
    $('sample').querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-pressed', String(i === index)))
    $('pager').hidden = leads.length < 2
    $('prev').disabled = index === 0
    $('next').disabled = index + 1 >= leads.length
    text('count', choice ? (index + 1) + ' / ' + leads.length : '')
    $('nextActions').hidden = !choice
    $('replay').hidden = $('fill').hidden = custom
    $('excerpt').hidden = !custom || !choice
    text('excerpt', custom && choice ? choice.quote : '')
    if (!choice) {
      text('leadLabel', t('Local rule', '本地规则'))
      text('source', '')
      text('question', scanned ? t('No clear lead yet.', '暂时没有明显线索。') : t('Which claim needs a second look?', '哪句话值得再看一眼？'))
      text('test', scanned
        ? t('The rules can miss subtle clues. Highlight 4–400 characters on one line, then choose “Use selection”.',
            '规则可能错过隐含线索。你也可以在同一行选中 4 至 400 个字，再点「用选中内容」。')
        : t('Try “Signups rose 20%, but paid orders stayed flat.” Look for one assumption at a time.',
            '试试“注册数涨了 20%，但付费订单没变。”一次只看一个假设。'))
      return
    }
    const [kind, question, test] = ideas()[choice.kind]
    if (custom) text('leadLabel', choice.kind === 'selected' ? t('Your choice', '自主选句') : t('Local rule', '本地规则'))
    text('source', lineLabel(choice.line) + '  /  ' + kind)
    const example = custom ? null : examples[lang].proposals[choice.line - 1]
    text('question', example ? example.question : question)
    text('test', example ? t('Prediction · ', '预测 · ') + example.prediction : test)
    $('prompt').value = LabInquiry.notePrompt(notes(), lang, choice)
    text('disclosure', lineLabel(choice.line) + ' · ' + choice.quote)
  }

  function select(i) {
    if (i === index || !leads[i]) return
    index = i
    resetReply()
    showLead()
  }

  function render() {
    translate()
    $('editor').hidden = !custom
    $('sample').hidden = $('sampleHelp').hidden = custom
    $('sample').replaceChildren()
    if (!custom) {
      leads = NoteLeads.find(notes())
      leads.forEach(({line, quote}, i) => {
        const button = document.createElement('button')
        button.className = 'sentence'
        const num = document.createElement('span')
        num.className = 'number'
        num.textContent = String(line).padStart(2, '0')
        button.append(num, document.createTextNode(quote))
        button.onclick = () => select(i)
        $('sample').append(button)
      })
    }
    showLead()
  }

  function invalidate() {
    close()
    resetReply()
    leads = []
    index = 0
    scanned = false
    $('entryError').hidden = true
    showLead()
  }

  function scan(manual = false) {
    const {selectionStart, selectionEnd} = $('notes')
    invalidate()
    try {
      const input = notes()
      // Validate the same bounds before searching for excerpts or preparing a prompt.
      LabInquiry.noteLines(input, lang)
      if (manual) {
        const quote = input.slice(selectionStart, selectionEnd).trim()
        const start = input.indexOf(quote, selectionStart)
        const line = input.slice(0, start).split(/\r\n|[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]/).length
        const selected = {line, quote, kind:'selected'}
        LabInquiry.noteLines(input, lang, selected)
        leads = [selected]
      } else {
        leads = NoteLeads.find(input)
      }
      scanned = true
      showLead()
      if (window.matchMedia('(max-width:800px)').matches) $('answer').scrollIntoView({block:'nearest'})
    } catch (err) {
      delete $('entryError').dataset.limit
      text('entryError', err.message)
      $('entryError').hidden = false
      $('notes').focus()
    }
  }

  function reveal() {
    $('agent').hidden = false
    $('ask').setAttribute('aria-expanded', 'true')
    $('agentTitle').focus({preventScroll:true})
    $('agent').scrollIntoView({block:'start'})
  }

  function fill() {
    const saved = examples[lang].proposals[leads[index].line - 1]
    $('reply').value = JSON.stringify(saved, null, 2)
    $('reply').oninput()
  }

  function clearOutcome() {
    $('outcome').hidden = $('replyError').hidden = true
    $('simulation').hidden = true
  }

  function compare(scenario) {
    const result = SampleChecks.compare(cases[index], lang, scenario)
    for (const option of ['A', 'B']) {
      $('scenario' + option).setAttribute('aria-pressed', String(scenario === option))
    }
    text('simTitle', result.title)
    text('basis', result.basis)
    text('before', result.groups[0])
    text('after', result.groups[1])
    $('counts').replaceChildren()
    for (const row of result.rows) {
      const tr = $('counts').insertRow()
      const th = document.createElement('th')
      th.scope = 'row'
      th.textContent = row[0]
      tr.append(th)
      for (const value of row.slice(1)) tr.insertCell().textContent = value
    }
    text('metric', result.metric)
    text('difference', (result.delta > 0 ? '+' : '') + result.delta + (result.delta === 0 ? t(' (unchanged)', '（不变）') : ''))
    text('followQuestion', result.next)
  }

  function verify(scroll = true) {
    clearOutcome()
    let item
    try {
      item = LabInquiry.noteReply($('reply').value, notes(), lang, leads[index])
    } catch (err) {
      delete $('replyError').dataset.limit
      text('replyError', err.message)
      $('replyError').hidden = false
      $('reply').focus()
      return
    }
    $('outcome').hidden = false
    $('proposal').hidden = !item
    text('status', item
      ? lineLabel(item.line) + t(' · Quote matched. Prediction untested.', ' · 引文吻合，预测尚未检验。')
      : t('No question proposed. Stop here.', '没有提出新的问题，本轮到此为止。'))
    if (item) {
      text('proposalQuestion', item.question)
      text('quote', item.quote)
      text('prediction', item.prediction)
      text('falsifier', item.falsifier)
      text('control', item.next)
      if (!custom && SampleChecks.matches(examples[lang].proposals[index], item)) {
        compare('A')
        $('simulation').hidden = false
      }
    }
    if (scroll) {
      $('outcome').focus({preventScroll:true})
      $('outcome').scrollIntoView({block:'start'})
    }
  }

  $('language').onclick = () => {
    lang = t('zh', 'en')
    revision++
    if (!custom) resetReply()
    text('copied','')
    render()
    if (!$('outcome').hidden) verify(false)
    for (const id of ['replyError', 'entryError']) {
      if (!$(id).hidden && $(id).dataset.limit) showPasteWarning(id, Number($(id).dataset.limit))
      else $(id).hidden = true
    }
  }
  $('mode').onclick = () => {
    custom = !custom
    invalidate()
    render()
    if (custom) $('notes').focus()
  }
  // Refuse oversized clipboard input before it reaches the native undo buffer.
  function showPasteWarning(id, max) {
    $(id).dataset.limit = max
    text(id, t('Paste up to ', '粘贴内容上限为 ') + (max / 1024) + ' KiB' + t('. Input unchanged.', '，已保留原文。'))
    $(id).hidden = false
  }
  for (const [id, max, warning] of [['notes',24576,'entryError'],['reply',16384,'replyError']]) {
    $(id).onpaste = e => {
      const change = e.clipboardData?.getData('text/plain')
      if (!change) return
      const {value, selectionStart, selectionEnd} = $(id)
      const result = value.slice(0, selectionStart) + change + value.slice(selectionEnd)
      if (result.length <= max && new TextEncoder().encode(result).length <= max) return
      e.preventDefault()
      if (id === 'notes') invalidate()
      else $('reply').oninput()
      showPasteWarning(warning, max)
    }
  }
  $('notes').oninput = invalidate
  $('clear').onclick = () => { $('notes').value = ''; invalidate(); $('notes').focus() }
  $('scan').onclick = () => scan()
  $('useSelection').onclick = () => scan(true)
  $('prev').onclick = () => select(index - 1)
  $('next').onclick = () => select(index + 1)
  $('ask').onclick = reveal
  $('replay').onclick = () => { reveal(); fill(); verify() }
  $('close').onclick = () => { close(); $('ask').focus() }
  $('fill').onclick = fill
  $('reply').oninput = clearOutcome
  $('verify').onclick = () => verify()
  $('scenarioA').onclick = () => compare('A')
  $('scenarioB').onclick = () => compare('B')
  $('copy').onclick = async () => {
    const current = revision
    if ($('agent').hidden || !leads[index] || !$('prompt').value) return
    try {
      await navigator.clipboard.writeText($('prompt').value)
      if (current === revision) text('copied', t('Copied', '已复制'))
    } catch {
      if (current !== revision || $('agent').hidden) return
      $('prompt').select()
      text('copied', t('Selected. Copy manually.', '已选中，请手动复制。'))
    }
  }
  render()
})()
