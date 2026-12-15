'use strict';

function analystMonthlyPay(amount) {
  return amount == null ? '—' : number(amount, {maximumFractionDigits: 2}) + ' ' + unit('EUR', 'month');
}

function analystFilterLabels(filters) {
  const and = ' ' + t('analyticsChatAnd') + ' ';
  const or = ' ' + t('analyticsChatOr') + ' ';
  const without = t('analyticsChatWithout') + ' ';
  const groups = filters.skill_groups;
  const expression = groups.map(({include, exclude}) => {
    const terms = [...include, ...exclude.map(skill => without + skill)];
    return terms.length > 1 && groups.length > 1 ? '(' + terms.join(and) + ')' : terms.join(and);
  }).join(or);
  return [
    filters.role && t('specialization') + ': ' + filters.role,
    filters.seniority && t('seniority') + ': ' + filters.seniority,
    expression && t('analyticsChatSkills') + ': ' + expression,
    filters.city && t('location') + ': ' + filters.city,
    filters.min_salary_eur_monthly != null && t('analyticsChatMinimumPay') + ' ≥ ' + analystMonthlyPay(filters.min_salary_eur_monthly)
  ].filter(Boolean);
}

function analystJobTable(jobs, rates, showPay) {
  const rows = jobs.map(job => [
    button(job.title || t('untitled'), () => detail(job)), job.company || '—', jobInfo(job, [job.location || '—'], 'span'),
    ...(showPay ? [analystMonthlyPay(SkillAnalytics.monthlySalaryInEuro(job, rates))] : []),
    sourceLink(job, t('sourceLink'))
  ]);
  return table([t('position'), t('company'), t('location'), ...(showPay ? [t('analyticsChatMinimumPay')] : []), t('site')], rows);
}

function renderAnalystSearch(container, result, rates) {
  const labels = analystFilterLabels(result.filters);
  if (labels.length) container.append(element('p', labels.join(' · '), 'analytics-hint'));
  if (result.jobs.length) container.append(analystJobTable(result.jobs, rates, result.filters.min_salary_eur_monthly != null));
}

function renderAnalystMetadata(container, title, meta) {
  const heading = element('h3', title);
  const scope = t(meta.scope === 'dashboard' ? 'analystDashboardScope' : 'analystDatasetScope');
  const source = [t(meta.kind === 'real' ? 'dataReal' : 'dataMock'), scope, meta.sites.join(', ') || '—',
    t('analystSnapshot', {date: meta.snapshot?.slice(0, 10) || '—'})].join(' · ');
  container.append(heading, element('p', source, 'analytics-hint'));
  if (meta.collectionFrom) container.append(element('p', t('analystCollection', {
    from: meta.collectionFrom, to: meta.collectionTo
  }), 'analytics-hint'));
  const labels = analystFilterLabels(meta.filters);
  if (meta.dashboard) {
    const {skills, from, to, days} = meta.dashboard;
    if (skills.length) labels.push(t('analystDashboardScope') + ' · ' + skills.join(', '));
    if (days) labels.push(t('period') + ': ' + number(days) + ' d');
    if (from || to) labels.push(t('period') + ': ' + (from || '—') + ' – ' + (to || '—'));
  }
  if (labels.length) container.append(element('p', labels.join(' · '), 'analytics-hint'));
}

function appendAnalystCards(container, items) {
  const cards = element('div', '', 'metrics analyst-kpis');
  for (const [label, value, note = ''] of items) {
    const card = element('article');
    card.append(element('span', label), element('strong', value));
    if (note) card.append(element('small', note));
    cards.append(card);
  }
  container.append(cards);
}

function appendAnalystSources(container, jobs, rates, showPay = false) {
  if (!jobs.length) return;
  const details = element('details', '', 'analyst-postings');
  details.append(element('summary', t('analystSourceList', {n: number(jobs.length)})), analystJobTable(jobs, rates, showPay));
  container.append(details);
}

function appendAnalystLimits(container, meta) {
  container.append(element('p', t('analystCoverage'), 'analytics-hint'));
  container.append(element('p', t('analystRankQuality', {excluded: number(meta.excludedCount)}), 'analytics-hint'));
}

function renderSalaryBars(container, distribution) {
  bars(container, distribution.map(row => [
    row.from === row.to ? number(row.from, {maximumFractionDigits: 2})
      : number(row.from, {maximumFractionDigits: 2}) + '–' + number(row.to, {maximumFractionDigits: 2}),
    row.count
  ]), Math.max(1, ...distribution.map(row => row.count)));
}

function renderAnalystDemand(container, result, rates) {
  const {target, metadata: meta, kpis, charts, jobs} = result;
  renderAnalystMetadata(container, t('analystDemandTitle', {skill: target}), meta);
  container.append(element('p', t('analystSummary', {
    skill: target, count: number(kpis.count), total: number(meta.sampleCount)
  }), 'analyst-summary'));
  appendAnalystCards(container, [
    [t('matchingJobs'), number(kpis.count), t('outOfJobs', {n: number(meta.sampleCount)})],
    [t('demandShare'), kpis.share == null ? '—' : number(kpis.share, {style: 'percent', maximumFractionDigits: 1}), t('withinChecked')],
    [t('medianMinimum'), analystMonthlyPay(kpis.median), t('salaryCoverageShort', {n: number(kpis.salaryCount), total: number(kpis.count)})],
    [t('analystEmployers'), number(kpis.companies), '']
  ]);
  if (kpis.count) {
    const chartGrid = element('div', '', 'analyst-chart-grid');
    function addChart(title, entries, note = '') {
      const panel = element('section', '', 'panel analyst-chart');
      const content = element('div');
      panel.append(element('h4', title));
      if (note) panel.append(element('p', note, 'analytics-hint'));
      panel.append(content);
      bars(content, entries, kpis.count);
      chartGrid.append(panel);
    }
    const rows = values => values.map(({name, count}) => [name === 'unknown' ? t('unknown') : name, count]);
    addChart(t(charts.typedOnly ? 'analystRelatedTech' : 'relatedSkills'), rows(charts.related),
      t(charts.typedOnly ? 'analystTypedOnly' : 'analystTypesMissing'));
    addChart(t('skillPresenceTitle'), [
      [t('analystRequiredOnly'), charts.presence.requiredOnly], [t('analystNiceOnly'), charts.presence.niceOnly],
      [t('analystBoth'), charts.presence.both]
    ]);
    addChart(t('location'), rows(charts.cities));
    addChart(t('seniority'), rows(charts.seniority));
    addChart(t('specialization'), rows(charts.specializations));
    addChart(t('analystLevelOrigin'), [
      [t('analystLevelTitle'), charts.provenance.title], [t('analystLevelExperience'), charts.provenance.experience],
      [t('unknown'), charts.provenance.unknown]
    ]);
    container.append(chartGrid);
    if (charts.related.length) container.append(element('p', t('analystRelatedConclusion', {
      skill: charts.related[0].name, count: number(charts.related[0].count)
    }), 'analyst-summary'));
    if (!kpis.salaryCount) container.append(element('p', t('noSalaryData'), 'analytics-hint'));
    appendAnalystSources(container, jobs, rates, true);
  } else {
    container.append(element('p', t(meta.sampleCount ? 'analystZero' : 'analystEmptyScope'), 'analytics-empty'));
  }
  container.append(element('p', t('analystCoverage'), 'analytics-hint'));
  container.append(element('p', t('analystQuality', {
    excluded: number(meta.excludedCount), target: number(meta.targetExcluded)
  }), 'analytics-hint'));
}

function renderAnalystRanking(container, result, rates) {
  const {ranking, rows, metadata: meta, coverage, jobs} = result;
  const categories = {all: 'analystRankAll', technology: 'analystRankTech',
    human_language: 'analystRankLanguage', soft_skill: 'analystRankSoft'};
  renderAnalystMetadata(container, t('analystRankTitle', {
    n: number(ranking.limit), category: t(categories[ranking.skill_type])
  }), meta);
  container.append(element('p', t('analystRankSample', {
    n: number(meta.sampleCount), shown: number(rows.length), available: number(coverage.categoryCount)
  }), 'analyst-summary'));
  if (rows.length) {
    container.append(element('p', t('analystRankLeading', {
      skill: rows[0].name, n: number(rows[0].count),
      share: number(rows[0].share, {style: 'percent', maximumFractionDigits: 1})
    }), 'analyst-summary'));
    const chart = element('div');
    bars(chart, rows.map(row => [row.name, row.count]), meta.sampleCount);
    container.append(chart);
    const evidence = element('section', '', 'analyst-answer');
    container.append(table(['#', t('analystRankSkill'), t('matchingJobs'), t('demandShare'),
      t('required_skills'), t('nice_to_have_skills')], rows.map((row, index) => [
      number(index + 1), button(row.name, () => {
        const matching = SkillAnalytics.matchingJobs(jobs, [row.name]);
        evidence.replaceChildren(element('h4', row.name + ' · ' + t('analystSourceList', {n: number(matching.length)})),
          analystJobTable(matching, rates, false));
      }), number(row.count), number(row.share, {style: 'percent', maximumFractionDigits: 1}),
      number(row.required), number(row.nice)
    ])));
    container.append(element('p', t('analystRankOverlap'), 'analytics-hint'), evidence);
    appendAnalystSources(container, jobs, rates);
  } else {
    container.append(element('p', t(meta.sampleCount ? 'analystRankEmpty' : 'analystEmptyScope'), 'analytics-empty'));
  }
  container.append(element('p', t('analystRankTypes', {known: number(coverage.known), unknown: number(coverage.unknown)}), 'analytics-hint'));
  appendAnalystLimits(container, meta);
}

function renderAnalystSalary(container, result, rates) {
  const {metadata: meta, salary, distribution, groups, jobs} = result;
  const n = salary?.count ?? 0;
  renderAnalystMetadata(container, t('analystSalaryTitle'), meta);
  container.append(element('p', t('analystSalaryBasis', {n: number(n), total: number(meta.sampleCount)}), 'analyst-summary'));
  appendAnalystCards(container, [
    [t('matchingJobs'), number(meta.sampleCount)],
    [t('salarySample'), number(n), t('excludedPay') + ': ' + number(meta.sampleCount - n)],
    [t('medianMinimum'), analystMonthlyPay(salary?.median)],
    [t('analystSalaryMean'), analystMonthlyPay(salary?.mean)]
  ]);
  if (salary) {
    container.append(element('p', t('salaryRange', {p25: number(salary.p25, {maximumFractionDigits: 2}),
      p75: number(salary.p75, {maximumFractionDigits: 2}), unit: unit('EUR', 'month')}), 'analyst-summary'));
    const chart = element('div');
    container.append(element('h4', t('salaryDistribution')), chart);
    renderSalaryBars(chart, distribution);
    container.append(element('p', t('analystSalaryConverted', {n: number(salary.derivedCount)}), 'analytics-hint'));
    if (n < 5) container.append(element('p', t('analystSmallSalary'), 'analytics-hint'));
    for (const [field, rows] of Object.entries(groups)) {
      container.append(element('h4', t(field)));
      container.append(table([t('groupColumn'), t('matchingJobs'), t('salarySample'), t('medianMinimum'), t('middleRange')], rows.map(row => [
        row.name === 'unknown' ? t('unknown') : row.name, number(row.total), number(row.count) + '/' + number(row.total),
        analystMonthlyPay(row.median), row.count ? analystMonthlyPay(row.p25) + ' – ' + analystMonthlyPay(row.p75) : '—'
      ])));
    }
  } else container.append(element('p', t(meta.sampleCount ? 'noSalaryData' : 'analystEmptyScope'), 'analytics-empty'));
  appendAnalystSources(container, jobs, rates, true);
  appendAnalystLimits(container, meta);
}

function renderAnalystComparison(container, result, rates) {
  const {metadata: meta, rows, overlap, jobs} = result;
  const [first, second] = rows;
  const isProfile = result.kind === 'profile_comparison';
  const bothLabel = t(isProfile ? 'analystBothRoles' : 'analystBothSkills');
  const matchProfile = (subset, name) => isProfile
    ? SkillAnalytics.filterProfile(subset, {role: name}) : SkillAnalytics.matchingJobs(subset, [name]);
  renderAnalystMetadata(container, t(isProfile ? 'analystProfileTitle' : 'analystComparisonTitle', {a: first.name, b: second.name}), meta);
  const share = value => value == null ? '—' : number(value, {style: 'percent', maximumFractionDigits: 1});
  appendAnalystCards(container, [
    [first.name, number(first.count), share(first.share)],
    [second.name, number(second.count), share(second.share)],
    [t('analystOverlap'), number(overlap.both)],
    [t('analystEligible'), number(meta.sampleCount)]
  ]);
  if (meta.sampleCount) {
    const chart = element('div');
    container.append(chart);
    bars(chart, rows.map(row => [row.name, row.count]), meta.sampleCount);
    const evidence = element('section', '', 'analyst-answer');
    container.append(table([t(isProfile ? 'specialization' : 'analystRankSkill'), t('matchingJobs'), t('demandShare'),
      t('analystEmployers'), t('medianMinimum'), t('salarySample')], rows.map(row => [
      button(row.name, () => {
        const matching = matchProfile(jobs, row.name);
        evidence.replaceChildren(element('h4', row.name + ' · ' + t('analystSourceList', {n: number(matching.length)})),
          analystJobTable(matching, rates, true));
      }), number(row.count), share(row.share), number(row.companies),
      analystMonthlyPay(row.median), number(row.salaryCount) + '/' + number(row.count)
    ])));
    container.append(element('p', t(isProfile ? 'analystProfileNote' : 'analystComparisonNote'), 'analytics-hint'), evidence);
    if (rows.some(row => row.salaryCount > 0 && row.salaryCount < 5)) container.append(element('p', t('analystSmallSalary'), 'analytics-hint'));
    const overlapChart = element('div');
    container.append(element('h4', t('analystOverlap')), overlapChart);
    bars(overlapChart, [
      [t('analystOnly', {skill: first.name}), overlap.firstOnly],
      [t('analystOnly', {skill: second.name}), overlap.secondOnly],
      [bothLabel, overlap.both],
      [t(isProfile ? 'analystNeitherRole' : 'analystNeither'), overlap.neither]
    ], meta.sampleCount);
    if (first.count !== second.count) {
      const leading = first.count > second.count ? first : second;
      container.append(element('p', t('analystComparisonLeading', {
        skill: leading.name, n: number(Math.abs(first.count - second.count)),
        pp: number(100 * Math.abs(first.share - second.share), {maximumFractionDigits: 1})
      }), 'analyst-summary'));
    } else container.append(element('p', t(isProfile ? 'analystProfileTie' : 'analystComparisonTie'), 'analyst-summary'));
    if (overlap.both) {
      container.append(button(bothLabel + ' · ' + number(overlap.both), () => {
        const matching = matchProfile(matchProfile(jobs, first.name), second.name);
        evidence.replaceChildren(element('h4', bothLabel), analystJobTable(matching, rates, true));
      }));
    }
    if (isProfile) {
      const chartGrid = element('div', '', 'analyst-chart-grid');
      for (const [index, profile] of result.details.entries()) {
        const row = rows[index];
        const card = element('section', '', 'panel analyst-chart');
        const skillsChart = element('div'), levelChart = element('div');
        card.append(element('h4', profile.name + ' · ' + t('relatedSkills')), skillsChart);
        bars(skillsChart, profile.topSkills.map(skill => [skill.name, skill.count]), row.count);
        card.append(element('h4', t('seniority')), levelChart);
        bars(levelChart, profile.seniority.map(level => [level.name === 'unknown' ? t('unknown') : level.name, level.count]), row.count);
        card.append(element('p', t('analystRemoteCount', {n: number(profile.remoteCount), total: number(row.count)}), 'analytics-hint'));
        if (row.salaryCount) card.append(element('p', t('salaryRange', {
          p25: number(profile.p25, {maximumFractionDigits: 2}), p75: number(profile.p75, {maximumFractionDigits: 2}),
          unit: unit('EUR', 'month')
        }), 'analytics-hint'));
        chartGrid.append(card);
      }
      container.append(chartGrid);
    }
    appendAnalystSources(container, jobs, rates, true);
  } else container.append(element('p', t('analystEmptyScope'), 'analytics-empty'));
  appendAnalystLimits(container, meta);
}

function renderAnalystRelationships(container, result, rates) {
  const {metadata: meta, anchors, anchorCount, ranking, rows, coverage, jobs} = result;
  const categories = {all: 'analystRankAll', technology: 'analystRankTech',
    human_language: 'analystRankLanguage', soft_skill: 'analystRankSoft'};
  const percent = value => value == null ? '—' : number(value, {style: 'percent', maximumFractionDigits: 1});
  renderAnalystMetadata(container, t('analystRelationshipsTitle', {skills: anchors.join(' + ')}), meta);
  appendAnalystCards(container, [
    [t('analystEligible'), number(meta.sampleCount)],
    [t('analystAnchorCount'), number(anchorCount), percent(meta.sampleCount ? anchorCount / meta.sampleCount : null)],
    [t('analystRankSkill'), number(rows.length), t(categories[ranking.skill_type])],
    [t('analystRelationshipAvailable'), number(coverage.categoryCount)]
  ]);
  if (rows.length) {
    container.append(element('p', t('analystRelationshipLeading', {
      skill: rows[0].name, n: number(rows[0].count), total: number(anchorCount), share: percent(rows[0].confidence)
    }), 'analyst-summary'));
    const chart = element('div');
    bars(chart, rows.map(row => [row.name, row.count]), anchorCount);
    container.append(chart);
    const evidence = element('section', '', 'analyst-answer');
    container.append(table(['#', t('analystRankSkill'), t('matchingJobs'), t('analystConditionalShare'),
      t('analystBaselineShare'), t('analystSupport'), t('analystLift')], rows.map((row, index) => [
      number(index + 1), button(row.name, () => {
        const matching = SkillAnalytics.matchingJobs(jobs, [row.name]);
        evidence.replaceChildren(element('h4', anchors.join(' + ') + ' + ' + row.name + ' · ' + t('analystSourceList', {n: number(matching.length)})),
          analystJobTable(matching, rates, false));
      }), number(row.count), percent(row.confidence),
      percent(row.baseShare) + ' (' + number(row.baseCount) + '/' + number(meta.sampleCount) + ')',
      percent(row.support), number(row.lift, {maximumFractionDigits: 2}) + '×'
    ])));
    container.append(element('p', t('analystRelationshipNote'), 'analytics-hint'), evidence);
  } else {
    container.append(element('p', t(!meta.sampleCount ? 'analystEmptyScope'
      : !anchorCount ? 'analystNoAnchors' : 'analystRankEmpty'), 'analytics-empty'));
  }
  if (anchorCount > 0 && anchorCount < 5) container.append(element('p', t('analystSmallAnchors'), 'analytics-hint'));
  container.append(element('p', t('analystRelationshipTypes', {n: number(coverage.unknown)}), 'analytics-hint'));
  appendAnalystSources(container, jobs, rates);
  container.append(element('p', t('analystRelationshipQuality', {n: number(meta.targetExcluded)}), 'analytics-hint'));
  appendAnalystLimits(container, meta);
}

function renderAnalystResult(container, result, rates) {
  if (result.kind === 'skill_demand') renderAnalystDemand(container, result, rates);
  else if (result.kind === 'top_skills') renderAnalystRanking(container, result, rates);
  else if (result.kind === 'salary_analytics') renderAnalystSalary(container, result, rates);
  else if (['skill_comparison', 'profile_comparison'].includes(result.kind)) renderAnalystComparison(container, result, rates);
  else if (result.kind === 'skill_relationships') renderAnalystRelationships(container, result, rates);
  else renderAnalystSearch(container, result, rates);
}
