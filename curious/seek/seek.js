(() => {
  'use strict'
  const $ = id => document.getElementById(id)
  const api = window.CuriousSeek
  const translations = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const budgets = document.querySelectorAll('[data-budget]')
  const metrics = ['first_text_s', 'close_s', 'corrections']
  const signs = ['lt', 'eq', 'gt']
  const arrows = {lt:'↓', eq:'=', gt:'↑'}
  const letter = i => 'ABCD'[i]
  const list = group => group.map(letter).join(' · ') || '—'
  const query = new URLSearchParams(location.search)
  let lang = query.get('lang') === 'zh' ? 'zh' : 'en'
  const t = (en, zh) => lang === 'zh' ? zh : en
  const metricName = key => ({
    first_text_s:t('First text', '首字时间'),
    close_s:t('Close time', '关单时间'),
    corrections:t('Edits', '修改次数')
  })[key]
  const direction = sign => ({lt:t('Lower', '更低'), eq:t('Equal', '相同'), gt:t('Higher', '更高')})[sign]
  let mode = query.get('sample') === 'c' ? 'unexpected' : 'csv'
  let budget = 3, used = 0, audit = false

  function node(tag, text, cls = '') {
    const el = document.createElement(tag)
    el.textContent = text
    el.className = cls
    return el
  }

  function translate() {
    document.documentElement.lang = lang
    document.title = t('Curious Loop · What should AI check first?', 'Curious Loop · AI 应该先查什么？')
    $('language').textContent = t('中文', 'English')
    for (const [el, en] of translations) el.textContent = t(en, el.dataset.zh)
    const base = location.protocol === 'file:' ? 'https://263311487-ux.github.io/curious-loop/' : ''
    for (const [id, page] of Object.entries({home:'index', back:'index', bridge:'bridge'})) {
      $(id).href = base + page + '.html' + t('', '?lang=zh')
    }
    $('guide').hash = t('', '中文上手')
  }

  function inputs(s) {
    $('sample').textContent = mode === 'csv' ? t('Sample A', '样本 A') :
      mode === 'alternative' ? t('Sample B', '样本 B') : t('Sample C', '样本 C')
    $('swap').textContent = mode === 'csv' ? t('Try sample B', '换样本 B') : t('Use sample A', '换回样本 A')
    $('unexpected').setAttribute('aria-pressed', String(mode === 'unexpected'))
    for (const button of budgets) button.setAttribute('aria-pressed', String(Number(button.dataset.budget) === budget))
    $('question').textContent = s.proposal.question
    $('notes').textContent = s.notes.trim()
    $('citation').textContent = t('Line ' + s.proposal.line, '第 ' + s.proposal.line + ' 行') + ' · “' + s.proposal.quote + '”'
    $('csv').textContent = s.csv.trim()
  }

  function matrix(hypotheses, remaining, choices, selected, ready) {
    const scores = new Map(choices.map(({metric, score}) => [metric, score]))
    const table = $('matrix')
    table.replaceChildren()
    const head = table.createTHead().insertRow()
    const col = key => key === selected ? 'active' : ''
    head.append(node('th', t('Explanation', '候选解释')))
    for (const m of metrics) head.append(node('th', metricName(m), col(m)))
    const body = table.createTBody()
    hypotheses.forEach(({name, prediction}, i) => {
      const row = body.insertRow()
      const alive = remaining.includes(i)
      if (!alive) row.className = 'out'
      else if (remaining.length === 1) row.className = 'survives'
      const title = node('th', '')
      title.scope = 'row'
      const key = node('div', '', 'key')
      key.append(node('span', letter(i), 'letter'), node('span', name))
      title.append(key)
      if (!alive) title.append(node('span', t('Ruled out', '已排除'), 'sr-only'))
      row.append(title)
      for (const m of metrics) {
        const cell = row.insertCell()
        const sign = prediction[m]
        cell.className = col(m)
        const mark = node('span', arrows[sign])
        mark.setAttribute('aria-hidden','true')
        cell.append(mark, node('span', direction(sign), 'sr-only'))
      }
    })
    const foot = table.createTFoot().insertRow()
    foot.append(node('th', ready ? t('Pairs split this round', '本轮能区分的对数') :
      t('Pairs split before the last check', '上次自动检查前能区分的对数')))
    for (const m of metrics) foot.append(node('td', scores.get(m) ?? '—', col(m)))
  }

  function branches(hypotheses, group, selected, observed) {
    $('metric').textContent = metricName(selected) + t(' · live vs complete', ' · 实时组对比完整组')
    $('branches').replaceChildren()
    for (const sign of signs) {
      const match = sign === observed
      const branch = node('div', '', match ? 'group match' : 'group')
      const label = (match ? '✓ ' : '') + direction(sign)
      branch.append(node('span', label))
      const letters = node('div', '')
      for (const i of group) {
        if (hypotheses[i].prediction[selected] === sign) letters.append(node('span', letter(i), 'letter'))
      }
      if (!letters.childElementCount) letters.append(node('span', '—', 'letter'))
      branch.append(letters)
      $('branches').append(branch)
    }
  }

  function evidence(step) {
    const unit = step.metric === 'corrections' ? '' : t(' s', ' 秒')
    return metricName(step.metric) + ' · ' + t('Live ', '实时组 ') + step.leftMean + unit +
      t(' vs complete ', '，完整组 ') + step.rightMean + unit
  }

  function history(steps, extra) {
    $('history').replaceChildren()
    $('history').hidden = !steps.length
    for (const [checks, isExtra] of [[steps, false], [extra, true]]) {
      checks.forEach((step, i) => {
        const label = isExtra ? t('Extra check ', '额外复核 ') : t('Check ', '检查 ')
        const row = node('div', '', isExtra ? 'step extra' : 'step')
        const change = !step.before.length ? t('None left', '已全部排除') :
          list(step.before) + ' → ' + (step.after.length ? list(step.after) : t('None', '无'))
        row.append(node('strong', label + (i + 1)), node('b', evidence(step)),
          node('small', 'n=' + step.leftCount + ' / ' + step.rightCount + '　' + change))
        $('history').append(row)
      })
    }
  }

  function explain(choices, remaining, last) {
    const total = remaining.length * (remaining.length - 1) / 2
    const score = choices[0].score
    const label = metricName(choices[0].metric)
    const why = $('prefer').checked
      ? t('Your preference breaks the tie.', '两项并列，你的偏好决定先查哪项。')
      : t('Column order breaks the tie.', '两项并列，按表头顺序选择。')
    const split = total === 1
      ? t('The last two hypotheses disagree on this metric.', '剩下的两种解释对这一项的预测不同。')
      : t(score + ' of ' + total + ' pairs disagree on ' + label.toLowerCase() + '. ' + why,
          '对于' + label + '，' + total + ' 对解释中有 ' + score + ' 对预测不同。' + why)
    const prior = last ? evidence(last) + t('. ', '。') : ''
    $('decision').textContent = t('Check ' + label.toLowerCase(), (last ? '再查' : '先查') + label)
    const same = !last && choices.at(-1).score === 0
      ? t('All four expect earlier text. ', '四种解释都预测首字出现更早。') : ''
    $('reason').textContent = prior + same + split
  }

  function comparison(result, extra, hypotheses) {
    const el = $('comparison')
    el.replaceChildren()
    el.hidden = !extra
    if (!extra) return
    const survivor = result.remaining[0]
    const {prediction} = hypotheses[survivor]
    const header = t('Prediction ' + letter(survivor) + ' → observed mean direction',
      '解释 ' + letter(survivor) + ' 的预测 → 实测均值方向')
    el.append(node('small', header))
    for (const {metric, observed} of [...result.steps, ...extra.steps]) {
      const expected = prediction[metric]
      const row = node('div', '', 'row')
      const ok = expected === observed
      const sign = (ok ? '✓ ' : '✕ ') + direction(expected) + ' → ' + direction(observed)
      row.append(node('span', metricName(metric)), node('b', sign, ok ? '' : 'failed'))
      el.append(row)
    }
  }

  function finish(result, extra) {
    const last = result.steps.at(-1)
    const survivor = list(result.remaining)
    if (extra) {
      const miss = extra.steps.find(step => step.before.length && !step.after.length)
      const total = extra.steps.length
      $('decision').textContent = miss ? t('No hypothesis fits all three checks', '没有解释符合全部三项结果') :
        t('Only ' + survivor + ' fits all three checks', '只有 ' + survivor + ' 符合全部三项结果')
      $('reason').textContent = t(total + ' extra ' + (total === 1 ? 'check. ' : 'checks. '), '额外复核 ' + total + ' 项。') +
        (miss ? evidence(miss) + t('. That rules out ' + survivor + '.', '，排除了 ' + survivor + '。') :
          t('All three directions match, though the cause remains uncertain.', '预测方向都符合这组样本，仍无法证明因果关系。'))
    } else if (result.stop === 'isolated') {
      const untested = metrics.length - used
      $('decision').textContent = t('Stop with ' + survivor + ' still in play', '停止探索，只剩解释 ' + survivor)
      $('reason').textContent = evidence(last) + t('. No rivals left. ', '。其他解释已排除。') +
        t(untested + (untested === 1 ? ' prediction is untested.' : ' predictions are untested.'), '还有 ' + untested + ' 项预测未查。')
    } else if (result.stop === 'budget') {
      $('decision').textContent = t('Check limit reached', '检查次数已用完')
      $('reason').textContent = evidence(last) + t('. Raise the limit to distinguish ' + survivor + '.', '。提高上限后可继续区分 ' + survivor + '。')
    } else if (result.stop === 'contradiction') {
      $('decision').textContent = t('No matching hypothesis', '现有解释均已排除')
      $('reason').textContent = evidence(last) + t('. Try a new set of predictions.', '。需要重新提出假说。')
    } else {
      $('decision').textContent = t('No useful split remains', '没有指标能继续区分')
      $('reason').textContent = t('All remaining hypotheses agree on the unused metrics.', '剩下的解释对未查指标的预测都相同。')
    }
  }

  function render() {
    const s = api.sample(lang)
    s.csv = s[mode]
    inputs(s)
    const result = api.run(s, used, $('prefer').checked ? 'corrections' : '')
    used = result.steps.length
    const ready = result.stop === 'budget' && used < budget
    const last = result.steps.at(-1)
    const extra = audit ? api.audit(s, result) : null
    const remaining = extra ? extra.remaining : result.remaining
    const selected = ready ? result.nextChoices[0]?.metric : last?.metric
    const choices = ready ? result.nextChoices : last?.choices || []
    const scene = $('scene')
    scene.dataset.stage = used
    scene.dataset.stop = ready ? 'ready' : result.stop
    scene.dataset.metric = selected || ''
    scene.dataset.audit = extra ? remaining.length ? 'held' : 'failed' : 'off'
    $('progress').textContent = t('Checks ', '已查 ') + used + ' / ' + budget +
      (extra ? t(' + ', ' + 复核 ') + extra.steps.length : '')
    $('remaining').textContent = remaining.length
    $('run').hidden = $('next').hidden = !ready
    $('audit').hidden = extra !== null || result.stop !== 'isolated' || used >= metrics.length
    $('again').hidden = ready
    $('again').classList.toggle('primary', $('audit').hidden)
    $('again').textContent = result.stop === 'budget' ? t('Raise limit by 1', '再加一次机会') : $('swap').textContent
    matrix(s.proposal.hypotheses, remaining, choices, selected, ready)
    $('fork').hidden = !selected || !!extra
    comparison(result, extra, s.proposal.hypotheses)
    if (ready) explain(choices, remaining, last)
    else finish(result, extra)
    if (!$('fork').hidden) branches(s.proposal.hypotheses, ready ? remaining : last.before, selected, ready ? null : last.observed)
    history(result.steps, extra?.steps || [])
  }

  function update(steps = 0, extra = false) {
    used = steps
    audit = extra
    const active = document.activeElement
    render()
    if (active?.hidden) $('panel').focus({preventScroll:true})
  }

  function switchSample() {
    mode = mode === 'csv' ? 'alternative' : 'csv'
    update()
  }

  $('language').addEventListener('click', () => {
    lang = t('zh', 'en')
    translate()
    render()
  })
  $('prefer').checked = false
  $('prefer').addEventListener('change', () => update())
  for (const button of budgets) button.addEventListener('click', () => {
    const limit = Number(button.dataset.budget)
    if (budget !== limit) {
      budget = limit
      update(Math.min(used, budget), audit && used <= budget)
    }
  })
  $('swap').addEventListener('click', switchSample)
  $('unexpected').addEventListener('click', () => {
    mode = mode === 'unexpected' ? 'csv' : 'unexpected'
    update()
  })
  $('reset').addEventListener('click', () => update())
  $('next').addEventListener('click', () => update(used + 1))
  $('run').addEventListener('click', () => update(budget))
  $('audit').addEventListener('click', () => update(used, true))
  $('again').addEventListener('click', () => {
    if ($('scene').dataset.stop === 'budget') {
      budget++
      update(used)
    } else switchSample()
  })
  translate()
  render()
})()
