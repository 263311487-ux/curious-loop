(() => {
  'use strict'
  const $ = id => document.getElementById(id)
  const api = window.CuriousBridge
  const translations = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const fields = ['notesA', 'csvA', 'notesB', 'csvB', 'reply']
  let lang = new URLSearchParams(location.search).get('lang') === 'zh' ? 'zh' : 'en'
  let custom = false, swapped = false, revision = 0
  const t = (en, zh) => lang === 'zh' ? zh : en
  const draft = side => ({notes: $('notes' + side).value, csv: $('csv' + side).value})
  const hasDraft = () => fields.some(id => $(id).value)
  const label = side => side === 'A' ? t('Bakery', '面包店') : t('Photo app', '相册应用')

  function fixture() {
    const data = api.sample(lang)
    if (swapped) data.b.csv = data.alternative
    return data
  }

  function translate() {
    document.documentElement.lang = lang
    document.title = t('Curious Loop · Does the analogy hold?', 'Curious Loop · 这个类比，经得起检验吗？')
    $('language').textContent = t('中文', 'English')
    document.querySelector('.modes').setAttribute('aria-label', t('Inputs', '材料来源'))
    for (const [el, en] of translations) el.textContent = t(en, el.dataset.zh)
    const base = location.protocol === 'file:' ? 'https://263311487-ux.github.io/curious-loop/' : ''
    for (const [id, page] of Object.entries({home:'index', back:'index', connect:'connect', lab:'lab'})) {
      $(id).href = base + page + '.html' + t('', '?lang=zh')
    }
    $('notesA').placeholder = t('What did you observe in the first setting?', '在第一种情境里观察到了什么？')
    $('notesB').placeholder = t('Describe another observation in a different setting.', '写下另一个场景里的观察。')
  }

  function resetResults() {
    $('error').textContent = ''
    $('results').hidden = true
    $('proposal').hidden = false
    for (const id of ['results', 'resultA', 'resultB']) delete $(id).dataset.status
    for (const id of ['resultA', 'resultB', 'verdict', 'outcome', 'reason', 'falsifier']) $(id).replaceChildren()
  }

  function preparePrompt() {
    revision++
    $('copy').textContent = t('Copy prompt', '复制提示词')
    $('copy').disabled = true
    $('prompt').textContent = ''
    $('preview').hidden = true
    $('promptInfo').classList.remove('error')
    $('clear').disabled = !hasDraft()
    if (!custom) return
    const a = draft('A'), b = draft('B')
    if (![a.notes, b.notes, a.csv, b.csv].every(value => value.trim())) {
      $('promptInfo').textContent = t('Add both notes and tables to prepare your prompt.', '填好两篇笔记和两张表后即可预览提示词。')
      return
    }
    try {
      $('prompt').textContent = api.prompt(a, b, lang)
      $('promptInfo').textContent = ''
      $('preview').hidden = false
      $('copy').disabled = false
    } catch (e) {
      $('promptInfo').textContent = e.message
      $('promptInfo').classList.add('error')
    }
  }

  function mode(own) {
    custom = own
    resetResults()
    $('sample').hidden = custom
    $('custom').hidden = !custom
    $('sampleFine').hidden = custom
    $('useExample').setAttribute('aria-pressed', String(!custom))
    $('useOwn').setAttribute('aria-pressed', String(custom))
    if (!custom) {
      const {a, b, proposal} = fixture()
      const {question, mechanism} = JSON.parse(proposal)
      $('noteA').textContent = a.notes.trim()
      $('noteB').textContent = b.notes.trim()
      $('question').textContent = question
      $('mechanism').textContent = mechanism
    }
    preparePrompt()
  }

  function edit(id) {
    const {a, b, proposal} = fixture()
    const values = [a.notes, a.csv, b.notes, b.csv, proposal]
    if (hasDraft() && fields.some((key, i) => $(key).value !== values[i]) &&
        !confirm(t('Replace your draft with this example?', '用这份示例替换当前草稿吗？'))) return
    fields.forEach((key, i) => { $(key).value = values[i] })
    $('preview').open = false
    mode(true)
    $(id).focus()
  }

  function node(tag, text, cls = '') {
    const el = document.createElement(tag)
    el.textContent = text
    el.className = cls
    return el
  }

  // Approximate only bar widths. The labels and decision retain the exact means.
  function approximate(text) {
    const [top, bottom = '1'] = text.split('/')
    return Number(top) / Number(bottom)
  }

  function chart(side, {test, result, line, quote}) {
    const card = $('result' + side)
    card.dataset.status = result.status
    const held = result.status === 'measured'
    const color = held ? 'pass' : 'miss'
    const badge = held ? t('Prediction held', '符合预测') : result.observed === '='
      ? t('Tie · prediction failed', '均值相等，预测未成立') : t('Prediction failed', '与预测相反')
    const header = node('div', '', 'row')
    header.append(node('h3', side + ' · ' + (custom ? test.metric : label(side))), node('strong', badge, color))
    const lower = test.relation === 'lt'
    const prediction = custom
      ? t('Predicted mean', '预测均值') + ' · ' + test.left + (lower ? ' < ' : ' > ') + test.right
      : side === 'A' ? t('Prediction · Shorter wait with half trays', '预测 · 半盘就上架，顾客平均等待时间更短')
        : t('Prediction · Faster preview with cover first', '预测 · 先传封面，平均预览耗时更短')
    card.replaceChildren(header, node('p', prediction))
    const names = side === 'A'
      ? [t('Half tray', '半盘上架'), t('Full tray', '整盘上架')]
      : [t('Cover first', '先传封面'), t('All images', '全部上传')]
    const unit = custom ? '' : side === 'A' ? t(' min', ' 分钟') : t(' s', ' 秒')
    const means = [result.leftMean, result.rightMean].map(approximate)
    const low = Math.min(0, ...means), high = Math.max(0, ...means)
    const span = high - low || 1
    for (const [i, key] of ['left', 'right'].entries()) {
      const name = custom ? test[key] : names[i]
      const number = result[key + 'Mean']
      const bar = node('div', '', 'bar')
      bar.append(node('span', name + ' · n=' + result[key + 'Count']),
        node('b', number + unit, number.length > 8 ? 'exact' : ''))
      const track = node('div', '', 'track')
      track.setAttribute('aria-hidden', 'true')
      const fill = node('span', '', i ? 'reference' : color)
      fill.style.left = ((Math.min(0, means[i]) - low) / span * 100) + '%'
      fill.style.width = (Math.abs(means[i]) / span * 100) + '%'
      track.append(fill)
      if (low < 0) {
        const zero = node('span', '', 'baseline')
        zero.style.left = (-low / span * 100) + '%'
        track.append(zero)
      }
      bar.append(track)
      card.append(bar)
    }
    if (custom) card.append(node('blockquote', t('Line ' + line, '第 ' + line + ' 行') + ' · “' + quote + '”'))
  }

  function render(result) {
    $('proposal').hidden = true
    $('results').dataset.status = result?.status || 'quiet'
    $('charts').hidden = $('limit').hidden = !result
    $('after').hidden = custom
    $('falsifier').hidden = !custom || !result
    if (!result) {
      $('verdict').textContent = t('No prediction', '没有预测')
      $('outcome').textContent = t('The reply proposed no testable analogy.', '回复没有提出可检验的类比。')
      $('reason').textContent = t('Try observations with measurable changes in both settings.', '试试两篇都描述了可测量变化的笔记。')
    } else {
      const missed = ['A','B'].filter(side => result[side.toLowerCase()].result.status !== 'measured')
      $('verdict').textContent = missed.length
        ? t('Counterexample · ', '发现反例 · ') + missed.join(' + ')
        : t('Both predictions held', '两项预测均符合样本')
      $('outcome').textContent = custom ? result.question : missed.length
        ? t('A shorter wait for bread. A longer wait for photos.', '买面包更快，等预览更久。')
        : t('Both waits were shorter in this sample.', '这组样本里，两边的等待时间都缩短了。')
      $('reason').textContent = custom ? t('Proposed mechanism · ', '提案中的机制 · ') + result.mechanism
        : t('Saved hypothesis · ', '已存档的猜想 · ') + result.question
      $('falsifier').textContent = t('Proposed counterexample · ', '提案中设想的反例 · ') + result.falsifier
      chart('A', result.a)
      chart('B', result.b)
      $('swap').textContent = swapped ? t('Restore original CSV B', '换回原表 B') : t('Try a different CSV B', '替换表 B 再试')
    }
    $('results').hidden = false
  }

  function check(focus = true) {
    resetResults()
    try {
      const input = custom ? {a: draft('A'), b: draft('B'), proposal: $('reply').value} : fixture()
      render(api.check(input.a, input.b, input.proposal, lang))
      if (focus) {
        $('results').focus({preventScroll:true})
        $('results').scrollIntoView({block:'nearest'})
      }
    } catch (e) {
      $('error').textContent = e.message
      $('error').scrollIntoView({block:'nearest'})
    }
  }

  $('language').addEventListener('click', () => {
    const checked = !$('results').hidden || !!$('error').textContent
    lang = t('zh', 'en')
    translate()
    mode(custom)
    if (checked) check(false)
  })
  $('useExample').addEventListener('click', () => {
    if (custom) { swapped = false; mode(false) }
  })
  $('useOwn').addEventListener('click', () => {
    if (!custom) mode(true)
  })
  $('edit').addEventListener('click', () => edit('notesA'))
  $('editB').addEventListener('click', () => edit('csvB'))
  $('clear').addEventListener('click', () => {
    if (!confirm(t('Clear this draft and its results?', '清空本页草稿和检验结果吗？'))) return
    for (const id of fields) $(id).value = ''
    $('preview').open = false
    mode(true)
    $('notesA').focus()
  })
  $('restart').addEventListener('click', () => {
    swapped = false
    mode(false)
    $('check').focus()
  })
  for (const id of fields) {
    $(id).addEventListener('input', () => {
      resetResults()
      if (id.startsWith('notes')) $('reply').value = ''
      if (id !== 'reply') preparePrompt()
      else $('clear').disabled = !hasDraft()
    })
  }
  $('check').addEventListener('click', () => check())
  $('verify').addEventListener('click', () => check())
  $('swap').addEventListener('click', () => { swapped = !swapped; check() })
  $('copy').addEventListener('click', async () => {
    const text = $('prompt').textContent
    const at = revision
    if (!text) return
    $('copy').disabled = true
    try {
      await navigator.clipboard.writeText(text)
      if (revision === at) $('copy').textContent = t('Copied ✓', '已复制 ✓')
    } catch {
      if (revision !== at) return
      $('preview').open = true
      const range = document.createRange()
      range.selectNodeContents($('prompt'))
      const selection = window.getSelection()
      selection.removeAllRanges()
      selection.addRange(range)
      $('prompt').scrollIntoView({block:'nearest'})
      $('copy').textContent = t('Copy the selected text', '请复制选中的文字')
    } finally {
      if (revision === at) $('copy').disabled = false
    }
  })

  translate()
  mode(false)
})()
