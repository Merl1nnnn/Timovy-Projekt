const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');

const source = ['analytics-model.js', 'esco-model.js'].map(name =>
  readFileSync(join(__dirname, '..', 'frontend', name), 'utf8')).join('\n');
const model = runInNewContext(source + '\nEscoAnalytics');
const pay = {currency: 'EUR', period: 'month', rates: {USD: 1.2}};
const candidate = (code, score) => ({code, score});
const job = (...roles) => ({occupation_candidates: roles});
const sample = [
  job(candidate('B', 0.455), candidate('A', 0.5), candidate('A', 0.46)),
  job(candidate('A', 0.5), candidate('B', 0.4549)),
  job(),
];

test('count a posting once overall and at most once per close ESCO role', () => {
  const {ranking, selected, counts} = model.overview(sample, 'all', pay);
  assert.equal(selected.length, 3);
  assert.equal(counts.close, 1);
  assert.equal(counts.single, 1);
  assert.equal(counts.none, 1);
  assert.deepEqual(Array.from(ranking, r => [r.role.code, r.count]), [['A', 2], ['B', 1]]);
  assert.equal(selected[0].best[0].score, 0.5);
  assert.equal(sample[0].occupation_candidates[0].code, 'B');
});

test('each result filter keeps the original denominator and the right job list', () => {
  for (const [mode, index] of [['close', 0], ['single', 1], ['none', 2]]) {
    const data = model.overview(sample, mode, pay);
    assert.equal(data.selected.length, 1);
    assert.equal(data.selected[0].job, sample[index]);
    assert.equal(data.counts.all, 3);
    assert.equal(data.ranking.length, 2 - index);
  }
  assert.equal(model.overview([], 'all', pay).ranking.length, 0);
});

test('pay chart and profile use identical converted minima and exclude unavailable amounts', () => {
  const jobs = [
    {salary_min: 1200, salary_currency: 'USD'},
    {salary_min: 36000, salary_currency: 'EUR', salary_period: 'year'},
    {salary_min: 4000, salary_currency: 'EUR', salary_basis: 'net'},
    {salary_min: 300, salary_currency: 'XYZ'},
    {salary_max: 5000, salary_currency: 'EUR'}
  ].map(fields => ({...job(candidate('A', 0.7)), ...fields}));
  const role = model.overview(jobs, 'all', pay).ranking[0];
  const profile = model.profile(role.items, pay);
  assert.equal(role.salary.count, 2);
  assert.equal(role.salary.median, 2000);
  assert.equal(profile.size, 5);
  assert.deepEqual(profile.salary, role.salary);
  assert.equal(model.profile(role.items.slice(2), pay).salary, null);
});

test('technology segments do not double count or include untyped terms and human languages', () => {
  const skills = [{canonical: 'Python', type: 'technology'}, {canonical: 'English', type: 'human_language'}];
  const profile = model.profile([
    {job: {skills, required_skills: ['Python', 'PYTHON', 'English', 'Unclassified'], nice_to_have_skills: ['Python'],
      seniority: 'senior', seniority_source: 'experience'}},
    {job: {skills, nice_to_have_skills: ['Python', 'English']}}
  ], pay);
  assert.equal(profile.technology.length, 1);
  const tech = profile.technology[0];
  assert.equal(tech.name, 'Python');
  assert.equal(tech.required, 1);
  assert.equal(tech.optional, 1);
  assert.equal(tech.count, 2);
  assert.equal(profile.estimated, 1);
  assert.equal(profile.seniority.find(g => g.name === 'unknown').count, 1);
});
