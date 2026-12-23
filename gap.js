'use strict'
{
  const replay = {{REPLAY}}
  const $ = id => document.getElementById(id)
  const labels = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const {ask, outcomes} = replay
  const choice = conditions => conditions.cache ? 'cache' : 'batch'
  const pick = choice(ask.conditions)
  const other = pick === 'cache' ? 'batch' : 'cache'
  const buttons = ['fast', 'slow']
  let zh = new URLSearchParams(location.search).get('lang') === 'zh'
  let state = 'ask'
  const t = (en, cn) => zh ? cn : en
  const name = key => key === 'cache' ? t('caching', '缓存') : t('batching', '批处理')
  const percent = p => Math.round(p * 1000) / 10 + '%'

  function cell(key, style, title, label) {
    const box = $(key)
    box.className = 'cell ' + style
    box.querySelector('strong').textContent = title
    box.querySelector('span').textContent = label
  }

  function prediction(id, label, probability) {
    $(id + 'Label').textContent = label
    $(id).textContent = percent(probability)
    $(id + 'Bar').style.width = percent(probability)
  }

  function draw() {
    const waiting = state === 'ask'
    $('response').dataset.state = state
    $('count').textContent = waiting ? t('16 past builds', '16 次历史构建') : t('16 builds + 1 test', '16 次构建 + 1 次模拟')
    $('reset').disabled = waiting
    $('note').hidden = !waiting
    $('alternative').hidden = waiting
    $('model').textContent = waiting ? t('Chance of a fast build', '快速完成的预测概率')
      : t('Single-switch model · Chance of a fast build', '只考虑单个开关 · 快速完成的预测概率')
    for (const id of buttons) $(id).setAttribute('aria-pressed', id === state)
    if (waiting) {
      cell(pick, 'pick', '?', t('AI’s pick', 'AI 选中'))
      cell(other, '', '—', t('Untested', '尚未尝试'))
      $('note').textContent = t(
        'The two settings always switched together. Either one could explain all 16 results.',
        '缓存和批处理一直同时开关。单看其中任何一项，都能解释这 16 次的结果。')
      $('stage').textContent = t('AI PROPOSES · BUILD 17', 'AI 提议 · 第 17 次构建')
      $('question').textContent = t(
        'Will the build still be fast with only ' + name(pick) + ' on?',
        '只开' + name(pick) + '，构建还会快吗？')
      ask.contrast.forEach(({rule, p_true}, index) => {
        const label = t('If ' + name(rule) + ' matters', '如果关键是' + name(rule))
        prediction(index === 0 ? 'first' : 'second', label, p_true)
      })
      $('hint').textContent = t('Pick a result for simulated build 17.', '模拟第 17 次构建，选择一个结果。')
    } else {
      const next = outcomes[state]
      const label = state === 'fast' ? t('1 fast', '这次快') : t('1 slow', '这次慢')
      const untested = name(choice(next.conditions))
      cell(pick, 'selected', label, t('Simulated', '模拟结果'))
      cell(other, 'pick', percent(next.p_true), t('Single switch', '单开关预测'))
      $('rival').textContent = state === 'fast'
        ? t('What if either switch is enough?', '如果开任意一个就够呢？')
        : t('What if it takes both switches?', '如果两个都得开呢？')
      $('weight').textContent = t(
        'Give “cache”, “batch”, “either” and “both” equal starting weights. The untested build’s chance of being fast stays at ',
        '加上「任一即可」和「两项都要」。四种解释起初同等可信，另一组快速完成的概率仍是 ')
      $('balanced').textContent = percent(next.balanced)
      $('stage').textContent = t('NEW FORECAST · UNTESTED', '更新预测 · 尚未验证')
      $('question').textContent = t(
        'What if we turn on only ' + untested + ' instead?',
        '换个方向，只开' + untested + '会怎样？')
      prediction('first', t('Before build 17', '第 17 次构建前'), next.before)
      prediction('second', t('After build 17', '第 17 次构建后'), next.p_true)
      $('hint').textContent = state === 'fast'
        ? t('A fast build favors ' + name(pick) + '. Try a slow one.', '这次快，更支持' + name(pick) + '。试试慢的结果。')
        : t('A slow build favors ' + name(other) + '. Try a fast one.', '这次慢，更支持' + name(other) + '。试试快的结果。')
    }
  }

  function localize() {
    document.documentElement.lang = t('en', 'zh')
    document.title = 'Curious Loop · ' + t('What would it try next?', 'AI 会先试哪一组？')
    $('language').lang = t('zh', 'en')
    $('language').textContent = t('中文', 'English')
    for (const [el, en] of labels) el.textContent = t(en, el.dataset.zh)
    draw()
  }

  for (const id of buttons) {
    for (let i = 0; i < 8; i++) $(id + 'Dots').appendChild(document.createElement('i'))
    $(id).onclick = () => { state = id; draw() }
  }
  $('language').onclick = () => { zh = !zh; localize() }
  $('reset').onclick = () => { state = 'ask'; draw(); $('count').focus({preventScroll: true}) }
  localize()
  $('desk').hidden = false
}
