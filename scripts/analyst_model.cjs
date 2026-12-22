'use strict';

// Offline reference calculations for the analyst and chat evaluations.
// Reuse the published model's public functions without changing the Pages bundle.
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');

const source = readFileSync(join(__dirname, '../frontend/analytics-model.js'), 'utf8');
const SkillAnalytics = runInNewContext(source + '\nSkillAnalytics');
const {catalog, matchingJobs, rolesOf, skillsOf, skillTypes} = SkillAnalytics;
const clean = value => typeof value === 'string' ? value.normalize('NFKC').trim().replace(/\s+/g, ' ') : '';
const keyOf = value => clean(value).toLowerCase();
const canonicalRole = specialization => rolesOf({specialization})[0] ?? null;

function eligibleJobs(jobs) {
  return SkillAnalytics.eligibleJobs(jobs).filter(job => job.analyst_validation?.status !== 'review');
}

function filterChatJobs(jobs, filters, rates) {
  const role = keyOf(canonicalRole(filters.role) || filters.role);
  const seniority = keyOf(filters.seniority);
  const cityKey = value => keyOf(value).normalize('NFD').replace(/\p{M}/gu, '');
  const city = cityKey(filters.city);
  const minimum = filters.min_salary_eur_monthly;
  const groups = filters.skill_groups.map(({include, exclude}) => ({
    include: include.map(keyOf), exclude: exclude.map(keyOf)
  }));
  return jobs.filter(job => {
    if (role && !rolesOf(job).some(value => keyOf(value) === role) && keyOf(job.specialization) !== role) return false;
    if (seniority && keyOf(job.seniority) !== seniority) return false;
    if (city && !clean(job.location).split(',').some(value => cityKey(value) === city)) return false;
    if (minimum != null) {
      const amount = SkillAnalytics.convertedSalary(job, {currency: 'EUR', period: 'month', rates});
      if (amount === null || amount < minimum) return false;
    }
    if (!groups.length) return true;
    const skills = new Set(skillsOf(job).map(keyOf));
    return groups.some(({include, exclude}) =>
      include.every(skill => skills.has(skill)) && !exclude.some(skill => skills.has(skill)));
  });
}

function skillPresence(jobs, target) {
  const key = keyOf(target);
  const contains = list => Array.isArray(list) && list.some(value => keyOf(value) === key);
  const presence = {requiredOnly: 0, niceOnly: 0, both: 0};
  for (const job of jobs) {
    const required = contains(job.required_skills);
    const nice = contains(job.nice_to_have_skills);
    if (required || nice) presence[required && nice ? 'both' : required ? 'requiredOnly' : 'niceOnly']++;
  }
  return presence;
}

function relatedSkills(jobs, anchors, {category = 'all', limit = 10} = {}) {
  const matched = matchingJobs(jobs, anchors);
  const selected = new Set(anchors.map(keyOf));
  const baseline = new Map(catalog(jobs).map(skill => [skill.key, skill.count]));
  const types = skillTypes(jobs);
  const related = catalog(matched).filter(skill => !selected.has(skill.key));
  const ranked = related.filter(skill => category === 'all' || types.get(skill.key) === category);
  const rows = ranked.slice(0, limit).map(skill => {
    const confidence = skill.count / matched.length;
    const baseCount = baseline.get(skill.key);
    const baseShare = baseCount / jobs.length;
    return {key: skill.key, name: skill.name, count: skill.count, baseCount, baseShare, confidence, support: skill.count / jobs.length, lift: confidence / baseShare};
  });
  return {rows, jobs: matched, coverage: {categoryCount: ranked.length,
    unknown: related.filter(skill => !types.has(skill.key)).length}};
}

function salaryHistogram(group) {
  if (!group?.count) return [];
  const bins = group.min === group.max ? 1 : Math.min(7, Math.ceil(Math.sqrt(group.count)));
  const width = (group.max - group.min) / bins || 1;
  const rows = Array.from({length: bins}, (_, index) => ({
    from: group.min + index * width, to: bins === 1 ? group.max : group.min + (index + 1) * width, count: 0
  }));
  for (const value of group.values) rows[Math.min(bins - 1, Math.floor((value - group.min) / width))].count++;
  return rows;
}

function specializations(jobs) {
  const groups = new Map();
  for (const job of jobs) {
    const name = clean(job.specialization) || 'unknown';
    const key = keyOf(name);
    if (!groups.has(key)) groups.set(key, {name, count: 0});
    groups.get(key).count++;
  }
  return [...groups.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name, 'en'));
}

function validQuery(query) {
  const filters = query?.filters;
  const list = values => Array.isArray(values) && values.every(value => typeof value === 'string' && value.trim());
  const label = value => value === null || (typeof value === 'string' && value.trim());
  if (!['job_search', 'skill_demand', 'top_skills', 'salary_analytics', 'skill_comparison', 'skill_relationships', 'profile_comparison'].includes(query?.intent) ||
      !['dataset', 'dashboard'].includes(query.scope) || !list(query.target_skills) ||
      !(query.intent === 'skill_relationships' ? query.target_skills.length >= 1 && query.target_skills.length <= 3
        : query.target_skills.length === (query.intent === 'skill_comparison' ? 2 : query.intent === 'skill_demand' ? 1 : 0)) ||
      new Set(query.target_skills.map(keyOf)).size !== query.target_skills.length ||
      !filters || !label(filters.city) || !label(filters.role) ||
      (filters.seniority !== null && !['junior', 'medior', 'senior', 'lead'].includes(filters.seniority)) ||
      (filters.min_salary_eur_monthly !== null &&
       (!Number.isFinite(filters.min_salary_eur_monthly) || filters.min_salary_eur_monthly <= 0)) ||
      !Array.isArray(filters.skill_groups) ||
      !filters.skill_groups.every(group => list(group?.include) && list(group?.exclude) &&
        group.include.length + group.exclude.length > 0)) return false;
  if (query.intent === 'profile_comparison') {
    const roles = query.target_roles;
    if (!Array.isArray(roles) || roles.length !== 2 || roles[0] === roles[1] ||
        !roles.every(role => typeof role === 'string' && canonicalRole(role) === role) || filters.role !== null) return false;
  } else if (query.target_roles != null) return false;
  if (['top_skills', 'skill_relationships'].includes(query.intent)) {
    const ranking = query.ranking;
    if (!ranking || !Number.isInteger(ranking.limit) || ranking.limit < 1 || ranking.limit > 50 ||
        !['all', 'technology', 'human_language', 'soft_skill'].includes(ranking.skill_type)) return false;
  } else if (query.ranking != null) return false;
  return true;
}

function metadata(query, context, candidates, eligible) {
  const dates = candidates.map(job => typeof job.scraped_at === 'string' ? job.scraped_at.slice(0, 10) : '')
    .filter(date => /^\d{4}-\d{2}-\d{2}$/.test(date)).sort();
  return {
    scope: query.scope, kind: context.dataset?.dataset_kind ?? null,
    snapshot: context.dataset?.generated_at ?? null,
    sites: [...new Set(context.baseJobs.flatMap(job => [job.site, ...(job.sources || []).map(source => source.site)]).filter(Boolean))].sort(),
    filters: query.filters, dashboard: query.scope === 'dashboard' ? context.dashboardFilters : null,
    candidateCount: candidates.length, sampleCount: eligible.length, excludedCount: candidates.length - eligible.length,
    collectionFrom: dates[0] ?? null, collectionTo: dates.at(-1) ?? null
  };
}

function contextualScope(query, context) {
  const candidates = filterChatJobs(
    query.scope === 'dashboard' ? context.dashboardCandidates : context.baseJobs, query.filters, context.rates);
  return {candidates, eligible: eligibleJobs(candidates)};
}

function skillDemand(query, context) {
  const target = query.target_skills[0];
  const {candidates, eligible} = contextualScope(query, context);
  const matched = matchingJobs(eligible, [target]);
  const summary = SkillAnalytics.summarize(matched, {currency: 'EUR', period: 'month', rates: context.rates});
  const pay = summary.salaryGroups.find(row => row.currency === 'EUR' && row.period === 'month');
  const presence = skillPresence(matched, target);
  const typed = new Set([...skillTypes(matched)]
    .filter(([, type]) => type === 'technology').map(([key]) => key));
  const related = summary.skills.filter(skill => skill.key !== keyOf(target));
  const provenance = {title: 0, experience: 0, unknown: 0};
  for (const job of matched) {
    const source = ['title', 'experience'].includes(job.seniority_source) && job.seniority
      ? job.seniority_source : 'unknown';
    provenance[source]++;
  }
  const meta = metadata(query, context, candidates, eligible);
  meta.targetExcluded = matchingJobs(candidates, [target]).length - matched.length;
  return {
    kind: 'skill_demand', target, metadata: meta, jobs: matched,
    kpis: {
      count: summary.count, share: eligible.length ? summary.count / eligible.length : null,
      companies: summary.companies, median: pay?.median ?? null, salaryCount: pay?.count ?? 0
    },
    charts: {
      related: related.filter(skill => !typed.size || typed.has(skill.key)).slice(0, 8),
      typedOnly: typed.size > 0, presence,
      cities: summary.locations, seniority: summary.seniority,
      specializations: specializations(matched), provenance
    }
  };
}

function topSkills(query, context) {
  const {candidates, eligible} = contextualScope(query, context);
  const {limit, skill_type: category} = query.ranking;
  const allSkills = catalog(eligible);
  const types = skillTypes(eligible);
  const ranked = allSkills.filter(skill => category === 'all' || types.get(skill.key) === category);
  const rows = ranked.slice(0, limit).map(skill => {
    const {requiredOnly, niceOnly, both} = skillPresence(eligible, skill.key);
    return {...skill, share: skill.count / eligible.length, required: requiredOnly + both, nice: niceOnly + both};
  });
  const selected = new Set(rows.map(skill => skill.key));
  const jobs = eligible.filter(job => skillsOf(job).some(skill => selected.has(keyOf(skill))));
  return {
    kind: 'top_skills', ranking: query.ranking, metadata: metadata(query, context, candidates, eligible),
    coverage: {known: allSkills.filter(skill => types.has(skill.key)).length,
      unknown: allSkills.filter(skill => !types.has(skill.key)).length, categoryCount: ranked.length},
    rows, jobs
  };
}

function salaryAnalytics(query, context) {
  const {candidates, eligible} = contextualScope(query, context);
  const options = {currency: 'EUR', period: 'month', rates: context.rates};
  const salary = SkillAnalytics.salaryGroups(eligible, options)[0] || null;
  if (salary) salary.mean = salary.values.reduce((sum, value) => sum + value, 0) / salary.count;
  return {
    kind: 'salary_analytics', metadata: metadata(query, context, candidates, eligible),
    jobs: eligible, salary, distribution: salaryHistogram(salary),
    groups: {seniority: SkillAnalytics.groupedSalary(eligible, 'seniority', options),
      location: SkillAnalytics.groupedSalary(eligible, 'location', options)}
  };
}

function comparisonResult(query, context, names, profiles) {
  const {candidates, eligible} = contextualScope(query, context);
  const options = {currency: 'EUR', period: 'month', rates: context.rates, convert: true};
  const comparison = SkillAnalytics.compareProfiles(eligible, profiles[0], profiles[1], options);
  const descriptions = [comparison.a, comparison.b];
  const rows = descriptions.map((data, index) => ({
    name: names[index], count: data.count, share: data.share, companies: data.companies,
    median: data.salary?.median ?? null, salaryCount: data.salary?.count ?? 0
  }));
  const both = comparison.overlap;
  const overlap = {both, firstOnly: rows[0].count - both, secondOnly: rows[1].count - both,
    neither: eligible.length - rows[0].count - rows[1].count + both};
  const matching = new Set(profiles.flatMap(profile => SkillAnalytics.filterProfile(eligible, profile)));
  const jobs = eligible.filter(job => matching.has(job));
  const result = {kind: query.intent, metadata: metadata(query, context, candidates, eligible), rows, overlap, jobs};
  if (query.intent === 'profile_comparison') {
    result.profiles = profiles;
    result.details = descriptions.map((data, index) => ({
      name: names[index], remoteCount: data.remoteCount, topSkills: data.skills.slice(0, 5),
      seniority: data.seniority, p25: data.salary?.p25 ?? null, p75: data.salary?.p75 ?? null
    }));
  }
  return result;
}

function skillComparison(query, context) {
  return comparisonResult(query, context, query.target_skills, query.target_skills.map(skill => ({skills: [skill]})));
}

function profileComparison(query, context) {
  return comparisonResult(query, context, query.target_roles, query.target_roles.map(role => ({role})));
}

function skillRelationships(query, context) {
  const {candidates, eligible} = contextualScope(query, context);
  const anchors = query.target_skills;
  const {rows, jobs, coverage} = relatedSkills(eligible, anchors, {
    category: query.ranking.skill_type, limit: query.ranking.limit
  });
  const meta = metadata(query, context, candidates, eligible);
  meta.targetExcluded = matchingJobs(candidates, anchors).length - jobs.length;
  return {kind: 'skill_relationships', anchors, ranking: query.ranking, metadata: meta,
    rows, jobs, coverage, anchorCount: jobs.length};
}

const routes = {
  job_search: (query, context) => ({
    kind: 'job_search', filters: query.filters,
    jobs: filterChatJobs(query.scope === 'dataset'
      ? eligibleJobs(context.baseJobs) : context.dashboardJobs, query.filters, context.rates)
  }),
  skill_demand: skillDemand,
  top_skills: topSkills,
  salary_analytics: salaryAnalytics,
  skill_comparison: skillComparison,
  skill_relationships: skillRelationships,
  profile_comparison: profileComparison
};

function run(query, context) {
  if (!validQuery(query)) throw new Error('Invalid analyst query');
  return routes[query.intent](query, context);
}

module.exports = {run, filterChatJobs};
