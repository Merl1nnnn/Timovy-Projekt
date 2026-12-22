const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {run, filterChatJobs} = require('../scripts/analyst_model.cjs');

const root = join(__dirname, '..');
const fixture = JSON.parse(readFileSync(join(root, 'examples/chat-evaluation/demand.json'), 'utf8'));

function execute(query, data = fixture) {
  const selected = data.jobs.filter(job => data.dashboard_ids.includes(job.id));
  const result = run(query, {
    baseJobs: data.jobs, dashboardCandidates: selected, dashboardJobs: selected,
    dataset: data.dataset, rates: data.rates, dashboardFilters: {skills: ['Docker']}
  });
  return JSON.parse(JSON.stringify(result));
}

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

const includeSkills = (...groups) => groups.map(include => ({include, exclude: []}));
const ids = (jobs, filters, rates) => filterChatJobs(jobs, filters, rates).map(job => job.id);

test('analyst review flags exclude postings independently of parser flags', () => {
  const jobs = [
    {id: 1, low_confidence: false},
    {id: 2, low_confidence: false, analyst_validation: {status: 'review'}},
    {id: 3, low_confidence: true, analyst_validation: {status: 'consistent'}}
  ];
  const result = execute({intent: 'job_search', scope: 'dataset', target_skills: [], filters: emptyFilters},
    {jobs, dashboard_ids: []});
  assert.deepEqual(result.jobs.map(job => job.id), [1]);
});

test('model filters match all skills, the role, and the recorded city', () => {
  const jobs = [
    {id: 1, title: 'Backend developer', location: 'Košice, Slovensko', required_skills: ['C++'], nice_to_have_skills: ['Docker']},
    {id: 2, title: 'Backend developer', location: 'Košice', required_skills: ['C', 'Docker']},
    {id: 3, title: 'Frontend developer', location: 'Košice', required_skills: ['C++', 'Docker']},
    {id: 4, title: 'Backend developer', location: 'okres Košice', required_skills: ['C++', 'Docker']},
    {id: 5, title: 'Network specialist', specialization: 'Sysadmin/Network', location: 'Bratislava'}
  ];
  assert.deepEqual(ids(jobs, {role: 'Backend', skill_groups: includeSkills(['C++', 'Docker']), city: 'Kosice'}), [1]);
  assert.deepEqual(ids(jobs, {role: 'Sysadmin/Network', skill_groups: [], city: null}), [5]);
});

test('alternative skills count each posting once and still apply role and city filters', () => {
  const jobs = [
    {id: 1, title: 'Backend developer', location: 'Košice', required_skills: ['Python']},
    {id: 2, title: 'Backend developer', location: 'Košice', nice_to_have_skills: ['Docker']},
    {id: 3, title: 'Backend developer', location: 'Košice', required_skills: ['Python', 'Docker']},
    {id: 4, title: 'Backend developer', location: 'Košice', required_skills: ['SQL']},
    {id: 5, title: 'Frontend developer', location: 'Košice', required_skills: ['Python']},
    {id: 6, title: 'Backend developer', location: 'Bratislava', required_skills: ['Docker']}
  ];
  assert.deepEqual(ids(jobs, {role: 'Backend', city: 'Košice', skill_groups: includeSkills(['Python'], ['Docker'])}), [1, 2, 3]);
  assert.deepEqual(ids(jobs, {role: 'Backend', city: 'Košice', skill_groups: includeSkills(['Python', 'Docker'])}), [3]);
});

test('a mixed query requires every skill in at least one group and counts overlaps once', () => {
  const jobs = [
    {id: 1, title: 'Backend developer', location: 'Košice', required_skills: ['Python', 'SQL']},
    {id: 2, title: 'Backend developer', location: 'Košice', nice_to_have_skills: ['Docker']},
    {id: 3, title: 'Backend developer', location: 'Košice', required_skills: ['Python', 'SQL', 'Docker']},
    {id: 4, title: 'Backend developer', location: 'Košice', required_skills: ['Python']},
    {id: 5, title: 'Frontend developer', location: 'Košice', required_skills: ['Docker']},
    {id: 6, title: 'Backend developer', location: 'Bratislava', required_skills: ['Docker']},
  ];
  assert.deepEqual(ids(jobs, {role: 'Backend', city: 'Košice', skill_groups: includeSkills(['Python', 'SQL'], ['Docker'])}), [1, 2, 3]);
  assert.deepEqual(ids(jobs, {role: 'Backend', city: 'Košice', skill_groups: includeSkills(['Python', 'Docker'], ['SQL', 'Docker'])}), [3]);
});

test('excluded skills in either skill list invalidate only that group', () => {
  const jobs = [
    {id: 1, required_skills: ['Python']},
    {id: 2, required_skills: ['Python', 'Docker']},
    {id: 3, required_skills: ['Python'], nice_to_have_skills: [' docker ']},
    {id: 4, required_skills: ['SQL', 'Docker']},
    {id: 5, required_skills: ['Java']},
  ];
  const withoutDocker = {include: ['Python'], exclude: ['Docker']};
  assert.deepEqual(ids(jobs, {skill_groups: [withoutDocker]}), [1]);
  assert.deepEqual(ids(jobs, {skill_groups: [withoutDocker, ...includeSkills(['SQL'])]}), [1, 4]);
  assert.deepEqual(ids(jobs, {skill_groups: [{include: [], exclude: ['Docker']}]}), [1, 5]);
});

test('chat combines the stored level with the role, city and skill filters', () => {
  const posting = {title: 'Backend developer', location: 'Bratislava', required_skills: ['Python']};
  const jobs = [
    {id: 1, ...posting, seniority: ' Junior '},
    {id: 2, ...posting, seniority: 'medior'},
    {id: 3, ...posting, title: 'Junior Backend developer', seniority: null},
    {id: 4, ...posting, seniority: 'junior', location: 'Košice'},
    {id: 5, ...posting, seniority: 'junior', required_skills: ['Docker']},
    {id: 6, ...posting, seniority: 'junior', title: 'Frontend developer'}
  ];
  const filters = {role: 'Backend', city: 'Bratislava', skill_groups: includeSkills(['Python'])};
  assert.deepEqual(ids(jobs, {...filters, seniority: 'junior'}), [1]);
  assert.deepEqual(ids(jobs, {...filters, seniority: null}), [1, 2, 3]);
});

test('chat salary floor uses comparable advertised minimums and keeps the other filters', () => {
  const posting = {
    title: 'Backend developer', seniority: 'junior', location: 'Bratislava',
    required_skills: ['Python'], salary_min: 1500, salary_currency: 'EUR'
  };
  const jobs = [
    {id: 1, ...posting},
    {id: 2, ...posting, salary_min: 1400, salary_max: 1800},
    {id: 3, ...posting, salary_min: null, salary_max: 2000},
    {id: 4, ...posting, salary_min: 18000, salary_period: 'year'},
    {id: 5, ...posting, salary_min: 2000, salary_basis: 'net'},
    {id: 6, ...posting, salary_min: 1800, salary_currency: 'USD'},
    {id: 7, ...posting, salary_min: 2000, salary_currency: 'GBP'},
    {id: 8, ...posting, salary_min: 3000, location: 'Košice'}
  ];
  const filters = {
    role: 'Backend', seniority: 'junior', city: 'Bratislava',
    skill_groups: includeSkills(['Python']), min_salary_eur_monthly: 1500
  };
  assert.deepEqual(ids(jobs, filters, {USD: 1.2}), [1, 4, 6]);
});
