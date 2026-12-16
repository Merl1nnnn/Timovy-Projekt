'use strict';

const AnalystModel = (() => {
  function validQuery(query) {
    const filters = query?.filters;
    const list = values => Array.isArray(values) && values.every(value => typeof value === 'string' && value.trim());
    const label = value => value === null || (typeof value === 'string' && value.trim());
    if (!['job_search', 'skill_demand', 'top_skills', 'salary_analytics', 'skill_comparison', 'skill_relationships', 'profile_comparison'].includes(query?.intent) ||
        !['dataset', 'dashboard'].includes(query.scope) || !list(query.target_skills) ||
        !(query.intent === 'skill_relationships' ? query.target_skills.length >= 1 && query.target_skills.length <= 3
          : query.target_skills.length === (query.intent === 'skill_comparison' ? 2 : query.intent === 'skill_demand' ? 1 : 0)) ||
        new Set(query.target_skills.map(SkillAnalytics.keyOf)).size !== query.target_skills.length ||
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
          !roles.every(role => typeof role === 'string' && SkillAnalytics.canonicalRole(role) === role) || filters.role !== null) return false;
    } else if (query.target_roles != null) return false;
    if (['top_skills', 'skill_relationships'].includes(query.intent)) {
      const ranking = query.ranking;
      if (!ranking || !Number.isInteger(ranking.limit) || ranking.limit < 1 || ranking.limit > 50 ||
          !['all', 'technology', 'human_language', 'soft_skill'].includes(ranking.skill_type)) return false;
    } else if (query.ranking != null) return false;
    return true;
  }

  const key = SkillAnalytics.keyOf;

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
    const candidates = SkillAnalytics.filterChatJobs(
      query.scope === 'dashboard' ? context.dashboardCandidates : context.baseJobs, query.filters, context.rates);
    return {candidates, eligible: SkillAnalytics.eligibleJobs(candidates)};
  }

  function skillDemand(query, context) {
    const target = query.target_skills[0];
    const {candidates, eligible} = contextualScope(query, context);
    const matched = SkillAnalytics.matchingJobs(eligible, [target]);
    const summary = SkillAnalytics.summarize(matched, {currency: 'EUR', period: 'month', rates: context.rates});
    const pay = summary.salaryGroups.find(row => row.currency === 'EUR' && row.period === 'month');
    const presence = SkillAnalytics.skillPresence(matched, target);
    const typed = new Set([...SkillAnalytics.skillTypes(matched)]
      .filter(([, type]) => type === 'technology').map(([key]) => key));
    const related = summary.skills.filter(skill => skill.key !== key(target));
    const provenance = {title: 0, experience: 0, unknown: 0};
    for (const job of matched) {
      const source = ['title', 'experience'].includes(job.seniority_source) && job.seniority
        ? job.seniority_source : 'unknown';
      provenance[source]++;
    }
    const meta = metadata(query, context, candidates, eligible);
    meta.targetExcluded = SkillAnalytics.matchingJobs(candidates, [target]).length - matched.length;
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
        specializations: SkillAnalytics.histogram(matched, 'specialization'), provenance
      }
    };
  }

  function topSkills(query, context) {
    const {candidates, eligible} = contextualScope(query, context);
    const {limit, skill_type: category} = query.ranking;
    const catalog = SkillAnalytics.catalog(eligible);
    const types = SkillAnalytics.skillTypes(eligible);
    const ranked = catalog.filter(skill => category === 'all' || types.get(skill.key) === category);
    const rows = ranked.slice(0, limit).map(skill => {
      const {requiredOnly, niceOnly, both} = SkillAnalytics.skillPresence(eligible, skill.key);
      return {...skill, share: skill.count / eligible.length, required: requiredOnly + both, nice: niceOnly + both};
    });
    const selected = new Set(rows.map(skill => skill.key));
    const jobs = eligible.filter(job => SkillAnalytics.skillsOf(job).some(skill => selected.has(key(skill))));
    return {
      kind: 'top_skills', ranking: query.ranking, metadata: metadata(query, context, candidates, eligible),
      coverage: {known: catalog.filter(skill => types.has(skill.key)).length,
        unknown: catalog.filter(skill => !types.has(skill.key)).length, categoryCount: ranked.length},
      rows, jobs
    };
  }

  function salaryAnalytics(query, context) {
    const {candidates, eligible} = contextualScope(query, context);
    const options = {currency: 'EUR', period: 'month', rates: context.rates};
    const salary = SkillAnalytics.salaryGroups(eligible, options)[0] || null;
    return {
      kind: 'salary_analytics', metadata: metadata(query, context, candidates, eligible),
      jobs: eligible, salary, distribution: SkillAnalytics.salaryHistogram(salary),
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
    const {rows, jobs, coverage} = SkillAnalytics.skillRelationships(eligible, anchors, {
      category: query.ranking.skill_type, limit: query.ranking.limit
    });
    const meta = metadata(query, context, candidates, eligible);
    meta.targetExcluded = SkillAnalytics.matchingJobs(candidates, anchors).length - jobs.length;
    return {kind: 'skill_relationships', anchors, ranking: query.ranking, metadata: meta,
      rows, jobs, coverage, anchorCount: jobs.length};
  }

  const routes = {
    job_search: (query, context) => ({
      kind: 'job_search', filters: query.filters,
      jobs: SkillAnalytics.filterChatJobs(query.scope === 'dataset'
        ? SkillAnalytics.eligibleJobs(context.baseJobs) : context.dashboardJobs, query.filters, context.rates)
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

  return {run, validQuery};
})();
