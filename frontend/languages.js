'use strict';
/*
 * Analytics tab "Programming languages": top languages, search of any skill (also exotic languages),
 * languages by specialisation and pay by language. Counts postings from the same filtered list as other tabs.
 */

// Short list of well-known programming languages (lower case) with common spellings → display name.
const KNOWN_LANGUAGES = new Map(Object.entries({
  'python': 'Python', 'java': 'Java', 'javascript': 'JavaScript', 'js': 'JavaScript', 'typescript': 'TypeScript',
  'ts': 'TypeScript', 'c#': 'C#', 'c++': 'C++', 'c': 'C', 'go': 'Go', 'golang': 'Go', 'rust': 'Rust',
  'kotlin': 'Kotlin', 'swift': 'Swift', 'php': 'PHP', 'ruby': 'Ruby', 'scala': 'Scala', 'r': 'R', 'dart': 'Dart',
  'objective-c': 'Objective-C', 'perl': 'Perl', 'lua': 'Lua', 'haskell': 'Haskell', 'elixir': 'Elixir',
  'erlang': 'Erlang', 'clojure': 'Clojure', 'f#': 'F#', 'groovy': 'Groovy', 'julia': 'Julia', 'matlab': 'MATLAB',
  'sql': 'SQL', 'pl/sql': 'PL/SQL', 't-sql': 'T-SQL', 'bash': 'Bash', 'shell': 'Bash', 'powershell': 'PowerShell',
  'cobol': 'COBOL', 'fortran': 'Fortran', 'assembly': 'Assembly', 'assembler': 'Assembly', 'vba': 'VBA',
  'visual basic': 'Visual Basic', 'abap': 'ABAP', 'apex': 'Apex', 'solidity': 'Solidity', 'zig': 'Zig',
  'ocaml': 'OCaml', 'delphi': 'Delphi', 'lisp': 'Lisp', 'prolog': 'Prolog', 'vb.net': 'VB.NET'
}));
const LANG_MIN_PAY_N = 3;

const LANGUAGE_MESSAGES = {
  en: {
    langClear: 'Clear search', langColSpec: 'Postings in specialisation', langColPay: 'Postings with pay',langIntro: 'Only programming languages: who asks for them, what they pay and a search for any language. General skills are in the Skills tab.',
    langTop: 'Most requested programming languages', langTopNote: 'Number of postings that mention the language.',
    langSearchNone: 'No posting mentions “{q}”.', langSearchDidYouMean: 'Did you mean:',
    langStatPostings: 'Postings', langStatShare: 'Share', langStatRequired: 'Required', langStatNice: 'Nice to have',
    langRelated: 'Most often together with', langRelatedNone: 'No related skills in the selection.',
    langBySpec: 'Languages by specialisation', langBySpecNote: 'Top 3 languages in each specialisation and the share of its postings.',
    langPay: 'Pay by language', langPayNote: 'Median advertised minimum, EUR per month. Only languages with at least {n} postings that state pay.',
    langName: 'Language', langSpec: 'Specialisation', langTopThree: 'Top languages', langNoLanguages: 'No known programming language in the selection.'
  },
  uk: {
    langClear: 'Очистити пошук', langColSpec: 'Вакансій у спеціалізації', langColPay: 'Вакансій із зарплатою',langIntro: 'Лише мови програмування: хто їх вимагає, скільки платять і пошук будь-якої мови. Загальні навички — у вкладці «Навички».',
    langTop: 'Найзатребуваніші мови програмування', langTopNote: 'Кількість вакансій, у яких згадана мова.',
    langSearchNone: 'Жодна вакансія не згадує «{q}».', langSearchDidYouMean: 'Можливо, ви шукали:',
    langStatPostings: 'Вакансій', langStatShare: 'Частка', langStatRequired: 'Обов’язкова', langStatNice: 'Бажана',
    langRelated: 'Найчастіше разом із', langRelatedNone: 'У вибірці немає суміжних навичок.',
    langBySpec: 'Мови за спеціалізацією', langBySpecNote: 'Топ-3 мови в кожній спеціалізації та частка її вакансій.',
    langPay: 'Зарплата за мовою', langPayNote: 'Медіана заявленого мінімуму, EUR на місяць. Лише мови, у яких принаймні {n} вакансій із зарплатою.',
    langName: 'Мова', langSpec: 'Спеціалізація', langTopThree: 'Топ мов', langNoLanguages: 'У вибірці немає відомих мов програмування.'
  },
  sk: {
    langClear: 'Vymazať hľadanie', langColSpec: 'Ponuky v špecializácii', langColPay: 'Ponuky so mzdou',langIntro: 'Iba programovacie jazyky: kto ich žiada, koľko sa platí a hľadanie ľubovoľného jazyka. Všeobecné zručnosti sú v záložke Zručnosti.',
    langTop: 'Najžiadanejšie programovacie jazyky', langTopNote: 'Počet ponúk, ktoré jazyk spomínajú.',
    langSearchNone: 'Žiadna ponuka nespomína „{q}“.', langSearchDidYouMean: 'Mysleli ste:',
    langStatPostings: 'Ponuky', langStatShare: 'Podiel', langStatRequired: 'Požadované', langStatNice: 'Výhodou',
    langRelated: 'Najčastejšie spolu s', langRelatedNone: 'Vo výbere nie sú súvisiace zručnosti.',
    langBySpec: 'Jazyky podľa špecializácie', langBySpecNote: 'Top 3 jazyky v každej špecializácii a podiel jej ponúk.',
    langPay: 'Mzdy podľa jazyka', langPayNote: 'Medián zverejneného minima, EUR mesačne. Iba jazyky s aspoň {n} ponukami, ktoré uvádzajú mzdu.',
    langName: 'Jazyk', langSpec: 'Špecializácia', langTopThree: 'Top jazyky', langNoLanguages: 'Vo výbere nie je známy programovací jazyk.'
  }
};
for (const [code, messages] of Object.entries(LANGUAGE_MESSAGES)) Object.assign(MESSAGES[code], messages);

let langMode = 'required', langQuery = '';

const allSkillsOf = job => [...(job.required_skills ?? []), ...(job.nice_to_have_skills ?? []), ...(job.technologies ?? [])];
const normalizeSkill = value => String(value).trim().toLowerCase();

// Known programming languages mentioned in a posting, as display names (each counted once).
function languagesOf(job, mode = 'any') {
  const source = mode === 'required' ? job.required_skills : mode === 'nice' ? job.nice_to_have_skills : allSkillsOf(job);
  const found = new Set();
  for (const skill of source ?? []) {
    const name = KNOWN_LANGUAGES.get(normalizeSkill(skill));
    if (name) found.add(name);
  }
  return [...found];
}

function renderLanguages(jobs) {
  bars($('lang-top'), rank(jobs, job => languagesOf(job, langMode), 10), jobs.length);
  $('lang-suggestions').replaceChildren(...rank(jobs, allSkillsOf, 300).map(([skill]) => element('option', skill)));
  renderLanguageSearch(jobs);
  renderLanguagesBySpecialization(jobs);
  renderLanguagePay(jobs);
}

function renderLanguageSearch(jobs) {
  const box = $('lang-result');
  const query = normalizeSkill(langQuery);
  box.replaceChildren();
  if (!query) return;

  const labels = new Map();          // lower case → most common spelling
  const spellings = new Map();
  for (const job of jobs) for (const skill of new Set(allSkillsOf(job))) {
    const key = normalizeSkill(skill);
    if (!spellings.has(key)) spellings.set(key, new Map());
    spellings.get(key).set(skill, (spellings.get(key).get(skill) ?? 0) + 1);
  }
  for (const [key, counts] of spellings) labels.set(key, [...counts].sort((a, b) => b[1] - a[1])[0][0]);

  const alias = KNOWN_LANGUAGES.get(query);
  const exactKey = labels.has(query) ? query : (alias && labels.has(normalizeSkill(alias)) ? normalizeSkill(alias) : null);
  if (!exactKey) {
    box.append(element('p', t('langSearchNone', {q: langQuery.trim()}), 'empty'));
    const near = [...labels].filter(([key]) => key.includes(query)).slice(0, 5);
    if (near.length) {
      const row = element('p', t('langSearchDidYouMean') + ' ', 'lang-suggest');
      for (const [, label] of near) row.append(button(label, () => { $('lang-search').value = label; langQuery = label; renderLanguageSearch(jobs); }, 'link-button'), ' ');
      box.append(row);
    }
    return;
  }

  const label = labels.get(exactKey);
  const has = (list, key) => (list ?? []).some(skill => normalizeSkill(skill) === key);
  const withSkill = jobs.filter(job => allSkillsOf(job).some(skill => normalizeSkill(skill) === exactKey));
  const required = withSkill.filter(job => has(job.required_skills, exactKey)).length;
  const nice = withSkill.filter(job => has(job.nice_to_have_skills, exactKey)).length;

  const stats = element('div', '', 'lang-stats');
  for (const [name, value] of [[t('langStatPostings'), number(withSkill.length)], [t('langStatShare'), percent(withSkill.length, jobs.length)],
    [t('langStatRequired'), number(required)], [t('langStatNice'), number(nice)]]) {
    const cell = element('div');
    cell.append(element('span', name), element('strong', value));
    stats.append(cell);
  }
  box.append(element('h3', label, 'lang-result-title'), stats);

  const related = rank(withSkill, job => allSkillsOf(job).filter(skill => normalizeSkill(skill) !== exactKey), 5);
  box.append(element('h4', t('langRelated')));
  if (related.length) {
    const list = element('div');
    bars(list, related, withSkill.length);
    box.append(list);
  } else box.append(element('p', t('langRelatedNone'), 'empty'));
}

function renderLanguagesBySpecialization(jobs) {
  const groups = new Map();
  for (const job of jobs) {
    if (!job.specialization) continue;
    if (!groups.has(job.specialization)) groups.set(job.specialization, []);
    groups.get(job.specialization).push(job);
  }
  const rows = [...groups].sort((a, b) => b[1].length - a[1].length).map(([spec, list]) => {
    const top = element('span', '', 'lang-pills');
    for (const [name, count] of rank(list, job => languagesOf(job), 3)) top.append(element('span', `${name} ${percent(count, list.length)}`, 'pill'));
    if (!top.children.length) top.textContent = '—';
    return [spec, number(list.length), top];
  });
  $('lang-by-spec').replaceChildren(rows.length
    ? table([t('langSpec'), t('langColSpec'), t('langTopThree')], rows)
    : element('p', t('langNoLanguages'), 'empty'));
}

function renderLanguagePay(jobs) {
  const groups = new Map();
  for (const job of jobs) {
    const pay = payPoint(job);
    if (!pay || pay.currency !== 'EUR' || pay.period !== 'month') continue;
    for (const name of languagesOf(job)) {
      if (!groups.has(name)) groups.set(name, []);
      groups.get(name).push(pay.amount);
    }
  }
  const rows = [...groups].filter(([, values]) => values.length >= LANG_MIN_PAY_N)
    .sort((a, b) => median(b[1]) - median(a[1]))
    .map(([name, values]) => [name, number(Math.round(median(values))), number(values.length)]);
  $('lang-pay-note').textContent = t('langPayNote', {n: LANG_MIN_PAY_N});
  $('lang-pay').replaceChildren(rows.length
    ? table([t('langName'), t('median') + ' · ' + t('perMonthEur'), t('langColPay')], rows)
    : element('p', t('noSalaryData'), 'empty'));
}

function initLanguages() {
  const input = $('lang-search');
  const clear = $('lang-clear');
  const update = () => { langQuery = input.value; clear.hidden = !input.value; if (state) renderLanguageSearch(baseJobs.filter(analyticsMatches)); };
  input.addEventListener('input', update);
  clear.addEventListener('click', () => { input.value = ''; update(); input.focus(); });
  for (const mode of ['required', 'nice']) {
    $('lang-' + mode).addEventListener('click', () => {
      langMode = mode;
      for (const other of ['required', 'nice']) {
        $('lang-' + other).classList.toggle('active', other === mode);
        $('lang-' + other).setAttribute('aria-pressed', String(other === mode));
      }
      if (state) renderLanguages(baseJobs.filter(analyticsMatches));
    });
  }
}

registerAnalyticsSection(renderLanguages, initLanguages);
