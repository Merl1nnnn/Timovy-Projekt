'use strict';

const analyticsTabNames = ['demand', 'salaries', 'compare'];
let analyticsCurrentTab = 'demand', analyticsTabsInitialized = false;

function syncAnalyticsTabContext() {
  const comparing = analyticsCurrentTab === 'compare';
  $('analytics-shared-skills').hidden = comparing;
  $('skill-clear').hidden = comparing;
  $('analytics-filter-title').textContent = t(comparing ? 'sharedFilters' : 'chooseSkills');
  $('analytics-metrics').hidden = comparing;
  $('analytics-pay-coverage').hidden = comparing;
  $('analytics-empty').hidden = comparing || analyticsJobs.length > 0;
  for (const id of ['analytics-pay-currency', 'analytics-pay-period']) $(id).closest('label').hidden = comparing;
}

function setAnalyticsTab(name, focus = false) {
  analyticsCurrentTab = analyticsTabNames.includes(name) ? name : 'demand';
  for (const key of analyticsTabNames) {
    const active = key === analyticsCurrentTab;
    const tab = $('analytics-tab-' + key);
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
    $('analytics-pane-' + key).hidden = !active;
    if (active && focus) tab.focus({preventScroll: true});
  }
  syncAnalyticsTabContext();
  savePreference('skillminer-analytics-tab', analyticsCurrentTab);
  renderTheme();
}

function initAnalyticsTabs() {
  if (analyticsTabsInitialized) return;
  analyticsTabsInitialized = true;
  for (const [index, name] of analyticsTabNames.entries()) {
    const tab = $('analytics-tab-' + name);
    tab.addEventListener('click', () => setAnalyticsTab(name));
    tab.addEventListener('keydown', event => {
      let next;
      if (event.key === 'ArrowRight') next = (index + 1) % analyticsTabNames.length;
      if (event.key === 'ArrowLeft') next = (index + analyticsTabNames.length - 1) % analyticsTabNames.length;
      if (event.key === 'Home') next = 0;
      if (event.key === 'End') next = analyticsTabNames.length - 1;
      if (next != null) { event.preventDefault(); setAnalyticsTab(analyticsTabNames[next], true); }
    });
  }
  $('analytics-salary-group').addEventListener('change', renderSalaryBreakdown);
  setAnalyticsTab(readPreference('skillminer-analytics-tab'));
}

function renderAnalyticsSkillPairs() {
  const pairs = SkillAnalytics.skillPairs(analyticsJobs, {limit: 10, selected: analyticsSelected,
    hiddenTypes: analyticsHiddenPairTypes, minCount: analyticsPairMinPostings});
  const rows = pairs.map(pair => {
    const choose = button(pair.names.join(' + '), () => {
      analyticsSelected = [...new Set([...analyticsSelected, ...pair.keys])];
      analyticsVisible = 10;
      savePreference('skillminer-analytics-skills-' + kind, JSON.stringify(analyticsSelected));
      renderSkillAnalytics();
    });
    return [choose, number(pair.count), number(pair.share, {style: 'percent', maximumFractionDigits: 1})];
  });
  $('analytics-skill-pairs').replaceChildren(rows.length
    ? table([t('skillPairColumn'), t('matchingJobs'), t('sampleShare')], rows)
    : element('p', t('noPairData'), 'analytics-hint'));
}

function renderAnalyticsCompanies() {
  const companies = SkillAnalytics.companyRanking(analyticsJobs);
  const rows = companies.map(company => [company.name, number(company.count), number(company.share, {style: 'percent', maximumFractionDigits: 1})]);
  $('analytics-top-companies').replaceChildren(rows.length
    ? table([t('company'), t('companyPostingsColumn'), t('sampleShare')], rows)
    : element('p', t('noEmployerData'), 'analytics-hint'));
}

function renderSkillPresence() {
  const skills = SkillAnalytics.catalog(analyticsJobs, {types: analyticsSkillType ? [analyticsSkillType] : []}).slice(0, 10);
  const counts = {required: new Map(), nice: new Map()};
  for (const job of analyticsJobs) {
    for (const [category, field] of [['required', 'required_skills'], ['nice', 'nice_to_have_skills']]) {
      for (const skill of SkillAnalytics.skillsOf({required_skills: job[field]})) {
        const key = comparisonSkillKey(skill);
        counts[category].set(key, (counts[category].get(key) || 0) + 1);
      }
    }
  }
  const describe = count => number(count) + ' · ' + number(count / analyticsJobs.length, {style: 'percent', maximumFractionDigits: 1});
  const rows = skills.map(skill => [skill.name, describe(counts.required.get(skill.key) || 0), describe(counts.nice.get(skill.key) || 0)]);
  $('analytics-skill-presence').replaceChildren(rows.length
    ? table([t('demandSkillsColumn'), t('demandRequiredColumn'), t('demandNiceColumn')], rows)
    : element('p', t('noSkillsFound'), 'analytics-hint'));
}

function renderSalaryBreakdown() {
  const options = analyticsSalaryOptions();
  const field = $('analytics-salary-group').value;
  const groups = SkillAnalytics.groupedSalary(analyticsJobs, field, options);
  const name = group => group === 'unknown' ? t('unknownGroup') : field === 'remote'
    ? t(group === 'remote' ? 'remoteGroup' : 'onsiteGroup') : group;
  const pay = value => value == null ? '—' : number(value, {maximumFractionDigits: 2});
  const rows = groups.map(group => [name(group.name), number(group.total), number(group.count) + '/' + number(group.total),
    pay(group.median), group.count ? pay(group.p25) + '–' + pay(group.p75) : '—', number(group.excludedCount)]);
  $('analytics-breakdown-unit').textContent = unit(options.currency, options.period);
  $('analytics-salary-breakdown').replaceChildren(rows.length
    ? table([t('groupColumn'), t('matchingJobs'), t('salarySample'), t('medianMinimum'), t('middleRange'), t('excludedPay')], rows)
    : element('p', t('noBreakdownData'), 'analytics-hint'));
}

function renderProfileSensitivity() {
  const catalog = SkillAnalytics.catalog(comparisonScope);
  const skillName = key => catalog.find(skill => skill.key === key)?.name || key;
  const first = comparisonState.profiles['profile-a'].skills;
  const second = comparisonState.profiles['profile-b'].skills;
  const difference = element('div', '', 'profile-skill-differences');
  difference.append(element('h4', t('profileSkillDifferences')), element('p', t('sharedProfileSkills') + ': ' +
    (first.filter(key => second.includes(key)).map(skillName).join(', ') || t('noSelectedSkills')), 'analytics-hint'));
  const sections = [difference];
  for (const [prefix, label] of [['profile-a', 'profileA'], ['profile-b', 'profileB']]) {
    const profile = comparisonState.profiles[prefix];
    const baseline = SkillAnalytics.filterProfile(comparisonScope, profile).length;
    const rows = profile.skills.map(key => {
      const without = SkillAnalytics.filterProfile(comparisonScope, {...profile, skills: profile.skills.filter(skill => skill !== key)}).length;
      return [skillName(key), number(without), '+' + number(without - baseline)];
    });
    const section = element('section');
    section.append(element('h4', t(label)));
    const other = prefix === 'profile-a' ? second : first;
    section.append(element('p', t('profileOnlySkills') + ': ' +
      (profile.skills.filter(key => !other.includes(key)).map(skillName).join(', ') || t('noSelectedSkills')), 'analytics-hint'));
    section.append(rows.length ? table([t('requirementColumn'), t('availableWithout'), t('additionalMatches')], rows)
      : element('p', t('noSensitivity'), 'analytics-hint'));
    sections.push(section);
  }
  $('profiles-sensitivity').replaceChildren(...sections);
}

function renderAnalyticsPanels() {
  renderAnalyticsSkillPairs();
  renderAnalyticsCompanies();
  renderSkillPresence();
  renderSalaryBreakdown();
  syncAnalyticsTabContext();
}
