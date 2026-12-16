const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');

const root = join(__dirname, '..');
const code = ['analytics-model.js', 'analyst-model.js'].map(file => readFileSync(join(root, 'frontend', file), 'utf8')).join('\n');
const fixture = JSON.parse(readFileSync(join(root, 'examples/chat-evaluation/demand.json'), 'utf8'));
const execute = (query, data = fixture) => JSON.parse(JSON.stringify(runInNewContext(code + `
  AnalystModel.run(query, {
    baseJobs: fixture.jobs, dashboardCandidates: fixture.jobs.filter(job => fixture.dashboard_ids.includes(job.id)),
    dashboardJobs: fixture.jobs.filter(job => fixture.dashboard_ids.includes(job.id)),
    dataset: fixture.dataset, rates: fixture.rates, dashboardFilters: {skills: ['Docker']}
  })
`, {query, fixture: data})));

function queryFor(case_) {
  const {city = null, seniority = null, skills = []} = case_.reply;
  return {
    intent: 'skill_demand', target_skills: [case_.target], scope: case_.scope,
    filters: {city, seniority, role: null, min_salary_eur_monthly: null,
      skill_groups: skills.length ? [{include: skills.map(skill => skill.name), exclude: []}] : []}
  };
}

test('demand uses the eligible contextual denominator and returns exact source postings', () => {
  for (const case_ of fixture.cases) {
    const result = execute(queryFor(case_));
    assert.equal(result.metadata.sampleCount, case_.sample, case_.id);
    assert.equal(result.metadata.targetExcluded, case_.review_matches, case_.id);
    assert.deepEqual(result.jobs.map(job => job.id), case_.ids, case_.id);
    assert.deepEqual(result.kpis, {count: case_.ids.length, share: case_.sample ? case_.ids.length / case_.sample : null,
      companies: case_.companies, median: case_.median, salaryCount: case_.salary_count}, case_.id);
  }
});

test('demand separates required, optional, both and level provenance; ranks known technologies', () => {
  const result = execute(queryFor(fixture.cases[0]));
  assert.deepEqual(result.charts.presence, {requiredOnly: 1, niceOnly: 1, both: 1});
  assert.deepEqual(result.charts.provenance, {title: 1, experience: 1, unknown: 1});
  assert.deepEqual(result.charts.related.map(({name, count}) => [name, count]), [['Docker', 2], ['Rust', 1], ['SQL', 1]]);
  assert.equal(result.metadata.excludedCount, 2);
  assert.equal(result.metadata.collectionFrom, '2026-11-20');
  assert.equal(result.metadata.snapshot, fixture.dataset.generated_at);
});

test('job search still uses the active dashboard selection', () => {
  const result = execute({intent: 'job_search', scope: 'dashboard', target_skills: [],
    filters: {city: null, seniority: null, role: null, min_salary_eur_monthly: null, skill_groups: []}});
  assert.deepEqual(result.jobs.map(job => job.id), ['D06']);
  const nationwide = execute({intent: 'job_search', scope: 'dataset', target_skills: [],
    filters: {city: null, seniority: null, role: null, min_salary_eur_monthly: null, skill_groups: []}});
  assert.deepEqual(nationwide.jobs.map(job => job.id), ['D01', 'D02', 'D03', 'D04', 'D06']);
});

const rankingFixture = JSON.parse(readFileSync(join(root, 'examples/chat-evaluation/ranking.json'), 'utf8'));
function rankingQuery(case_) {
  const {city = null, seniority = null} = case_.reply;
  return {intent: 'top_skills', target_skills: [], scope: case_.scope, ranking: case_.ranking,
    filters: {city, seniority, role: null, min_salary_eur_monthly: null, skill_groups: []}};
}

test('ranking counts distinct postings with contextual denominator and source evidence', () => {
  for (const case_ of rankingFixture.cases) {
    const result = execute(rankingQuery(case_), rankingFixture);
    assert.equal(result.metadata.sampleCount, case_.sample, case_.id);
    assert.equal(result.metadata.excludedCount, case_.excluded, case_.id);
    assert.deepEqual(result.coverage, case_.coverage, case_.id);
    assert.deepEqual(result.rows.map(({name, count, required, nice}) => [name, count, required, nice]), case_.rows, case_.id);
    assert.deepEqual(result.rows.map(row => row.share), case_.rows.map(row => row[1] / case_.sample), case_.id);
    assert.deepEqual(result.jobs.map(job => job.id), case_.ids, case_.id);
    for (const row of result.rows) {
      const evidence = result.jobs.filter(job => [...job.required_skills, ...job.nice_to_have_skills]
        .some(skill => skill.trim().toLowerCase() === row.key));
      assert.equal(evidence.length, row.count, case_.id + ': ' + row.name);
    }
  }
});

test('ranking rejects malformed query parameters', () => {
  const query = rankingQuery(rankingFixture.cases[0]);
  for (const ranking of [null, {limit: 0, skill_type: 'all'}, {limit: 2.5, skill_type: 'all'}, {limit: 51, skill_type: 'all'}, {limit: 5, skill_type: 'unknown'}]) {
    assert.throws(() => execute({...query, ranking}, rankingFixture), /Invalid analyst query/);
  }
});

const emptyFilters = {city: null, seniority: null, role: null, min_salary_eur_monthly: null, skill_groups: []};
function referenceQuery(case_) {
  return {...case_.query, filters: {...emptyFilters, ...case_.query.filters}};
}

test('salary analysis uses comparable minima and never treats missing or net pay as zero', () => {
  const data = JSON.parse(readFileSync(join(root, 'examples/chat-evaluation/salary.json'), 'utf8'));
  for (const case_ of data.cases) {
    const result = execute(referenceQuery(case_), data);
    const expected = case_.expected;
    assert.equal(result.metadata.sampleCount, expected.sample, case_.id);
    assert.equal(result.metadata.excludedCount, expected.excluded, case_.id);
    assert.deepEqual(result.jobs.map(job => job.id), expected.ids, case_.id);
    assert.equal(result.salary?.count ?? 0, expected.salary?.count ?? 0, case_.id);
    if (expected.salary) {
      for (const [field, value] of Object.entries(expected.salary)) assert.equal(result.salary[field], value, case_.id + ': ' + field);
      assert.equal(result.distribution.reduce((count, row) => count + row.count, 0), expected.salary.count, case_.id);
    } else assert.deepEqual(result.distribution, [], case_.id);
    for (const rows of Object.values(result.groups)) {
      assert.equal(rows.reduce((sum, row) => sum + row.total, 0), expected.sample, case_.id);
      assert.equal(rows.reduce((sum, row) => sum + row.count, 0), expected.salary?.count ?? 0, case_.id);
    }
  }
  const overall = execute(referenceQuery(data.cases[0]), data);
  assert.deepEqual(overall.distribution.map(row => row.count), [2, 2]);
  assert.equal(overall.groups.seniority.find(row => row.name === 'senior').count, 1);
  assert.equal(overall.groups.location.find(row => row.name === 'Košice').median, 2700);
});

const skillFixture = JSON.parse(readFileSync(join(root, 'examples/chat-evaluation/skills.json'), 'utf8'));

test('skill comparison uses independent subsets and a common denominator', () => {
  for (const case_ of skillFixture.cases.filter(case_ => case_.query.intent === 'skill_comparison')) {
    const result = execute(referenceQuery(case_), skillFixture);
    const expected = case_.expected;
    assert.equal(result.metadata.sampleCount, expected.sample, case_.id);
    assert.equal(result.metadata.excludedCount, expected.excluded, case_.id);
    assert.deepEqual(result.rows, expected.rows, case_.id);
    assert.deepEqual(result.overlap, expected.overlap, case_.id);
    assert.deepEqual(result.jobs.map(job => job.id), expected.ids, case_.id);
    assert.equal(Object.values(result.overlap).reduce((sum, count) => sum + count, 0), expected.sample, case_.id);
  }
  const query = referenceQuery(skillFixture.cases[0]);
  assert.throws(() => execute({...query, target_skills: ['Python', 'python']}, skillFixture), /Invalid analyst query/);
});

test('relationships count joint postings and separate confidence, support and lift', () => {
  for (const case_ of skillFixture.cases.filter(case_ => case_.query.intent === 'skill_relationships')) {
    const result = execute(referenceQuery(case_), skillFixture);
    const expected = case_.expected;
    assert.equal(result.metadata.sampleCount, expected.sample, case_.id);
    assert.equal(result.metadata.excludedCount, expected.excluded, case_.id);
    assert.equal(result.metadata.targetExcluded, expected.targetExcluded, case_.id);
    assert.equal(result.anchorCount, expected.anchorCount, case_.id);
    assert.deepEqual(result.jobs.map(job => job.id), expected.ids, case_.id);
    assert.deepEqual(result.coverage, expected.coverage, case_.id);
    assert.deepEqual(result.rows, expected.rows, case_.id);
    for (const row of result.rows) {
      assert.ok(!result.anchors.map(value => value.toLowerCase()).includes(row.key), case_.id);
      const evidence = result.jobs.filter(job => [...job.required_skills, ...job.nice_to_have_skills].includes(row.name));
      assert.equal(evidence.length, row.count, case_.id);
    }
  }
  const query = referenceQuery(skillFixture.cases.find(case_ => case_.query.intent === 'skill_relationships'));
  for (const targets of [[], ['Python','SQL','Docker','Git'], ['Python','python']]) {
    assert.throws(() => execute({...query, target_skills: targets}, skillFixture), /Invalid analyst query/);
  }
});

const profileFixture = JSON.parse(readFileSync(join(root, 'examples/chat-evaluation/profiles.json'), 'utf8'));

test('profile comparison reuses the dashboard role filters, overlap and salary calculation', () => {
  for (const case_ of profileFixture.cases) {
    const result = execute(referenceQuery(case_), profileFixture);
    const expected = case_.expected;
    assert.equal(result.metadata.sampleCount, expected.sample, case_.id);
    assert.equal(result.metadata.excludedCount, expected.excluded, case_.id);
    assert.deepEqual(result.rows, expected.rows, case_.id);
    assert.deepEqual(result.overlap, expected.overlap, case_.id);
    assert.deepEqual(result.jobs.map(job => job.id), expected.ids, case_.id);
  }
  const query = referenceQuery(profileFixture.cases[0]);
  const result = execute(query, profileFixture);
  assert.deepEqual(result.details.map(row => row.remoteCount), [2, 2]);
  assert.deepEqual(result.details[0].topSkills.map(row => [row.name, row.count]), [['Python', 2], ['Docker', 1], ['SQL', 1]]);
  assert.deepEqual(result.details[1].topSkills.map(row => [row.name, row.count]), [['Docker', 3], ['AWS', 1], ['Kubernetes', 1], ['Python', 1]]);
  assert.deepEqual(result.details.map(row => [row.p25, row.p75]), [[1950, 2250], [2700, 3000]]);
  for (const targets of [[], ['Backend', 'Backend'], ['Backend', 'UnknownRole']]) {
    assert.throws(() => execute({...query, target_roles: targets}, profileFixture), /Invalid analyst query/);
  }
  assert.throws(() => execute({...query, filters: {...query.filters, role: 'Backend'}}, profileFixture), /Invalid analyst query/);
});

test('chat sends only the last successful structured query and clears it on reset or failure', async () => {
  const ui = readFileSync(join(root, 'frontend', 'analytics-ui.js'), 'utf8');
  const sequence = [
    {query: {intent: 'skill_demand', scope: 'dataset', target_skills: ['Python'], filters: emptyFilters}},
    {query: {intent: 'skill_demand', scope: 'dataset', target_skills: ['Python'], filters: {...emptyFilters, city: 'Bratislava'}}, contextual: true},
    {query: null}, {query: null, needs_context: true},
    {query: {intent: 'skill_demand', scope: 'dataset', target_skills: ['Python'], filters: emptyFilters}},
    {query: null, needs_context: true}
  ];
  const requests = [];
  const nodes = new Map();
  const $ = id => {
    if (!nodes.has(id)) nodes.set(id, {value: ''});
    return nodes.get(id);
  };
  const fetch = async (_, {body}) => {
    requests.push(JSON.parse(body));
    return {ok: true, status: 200, json: async () => sequence.shift()};
  };
  const result = await runInNewContext(code + '\n' + ui + `
    renderAnalyticsChat = () => {};
    (async () => {
      const ask = async question => {
        $('analytics-chat-question').value = question;
        await submitAnalyticsChat({preventDefault() {}});
        return {status: analyticsChat.status, contextual: analyticsChat.contextual};
      };
      const states = [];
      states.push(await ask('Aký je dopyt po Pythone?'));
      states.push(await ask('A iba v Bratislave?'));
      states.push(await ask('A čo Java?'));
      states.push(await ask('A čo junior pozície?'));
      states.push(await ask('Aký je dopyt po Pythone?'));
      resetAnalyticsDataset();
      states.push(await ask('A iba v Bratislave?'));
      return states;
    })()
  `, {$, state: {}, fetch, AbortSignal});
  assert.deepEqual(requests.map(request => request.context?.filters.city ?? null), [null, null, 'Bratislava', null, null, null]);
  assert.equal(requests[0].context, undefined);
  assert.equal(requests[1].context.target_skills[0], 'Python');
  assert.equal(requests[3].context, undefined);
  assert.equal(requests[5].context, undefined);
  assert.equal(result[1].contextual, true);
  assert.equal(result[3].status, 'analystContextRequired');
  assert.equal(result[5].status, 'analystContextRequired');
});
