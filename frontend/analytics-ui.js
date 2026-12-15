'use strict';

let analyticsSelected = [], analyticsExpanded = false, analyticsVisible = 10;
let analyticsJobs = [], analyticsPayKey = '', analyticsSkillType = '';
// Languages, soft skills and general terms pair with almost everything; a pair in fewer postings is noise.
const analyticsHiddenPairTypes = ['human_language', 'soft_skill', 'generic'];
const analyticsPairMinPostings = 3;
let analyticsChat = null;
let analyticsHistory = [];
const analyticsChatQuestion = 'Koľko backendových ponúk spomína Python aj Docker?';
const analyticsPayId = group => group.currency + ':' + group.period;

function analyticsSalaryOptions() {
  return {convert: true, currency: $('analytics-pay-currency').value || 'EUR', period: $('analytics-pay-period').value || 'month', rates: AnalyticsFX.rates()};
}

function renderAnalyticsSalaryControls() {
  const select = $('analytics-pay-currency');
  const current = select.value || 'EUR';
  const currencies = [...new Set([...Object.keys(AnalyticsFX.rates()), current,
    ...baseJobs.map(job => job.salary_currency?.toUpperCase()).filter(value => /^[A-Z]{3}$/.test(value || ''))])].sort();
  select.replaceChildren(...currencies.map(currency => {
    const option = element('option', currency); option.value = currency; return option;
  }));
  select.value = current;
  analyticsPayKey = current + ':' + $('analytics-pay-period').value;
  $('analytics-fx-source').textContent = AnalyticsFX.date() ? t('fxSource', {date: AnalyticsFX.date()}) : t('fxUnavailable');
  $('analytics-conversion-note').textContent = t('conversionMethod');
}

function syncAnalyticsSelection() {
  const available = new Set(SkillAnalytics.catalog(baseJobs).map(skill => skill.key));
  try {
    const saved = JSON.parse(readPreference('skillminer-analytics-skills-' + kind) || '[]');
    analyticsSelected = Array.isArray(saved) ? [...new Set(saved.filter(key => typeof key === 'string' && available.has(key)))] : [];
  } catch { analyticsSelected = []; }
}

function resetAnalyticsDataset() {
  analyticsSelected = [];
  analyticsExpanded = false;
  analyticsPayKey = '';
  analyticsSkillType = '';
  analyticsVisible = 10;
  analyticsChat = null;
  analyticsHistory = [];
  $('skill-search').value = $('analytics-from').value = $('analytics-to').value = '';
}

function selectAnalyticsSkill(key) {
  analyticsSelected = analyticsSelected.includes(key)
    ? analyticsSelected.filter(value => value !== key) : [...analyticsSelected, key];
  savePreference('skillminer-analytics-skills-' + kind, JSON.stringify(analyticsSelected));
  analyticsVisible = 10;
  renderSkillAnalytics();
  [...$('skill-catalog').querySelectorAll('button')].find(node => node.dataset.skillKey === key)?.focus({preventScroll: true});
}

function renderSkillCatalog() {
  const eligible = SkillAnalytics.eligibleJobs(baseJobs);
  const scoped = analyticsDateScope(baseJobs, eligible);
  const catalog = SkillAnalytics.catalog(scoped);
  const category = activeSkillType() || analyticsSkillType;
  const counts = new Map(SkillAnalytics.catalog(SkillAnalytics.eligibleJobs(scoped)).map(s => [s.key, s.count]));
  const names = new Map(SkillAnalytics.catalog(baseJobs).map(s => [s.key, s.name]));
  const query = $('skill-search').value.normalize('NFKC').trim().toLowerCase();
  const found = catalog.filter(skill => skill.key.includes(query) && (!category || skill.type === category))
    .map(skill => ({...skill, excluded: skill.count - (counts.get(skill.key) || 0), count: counts.get(skill.key) || 0}))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
  const showAll = query || analyticsExpanded;
  const limit = activeSkillType() || analyticsRoute === 'esco' ? 8 : 14;
  const shown = showAll ? found : found.slice(0, limit);
  $('skill-catalog').replaceChildren();
  for (const skill of shown) {
    const chip = button('', () => selectAnalyticsSkill(skill.key), 'skill-chip');
    chip.dataset.skillKey = skill.key;
    chip.setAttribute('aria-pressed', String(analyticsSelected.includes(skill.key)));
    chip.append(element('span', skill.name), element('span', number(skill.count), 'skill-chip-count'));
    if (skill.excluded && (query || !skill.count)) chip.append(element('span', t('excludedCount', {n: skill.excluded})));
    $('skill-catalog').append(chip);
  }
  if (!shown.length) $('skill-catalog').append(element('p', t('noSkillsFound'), 'empty'));
  $('skill-more').hidden = !!query || found.length <= limit;
  $('skill-more').textContent = analyticsExpanded ? t('showFewerSkills') : t('showAllSkills', {n: number(found.length)});
  $('skill-more').setAttribute('aria-expanded', String(analyticsExpanded));
  $('selected-skills').replaceChildren();
  $('selected-skills').parentElement.hidden = analyticsSelected.length === 0;
  document.querySelector('[data-i18n="allSelectedSkills"]').hidden = analyticsSelected.length === 0;
  if (!analyticsSelected.length) $('selected-skills').append(element('span', t('allSkills'), 'analytics-hint'));
  for (const key of analyticsSelected) {
    const name = names.get(key) || key;
    const chip = button(name + ' ×', () => selectAnalyticsSkill(key), 'skill-chip selected');
    chip.setAttribute('aria-label', t('removeSkill', {skill: name}));
    $('selected-skills').append(chip);
  }
  $('skill-clear').disabled = !analyticsSelected.length;
}

// Skill types exist only in real postings; the control stays hidden for data without them.
function renderSkillTypeControl() {
  const present = new Set(SkillAnalytics.skillTypes(SkillAnalytics.eligibleJobs(baseJobs)).values());
  const types = SkillAnalytics.skillTypeNames.filter(type => present.has(type));
  if (!types.includes(analyticsSkillType)) analyticsSkillType = '';
  $('skill-type').replaceChildren(...['', ...types].map(type => {
    const option = element('option', t(type ? 'skillType_' + type : 'allSkillTypes'));
    option.value = type;
    option.dataset.i18n = type ? 'skillType_' + type : 'allSkillTypes';
    return option;
  }));
  $('skill-type').value = analyticsSkillType;
  $('skill-type-control').hidden = !types.length || !!activeSkillType();
}

// Null when every type is shown; otherwise a test for a skill name.
function analyticsTypeTest() {
  if (!analyticsSkillType) return null;
  const types = SkillAnalytics.skillTypes(SkillAnalytics.eligibleJobs(baseJobs));
  return name => typeof name === 'string' && types.get(comparisonSkillKey(name)) === analyticsSkillType;
}

function analyticsDateScope(jobs, reference = jobs) {
  const days = Number($('period').value);
  const dates = reference.map(SkillAnalytics.dateOf).filter(Boolean).sort();
  let from = $('analytics-from').value, to = $('analytics-to').value;
  if (days && dates.length) {
    const start = new Date(dates.at(-1) + 'T00:00:00Z');
    start.setUTCDate(start.getUTCDate() - days + 1);
    const cutoff = start.toISOString().slice(0, 10);
    from = from > cutoff ? from : cutoff;
  }
  return jobs.filter(job => {
    const date = SkillAnalytics.dateOf(job);
    return (!from && !to) || (date && (!from || date >= from) && (!to || date <= to));
  });
}

function analyticsGroup(groups) {
  return groups.find(group => analyticsPayId(group) === analyticsPayKey) || null;
}

function analyticsPlot(container, points, series, headers, rows, zero) {
  const nodes = [];
  if (!points.length || !points.some(point => series.some(item => Number.isFinite(point[item.key])))) {
    clearChart(container, element('p', t('noChartData'), 'empty'));
    return;
  }
  if (points.length === 1) nodes.push(element('p', t('singleDate'), 'analytics-hint'));
  const preview = element('p', '', 'analytics-chart-preview');
  nodes.push(chart(points, series, {zero, preview: point => {
    preview.textContent = point ? [day(point.at), ...series.map(item => item.label + ': ' + (point[item.key] == null ? '—' : number(point[item.key])))].join(' · ') : '';
  }}), preview, chartTable(headers, rows));
  clearChart(container, ...nodes);
}

function renderSkillTrend(jobs) {
  const trend = SkillAnalytics.trend(jobs, analyticsSalaryOptions());
  const totals = SkillAnalytics.trend(analyticsDateScope(SkillAnalytics.eligibleJobs(baseJobs)));
  const byDay = new Map(trend.map(p => [p.date, p.count]));
  const shares = totals.map(p => ({at: Date.parse(p.date + 'T00:00:00Z'), count: byDay.get(p.date) || 0,
    total: p.count, share: +(100 * (byDay.get(p.date) || 0) / p.count).toFixed(1)}));
  const countSeries = [{key: 'count', label: t('matchingJobs'), color: '--accent'}];
  const points = trend.map(point => ({...point, at: Date.parse(point.date + 'T00:00:00Z')}));
  if (analyticsSelected.length) {
    analyticsPlot($('activity'), shares, [{key: 'share', label: t('sampleShare') + ' (%)', color: '--accent'}],
      [t('date'), t('matchingJobs'), t('sample'), t('sampleShare')],
      shares.map(p => [day(p.at), number(p.count), number(p.total), number(p.share) + '%']), true);
  } else {
    analyticsPlot($('activity'), points, countSeries, [t('date'), t('matchingJobs')],
      points.map(point => [day(point.at), number(point.count)]), true);
  }
  const payPoints = points.map(point => ({at: point.at, ...analyticsGroup(point.salaryGroups)}));
  const paySeries = [{key: 'median', label: t('medianMinimum'), color: '--accent'},
    {key: 'p25', label: 'P25', color: '--blue'}, {key: 'p75', label: 'P75', color: '--green'}];
  analyticsPlot($('analytics-pay-trend'), payPoints, paySeries,
    [t('date'), t('medianMinimum'), 'P25', 'P75', t('sample')],
    payPoints.map(point => [day(point.at), ...['median', 'p25', 'p75', 'count'].map(key => point[key] == null ? '—' : number(point[key]))]), false);
  const kinds = new Set(analyticsDateScope(SkillAnalytics.eligibleJobs(baseJobs)).map(SkillAnalytics.dateKind));
  $('analytics-date-note').textContent = t(kinds.has('parsed') ? 'parsedDateNote' : kinds.has('scraped') ? 'scrapedDateNote' : 'publishedDateNote');
  if (kinds.has('missing')) $('analytics-date-note').textContent += ' ' + t('missingDateNote');
}

function renderAnalyticsHistogram(group) {
  const container = $('analytics-histogram');
  container.replaceChildren();
  $('analytics-pay-range').textContent = group
    ? t('salaryRange', {p25: number(group.p25), p75: number(group.p75), unit: unit(group.currency, group.period)}) : t('noSalaryData');
  if (!group) { container.append(element('p', t('noSalaryData'), 'empty')); return; }
  renderSalaryBars(container, SkillAnalytics.salaryHistogram(group));
}

function renderAnalyticsResults() {
  const options = analyticsSalaryOptions();
  const shown = analyticsJobs.slice(0, analyticsVisible);
  const rows = shown.map(job => {
    const title = button(job.title, () => detail(job));
    const stack = element('div', '', 'analytics-result-skills');
    stack.append(...SkillAnalytics.skillsOf(job).map(skill => {
      const selected = analyticsSelected.includes(skill.normalize('NFKC').toLowerCase().trim());
      return element('span', skill, 'tag' + (selected ? ' analytics-highlight' : ''));
    }));
    const pay = element('div');
    const amount = SkillAnalytics.convertedSalary(job, options);
    pay.append(element('span', amount == null ? '—' : number(amount, {maximumFractionDigits: 2}) + '+ ' + unit(options.currency, options.period)));
    pay.append(element('small', t('convertedOriginal') + ': ' + salary(job) + (salaryUnit(job) ? ' · ' + salaryUnit(job) : ''), 'cell-note'));
    const position = element('div');
    position.append(title, jobInfo(job, [job.location], 'small'));
    return [position, job.company, pay, stack];
  });
  $('analytics-results').replaceChildren(rows.length ? table([t('position'), t('company'), t('salary'), t('chooseSkills')], rows)
    : element('p', t('noSkillMatches'), 'empty'));
  $('analytics-result-count').textContent = number(analyticsJobs.length);
  $('analytics-more').hidden = analyticsVisible >= analyticsJobs.length;
}

function renderAnalyticsChat() {
  const status = $('analytics-chat-status');
  const results = $('analytics-chat-jobs');
  const message = $('analytics-chat-message');
  const history = $('analytics-chat-history');
  $('analytics-chat-submit').disabled = !state || analyticsChat?.status === 'analyticsChatLoading';
  $('analytics-chat-reset').disabled = analyticsChat === null && analyticsHistory.length === 0;
  $('analytics-chat-context').hidden = analyticsChat?.contextual !== true;
  results.replaceChildren();
  history.replaceChildren();
  message.hidden = !state || !analyticsChat;
  message.textContent = analyticsChat?.question ?? '';
  status.hidden = !state || analyticsChat === null;
  if (status.hidden) {
    status.textContent = '';
    return;
  }
  for (const entry of analyticsHistory) {
    const section = element('details');
    section.append(element('summary', entry.question));
    if (entry.result) {
      if (entry.contextual) section.append(element('p', t('analystInheritedContext'), 'analytics-hint'));
      if (entry.result.kind === 'job_search') {
        section.append(element('p', t('matchingJobs') + ': ' + number(entry.result.jobs.length)));
      }
      renderAnalystResult(section, entry.result, entry.rates);
    } else {
      section.append(element('p', t(entry.status, {question: analyticsChatQuestion})));
    }
    history.append(section);
  }
  if (analyticsChat.status !== 'ready') {
    status.textContent = t(analyticsChat.status, {question: analyticsChatQuestion});
    return;
  }
  const rates = AnalyticsFX.rates();
  const dashboardCandidates = SkillAnalytics.matchingJobs(
    analyticsDateScope(baseJobs, SkillAnalytics.eligibleJobs(baseJobs)), analyticsSelected);
  const result = AnalystModel.run(analyticsChat.query, {
    baseJobs, dashboardJobs: analyticsJobs, dashboardCandidates, rates, dataset,
    dashboardFilters: {skills: [...analyticsSelected], from: $('analytics-from').value,
      to: $('analytics-to').value, days: Number($('period').value)}
  });
  analyticsChat.result = result;
  analyticsChat.rates = rates;
  status.textContent = result.kind === 'top_skills'
    ? t('analystRankStatus', {n: number(result.rows.length)})
    : t('matchingJobs') + ': ' + number(result.jobs.length);
  renderAnalystResult(results, result, rates);
}

async function submitAnalyticsChat(event) {
  event.preventDefault();
  const question = $('analytics-chat-question').value.trim();
  if (!state || !question || analyticsChat?.status === 'analyticsChatLoading') return;
  const context = analyticsChat?.status === 'ready' ? analyticsChat.query : null;
  if (analyticsChat) analyticsHistory = [...analyticsHistory, analyticsChat].slice(-10);
  const pending = {status: 'analyticsChatLoading', question};
  analyticsChat = pending;
  renderAnalyticsChat();
  try {
    const staticSite = globalThis.location?.hostname.endsWith('.github.io');
    const response = staticSite ? {status: 405} : await fetch('api/analytics-chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(context ? {question, context} : {question}),
      signal: AbortSignal.timeout(60000)
    });
    let next;
    if ([404, 405, 501].includes(response.status)) {
      next = SkillAnalytics.matchesBackendSkillQuestion(question)
        ? {status: 'ready', query: {intent: 'job_search', scope: 'dashboard', target_skills: [], filters: {
          role: 'Backend', seniority: null, skill_groups: [{include: ['Python', 'Docker'], exclude: []}],
          city: null, min_salary_eur_monthly: null
        }}}
        : {status: 'analyticsChatStatic'};
    } else {
      if (!response.ok) throw new Error('Analytics chat backend unavailable');
      const payload = await response.json();
      const query = 'query' in payload ? payload.query : payload.filters === null ? null :
        {intent: 'job_search', scope: 'dashboard', target_skills: [], filters: payload.filters};
      if (query !== null && !AnalystModel.validQuery(query)) throw new Error('Invalid analyst query');
      next = query ? {status: 'ready', query, contextual: payload.contextual === true}
        : {status: payload.needs_context === true ? 'analystContextRequired' : 'analyticsChatUnsupported'};
    }
    if (analyticsChat === pending) analyticsChat = {question, ...next};
  } catch {
    if (analyticsChat === pending) analyticsChat = {question, status: 'analyticsChatUnavailable'};
  }
  renderAnalyticsChat();
}

function renderSkillAnalytics() {
  const eligible = SkillAnalytics.eligibleJobs(baseJobs);
  const scoped = analyticsDateScope(eligible);
  analyticsJobs = SkillAnalytics.matchingJobs(scoped, analyticsSelected);
  renderAnalyticsChat();
  renderAnalyticsSalaryControls();
  renderSkillTypeControl();
  const summary = SkillAnalytics.summarize(analyticsJobs, analyticsSalaryOptions());
  $('analytics-kind').textContent = t(kind === 'real' ? 'dataReal' : 'dataMock');
  $('analytics-quality').textContent = t('checkedScope', {n: number(eligible.length), total: number(baseJobs.length)});
  renderSkillCatalog();
  $('analytics-scope').textContent = $('analytics-from').value && $('analytics-to').value && $('analytics-from').value > $('analytics-to').value
    ? t('invalidDateRange') : t('scopeNote', {n: number(scoped.length)});
  const groups = summary.salaryGroups;
  const group = analyticsGroup(groups);
  $('analytics-count').textContent = number(summary.count);
  $('analytics-total').textContent = t('outOfJobs', {n: number(scoped.length)});
  $('analytics-share').textContent = scoped.length ? number(summary.count / scoped.length, {style: 'percent', maximumFractionDigits: 1}) : '—';
  $('analytics-median').textContent = group ? number(group.median, {maximumFractionDigits: group.period === 'hour' ? 2 : 0}) : '—';
  $('analytics-pay-sample').textContent = unit(analyticsSalaryOptions().currency, analyticsSalaryOptions().period) + ' · ' + t('salaryCoverageShort', {n: number(group?.count || 0), total: number(summary.count)});
  $('analytics-pay-coverage').textContent = t('conversionCoverage', {n: number(group?.count || 0), total: number(summary.count), excluded: number(summary.count - (group?.count || 0))});
  $('analytics-companies').textContent = number(summary.companies);
  $('analytics-remote').textContent = t('remote') + ': ' + (summary.count ? number(summary.remoteCount / summary.count, {style: 'percent', maximumFractionDigits: 0}) : '—');
  $('analytics-empty').hidden = !!summary.count;
  const typeTest = analyticsTypeTest();
  bars($('bars'), rank(analyticsJobs, job => {
    const names = (rankMode === 'nice' ? job.nice_to_have_skills : job.required_skills) ?? [];
    return typeTest ? names.filter(typeTest) : names;
  }), summary.count);
  const distributionField = $('group-by').value;
  bars($('distribution'), rank(analyticsJobs, job => [distributionField === 'remote'
    ? t(job.remote === true ? 'remoteGroup' : job.remote === false ? 'onsiteGroup' : 'unknownGroup')
    : job[distributionField] || t('unknown')]), summary.count);
  const salaryOptions = analyticsSalaryOptions();
  const convertedJobs = analyticsJobs.flatMap(job => {
    const amount = SkillAnalytics.convertedSalary(job, salaryOptions);
    return amount == null ? [] : [{...job, salary_min: amount, salary_currency: salaryOptions.currency, salary_period: salaryOptions.period}];
  });
  renderPayComparison(convertedJobs);
  renderActivity(analyticsJobs);
  renderAnalyticsHistogram(group);
  renderAnalyticsResults();
  renderSkillFunnel(scoped);
  renderSkillComparisons(scoped);
  renderAnalyticsPanels();
  renderExplorer();
}

function initSkillAnalytics() {
  initAnalyticsTabs();
  $('period').value = '0';
  $('skill-search').addEventListener('input', () => {
    renderSkillCatalog();
    if (activeSkillType()) renderCategory();
  });
  const question = $('analytics-chat-question');
  question.placeholder = analyticsChatQuestion;
  $('analytics-chat-form').addEventListener('submit', submitAnalyticsChat);
  $('analytics-chat-reset').addEventListener('click', () => {
    analyticsChat = null;
    analyticsHistory = [];
    question.value = '';
    renderAnalyticsChat();
    question.focus();
  });
  $('skill-type').addEventListener('change', event => { analyticsSkillType = event.target.value; renderSkillAnalytics(); });
  $('skill-clear').addEventListener('click', () => {
    analyticsSelected = []; analyticsVisible = 10;
    savePreference('skillminer-analytics-skills-' + kind, '[]'); renderSkillAnalytics();
  });
  $('skill-more').addEventListener('click', () => { analyticsExpanded = !analyticsExpanded; renderSkillCatalog(); });
  for (const id of ['analytics-from', 'analytics-to']) $(id).addEventListener('change', () => { analyticsVisible = 10; renderSkillAnalytics(); });
  for (const id of ['analytics-pay-currency', 'analytics-pay-period']) $(id).addEventListener('change', renderSkillAnalytics);
  AnalyticsFX.ready.then(() => { if (state) renderSkillAnalytics(); });
  $('analytics-more').addEventListener('click', () => { analyticsVisible += 10; renderAnalyticsResults(); });
}
