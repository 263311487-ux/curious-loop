// Offline replay of the bundled hypotheses. Selection uses predictions alone.
globalThis.CuriousSeek = (() => {
  'use strict'
  const lab = typeof module !== 'undefined' && module.exports ? require('../lab/lab-core.js') : LabCore
  const fixtures = {"en":{"notes":"# Support desk pilot\nOperators said the live draft felt faster because text appeared right away.\nWith the live draft, an early answer was sometimes revised while the operator was copying it.\nA complete draft arrived all at once. Supervisors care about the time until the ticket is closed.\nThe team has yet to choose which mode to ship.\n","csv":"group,first_text_s,close_s,corrections\nlive,1,52,2\ncomplete,6,38,0\nlive,2,47,1\ncomplete,7,40,1\nlive,1,60,3\ncomplete,5,49,1\nlive,2,53,2\ncomplete,6,41,0\n","alternative":"group,first_text_s,close_s,corrections\nlive,1,31,2\ncomplete,6,38,0\nlive,2,33,1\ncomplete,7,40,1\nlive,1,35,3\ncomplete,5,49,1\nlive,2,37,2\ncomplete,6,41,0\n","proposal":{"line":4,"quote":"Supervisors care about the time until the ticket is closed.","question":"Does showing text early save enough time to close tickets faster even if operators have to make more corrections?","left":"live","right":"complete","hypotheses":[{"name":"Early review catches mistakes before copying","prediction":{"first_text_s":"lt","close_s":"lt","corrections":"lt"}},{"name":"Head start outweighs extra corrections","prediction":{"first_text_s":"lt","close_s":"lt","corrections":"gt"}},{"name":"Operators wait for stable text before copying","prediction":{"first_text_s":"lt","close_s":"eq","corrections":"eq"}},{"name":"Rework takes longer than the head start saves","prediction":{"first_text_s":"lt","close_s":"gt","corrections":"gt"}}]},"unexpected":"group,first_text_s,close_s,corrections\nlive,9,52,2\ncomplete,6,38,0\nlive,9,47,1\ncomplete,7,40,1\nlive,9,60,3\ncomplete,5,49,1\nlive,9,53,2\ncomplete,6,41,0\n"},"zh":{"notes":"# 客服工单试点\n客服觉得实时草稿更快，因为一开始就能看到文字。\n使用实时草稿时，客服复制答案的过程中，前面的文字有时还会被修改。\n完整草稿一次性显示全部内容。主管关心的是工单多久才能关闭。\n团队还没决定上线哪个版本。\n","csv":"group,first_text_s,close_s,corrections\nlive,1,52,2\ncomplete,6,38,0\nlive,2,47,1\ncomplete,7,40,1\nlive,1,60,3\ncomplete,5,49,1\nlive,2,53,2\ncomplete,6,41,0\n","alternative":"group,first_text_s,close_s,corrections\nlive,1,31,2\ncomplete,6,38,0\nlive,2,33,1\ncomplete,7,40,1\nlive,1,35,3\ncomplete,5,49,1\nlive,2,37,2\ncomplete,6,41,0\n","proposal":{"line":4,"quote":"主管关心的是工单多久才能关闭。","question":"即使要多改几次，提前看到文字能让客服更快关单吗？","left":"live","right":"complete","hypotheses":[{"name":"早点审阅，复制前就能纠错","prediction":{"first_text_s":"lt","close_s":"lt","corrections":"lt"}},{"name":"虽然多改几次，整体还是更快","prediction":{"first_text_s":"lt","close_s":"lt","corrections":"gt"}},{"name":"客服等到文字稳定后才复制","prediction":{"first_text_s":"lt","close_s":"eq","corrections":"eq"}},{"name":"返工比提前开始省下的时间更长","prediction":{"first_text_s":"lt","close_s":"gt","corrections":"gt"}}]},"unexpected":"group,first_text_s,close_s,corrections\nlive,9,52,2\ncomplete,6,38,0\nlive,9,47,1\ncomplete,7,40,1\nlive,9,60,3\ncomplete,5,49,1\nlive,9,53,2\ncomplete,6,41,0\n"}}
  const sample = (lang = 'en') => structuredClone(fixtures[lang === 'zh' ? 'zh' : 'en'])

  function rank(metrics, hypotheses, active, prefer) {
    const choices = metrics.map(metric => {
      // Each new prediction separates this scenario from earlier ones voting differently.
      const counts = {lt: 0, eq: 0, gt: 0}
      let score = 0
      for (const [position, i] of active.entries()) {
        const vote = hypotheses[i].prediction[metric]
        if (typeof vote !== 'string' || !Object.hasOwn(counts, vote)) throw new Error('Missing or invalid prediction for ' + metric)
        score += position - counts[vote]
        counts[vote]++
      }
      return {metric, score}
    })
    // Stable sort keeps CSV header order when neither score nor preference breaks a tie.
    return choices.sort((a, b) => b.score - a.score || Number(b.metric === prefer) - Number(a.metric === prefer))
  }

  function measure(proposal, schema, metric, before) {
    const {left, right, hypotheses} = proposal
    const result = lab.check(schema, {metric, left, right, relation: 'lt'})
    const observed = {'<': 'lt', '=': 'eq', '>': 'gt'}[result.observed]
    const {leftMean, rightMean, leftCount, rightCount} = result
    const after = before.filter(i => hypotheses[i].prediction[metric] === observed)
    return {metric, observed, leftMean, rightMean, leftCount, rightCount, before, after}
  }

  function audit({csv, proposal}, result) {
    const schema = lab.parse(csv)
    let remaining = result.remaining
    const used = new Set(result.steps.map(s => s.metric))
    const steps = []
    for (const metric of schema.columns) {
      if (used.has(metric)) continue
      const step = measure(proposal, schema, metric, remaining)
      steps.push(step)
      remaining = step.after
    }
    return {steps, remaining}
  }

  function run({csv, proposal}, budget = 3, prefer = '') {
    if (!Number.isInteger(budget) || budget < 0 || budget > 3) throw new Error('Use a budget from 0 to 3.')
    const {hypotheses} = proposal
    const schema = lab.parse(csv)
    let metrics = schema.columns
    let remaining = hypotheses.map((_, i) => i)
    const steps = []
    while (remaining.length > 1) {
      const choices = rank(metrics, hypotheses, remaining, prefer)
      if (!choices[0]?.score) return {steps, remaining, stop: 'indistinguishable', nextChoices: []}
      if (steps.length === budget) return {steps, remaining, stop: 'budget', nextChoices: choices}
      const {metric} = choices[0]
      const step = measure(proposal, schema, metric, remaining)
      steps.push({...step, choices})
      remaining = step.after
      metrics = metrics.filter(name => name !== metric)
    }
    return {steps, remaining, stop: remaining.length ? 'isolated' : 'contradiction', nextChoices: []}
  }

  return Object.freeze({sample, run, audit})
})()

if (typeof module !== 'undefined' && module.exports) module.exports = globalThis.CuriousSeek
