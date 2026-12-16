'use strict';

const escoLabels = {
  escoDemand: ['Dopyt a mzdy podľa povolania', 'Demand and pay by occupation', 'Попит і зарплати за професіями', 'Poptávka a mzdy podle povolání', 'Nachfrage und Gehalt nach Beruf'],
  escoSort: ['Zoradiť podľa', 'Sort by', 'Сортувати за', 'Seřadit podle', 'Sortieren nach'],
  escoSingle: ['Jeden hlavný návrh', 'Single leading role', 'Один лідер', 'Jeden hlavní návrh', 'Eindeutiger Vorschlag'],
  escoAllRoles: ['Všetky povolania', 'All occupations', 'Усі професії', 'Všechna povolání', 'Alle Berufe'],
  escoExpand: ['Všetky povolania ({n})', 'Show all {n} occupations', 'Показати всі професії ({n})', 'Všechna povolání ({n})', 'Alle Berufe anzeigen ({n})'],
  escoCollapse: ['Zobraziť menej', 'Show fewer', 'Згорнути', 'Zobrazit méně', 'Weniger anzeigen'],
  escoBack: ['Späť na porovnanie', 'Back to comparison', 'До порівняння', 'Zpět na porovnání', 'Zurück zum Vergleich'],
  escoCalculation: ['Ako počítame výsledky', 'How we count', 'Як рахуємо', 'Jak počítáme výsledky', 'Berechnung'],
  escoRankHint: ['Vyberte riadok pre detail. Pri mzde je uvedený počet porovnateľných ponúk.',
    'Select a row for details. Pay figures include the number of comparable postings.',
    'Натисніть рядок, щоб переглянути деталі. Біля зарплати вказано кількість порівнюваних вакансій.',
    'Vyberte řádek pro detail. U mzdy je uveden počet srovnatelných nabídek.',
    'Zeile für Details wählen. Die Anzahl vergleichbarer Stellen steht beim Gehalt.'],
  escoOverlap: ['Ponuku započítame raz v každom povolaní so skóre do 0,045 od najvyššej hodnoty. V súhrne ju počítame iba raz. Porovnávame dolné hranice ponúkaných miezd. Pri malej vzorke je medián orientačný.',
    'Each role within 0.045 of the best score counts the posting once. Overall totals count it once across all roles. Pay uses advertised minima. Small samples can give unstable medians.',
    'Вакансія врахована в кожній професії з відставанням від лідера до 0,045 бала. У загальному підсумку вона врахована один раз. Порівнюємо нижні межі зарплат з оголошень. На малих вибірках медіана орієнтовна.',
    'Nabídku započítáme jednou v každém povolání se skóre do 0,045 od maxima. Celkově ji počítáme jednou. Porovnáváme dolní hranice nabízených mezd. Při malém vzorku je medián orientační.',
    'Jeder Beruf mit höchstens 0,045 Abstand zum besten Wert zählt die Stelle einmal. Insgesamt zählt sie nur einmal. Grundlage sind die angegebenen Mindestgehälter. Kleine Stichproben sind nur bedingt aussagekräftig.'],
  escoTech: ['Najčastejšie technológie', 'Most common technologies', 'Найчастіші технології', 'Nejčastější technologie', 'Häufigste Technologien'],
  escoOptional: ['Len výhodou', 'Optional only', 'Лише бажані', 'Jen výhodou', 'Nur erwünscht'],
  escoEstimated: ['Úroveň odvodená z praxe · {n}', 'Level inferred from experience · {n}', 'Рівень визначено за досвідом · {n}', 'Úroveň odvozená z praxe · {n}', 'Aus Erfahrung abgeleitet · {n}'],
  escoNoTech: ['Ponuky nemajú označené technológie.', 'No technologies tagged for these postings.', 'Для цих вакансій немає позначених технологій.', 'Nabídky nemají označené technologie.', 'Keine Technologien für diese Stellen hinterlegt.'],
  escoSmall: ['Malá vzorka', 'Small sample', 'Мала вибірка', 'Malý vzorek', 'Kleine Stichprobe'],
};
for (const [key, labels] of Object.entries(escoLabels)) {
  ['sk', 'en', 'uk', 'cs', 'de'].forEach((code, index) => { MESSAGES[code][key] = labels[index]; });
}

const escoLabel = role => (role.labels[language] || role.labels.en || role.labels.sk || role.code).trim();
const escoAmount = (value, pay) => number(value, {maximumFractionDigits: pay.period === 'hour' ? 2 : 0});
const escoShare = (count, total) => number(count / total, {style: 'percent', maximumFractionDigits: 1});

function escoTrack(value, max, color) {
  const track = element('span', '', 'esco-track');
  const fill = element('span', '', color);
  fill.style.width = 100 * value / (max || 1) + '%';
  track.setAttribute('aria-hidden', 'true');
  track.append(fill);
  return track;
}

function renderEscoRanking(ranking, current, pay) {
  $('esco-ranking').hidden = !ranking.length;
  const list = $('esco-ranking-list');
  list.replaceChildren();
  if (!ranking.length) return;
  const expanded = $('esco-expand').getAttribute('aria-expanded') === 'true';
  const bySalary = $('esco-sort').value === 'salary';
  const order = bySalary ? [...ranking].sort((a,b) => (b.salary?.median ?? 0) - (a.salary?.median ?? 0)) : ranking;
  const highest = Math.max(...ranking.map(row => row.salary?.median ?? 0));
  $('esco-pay-label').textContent = t('medianMinimum') + ' · ' + unit(pay.currency, pay.period);
  $('esco-expand').hidden = order.length <= 8;
  $('esco-expand').textContent = expanded ? t('escoCollapse') : t('escoExpand', {n: order.length});
  for (const [index, {role, salary, count}] of order.entries()) {
    if (!expanded && index >= 8 && current !== role.code) continue;
    const row = button('', () => chooseEscoRole(role.code), 'esco-ranking-grid esco-rank');
    row.dataset.code = role.code;
    row.setAttribute('aria-label', [escoLabel(role), t('matchingJobs') + ' ' + number(count),
      salary ? t('medianMinimum') + ' ' + escoAmount(salary.median, pay) + ' ' + unit(pay.currency, pay.period)
        + ', ' + t('salarySample') + ' ' + number(salary.count) : t('noSalaryData')].join(', '));
    row.setAttribute('aria-pressed', String(role.code === current));
    const name = element('span', escoLabel(role), 'esco-name');
    name.prepend(element('small', String(index + 1).padStart(2, '0')));
    const demand = element('span', '', 'esco-measure');
    demand.append(escoTrack(count, ranking[0].count, 'esco-purple'), element('b', number(count)));
    const payCell = element('span', '', 'esco-measure esco-salary');
    const value = element('b', salary ? escoAmount(salary.median, pay) : '—');
    const sample = element('small', 'n=' + number(salary?.count || 0));
    if (salary && salary.count < 3) {
      sample.className = 'esco-small';
      sample.title = t('escoSmall');
    }
    payCell.append(escoTrack(salary?.median || 0, highest, 'esco-green'), value, sample);
    row.append(name, demand, payCell);
    list.append(row);
  }
}

function renderEscoSalary(group, size, pay) {
  const money = n => escoAmount(n, pay);
  $('esco-median').textContent = group ? money(group.median) + ' ' + unit(pay.currency, pay.period) : '—';
  $('esco-pay-size').textContent = t('salarySample') + ' · ' + number(group?.count || 0) + '/' + number(size)
    + (group && group.count < 3 ? ' · ' + t('escoSmall') : '');
  $('esco-quartiles').textContent = group && group.count >= 3
    ? 'P25 – P75 · ' + money(group.p25) + ' – ' + money(group.p75) : '';
  const container = $('esco-distribution');
  container.replaceChildren();
  if (!group) {
    container.append(element('p', t('noSalaryData'), 'analytics-hint'));
    return;
  }
  const bins = SkillAnalytics.salaryHistogram(group);
  const max = Math.max(...bins.map(bin => bin.count));
  for (const bin of bins) {
    const row = element('div', '', 'esco-bin');
    const label = bin.from === bin.to ? money(bin.from)
      : money(bin.from) + (bin === bins.at(-1) ? ' – ' : ' – <') + money(bin.to);
    row.append(element('span', label), escoTrack(bin.count, max, 'esco-green'), element('b', number(bin.count)));
    container.append(row);
  }
}

function renderEscoLevels({seniority, size, estimated}) {
  const colors = {junior: 'var(--blue)', medior: 'var(--accent)', senior: 'var(--green)',
    lead: 'var(--warning)', unknown: 'var(--line)'};
  const legend = element('div', '', 'esco-level-list');
  const circle = element('div', '', 'esco-ring');
  circle.setAttribute('aria-hidden', 'true');
  circle.append(element('strong', number(size)));
  let sum = 0;
  const stops = [];
  for (const group of seniority) {
    const key = SkillAnalytics.keyOf(group.name);
    const color = colors[key] || 'var(--muted)';
    const start = 100 * sum / size;
    sum += group.count;
    stops.push(color + ' ' + start + '% ' + 100 * sum / size + '%');
    const row = element('div', '', 'esco-level');
    const dot = element('span', '', 'legend-dot');
    dot.style.setProperty('--series', color);
    row.append(dot, element('span', key === 'unknown' ? t('unknown') : group.name),
      element('b', number(group.count)), element('span', escoShare(group.count, size)));
    legend.append(row);
  }
  circle.style.background = 'conic-gradient(' + stops.join(',') + ')';
  $('esco-seniority').replaceChildren(circle, legend);
  $('esco-estimated').textContent = estimated ? t('escoEstimated', {n: estimated}) : '';
}

function renderEscoTechnologies({technology, size}) {
  const container = $('esco-technology');
  container.replaceChildren();
  if (!technology.length) container.append(element('p', t('escoNoTech'), 'analytics-hint'));
  for (const skill of technology) {
    const row = element('div', '', 'esco-tech-row');
    const track = escoTrack(skill.required, technology[0].count, 'esco-required');
    const optional = element('span', '', 'esco-optional');
    optional.style.width = 100 * skill.optional / technology[0].count + '%';
    track.append(optional);
    const split = t('rankRequired') + ' ' + skill.required + ' · ' + t('escoOptional') + ' ' + skill.optional;
    row.title = split;
    row.append(element('span', skill.name), track, element('b', number(skill.count)),
      element('span', escoShare(skill.count, size)), element('span', split, 'sr-only'));
    container.append(row);
  }
}
