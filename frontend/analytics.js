'use strict';
/*
 * Analytics section: shared filter, sticky tab bar and one render function per tab.
 * Loaded before app.js; it only defines things. app.js calls initAnalytics() once its own
 * globals ($, element, bars, rank, ...) exist, and renderAnalytics() on every update.
 */

const ANALYTICS_TABS = ['overview', 'skills', 'trends', 'links', 'pay', 'market', 'esco', 'forecast'];
const analyticsFields = ['specialization', 'seniority', 'location', 'company_size'];
const SENIORITY_ORDER = ['junior', 'medior', 'senior', 'lead'];
const SMALL_SAMPLE = 30;

const ANALYTICS_MESSAGES = {
  en: {
    analyticsIntro: 'Skills, pay and demand across the collected IT postings. The filter applies to every tab.',
    analyticsFilters: 'Analysis filter', analyticsSections: 'Analytics sections', editFilters: 'Change filter',
    tabOverview: 'Market overview', tabSkills: 'Skills', tabTrends: 'Trends', tabLinks: 'Skill links',
    tabPay: 'Pay', tabMarket: 'Market', tabEsco: 'ESCO', tabForecast: 'Forecast', soon: 'soon',
    workForm: 'Work form', remoteOnly: 'Remote / hybrid', officeOnly: 'On site',
    sampleSmall: 'Only {n} postings match. Treat these numbers as indicative.',
    sampleNone: 'No postings match this filter.', sampleOf: 'n = {n}',
    medianPay: 'Median advertised minimum pay', perMonthEur: 'EUR / month',
    topSkills: 'Most requested skills', highlights: 'Key findings', jumpTitle: 'Explore further',
    hlSkill: '{skill} is required in {pct} of the postings.',
    hlSpec: '{spec} is the largest specialisation ({pct}).',
    hlPay: 'Median advertised minimum pay is {amount} EUR per month ({n} postings state pay).',
    hlRemote: '{pct} of the postings allow remote or hybrid work.',
    jumpSkills: 'Top skill', jumpPay: 'Median pay', jumpMarket: 'Busiest city', jumpTrends: 'History covers',
    days: '{n} d', noData: 'no data',
    qualityTitle: 'Data quality', qualityText: '{n} postings ({pct}) are flagged for review. The extraction is automatic and can contain errors.',
    trendsNote: 'The history covers {days} day(s) since the first collected snapshot. Real trends need weeks of data.',
    payBy: 'Median pay by group', payByNote: 'Median of the advertised minimum, EUR per month, only postings that state it.',
    group: 'Group', median: 'Median', postingsShort: 'Postings',
    marketCity: 'Cities', marketCompany: 'Employers', marketSize: 'Company size', marketForm: 'Work form',
    soonLinksTitle: 'Skill links', soonLinks: 'Which technologies are requested together, and what usually comes next to a given set of skills.',
    soonEscoTitle: 'ESCO mapping', soonEsco: 'Coverage of the official ESCO occupations and skills, and skills that could not be mapped.',
    soonForecastTitle: 'Forecast', soonForecast: 'Demand outlook. It needs several weeks of collected history.',
    inDevelopment: 'In development'
  },
  uk: {
    analyticsIntro: 'Навички, зарплати й попит за зібраними IT-вакансіями. Фільтр діє на всіх вкладках.',
    analyticsFilters: 'Фільтр аналізу', analyticsSections: 'Розділи аналітики', editFilters: 'Змінити фільтр',
    tabOverview: 'Огляд ринку', tabSkills: 'Навички', tabTrends: 'Тренди', tabLinks: 'Зв’язки навичок',
    tabPay: 'Зарплати', tabMarket: 'Ринок', tabEsco: 'ESCO', tabForecast: 'Прогноз', soon: 'скоро',
    workForm: 'Форма роботи', remoteOnly: 'Віддалено / гібрид', officeOnly: 'В офісі',
    sampleSmall: 'Підходить лише {n} вакансій. Ці цифри лише орієнтовні.',
    sampleNone: 'За цим фільтром вакансій немає.', sampleOf: 'n = {n}',
    medianPay: 'Медіана оголошеного мінімуму', perMonthEur: 'EUR / міс.',
    topSkills: 'Найпопулярніші навички', highlights: 'Головні висновки', jumpTitle: 'Дивитись детальніше',
    hlSkill: '{skill} потрібна у {pct} вакансій.',
    hlSpec: '{spec} — найбільша спеціалізація ({pct}).',
    hlPay: 'Медіана оголошеного мінімуму — {amount} EUR на місяць ({n} вакансій із зарплатою).',
    hlRemote: '{pct} вакансій дозволяють віддалену або гібридну роботу.',
    jumpSkills: 'Топ-навичка', jumpPay: 'Медіана зарплати', jumpMarket: 'Найбільше вакансій', jumpTrends: 'Історія охоплює',
    days: '{n} дн.', noData: 'немає даних',
    qualityTitle: 'Якість даних', qualityText: '{n} вакансій ({pct}) позначено для перевірки. Витягування даних автоматичне й може містити помилки.',
    trendsNote: 'Історія охоплює {days} дн. від першого зібраного знімка. Для справжніх трендів потрібні тижні даних.',
    payBy: 'Медіана зарплати за групами', payByNote: 'Медіана оголошеного мінімуму, EUR на місяць, лише вакансії із зарплатою.',
    group: 'Група', median: 'Медіана', postingsShort: 'Вакансії',
    marketCity: 'Міста', marketCompany: 'Роботодавці', marketSize: 'Розмір компанії', marketForm: 'Форма роботи',
    soonLinksTitle: 'Зв’язки навичок', soonLinks: 'Які технології потрібні разом і що зазвичай додається до заданого набору навичок.',
    soonEscoTitle: 'Мапінг на ESCO', soonEsco: 'Покриття офіційних професій і навичок ESCO та навички, які не вдалося зіставити.',
    soonForecastTitle: 'Прогноз', soonForecast: 'Прогноз попиту. Потрібна історія за кілька тижнів збору.',
    inDevelopment: 'У розробці'
  },
  sk: {
    analyticsIntro: 'Zručnosti, mzdy a dopyt v zozbieraných IT ponukách. Filter platí pre všetky záložky.',
    analyticsFilters: 'Filter analýzy', analyticsSections: 'Sekcie analytiky', editFilters: 'Zmeniť filter',
    tabOverview: 'Prehľad trhu', tabSkills: 'Zručnosti', tabTrends: 'Trendy', tabLinks: 'Väzby zručností',
    tabPay: 'Mzdy', tabMarket: 'Trh', tabEsco: 'ESCO', tabForecast: 'Prognóza', soon: 'čoskoro',
    workForm: 'Forma práce', remoteOnly: 'Na diaľku / hybridne', officeOnly: 'V kancelárii',
    sampleSmall: 'Vyhovuje iba {n} ponúk. Tieto čísla sú len orientačné.',
    sampleNone: 'Tomuto filtru nevyhovuje žiadna ponuka.', sampleOf: 'n = {n}',
    medianPay: 'Medián zverejneného minima', perMonthEur: 'EUR / mesiac',
    topSkills: 'Najžiadanejšie zručnosti', highlights: 'Kľúčové zistenia', jumpTitle: 'Pozrieť podrobnejšie',
    hlSkill: '{skill} sa vyžaduje v {pct} ponúk.',
    hlSpec: '{spec} je najväčšia špecializácia ({pct}).',
    hlPay: 'Medián zverejneného minima je {amount} EUR mesačne ({n} ponúk uvádza mzdu).',
    hlRemote: '{pct} ponúk umožňuje prácu na diaľku alebo hybridne.',
    jumpSkills: 'Top zručnosť', jumpPay: 'Medián mzdy', jumpMarket: 'Najviac ponúk', jumpTrends: 'História zahŕňa',
    days: '{n} d', noData: 'bez údajov',
    qualityTitle: 'Kvalita údajov', qualityText: '{n} ponúk ({pct}) je označených na kontrolu. Extrakcia je automatická a môže obsahovať chyby.',
    trendsNote: 'História zahŕňa {days} dní od prvého zozbieraného snímku. Skutočné trendy potrebujú týždne údajov.',
    payBy: 'Medián mzdy podľa skupín', payByNote: 'Medián zverejneného minima, EUR mesačne, len ponuky s mzdou.',
    group: 'Skupina', median: 'Medián', postingsShort: 'Ponuky',
    marketCity: 'Mestá', marketCompany: 'Zamestnávatelia', marketSize: 'Veľkosť firmy', marketForm: 'Forma práce',
    soonLinksTitle: 'Väzby zručností', soonLinks: 'Ktoré technológie sa vyžadujú spolu a čo zvyčajne pribudne k danej sade zručností.',
    soonEscoTitle: 'Mapovanie na ESCO', soonEsco: 'Pokrytie oficiálnych povolaní a zručností ESCO a zručnosti, ktoré sa nepodarilo priradiť.',
    soonForecastTitle: 'Prognóza', soonForecast: 'Výhľad dopytu. Vyžaduje históriu z niekoľkých týždňov zberu.',
    inDevelopment: 'V príprave'
  }
};
for (const [code, messages] of Object.entries(ANALYTICS_MESSAGES)) Object.assign(MESSAGES[code], messages);

function analyticsTab(value) {
  return ANALYTICS_TABS.includes(value) ? value : 'overview';
}

function analyticsMatches(job) {
  const form = $('a-form').value;
  return analyticsFields.every(field => !$('a-' + field).value || job[field] === $('a-' + field).value)
    && (!form || (form === 'remote' ? Boolean(job.remote) : !job.remote));
}

function populateAnalyticsFilters() {
  for (const field of analyticsFields.filter(field => field !== 'company_size')) {
    const select = $('a-' + field);
    const selected = select.value;
    const values = new Set(baseJobs.map(job => job[field]).filter(Boolean));
    const order = value => field === 'seniority' && SENIORITY_ORDER.includes(value) ? SENIORITY_ORDER.indexOf(value) : 99;
    select.replaceChildren(select.options[0]);
    for (const value of [...values].sort((a, b) => order(a) - order(b) || a.localeCompare(b))) {
      const option = element('option', value);
      option.value = value;
      select.append(option);
    }
    select.value = values.has(selected) ? selected : '';
  }
}

function resetAnalyticsFilters() {
  for (const id of [...analyticsFields, 'form']) $('a-' + id).value = '';
}

function filterSummary(count) {
  const parts = [t(kind === 'real' ? 'dataReal' : 'dataMock')];
  for (const field of analyticsFields) {
    const value = $('a-' + field).value;
    if (value) parts.push(field === 'company_size' ? t(value) : value);
  }
  if ($('a-form').value) parts.push(t($('a-form').value === 'remote' ? 'remoteOnly' : 'officeOnly'));
  parts.push(t('sampleOf', {n: number(count)}));
  return parts.join(' · ');
}

function updateAnalyticsSummary(jobs) {
  $('a-summary').textContent = filterSummary(jobs.length);
  $('a-count').textContent = t('sampleOf', {n: number(jobs.length)});
  const warning = $('a-sample');
  warning.hidden = jobs.length >= SMALL_SAMPLE;
  warning.textContent = jobs.length ? t('sampleSmall', {n: number(jobs.length)}) : t('sampleNone');
}

function percent(part, whole) {
  return whole ? number(part / whole, {style: 'percent', maximumFractionDigits: 0}) : '—';
}

function medianPay(jobs) {
  const amounts = jobs.map(payPoint).filter(pay => pay && pay.currency === 'EUR' && pay.period === 'month')
    .map(pay => pay.amount);
  return {value: median(amounts), n: amounts.length};
}

function renderAnalytics(jobs) {
  updateAnalyticsSummary(jobs);
  const renderers = {overview: renderOverview, skills: renderSkills, trends: renderTrends,
    pay: renderPay, market: renderMarket};
  renderers[activeSub]?.(jobs);
}

function renderOverview(jobs) {
  const pay = medianPay(jobs);
  $('ao-count').textContent = number(jobs.length);
  $('ao-skills').textContent = number(new Set(jobs.flatMap(skillsOf)).size);
  $('ao-salary').textContent = pay.value == null ? '—' : number(Math.round(pay.value));
  $('ao-remote').textContent = percent(jobs.filter(job => job.remote).length, jobs.length);
  const skills = rank(jobs, job => job.required_skills ?? [], 10);
  bars($('ov-skills'), skills, jobs.length);
  bars($('distribution'), rank(jobs, job => [job[$('group-by').value] || t('unknown')]), jobs.length);

  const facts = [];
  if (skills.length) facts.push(t('hlSkill', {skill: skills[0][0], pct: percent(skills[0][1], jobs.length)}));
  const specs = rank(jobs, job => (job.specialization ? [job.specialization] : []), 1);
  if (specs.length) facts.push(t('hlSpec', {spec: specs[0][0], pct: percent(specs[0][1], jobs.length)}));
  if (pay.value != null) facts.push(t('hlPay', {amount: number(Math.round(pay.value)), n: number(pay.n)}));
  if (jobs.length) facts.push(t('hlRemote', {pct: percent(jobs.filter(job => job.remote).length, jobs.length)}));
  $('ov-facts').replaceChildren(...facts.map(text => element('li', text)));
  $('ov-facts').hidden = !facts.length;

  const cities = rank(jobs, job => (job.location ? [job.location] : []), 1);
  const span = state.history.length ? Math.max(1, Math.round((state.history.at(-1).at - state.history[0].at) / DAY)) : 0;
  const jumps = [
    ['skills', 'jumpSkills', skills[0]?.[0]],
    ['pay', 'jumpPay', pay.value == null ? null : number(Math.round(pay.value)) + ' EUR'],
    ['market', 'jumpMarket', cities[0]?.[0]],
    ['trends', 'jumpTrends', span ? t('days', {n: number(span)}) : null]
  ];
  $('ov-jumps').replaceChildren(...jumps.map(([tab, label, value]) => {
    const card = element('a', '', 'jump-card');
    card.href = '#/analytics/' + tab;
    card.append(element('span', t('tab' + tab[0].toUpperCase() + tab.slice(1)), 'jump-title'),
      element('strong', value ?? t('noData')), element('small', t(label)));
    return card;
  }));

  const flagged = jobs.filter(job => job.low_confidence).length;
  $('ov-quality').textContent = jobs.length
    ? t('qualityText', {n: number(flagged), pct: percent(flagged, jobs.length)}) : '';
}

function renderSkills(jobs) {
  bars($('bars'), rank(jobs, job => (rankMode === 'nice' ? job.nice_to_have_skills : job.required_skills) ?? [], 15), jobs.length);
}

function renderTrends(jobs) {
  const span = state.history.length ? Math.max(1, Math.round((state.history.at(-1).at - state.history[0].at) / DAY)) : 0;
  $('trends-note').textContent = t('trendsNote', {days: number(span)});
  renderActivity(jobs);
}

function renderPay(jobs) {
  renderPayComparison(jobs);
  const field = $('pay-group').value;
  const groups = new Map();
  for (const job of jobs) {
    const pay = payPoint(job);
    const key = job[field];
    if (!key || !pay || pay.currency !== 'EUR' || pay.period !== 'month') continue;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(pay.amount);
  }
  const order = key => field === 'seniority' && SENIORITY_ORDER.includes(key) ? SENIORITY_ORDER.indexOf(key) : 99;
  const rows = [...groups].sort((a, b) => order(a[0]) - order(b[0]) || median(b[1]) - median(a[1]))
    .map(([key, values]) => [key, number(Math.round(median(values))), number(values.length)]);
  $('pay-by').replaceChildren(rows.length
    ? table([t('group'), t('median') + ' · ' + t('perMonthEur'), t('postingsShort')], rows)
    : element('p', t('noSalaryData'), 'empty'));
}

function renderMarket(jobs) {
  bars($('market-city'), rank(jobs, job => (job.location ? [job.location] : [])), jobs.length);
  bars($('market-company'), rank(jobs, job => (job.company ? [job.company] : [])), jobs.length);
  bars($('market-size'), rank(jobs, job => [t(job.company_size || 'unknown')]), jobs.length);
  bars($('market-form'), rank(jobs, job => [t(job.remote ? 'remoteOnly' : 'officeOnly')]), jobs.length);
}

// Called from app.js showScreen(): marks the active tab everywhere and keeps the sticky bar in view.
function showAnalyticsTab(previousTab) {
  for (const tab of ANALYTICS_TABS) $('sub-' + tab).hidden = tab !== activeSub;
  for (const link of document.querySelectorAll('[data-sub]')) {
    if (link.dataset.sub === activeSub) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  $('analytics-subnav').hidden = activeScreen !== 'analytics';
  $('nav-analytics').classList.toggle('is-parent', activeScreen === 'analytics' && activeSub !== 'overview');
  if (previousTab && previousTab !== activeSub) {
    const top = $('analytics-tabs').getBoundingClientRect().top + scrollY;
    if (scrollY > top) window.scrollTo(0, top);
  }
}

function initAnalytics() {
  for (const id of [...analyticsFields, 'form']) {
    $('a-' + id).addEventListener('input', () => { if (state) renderAnalytics(baseJobs.filter(analyticsMatches)); });
  }
  $('a-reset').onclick = () => {
    resetAnalyticsFilters();
    if (state) renderAnalytics(baseJobs.filter(analyticsMatches));
  };
  $('a-edit').onclick = () => {
    window.scrollTo({top: 0, behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
    $('a-specialization').focus({preventScroll: true});
  };
  $('pay-group').onchange = () => { if (state) renderAnalytics(baseJobs.filter(analyticsMatches)); };
  // Show the filter summary inside the sticky bar once the full filter has scrolled out of view.
  new IntersectionObserver(([entry]) => {
    $('analytics-tabs').classList.toggle('is-compact', !entry.isIntersecting);
  }).observe($('analytics-filters'));
}
