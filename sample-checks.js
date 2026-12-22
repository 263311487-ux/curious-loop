// Two invented outcomes for each saved question. No observations are collected.
const SampleChecks = (() => {
  function matches(saved, item) {
    return Boolean(saved && item && Object.keys(item).length === 6 &&
      ['question', 'line', 'quote', 'prediction', 'falsifier', 'next'].every(key => saved[key] === item[key]))
  }

  function compare(sample, lang, scenario) {
    const t = (en, zh) => lang === 'zh' ? zh : en
    const first = scenario === 'A'
    if (sample === 'support') {
      const after = first ? 15 : 5
      return {
        title: t('Tickets fell 30%. Did more problems go unresolved?', '工单少了 30%，问题没解决也没提工单的人更多了吗？'),
        basis: t('100 attempts per group, one per person. Follow up with everyone after 24 hours.',
          '每组 100 人。24 小时后回访所有人，核对工单记录。'),
        groups: t(['Old link', 'New link'], ['原入口', '新入口']),
        rows: [
          [t('Tickets', '工单数'), 20, 14],
          [t('Opened help', '打开帮助页的人数'), 60, 45],
          [t('Unresolved', '未解决且未提工单的人数'), 8, after]
        ],
        metric: t('Unresolved per 100 attempts', '每百人中未解决且未提工单的人数'),
        delta: after - 8,
        next: first
          ? t('Did people who still needed help notice the new link?', '没解决问题的人里，有多少看到了新入口？')
          : t('Among people who never opened help, how many had a problem? How many still had it after 24 hours?',
              '没打开帮助页的人里，有多少遇到了问题？24 小时后还有多少没解决？')
      }
    }
    if (sample === 'reminders') {
      const cancelled = first ? 12 : 4
      const attended = 100 - 8 - cancelled
      return {
        title: t('No-shows fell from 12% to 8%. Did attendance rise?', '爽约率从 12% 降到 8%，到场的人更多了吗？'),
        basis: t('100 original bookings per group. Assume no rescheduling or replacement attendees. One comparison cannot show a lasting effect.',
          '每组 100 份原预约，假设无人改期或补位。只比较人数，未计算预测中要求的 95% 置信区间。'),
        groups: t(['Original', 'Earlier'], ['提前两小时', '提前一天']),
        rows: [
          [t('No-shows', '爽约'), 12, 8],
          [t('Advance cancellations', '提前取消'), 8, cancelled],
          [t('Attended', '原时段到场'), 80, attended]
        ],
        metric: t('Attended per 100 bookings', '每百份预约的原时段到场人数'),
        delta: attended - 80,
        next: first
          ? t('Could someone else use the slots freed by earlier cancellations?', '提前取消后，空出来的时段还来得及让别人预约吗？')
          : t('Would the gain hold across several weeks of comparable bookings?', '在可比的预约里连续观察几周，到场率还会提高吗？')
      }
    }
    if (sample === 'preview' && lang === 'zh') {
      const early = first ? 35 : 14
      return {
        title: '首帧提前了 3 秒，更多人会过早点击保存吗？',
        basis: '两组各 100 人，都在第 9 秒开放保存。每人最多计一次。',
        groups: ['原版', '新版'],
        rows: [['首帧出现（秒）', 4, 1], ['可保存（秒）', 9, 9], ['第 9 秒前点击的人数', 20, early]],
        metric: '每百人中过早点击的人数',
        delta: early - 20,
        next: first ? '显示剩余等待时间，能减少过早点击吗？' : '用户是从哪个界面提示判断出可以保存的？'
      }
    }
    if (sample === 'preview') {
      const duration = first ? 6 : 9
      return {
        title: 'What if you wait 3 seconds before saving?',
        basis: 'Use identical copies of one photo. Total time includes the wait after the preview opens. All times in seconds.',
        groups: ['Save now', 'Wait first'],
        rows: [['Wait before click', 0, 3], ['Preview open to completion', 9, 3 + duration], ['Click to completion', 9, duration]],
        metric: 'Seconds from click to completion',
        delta: duration - 9,
        next: first ? 'What work could finish during the wait without reducing the total time?'
          : 'Which steps start only after you click Save?'
      }
    }
    throw new Error('Unknown sample')
  }

  return {matches, compare}
})()

if (typeof module !== 'undefined') module.exports = SampleChecks
