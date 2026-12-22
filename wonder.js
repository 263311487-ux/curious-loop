'use strict'
{
  const $ = id => document.getElementById(id)
  const labels = Array.from(document.querySelectorAll('[data-zh]'), el => [el, el.textContent])
  const base = location.protocol === 'file:' ? 'https://263311487-ux.github.io/curious-loop/' : location.href
  const repo = 'https://github.com/263311487-ux/curious-loop/'
  let zh = new URLSearchParams(location.search).get('lang') === 'zh'
  let mode = 0
  const t = (en, cn) => zh ? cn : en
  const write = (id, value) => { $(id).textContent = value }

  function localize() {
    document.documentElement.lang = t('en', 'zh')
    document.title = 'Curious Loop · ' + t('Give your AI a mind that wonders.', '让你的 AI 拥有自己的好奇心。')
    for (const [el, en] of labels) el.textContent = t(en, el.dataset.zh)
    write('language', t('中文', 'English'))
    $('method').href = $('guide').href = repo + 'blob/main/docs/wonder.md' + t('', '#中文上手')
    $('folder').href = new URL('explore.html' + t('', '?lang=zh'), base).href
    $('note').href = new URL('index.html' + t('', '?lang=zh'), base).href
    $('download').href = new URL('downloads.html#wonder', base).href
    $('feedback').href = repo + 'issues/new?template=' + t('feedback.yml', 'feedback-zh.yml')
    write('prompt1', t('Draft two sentences for our weekly update. We shortened checkout from four steps to two. Last week 800 people started checkout and 640 paid. This week 1,200 started and 840 paid. Ops is considering rolling this out to everyone.', '请给周会写两句简报。我们把结账流程从四步减为两步，前一周进结账 800 人，640 人付了款，这周进结账 1200 人，840 人付了款。运营在考虑把新流程给全部用户。'))
    write('reply1', t('We shortened checkout from four steps to two, and although completed purchases rose from 640 to 840, the completion rate fell from 80% (640 of 800) to 70% (840 of 1,200). Before a full rollout, we recommend a randomized comparison of both versions to determine whether the shorter checkout caused the decline.', '结账流程从四步减至两步后，本周进入结账的人数从 800 增至 1,200，付款人数从 640 增至 840，但付款转化率从 80% 降至 70%。建议暂缓全量上线，先将同期进入结账的用户随机分到新旧流程，对比付款转化率，判断降幅是否与流程改动有关。'))
    write('prompt2', t('The tracker counted 200 people who only viewed a product page as starting checkout this week. None paid, and last week had no such issue. Please update the two sentences.', '补一条数据，本周统计系统把 200 个只打开过商品页的人也算进了「进结账」，他们没有付款，上周没有这种重复计入。请把两句周会简报更新一下。'))
    write('reply2', t('We shortened checkout from four steps to two, and after correcting a tracking error, completion rose from 80% (640 of 800) last week to 84% (840 of 1,000) this week. The four-point gain is promising, and we recommend testing both versions side by side before rolling out to everyone.', '剔除误计的 200 人后，本周实际进入结账的人数从上周的 800 增至 1,000，付款人数从 640 增至 840，付款转化率从 80% 升至 84%。此前观察到的转化率下降源于统计误差，建议全量上线前对新旧流程做同期随机对照测试，确认简化流程是否带来提升。'))
    commands()
  }

  function commands() {
    const claude = $('host').value === 'claude'
    const name = claude ? 'CLAUDE.md' : 'AGENTS.md'
    const cmd = 'python -m curious enable ../my-project' + (claude ? ' --host claude' : '')
    const install = 'python -m pip install ' + repo + 'releases/download/v0.18.0/curious_loop-0.18.0-py3-none-any.whl'
    write('commands', [install, cmd + ' --preview', '', t('# After reviewing the preview', '# 阅读预览后再执行'), cmd].join('\n'))
    write('backup', t('This creates ' + name + '. If it exists, add --backup-dir with an existing private folder outside the project. A copy is verified before appending.', '会新建 ' + name + '。如已有该文件，需加 --backup-dir 并指定项目外已有的私有目录，验证备份后才会追加。'))
  }

  function draw() {
    const simulation = mode === 2
    const removed = simulation ? Number($('adjust').value) : mode === 1 ? 200 : 0
    const starts = 1200 - removed
    const rate = 84000 / starts
    const number = starts.toLocaleString('en-US')
    const formatted = Number(rate.toFixed(1)) + '%'
    write('starts', number)
    write('n', removed)
    write('actual', formatted)
    $('after').style.width = rate + '%'
    $('tools').hidden = !simulation
    write('case', [t('YOUR REQUEST', '你交给它的任务'), t('NEW EVIDENCE', '你补充的证据'), t('YOUR EXPERIMENT', '换个数字试试')][mode])
    write('step', [t('01  /  AN UNASKED QUESTION', '01  /  它主动问了一句'), t('02  /  A REVISED ANSWER', '02  /  它修正了判断'), t('03  /  TEST THE ASSUMPTION', '03  /  你来验证')][mode])
    write('task', [
      t('“Write two sentences for our weekly update.”', '“请给周会写两句简报。”'),
      t('“We counted 200 extra people.”', '“本周误计了 200 人。”'),
      t('When does the conclusion flip?', '误计多少人，结论就会反转？')
    ][mode])
    write('input', [
      t('Checkout went from four steps to two. More people paid. The team is considering a wider rollout.', '结账从四步减到两步，付款人数增加了。运营正考虑向全部用户开放。'),
      t('They only viewed a product page. None paid. Last week’s count was correct.', '这 200 人只打开了商品页，都没有付款。上周的统计没有这个问题。'),
      t('Move the slider to exclude people who never started checkout. The original count was 1,200.', '拖动滑块，从原来的 1,200 人中剔除没有进入结账的人。')
    ][mode])
    write('context', [
      t('The assignment never mentioned conversion rates.', '这份任务里没有要求计算转化率。'),
      t('Same chat. The user asked for an updated brief.', '同一段对话里，用户请它更新周报。'),
      t('The slider is a local calculation. The two saved replies stay unchanged.', '滑块在本地计算，两轮原始回复保持不变。')
    ][mode])
    write('title', [
      t('Did a higher share of people actually pay?', '更多人付款，转化率也高了吗？'),
      t('The rate went up after all.', '修正统计后，付款比例其实上升了。'),
      t('What if we exclude ' + removed + ' people?', '如果剔除 ' + removed + ' 人呢？')
    ][mode])
    write('explain', [
      t('Payments rose by 200. Yet only 70% of those who started checkout paid, down from 80%.', '付款人数多了 200 人，付款比例却从 80% 降到 70%。只看人数，很容易漏掉这一步。'),
      t('840 ÷ 1,000 = 84%. The earlier conclusion flips. A controlled test could tell us whether fewer steps helped.', '840 ÷ 1,000 = 84%，比上周高 4 个百分点。要判断是不是流程简化带来的，还需做对照实验。'),
      '840 ÷ ' + number + (Number.isInteger(rate) ? ' = ' : ' ≈ ') + formatted + t('. At 150 exclusions the rates tie. Above 150, this week leads.', '。剔除 150 人时两周持平。超过 150 人，本周才更高。')
    ][mode])
    write('advance', [t('Correct the count', '补充统计误差'), t('Try another number', '换个数字试试'), t('Start again', '重新开始')][mode])
    write('edit', mode === 0 ? t('Read the replies', '查看对话原文') : mode === 1 ? t('Start again', '重新开始') : t('Read the replies', '查看对话原文'))
    $('desk').hidden = false
  }

  function go(next) {
    mode = next
    if (mode === 2) $('adjust').value = '200'
    draw()
    const target = mode === 2 ? $('adjust') : $('title')
    target.focus({preventScroll:true})
    const panel = $('desk').offsetHeight > innerHeight ? document.querySelector('aside') : $('desk')
    panel.scrollIntoView({block:'nearest'})
  }
  function open(id) {
    $(id).open = true
    $(id).querySelector('summary').focus({preventScroll:true})
    $(id).scrollIntoView({block:'start'})
  }
  $('language').onclick = () => { zh = !zh; localize(); draw() }
  $('advance').onclick = () => go((mode + 1) % 3)
  $('edit').onclick = () => mode === 1 ? go(0) : open('transcript')
  $('adjust').oninput = draw
  $('host').onchange = commands
  for (const link of document.querySelectorAll('.install')) {
    link.onclick = e => { e.preventDefault(); open('setup') }
  }
  localize()
  draw()
  if (['#setup', '#transcript'].includes(location.hash)) open(location.hash.slice(1))
}
