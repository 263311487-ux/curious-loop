'use strict'
{
  const replay = {{REPLAY}}
  const $ = id => document.getElementById(id)
  const labels = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  let zh = new URLSearchParams(location.search).get('lang') === 'zh'
  const t = (en, cn) => zh ? cn : en

  function localize() {
    document.documentElement.lang = t('en', 'zh')
    document.title = 'Curious Loop · ' + t('Which question will it ask next?', 'AI 下一次会追问什么？')
    $('language').lang = t('zh', 'en')
    $('language').textContent = t('中文', 'English')
    for (const [el, en] of labels) el.textContent = t(en, el.dataset.zh)
  }

  function prediction(id, probability) {
    const rate = Number((probability * 100).toFixed(1)) + '%'
    $(id).querySelector('strong').textContent = rate
    $(id).querySelector('i').style.width = rate
  }

  function showGain(line, value) {
    const row = $('result-' + line)
    const bar = row.querySelector('i')
    row.className = 'row ' + (value < 0 ? 'loss' : 'gain')
    // Squared error drops range from -1 to 1. Both lines share a zero midpoint.
    bar.style.left = (50 + Math.min(0, value) * 50) + '%'
    bar.style.width = Math.abs(value) * 50 + '%'
    $('gain-' + line).textContent = (value > 0 ? '+' : '') + value.toFixed(3)
  }

  function explain({a, b, choice}) {
    if (a !== b) {
      const other = choice === 'A' ? 'B' : 'A'
      return t(
        'The lower forecast was closer on ' + choice + ' and further off on ' + other + '. So the AI checks ' + choice + ' again.',
        '调低预测后，' + choice + ' 线猜得更准，' + other + ' 线反而偏得更远。所以这次再查 ' + choice + ' 线。')
    }
    // Experience starts at zero. The more recent B result carries more weight.
    return a > 0 ? t(
      'Both checks helped. Gains start at zero and recent results count more, so ' + choice + ' gets the next check.',
      '两次都更准。经验从零开始累积，最近一次的好结果分量更重，所以选 ' + choice + ' 线。') : t(
      'Both checks hurt. Starting from zero, the more recent miss weighs more heavily. The AI gives ' + choice + ' a second chance.',
      '两次都猜得更偏。经验从零开始累积，最近一次的失误分量更重，所以再给 ' + choice + ' 线一次机会。')
  }

  function draw() {
    const key = ['a', 'b'].map(line => document.querySelector('input[name=' + line + ']:checked').value).join('')
    const result = replay.cases[key]
    showGain('a', result.a)
    showGain('b', result.b)
    $('choice').textContent = result.choice
    $('reason').textContent = explain(result)
  }

  $('outcomes').onchange = draw
  $('language').onclick = () => { zh = !zh; localize(); draw() }
  localize()
  prediction('before', replay.before)
  prediction('after', replay.after)
  draw()
  $('desk').hidden = false
}
