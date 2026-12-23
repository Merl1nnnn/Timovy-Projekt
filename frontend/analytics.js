'use strict';
/*
 * Analytics section: shared filter, sticky tab bar and one render function per tab.
 * Loaded before app.js; it only defines things. app.js calls initAnalytics() once its own
 * globals ($, element, bars, rank, ...) exist, and renderInsights() on every update.
 */

const ANALYTICS_TABS = ['overview', 'lang', 'tech', 'human', 'skills', 'trends', 'links', 'pay', 'seniority', 'market', 'esco', 'forecast'];
const analyticsFields = ['specialization', 'seniority', 'location', 'company_size'];
const SENIORITY_ORDER = ['junior', 'medior', 'senior', 'lead'];
const SMALL_SAMPLE = 30;

const ANALYTICS_MESSAGES = {
  en: {
    insights: 'Analytics 2',
    insIntro: 'Skills, pay and demand across the collected IT postings. The filter applies to every tab.',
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
    inDevelopment: 'In development',
    humanNote: 'Preview. Needs a new parser field with the languages required from the candidate (to be agreed with the team).', humanFact: 'Key finding', humanFactText: 'English is required in — % of postings.', humanTop: 'Most requested languages', humanLevels: 'Required level', humanPick: 'Language', humanNoData: 'Data not available yet.', tabsPrev: 'Scroll tabs left', tabsNext: 'Scroll tabs right',
    tabLang: 'Programming languages',
    tabTech: 'Technologies',
    tabHuman: 'Spoken languages',
    tabSeniority: 'Seniority',
    soonLangTitle: 'Most popular programming languages',
    soonLang: 'Ranking of languages by demand. Needs a skill → category dictionary (to be agreed with the team).',
    soonTechTitle: 'Frameworks, databases, cloud and tools',
    soonTech: 'Ranking of the technical stack by popularity. Needs a skill → category dictionary (to be agreed with the team).',
    soonHumanTitle: 'Required human languages',
    soonHuman: 'Which languages (Slovak, English, German…) postings ask for. Needs a source field in the data (to be agreed with the team).',
    langSearch: 'Find a language',
    langSearchPh: 'e.g. Haskell, Elixir, Rust…',
    langSearchHint: 'Search a rare language to see its demand, pay and related skills.',
    seniorityDist: 'Postings by seniority',
    seniorityYears: 'Minimum years of experience',
    seniorityStar: '* level derived from years of experience',
    seniorityStarTip: 'The posting names no level; it is equivalent to the position shown, based on the required years of experience.'
  },
  uk: {
    insights: 'Аналітика 2',
    insIntro: 'Навички, зарплати й попит за зібраними IT-вакансіями. Фільтр діє на всіх вкладках.',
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
    inDevelopment: 'У розробці',
    humanNote: 'Макет. Потрібне нове поле в парсері з мовами, яких вимагають від кандидата (треба узгодити з командою).', humanFact: 'Ключовий висновок', humanFactText: 'Англійська потрібна у — % вакансій.', humanTop: 'Найзатребуваніші мови', humanLevels: 'Потрібний рівень', humanPick: 'Мова', humanNoData: 'Даних поки немає.', tabsPrev: 'Прокрутити вкладки ліворуч', tabsNext: 'Прокрутити вкладки праворуч',
    tabLang: 'Мови програмування',
    tabTech: 'Технології',
    tabHuman: 'Мови спілкування',
    tabSeniority: 'Рівень (seniority)',
    soonLangTitle: 'Найпопулярніші мови програмування',
    soonLang: 'Рейтинг мов за попитом. Потрібен словник «навичка → категорія» (треба узгодити з командою).',
    soonTechTitle: 'Фреймворки, бази даних, хмара й інструменти',
    soonTech: 'Рейтинг технічного стеку за популярністю. Потрібен словник «навичка → категорія» (треба узгодити з командою).',
    soonHumanTitle: 'Потрібні мови спілкування',
    soonHuman: 'Які мови (словацька, англійська, німецька…) вимагають вакансії. Потрібне окреме поле в даних (треба узгодити з командою).',
    langSearch: 'Знайти мову',
    langSearchPh: 'напр. Haskell, Elixir, Rust…',
    langSearchHint: 'Знайдіть рідкісну мову, щоб побачити попит, зарплату й суміжні навички.',
    seniorityDist: 'Вакансії за рівнем',
    seniorityYears: 'Мінімальний досвід, років',
    seniorityStar: '* рівень визначено за роками досвіду',
    seniorityStarTip: 'У вакансії рівень не вказано; вона еквівалентна показаній позиції за вимогою до років досвіду.'
  },
  sk: {
    insights: 'Analytika 2',
    insIntro: 'Zručnosti, mzdy a dopyt v zozbieraných IT ponukách. Filter platí pre všetky záložky.',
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
    inDevelopment: 'V príprave',
    humanNote: 'Náhľad. Vyžaduje nové pole v parseri s jazykmi požadovanými od kandidáta (dohodnúť s tímom).', humanFact: 'Kľúčové zistenie', humanFactText: 'Angličtina sa vyžaduje v — % ponúk.', humanTop: 'Najžiadanejšie jazyky', humanLevels: 'Požadovaná úroveň', humanPick: 'Jazyk', humanNoData: 'Údaje zatiaľ nie sú k dispozícii.', tabsPrev: 'Posunúť záložky doľava', tabsNext: 'Posunúť záložky doprava',
    tabLang: 'Programovacie jazyky',
    tabTech: 'Technológie',
    tabHuman: 'Jazykové znalosti',
    tabSeniority: 'Seniorita',
    soonLangTitle: 'Najpopulárnejšie programovacie jazyky',
    soonLang: 'Rebríček jazykov podľa dopytu. Vyžaduje slovník zručnosť → kategória (dohodnúť s tímom).',
    soonTechTitle: 'Frameworky, databázy, cloud a nástroje',
    soonTech: 'Rebríček technického stacku podľa popularity. Vyžaduje slovník zručnosť → kategória (dohodnúť s tímom).',
    soonHumanTitle: 'Požadované jazyky',
    soonHuman: 'Aké jazyky (slovenčina, angličtina, nemčina…) ponuky vyžadujú. Vyžaduje samostatné pole v dátach (dohodnúť s tímom).',
    langSearch: 'Nájsť jazyk',
    langSearchPh: 'napr. Haskell, Elixir, Rust…',
    langSearchHint: 'Vyhľadajte zriedkavý jazyk a uvidíte dopyt, mzdu a súvisiace zručnosti.',
    seniorityDist: 'Ponuky podľa seniority',
    seniorityYears: 'Minimálna prax v rokoch',
    seniorityStar: '* úroveň odvodená z rokov praxe',
    seniorityStarTip: 'Ponuka úroveň neuvádza; zodpovedá zobrazenej pozícii podľa požadovaných rokov praxe.'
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

function updateAnalyticsSummary(jobs) {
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

// Sections with their own script (languages.js, seniority.js) register here, so each can live on its own branch.
const analyticsSections = [];
function registerAnalyticsSection(render, init) {
  analyticsSections.push({render, init});
}

let insRankMode = 'required';

// The activity chart replays the whole posting history, which is slow with a large real dataset
// (tens of seconds), so it is drawn only when the Trends section is on screen and only if its inputs changed.
let insActivityJobs = [], insActivityKey = '', insTrendsVisible = false;
function scheduleInsightsActivity(jobs) {
  insActivityJobs = jobs;
  if (insTrendsVisible) runInsightsActivity();
}
function runInsightsActivity() {
  const key = [kind, state.history.length, state.anchor, $('ins-period').value, language,
    ...analyticsFields.map(field => $('a-' + field).value), $('a-form').value].join('|');
  if (key === insActivityKey) return;
  insActivityKey = key;
  renderInsightsActivity(insActivityJobs);
}

function renderInsightsActivity(jobs) {
  $('ins-activity-legend').replaceChildren();
  if (!state.history.length) {
    clearChart($('ins-activity'), element('p', t('queueEmpty'), 'empty'));
    return;
  }
  const days = Number($('ins-period').value);
  const anchor = Math.max(state.anchor, state.history.at(-1).at);
  const end = (Math.floor(anchor / DAY) + 1) * DAY;
  const start = end - days * DAY;
  const step = (days > 30 ? 7 : 1) * DAY;
  const series = [
    {key: 'active', label: t('active'), color: colors[0]},
    {key: 'added', label: t('added'), color: colors[1]},
    {key: 'updated', label: t('updatedSeries'), color: colors[2]}
  ];
  for (const item of series) {
    const key = element('span', '', 'legend-key');
    const dot = element('span', '', 'legend-dot');
    dot.style.setProperty('--series', 'var(' + item.color + ')');
    key.append(dot, item.label);
    $('ins-activity-legend').append(key);
  }
  const activityChoices = countHistory(state, start, end, step, analyticsMatches);
  if (selectedPeriod) selectedPeriod = activityChoices.find(point => point.at === selectedPeriod.at);
  const preview = element('p', '', 'activity-selection');
  const select = point => {
    selectedPeriod = point;
    visible = pageSize;
    renderPostings(jobs);
    location.hash = '/postings';
  };
  const plot = chart(activityChoices, series, {
    zero: true, select,
    preview: point => {
      preview.textContent = point ? [periodLabel(point), ...series.map(item =>
        item.label + ' ' + number(point[item.key]))].join(' · ') : '';
    }
  });
  const values = chartTable([t('date'), ...series.map(item => item.label)], activityChoices.map(point => [
    button(periodLabel(point), () => select(point)), ...series.map(item => number(point[item.key]))
  ]));
  clearChart($('ins-activity'), plot, preview, values);
}

function renderInsightsPayComparison(jobs) {
  const groups = salaryComparisons(jobs);
  $('ins-pay-comparison').replaceChildren();
  if (!groups.length) $('ins-pay-comparison').append(element('p', t('noSalaryData'), 'empty'));
  for (const {currency, period, baseline, rows} of groups) {
    const block = element('div', '', 'pay-block');
    const columns = [t('company_size'), t('salaryMinimum') + ' · ' + unit(currency, period), t('sample'), t('difference')];
    const values = rows.map(({size, count, amount, delta}) => [
      t(size), amount == null ? '—' : number(amount), number(count),
      delta == null ? '—' : size === baseline ? t('baseline')
        : element('span', number(delta / 100, {style: 'percent', maximumFractionDigits: 1, signDisplay: 'exceptZero'}), 'delta')
    ]);
    block.append(table(columns, values));
    $('ins-pay-comparison').append(block);
  }
}

function renderInsights(jobs) {
  updateAnalyticsSummary(jobs);
  for (const render of [renderOverview, renderSkills, renderTrends, renderPay, renderMarket]) render(jobs);
  for (const section of analyticsSections) section.render(jobs);
}

function renderOverview(jobs) {
  const pay = medianPay(jobs);
  $('ao-count').textContent = number(jobs.length);
  $('ao-skills').textContent = number(new Set(jobs.flatMap(skillsOf)).size);
  $('ao-salary').textContent = pay.value == null ? '—' : number(Math.round(pay.value));
  $('ao-remote').textContent = percent(jobs.filter(job => job.remote).length, jobs.length);
  const skills = rank(jobs, job => job.required_skills ?? [], 10);
  bars($('ov-skills'), skills, jobs.length);
  bars($('ins-distribution'), rank(jobs, job => [job[$('ins-group-by').value] || t('unknown')]), jobs.length);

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
    card.href = '#/insights/' + tab;
    card.append(element('span', t('tab' + tab[0].toUpperCase() + tab.slice(1)), 'jump-title'),
      element('strong', value ?? t('noData')), element('small', t(label)));
    return card;
  }));

  const flagged = jobs.filter(job => job.low_confidence).length;
  $('ov-quality').textContent = jobs.length
    ? t('qualityText', {n: number(flagged), pct: percent(flagged, jobs.length)}) : '';
}

function renderSkills(jobs) {
  bars($('ins-bars'), rank(jobs, job => (insRankMode === 'nice' ? job.nice_to_have_skills : job.required_skills) ?? [], 15), jobs.length);
}

function renderTrends(jobs) {
  const span = state.history.length ? Math.max(1, Math.round((state.history.at(-1).at - state.history[0].at) / DAY)) : 0;
  $('trends-note').textContent = t('trendsNote', {days: number(span)});
  scheduleInsightsActivity(jobs);
}

function renderPay(jobs) {
  renderInsightsPayComparison(jobs);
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

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function markActiveTab() {
  for (const link of document.querySelectorAll('#analytics-tabs [data-sub]')) {
    if (link.dataset.sub === activeSub) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  const nav = document.querySelector('#analytics-tabs .tabs'), active = nav.querySelector('[aria-current]');
  if (active) {
    const left = active.offsetLeft - (nav.clientWidth - active.offsetWidth) / 2;
    nav.scrollTo({left, behavior: reducedMotion() ? 'auto' : 'smooth'});
  }
}

function scrollToSection(tab) {
  $('sub-' + tab).scrollIntoView({behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start'});
}

// Called from app.js showScreen(): old per-tab links (#/insights/pay) scroll to the matching section.
function showAnalyticsTab(previousTab) {
  markActiveTab();
  if (activeSub !== 'overview' || previousTab) requestAnimationFrame(() => scrollToSection(activeSub));
}

// Highlights the tab whose section is currently under the sticky bar.
let tabLockUntil = 0, tabLockTimer = 0;
function updateActiveTabFromScroll() {
  if (activeScreen !== 'insights' || Date.now() < tabLockUntil) return;
  const line = $('analytics-tabs').getBoundingClientRect().bottom + 30;
  let current = ANALYTICS_TABS[0];
  for (const tab of ANALYTICS_TABS) if ($('sub-' + tab).getBoundingClientRect().top <= line) current = tab;
  if (scrollY + innerHeight >= document.documentElement.scrollHeight - 2) current = ANALYTICS_TABS.at(-1);
  if (current !== activeSub) { activeSub = current; markActiveTab(); }
}

function initAnalytics() {
  for (const id of [...analyticsFields, 'form']) {
    $('a-' + id).addEventListener('input', () => { if (state) renderInsights(baseJobs.filter(analyticsMatches)); });
  }
  $('a-reset').onclick = () => {
    resetAnalyticsFilters();
    if (state) renderInsights(baseJobs.filter(analyticsMatches));
  };
  $('a-edit').onclick = () => {
    $('analytics-filters').scrollIntoView({behavior: reducedMotion() ? 'auto' : 'smooth', block: 'start'});
    $('a-specialization').focus({preventScroll: true});
  };
  for (const mode of ['required', 'nice']) {
    $('ins-rank-' + mode).onclick = () => {
      insRankMode = mode;
      for (const other of ['required', 'nice']) {
        $('ins-rank-' + other).classList.toggle('active', other === mode);
        $('ins-rank-' + other).setAttribute('aria-pressed', String(other === mode));
      }
      if (state) renderInsights(baseJobs.filter(analyticsMatches));
    };
  }
  $('ins-group-by').onchange = () => { if (state) renderInsights(baseJobs.filter(analyticsMatches)); };
  new IntersectionObserver(([entry]) => {
    insTrendsVisible = entry.isIntersecting;
    if (insTrendsVisible && state) runInsightsActivity();
  }).observe($('sub-trends'));
  $('ins-period').onchange = () => { if (state) renderInsights(baseJobs.filter(analyticsMatches)); };
  $('pay-group').onchange = () => { if (state) renderInsights(baseJobs.filter(analyticsMatches)); };
  for (const link of document.querySelectorAll('#analytics-tabs [data-sub]')) {
    link.addEventListener('click', event => {
      event.preventDefault();
      activeSub = link.dataset.sub;
      markActiveTab();
      tabLockUntil = Infinity;
      clearTimeout(tabLockTimer);
      tabLockTimer = setTimeout(() => { tabLockUntil = 0; }, 3000);
      scrollToSection(activeSub);
      history.replaceState(null, '', activeSub === 'overview' ? '#/insights' : '#/insights/' + activeSub);
    });
  }
  // A clicked tab stays highlighted while the page scrolls to it (short sections at the page bottom can't reach the top).
  // The lock ends on any user scroll input or after a few seconds.
  const unlock = () => { tabLockUntil = 0; clearTimeout(tabLockTimer); };
  for (const type of ['wheel', 'touchstart', 'keydown']) window.addEventListener(type, unlock, {passive: true});
  let ticking = false;
  window.addEventListener('scroll', () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => { ticking = false; updateActiveTabFromScroll(); });
  }, {passive: true});
  for (const section of analyticsSections) section.init?.();
  initTabsScroller();
}

// Horizontal tab bar: arrows and edge fades show that more tabs exist; wheel and mouse drag scroll it.
function initTabsScroller() {
  const scroller = $('tabs-scroller'), nav = scroller.querySelector('.tabs');
  const update = () => {
    scroller.classList.toggle('can-left', nav.scrollLeft > 4);
    scroller.classList.toggle('can-right', nav.scrollLeft + nav.clientWidth < nav.scrollWidth - 4);
  };
  const step = direction => nav.scrollBy({left: direction * nav.clientWidth * 0.6, behavior: reducedMotion() ? 'auto' : 'smooth'});
  $('tabs-prev').onclick = () => step(-1);
  $('tabs-next').onclick = () => step(1);
  nav.addEventListener('scroll', update, {passive: true});
  window.addEventListener('resize', update);
  nav.addEventListener('wheel', event => {
    const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY;
    const atStart = nav.scrollLeft <= 0 && delta < 0, atEnd = nav.scrollLeft + nav.clientWidth >= nav.scrollWidth - 1 && delta > 0;
    if (nav.scrollWidth <= nav.clientWidth || atStart || atEnd) return;
    event.preventDefault();
    nav.scrollLeft += delta;
  }, {passive: false});
  let startX = 0, startLeft = 0, dragging = false, moved = false;
  nav.addEventListener('pointerdown', event => {
    if (event.pointerType !== 'mouse' || event.button !== 0) return;
    dragging = true; moved = false; startX = event.clientX; startLeft = nav.scrollLeft;
  });
  window.addEventListener('pointermove', event => {
    if (!dragging) return;
    const dx = event.clientX - startX;
    if (!moved && Math.abs(dx) < 5) return;
    moved = true;
    nav.classList.add('is-dragging');
    nav.scrollLeft = startLeft - dx;
  });
  window.addEventListener('pointerup', () => { dragging = false; nav.classList.remove('is-dragging'); });
  nav.addEventListener('click', event => {
    if (moved) { event.preventDefault(); event.stopImmediatePropagation(); moved = false; }
  }, true);
  nav.addEventListener('dragstart', event => event.preventDefault());
  update();
}
