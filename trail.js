'use strict'
{
  const replay = {{REPLAY}}
  const feedback = {{FEEDBACK}}
  const $ = id => document.getElementById(id)
  const labels = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const chats = Array.from(document.querySelectorAll('#desk li'))
  const params = new URLSearchParams(location.search)
  let zh = params.get('lang') === 'zh'
  let calibrating = params.get('mode') === 'calibrate'
  const t = (en, cn) => zh ? cn : en
  let chat = 3
  let cache = true
  let batch = false
  let dismissed = false

  function pair(id, step, fast) {
    const seen = chat >= step
    const choose = seen && !dismissed
    const setting = id === 'cache' ? t('Cache only', '只开缓存') : t('Batching only', '只开批处理')
    const result = fast ? t('fast', '快') : t('slow', '慢')
    $(id).textContent = !seen ? t('Awaiting a build', '等待构建记录')
      : dismissed ? setting + ' → ' + result : setting
    $(id + 'Pair').hidden = !choose
    $(id + 'Fast').setAttribute('aria-pressed', choose && fast)
    $(id + 'Slow').setAttribute('aria-pressed', choose && !fast)
    $(id + 'Note').hidden = !seen
  }

  function draw() {
    const path = replay[dismissed ? 'dismiss' : (cache ? '1' : '0') + (batch ? '1' : '0')]
    const {action, leader, weight} = path[chat - 1]
    const first = t('Will the build still be fast with only caching on?', '只开缓存，构建还会快吗？')
    const follow = t('What if we turn on only batching?', '那只开批处理呢？')
    const silent = t('No follow-up. You let this question go.', '你已放下这个问题，AI 没有追问。')
    const stage = {
      ask: t('AI ASKS', 'AI 主动提问'),
      quiet: t('AI STAYS QUIET', 'AI 保持安静'),
      dismissed: t('QUESTION DISMISSED', '已放下问题'),
      follow: t('AI FOLLOWS UP', 'AI 主动追问'),
      review: t('BEST FIT SO FAR', '目前最符合的解释')
    }
    chats.forEach((item, i) => {
      item.className = i + 1 < chat ? 'past' : i + 1 > chat ? 'future' : ''
      if (i + 1 === chat) item.setAttribute('aria-current', 'step')
      else item.removeAttribute('aria-current')
    })
    $('first').textContent = t('AI asked “', 'AI 问「') + first + t('”', '」')
    $('first').hidden = chat === 1
    $('again').textContent = chat === 1 ? t('Awaiting an update', '等待新记录')
      : dismissed ? t('Question dismissed', '已放下问题')
      : t('Both on again → fast', '两项又都开 → 快')
    $('reply').hidden = chat === 1
    $('reply').textContent = path[1].action === 'dismissed'
      ? t('You asked the AI to stop following up.', '你告诉 AI，不用再追问了。')
      : t('No new clue. The AI kept the question open.', '没有新线索。AI 记下问题，没有重复问。')
    pair('cache', 3, dismissed || cache)
    pair('batch', 4, !dismissed && batch)
    $('cacheNote').textContent = dismissed ? silent : chat === 4
      ? t('AI asked “', 'AI 问「') + follow + t('”', '」')
      : t('The new build answers the first question.', '这条新记录回答了第一次对话里的问题。')
    $('batchNote').textContent = dismissed ? silent : t('All four settings now have results.', '四种开关组合都有记录了。')
    $('response').dataset.state = action
    $('stage').textContent = t('CHAT ' + chat, '第 ' + chat + ' 次对话') + ' · ' + stage[action]
    $('contrast').hidden = action !== 'ask' && action !== 'follow'
    $('result').hidden = action !== 'review'
    $('weight').textContent = action === 'review' ? Math.round(weight * 10000) / 100 + '%' : ''
    $('reset').disabled = chat === 1
    $('back').hidden = chat === 1
    $('dismiss').hidden = dismissed || chat === 1
    $('dismiss').textContent = chat === 2 ? t('Drop the question', '放下这个问题')
      : t('What if I dropped it in chat 2?', '如果第二次对话就放下呢？')
    $('next').hidden = !dismissed && chat > 1
    $('fast').hidden = $('slow').hidden = dismissed || chat === 1 || chat === 4
    $('controls').hidden = action === 'review'
    $('next').querySelector('span').textContent = chat === 4
      ? t('Replay without dismissing', '回放保留问题的分支') : t('Next chat', '下一次对话')
    $('hint').hidden = dismissed && chat === 4
    const chooseCache = t('Choose the next build’s result with only caching on.', '模拟下一次对话，只开缓存的构建结果如何？')
    const chooseBatch = t('Choose the next build’s result with only batching on.', '模拟下一次对话，只开批处理的构建结果如何？')
    if (action === 'ask') {
      $('question').textContent = first
      $('reason').textContent = t(
        'Caching and batching always switched together. Either one could explain all 16 builds.',
        '缓存和批处理总是一起开关。单看任何一项，都能解释这 16 次构建。')
      $('test').textContent = t('Cache only', '只开缓存')
      $('yes').textContent = t('Caching', '缓存')
      $('no').textContent = t('Batching', '批处理')
      $('hint').textContent = t('See what happens when another build arrives.', '下一次对话又来了一条构建记录。')
    } else if (action === 'dismissed' || (dismissed && action === 'quiet')) {
      $('question').textContent = action === 'dismissed'
        ? t('You let the question go.', '你放下了这个问题。')
        : t('A relevant result. No new question.', '相关记录来了，AI 没有追问。')
      $('reason').textContent = t(
        'You closed this question in chat 2. Even a build that answers it won’t reopen the conversation.',
        '你在第二次对话里明确放下了问题。即使之后的记录刚好能回答它，AI 也不会重提。')
      $('hint').textContent = chat === 4 ? '' : chat === 2
        ? t('Next comes a build with only caching on.', '下一次对话会收到一条只开缓存的记录。')
        : t('Next comes a build with only batching on.', '下一次对话会收到一条只开批处理的记录。')
    } else if (action === 'quiet') {
      $('question').textContent = t('Still waiting for a clue.', '还在等一条关键线索。')
      $('reason').textContent = t(
        'Both settings were on again. This build can’t tell us which one matters, so the AI doesn’t ask twice.',
        '两项依然一起开，这次构建没法区分它们的作用。AI 留着原来的问题，没有再问一遍。')
      $('hint').textContent = chooseCache
    } else if (action === 'follow') {
      $('question').textContent = follow
      $('reason').textContent = cache
        ? t('Caching alone was fast. Maybe caching is the key, or maybe either setting is enough.',
            '只开缓存也快。可能关键在缓存，也可能任意开一项就够了。')
        : t('Caching alone was slow. Maybe batching is the key, or maybe it takes both settings.',
            '只开缓存很慢。可能关键在批处理，也可能两项都得开。')
      $('test').textContent = t('Batching only', '只开批处理')
      $('yes').textContent = cache ? t('Either setting', '任一项即可') : t('Batching', '批处理')
      $('no').textContent = cache ? t('Caching', '缓存') : t('Both together', '两项缺一不可')
      $('hint').textContent = chooseBatch
    } else if (action === 'review') {
      $('question').textContent = {
        cache: t('Caching fits best.', '缓存最能解释快慢。'),
        batch: t('Batching fits best.', '批处理最能解释快慢。'),
        either: t('Either setting may be enough.', '开任意一项可能就够了。'),
        both: t('It may take both settings.', '可能两项都得开。')
      }[leader]
      $('reason').textContent = t(
        'The four rules start with equal weight. Each assumes a 5% error rate when predicting build speed.',
        '缓存、批处理、任一即可、两项都要，四种解释起初权重相同，假定预测出错的概率都是 5%。')
      $('hint').textContent = t('Change either result in chats 3 and 4 to compare explanations.',
        '试着改动第三次或第四次对话中的快慢，看看哪种解释更符合记录。')
    }
  }

  const cutoff = feedback.find(row => row.action === 'follow').matches
  const total = feedback.length - 1
  $('historyBars').style.setProperty('--cutoff', cutoff / total * 100 + '%')
  for (let i = 0; i < total; i++) $('historyBars').append(document.createElement('i'))

  function calibrate() {
    const {matches, baseline, p_true, action} = feedback[$('matches').valueAsNumber]
    const percent = p => Math.round(p * 10000) / 100 + '%'
    $('matchCount').textContent = matches + ' / ' + total
    $('matches').setAttribute('aria-valuetext', t(matches + ' of ' + total + ' pairs match',
      total + ' 对中有 ' + matches + ' 对吻合'))
    Array.from($('historyBars').children).forEach((bar, i) => bar.classList.toggle('match', i < matches))
    $('threshold').textContent = t('Follow up at ' + cutoff + '+', '至少 ' + cutoff + ' 对才追问')
    $('priorForecast').textContent = percent(baseline)
    $('repeatForecast').textContent = percent(p_true)
    $('priorBar').style.width = percent(baseline)
    $('repeatBar').style.width = percent(p_true)
    $('calibrationResponse').dataset.state = action
    const follow = action === 'follow'
    $('calibrationStage').textContent = follow ? t('AI FOLLOWS UP', 'AI 主动追问') : t('AI STAYS QUIET', 'AI 保持安静')
    $('calibrationQuestion').textContent = follow
      ? t('What if we turn on only batching?', '那只开批处理呢？')
      : t('One fast build tells us too little.', '只快一次，线索还不够。')
    $('calibrationReason').textContent = follow
      ? t('Both histories meet the cutoff. The agent now asks about the untested setting.',
        '两组记录的吻合对数都达标了。AI 接着问起这次还没试过的另一种设置。')
      : t('Past pairs agree too rarely to trust a repeat. The forecast stays at 50% and the agent holds off.',
        '过去同样条件下的结果不够稳定，模型把预测留在 50%，暂不追问。')
  }

  function localize() {
    document.documentElement.lang = t('en', 'zh')
    $('language').lang = t('zh', 'en')
    $('language').textContent = t('中文', 'English')
    for (const [el, en] of labels) el.textContent = t(en, el.dataset.zh)
    $('mode').querySelector('span').textContent = calibrating
      ? t('Four chats', '四次对话') : t('Calibration', '测试可信度')
    $('calibration').hidden = !calibrating
    $('desk').hidden = calibrating
    const guide = calibrating ? 'calibration.md' : 'trail.md'
    document.querySelector('footer a').href = 'https://github.com/263311487-ux/curious-loop/blob/main/docs/' +
      guide + t('', '#中文说明')
    if (calibrating) {
      document.querySelector('h1 span').textContent = t('One fast build. ', '只快了一次，')
      document.querySelector('h1 em').textContent = t('Ask again?', '值得追问吗？')
      $('sub').textContent = t('Keep the latest result fixed. Change how often past builds agreed to see when the agent follows up.',
        '这次的结果不变。调整过去的记录，看看 AI 什么时候会接着问。')
      calibrate()
    } else {
      draw()
    }
    document.title = 'Curious Loop · ' + document.querySelector('h1').textContent
  }

  function visit(step) {
    chat = step
    if (chat === 1) dismissed = false
    draw()
    $('question').focus({preventScroll: true})
    const top = $('question').getBoundingClientRect().top
    if (top < 0 || top > innerHeight - 120) $('response').scrollIntoView()
  }

  $('reset').onclick = () => { cache = true; batch = false; visit(1) }
  $('back').onclick = () => visit(chat - 1)
  $('next').onclick = () => {
    if (chat === 4) { dismissed = false; visit(2) }
    else visit(chat + 1)
  }
  $('dismiss').onclick = () => { dismissed = true; visit(2) }
  for (const speed of ['Fast', 'Slow']) {
    const fast = speed === 'Fast'
    $('cache' + speed).onclick = () => { cache = fast; draw() }
    $('batch' + speed).onclick = () => { batch = fast; draw() }
    $(speed.toLowerCase()).onclick = () => {
      if (chat === 2) cache = fast
      else batch = fast
      visit(chat + 1)
    }
  }
  $('language').onclick = () => { zh = !zh; localize() }
  $('mode').onclick = () => { calibrating = !calibrating; localize() }
  $('matches').oninput = calibrate
  localize()
  $('mode').hidden = false
}
