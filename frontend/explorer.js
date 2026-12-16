'use strict';

const explorerLabels = {
  inventoryHeading: ['Aktívne ponuky v uložených snímkach', 'Active postings by inventory snapshot', 'Активні вакансії за знімками', 'Aktivní nabídky podle snímků', 'Aktive Stellen je Erhebung'],
  languageNav: ['Cudzie jazyky', 'Human languages', 'Іноземні мови', 'Cizí jazyky', 'Fremdsprachen'],
  escoNav: ['Povolania ESCO', 'ESCO occupations', 'Професії ESCO', 'Povolání ESCO', 'ESCO-Berufe'],
  aiNav: ['AI analytik', 'AI Analyst', 'AI-аналітик', 'AI analytik', 'KI-Analyse'],
  excludedCount: ['+{n} na kontrolu', '+{n} for review', '+{n} на перевірці', '+{n} ke kontrole', '+{n} zu prüfen'],
  experienceEstimate: ['Odhad podľa požadovanej praxe. Úroveň nie je v názve ponuky.', 'Estimated from required experience. No level in the job title.', 'Оцінка за вимогами до досвіду. У назві рівень не вказано.', 'Odhad podle požadované praxe. Úroveň není v názvu.', 'Aus der geforderten Erfahrung abgeleitet. Keine Stufe im Titel.'],
  typeCoverage: ['Známy typ má {n} z {total} zručností.', '{n} of {total} skills have a known type.', 'Тип визначено для {n} із {total} навичок.', 'Známý typ má {n} z {total} dovedností.', 'Bekannter Typ für {n} von {total} Kompetenzen.'],
  escoSuggestions: ['Možné povolania ESCO', 'Possible ESCO occupations', 'Можливі професії ESCO', 'Možná povolání ESCO', 'Mögliche ESCO-Berufe'],
  missingPeriod: ['Obdobie mzdy chýba. Výpočet predpokladá mesačnú mzdu.', 'Pay period missing. Calculations assume monthly pay.', 'Період оплати не вказано. Для розрахунку взято місячну ставку.', 'Období mzdy chybí. Výpočet předpokládá měsíční mzdu.', 'Zeitraum fehlt. Die Berechnung geht vom Monatsgehalt aus.'],
  escoResults: ['Výsledky', 'Results', 'Результати', 'Výsledky', 'Ergebnisse'],
  escoAll: ['Všetky ponuky', 'All postings', 'Усі вакансії', 'Všechny nabídky', 'Alle Stellen'],
  escoClose: ['Podobné skóre', 'Close scores', 'Близькі оцінки', 'Podobná skóre', 'Ähnliche Werte'],
  escoNone: ['Bez návrhu', 'No suggestion', 'Без підказки', 'Bez návrhu', 'Ohne Vorschlag'],
  escoCoverage: ['{n} z {total} ponúk má návrh povolania.', '{n} of {total} postings have occupation suggestions.', 'Для {n} із {total} вакансій є підказки щодо професії.', '{n} z {total} nabídek má návrh povolání.', 'Berufsvorschläge für {n} von {total} Stellen.'],
  escoMissing: ['Katalóg povolaní nie je pripojený.', 'No occupation catalogue connected.', 'Каталог професій не підключено.', 'Katalog povolání není připojen.', 'Kein Berufskatalog verbunden.'],
  quickAnalysis: ['Priamy výpočet bez modelu', 'Direct calculation without a model', 'Прямий розрахунок без моделі', 'Přímý výpočet bez modelu', 'Direktberechnung ohne Modell'],
  samplePeriod: ['Zber vzorky', 'Sample collection', 'Збір вибірки', 'Sběr vzorku', 'Stichprobenerhebung'],
  escoScore: ['Podobnosť', 'Similarity', 'Подібність', 'Podobnost', 'Ähnlichkeit'],
  occupation: ['Povolanie', 'Occupation', 'Професія', 'Povolání', 'Beruf'],
  datedShare: ['Podiel v rámci každého dátumu záznamu (%)', 'Share within each recorded date (%)', 'Частка за кожну дату запису (%)', 'Podíl pro každé datum záznamu (%)', 'Anteil je Erfassungsdatum (%)'],
  escoMethod: ['Odhad z názvu, pracovných úloh a existujúcich väzieb zručností ESCO. Skóre meria podobnosť. Pri blízkych výsledkoch zobrazujeme viac možností.',
    'Estimates use titles, duties and available ESCO skill links. Scores measure similarity. Close candidates appear together.',
    'Оцінка враховує назву, обов’язки й наявні зв’язки навичок ESCO. Бал показує подібність. Близькі варіанти показано разом.',
    'Odhad z názvu, pracovních úkolů a existujících vazeb dovedností ESCO. Skóre měří podobnost. Blízké možnosti uvádíme spolu.',
    'Schätzung anhand von Titel, Aufgaben und vorhandenen ESCO-Verknüpfungen. Der Wert misst die Ähnlichkeit. Ähnliche Vorschläge stehen zusammen.'],
  escoEvidence: ['Podklady', 'Evidence', 'Підстави', 'Podklady', 'Belege'],
  escoCheck: ['Kontrola údajov', 'Data checks', 'Перевірка даних', 'Kontrola údajů', 'Datenprüfung'],
  checkNeeded: ['Vyžaduje kontrolu', 'Review needed', 'Потрібна перевірка', 'Vyžaduje kontrolu', 'Prüfung erforderlich'],
};
for (const [label, translations] of Object.entries(explorerLabels)) {
  ['sk', 'en', 'uk', 'cs', 'de'].forEach((code, index) => { MESSAGES[code][label] = translations[index]; });
}

let escoLimit = 20;

function jobInfo(job, fields, tag) {
  const box = element(tag, fields.filter(Boolean).join(' · '), tag === 'small' ? 'cell-note' : '');
  if (!job.seniority) return box;
  if (box.textContent) box.append(' · ');
  box.append(job.seniority);
  if (job.seniority_source === 'experience') {
    const mark = element('span', '*', 'estimated-level');
    mark.tabIndex = 0;
    mark.setAttribute('aria-label', t('experienceEstimate'));
    mark.append(element('span', t('experienceEstimate'), 'estimate-tip'));
    box.append(mark);
  }
  return box;
}

function activeSkillType() {
  if (analyticsRoute === 'technologies') return 'technology';
  if (analyticsRoute === 'languages') return 'human_language';
  return null;
}

function renderCategory() {
  const types = SkillAnalytics.skillTypes(analyticsJobs);
  const skills = SkillAnalytics.catalog(analyticsJobs);
  const query = SkillAnalytics.keyOf($('skill-search').value);
  const items = skills.filter(s => types.get(s.key) === activeSkillType() && s.key.includes(query));
  $('category-heading').textContent = t(analyticsSections[analyticsRoute]);
  $('category-coverage').textContent = t('typeCoverage', {n: types.size, total: skills.length});
  const rows = items.map(s => {
    const presence = SkillAnalytics.skillPresence(analyticsJobs, s.name);
    const bar = element('div', '', 'demand-meter');
    const meter = element('meter');
    meter.min = 0; meter.max = analyticsJobs.length; meter.value = s.count;
    meter.setAttribute('aria-label', s.name);
    bar.append(meter, number(s.count / analyticsJobs.length, {style: 'percent', maximumFractionDigits: 1}));
    const choice = button(s.name, () => selectAnalyticsSkill(s.key));
    choice.setAttribute('aria-pressed', String(analyticsSelected.includes(s.key)));
    return [choice, s.count, bar, presence.requiredOnly + presence.both, presence.niceOnly + presence.both];
  });
  $('category-rows').replaceChildren(rows.length
    ? table([t('analyticsChatSkills'), t('matchingJobs'), t('sampleShare'), t('rankRequired'), t('rankNice')], rows)
    : element('p', t('noSkillsFound'), 'empty'));
}

function conceptLink(candidate) {
  const link = element('a', escoLabel(candidate));
  if (/^http:\/\/data\.europa\.eu\/esco\/occupation\/[a-f0-9-]+$/.test(candidate.uri)) {
    link.href = candidate.uri;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
  }
  return link;
}

function renderEscoDetail(box, job) {
  const validation = job.analyst_validation;
  if (validation) {
    if (validation.status === 'review') {
      const check = element('details');
      check.append(element('summary', t('escoCheck') + ' · ' + t('checkNeeded')),
        element('p', validation.issues.join(', ') || validation.evidence?.validation_issues.join(', ')));
      box.append(check);
    }
    if (validation.missing_fields.includes('salary_period')) {
      box.append(element('p', t('missingPeriod'), 'analytics-hint'));
    }
  }
  if (!dataset?.esco?.occupations) return;
  box.append(element('h3', 'ESCO ' + dataset.esco.version));
  const candidates = job.occupation_candidates || [];
  box.append(element('p', t(candidates.length ? 'escoMethod' : 'escoNone'), 'analytics-hint'));
  for (const row of candidates) {
    const card = element('div', '', 'esco-card');
    const heading = element('div', '', 'esco-heading');
    heading.append(conceptLink(row), element('span', row.code + ' · ' + t('escoScore') + ' ' + number(row.score, {maximumFractionDigits: 4})));
    card.append(heading);
    if (row.matched_label) card.append(element('p', t('position') + ' · ' + row.matched_label));
    if (row.role_hint) card.append(element('p', t('escoEvidence') + ' · ' + row.role_hint.title + ' / ' + row.role_hint.summary));
    if (row.matched_names?.length) card.append(element('p', t('analyticsChatSkills') + ' · ' + row.matched_names.join(', ')));
    box.append(card);
  }
}

function initEsco() {
  $('esco-filters').addEventListener('click', event => {
    const open = event.currentTarget.getAttribute('aria-expanded') !== 'true';
    event.currentTarget.setAttribute('aria-expanded', String(open));
    $('skill-picker').hidden = !open;
  });
  $('esco-show').addEventListener('change', () => {
    $('esco-role').value = '';
    escoLimit = 20;
    renderEsco();
  });
  $('esco-role').addEventListener('change', () => chooseEscoRole($('esco-role').value));
  $('esco-reset').addEventListener('click', () => chooseEscoRole(''));
  $('esco-expand').addEventListener('click', event => {
    const el = event.currentTarget;
    el.setAttribute('aria-expanded', String(el.getAttribute('aria-expanded') !== 'true'));
    renderEsco();
    if (el.getAttribute('aria-expanded') === 'false') $('esco-ranking').scrollIntoView();
  });
  $('esco-sort').addEventListener('change', renderEsco);
  $('esco-more').addEventListener('click', () => { escoLimit += 20; renderEsco(); });
}

function chooseEscoRole(code) {
  $('esco-role').value = code;
  escoLimit = 20;
  renderEsco();
  const target = code ? $('esco-profile-name') : $('esco-role');
  target.focus({preventScroll: true});
  (code ? $('esco-profile') : $('esco-sample')).scrollIntoView({block: 'start'});
}

function renderEsco() {
  const active = !!dataset?.esco?.occupations;
  $('esco-controls').hidden = $('esco-postings').hidden = !active;
  $('esco-version').textContent = active ? 'ESCO ' + dataset.esco.version : '';
  $('esco-version').hidden = !active;
  $('esco-fill').parentElement.hidden = !active;
  if (!active) {
    $('esco-coverage-text').textContent = t('escoMissing');
    $('esco-profile').hidden = $('esco-ranking').hidden = true;
    $('esco-rows').replaceChildren();
    $('esco-show').replaceChildren();
    $('esco-role').replaceChildren();
    $('esco-expand').setAttribute('aria-expanded', 'false');
    escoLimit = 20;
    return;
  }
  const filters = analyticsSelected.length + ['analytics-from', 'analytics-to'].filter(id => $(id).value).length
    + Number($('period').value !== '0');
  $('esco-filters').textContent = t('filters') + (filters ? ' · ' + filters : '')
    + ($('skill-picker').hidden ? '  ▾' : '  ▴');
  const pay = analyticsSalaryOptions();
  const filter = $('esco-show').value || 'all';
  const {selected, counts, ranking} = EscoAnalytics.overview(analyticsJobs, filter, pay);
  const covered = counts.all - counts.none;
  $('esco-coverage-text').textContent = t('escoCoverage', {n: number(covered), total: number(counts.all)});
  $('esco-fill').style.width = 100 * covered / (counts.all || 1) + '%';
  const labels = {all: 'escoAll', single: 'escoSingle', close: 'escoClose', none: 'escoNone'};
  $('esco-show').replaceChildren(...Object.entries(labels).map(([key, label]) =>
    new Option(t(label) + ' · ' + number(counts[key]), key)));
  $('esco-show').value = filter;

  const select = $('esco-role');
  const chosen = ranking.find(entry => entry.role.code === select.value);
  select.replaceChildren(new Option(t('escoAllRoles'), ''), ...ranking.map(({role, count}) =>
    new Option(escoLabel(role) + ' · ' + number(count), role.code)));
  select.value = chosen?.role.code || '';
  $('esco-role-label').hidden = !ranking.length;
  renderEscoRanking(ranking, select.value, pay);

  const visible = chosen?.items || selected;
  $('esco-profile').hidden = !visible.length;
  $('esco-reset').hidden = !chosen;
  $('esco-count').textContent = t('matchingJobs') + ' · ' + number(visible.length);
  $('esco-profile-name').textContent = chosen
    ? escoLabel(chosen.role) + ' · ' + chosen.role.code : t(labels[filter]);
  if (visible.length) {
    const profile = EscoAnalytics.profile(visible, pay);
    renderEscoSalary(profile.salary, profile.size, pay);
    renderEscoLevels(profile);
    renderEscoTechnologies(profile);
  }
  const score = item => (chosen ? item.best.find(c => c.code === select.value) : item.best[0])?.score || 0;
  visible.sort((a,b) => score(b) - score(a));
  const rows = visible.slice(0, escoLimit).map(({job, best}) => {
    const names = element('div', '', 'esco-best');
    for (const candidate of best) {
      const item = element('div', '', 'esco-heading');
      item.append(conceptLink(candidate), element('span', candidate.code + ' · ' + t('escoScore') + ' ' +
        number(candidate.score, {maximumFractionDigits: 4})));
      names.append(item);
    }
    if (best.length > 1) names.append(element('small', t('escoClose'), 'flag'));
    return [button(job.title, () => detail(job)), best.length ? names : '—'];
  });
  $('esco-rows').replaceChildren(rows.length ? table([t('position'), t('occupation') + ' · ESCO'], rows)
    : element('p', t('empty'), 'empty'));
  $('esco-more').hidden = escoLimit >= visible.length;
}

function directAnalysis(skill) {
  if (analyticsChat?.status === 'analyticsChatLoading') return;
  if (analyticsChat) analyticsHistory = [...analyticsHistory, analyticsChat].slice(-10);
  const filters = {role: null, city: null, seniority: null, min_salary_eur_monthly: null, skill_groups: []};
  analyticsChat = {status: 'ready', question: t('quickAnalysis') + ' · ' + skill,
    query: {intent: 'skill_demand', scope: 'dataset', target_skills: [skill], filters}};
  renderAnalyticsChat();
}

function renderExplorer() {
  const dates = baseJobs.map(j => j.scraped_at?.slice(0,10)).filter(Boolean).sort();
  $('scope-dates').textContent = dates.length && kind === 'real'
    ? t('samplePeriod') + ' · ' + [...new Set([dates[0], dates.at(-1)])].join(' – ') : '';
  if (activeSkillType()) renderCategory();
  if (analyticsRoute === 'esco') renderEsco();
  if (analyticsRoute === 'analyst') {
    const quick = $('analyst-quick');
    quick.replaceChildren(element('span', t('quickAnalysis') + ' · ' + t('analystDatasetScope'), 'analytics-hint'));
    for (const skill of SkillAnalytics.catalog(SkillAnalytics.eligibleJobs(baseJobs)).slice(0, 5)) {
      quick.append(button(skill.name, () => directAnalysis(skill.name), 'skill-chip'));
    }
  }
  if (analyticsRoute === 'analytics') {
    renderRelationships();
    renderInventory();
  }
  $('activity-method').textContent = t(analyticsSelected.length ? 'datedShare' : 'demandMethod');
}

function renderRelationships() {
  const panel = $('related-panel');
  panel.hidden = !analyticsSelected.length || analyticsSelected.length > 3 || !analyticsJobs.length;
  if (panel.hidden) return;
  const scope = analyticsDateScope(SkillAnalytics.eligibleJobs(baseJobs));
  const results = SkillAnalytics.skillRelationships(scope, analyticsSelected, {category: 'technology', limit: 8});
  const percent = n => number(n, {style: 'percent', maximumFractionDigits: 1});
  const rows = results.rows.filter(row => row.count >= analyticsPairMinPostings).map(row => [button(row.name, () => selectAnalyticsSkill(row.key)), row.count,
    percent(row.confidence), percent(row.support), number(row.lift, {maximumFractionDigits: 2})]);
  $('related-heading').textContent = t('analystRelationshipsTitle', {skills: analyticsSelected.join(' + ')});
  $('related-rows').replaceChildren();
  if (results.jobs.length < 5) $('related-rows').append(element('p', t('analystSmallAnchors'), 'analytics-hint'));
  if (rows.length) $('related-rows').append(table([t('technologies'), t('matchingJobs'), t('analystConditionalShare'),
    t('analystSupport'), t('analystLift')], rows));
  else panel.hidden = true;
}

function renderInventory() {
  const panel = $('inventory-trend');
  panel.hidden = dataset?.snapshot_kind !== 'inventory' || !dataset.snapshot_history?.length;
  if (panel.hidden) return;
  const daily = new Map();
  for (const snapshot of [...dataset.snapshot_history, dataset]) {
    const at = Date.parse(snapshot.generated_at);
    daily.set(new Date(at).toISOString().slice(0, 10), {scraped_at: snapshot.generated_at, snapshot, at});
  }
  const rows = analyticsDateScope([...daily.values()]).map(({snapshot, at}) => {
    const current = reconcileSnapshot(snapshot, null, null, at).current;
    const eligible = SkillAnalytics.eligibleJobs(canonicalJobs(Object.values(current)));
    const count = SkillAnalytics.matchingJobs(eligible, analyticsSelected).length;
    return [dateTime(at), number(eligible.length), number(count), eligible.length
      ? number(count / eligible.length, {style: 'percent', maximumFractionDigits: 1}) : '—'];
  });
  $('inventory-series').replaceChildren(rows.length
    ? table([t('date'), t('sample'), t('matchingJobs'), t('sampleShare')], rows)
    : element('p', t('noChartData'), 'analytics-hint'));
}
