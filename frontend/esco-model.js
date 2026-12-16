'use strict';

// Input is the dashboard's deduplicated, eligible sample after dates and skills.
// The main table counts a posting once. Occupation groups may overlap.
const EscoAnalytics = (() => {
  function leaders(job) {
    const choices = job.occupation_candidates || [];
    const peak = Math.max(...choices.map(c => c.score));
    const unique = new Map();
    for (const candidate of choices) {
      if (peak - candidate.score <= 0.0450001 && candidate.score > (unique.get(candidate.code)?.score ?? -Infinity)) {
        unique.set(candidate.code, candidate);
      }
    }
    return [...unique.values()].sort((a, b) => b.score - a.score);
  }

  function overview(jobs, filter, pay) {
    const groups = new Map();
    const counts = {all: jobs.length, single: 0, close: 0, none: 0};
    const selected = [];
    for (const job of jobs) {
      const best = leaders(job);
      const kind = !best.length ? 'none' : best.length === 1 ? 'single' : 'close';
      counts[kind]++;
      if (filter !== 'all' && kind !== filter) continue;
      const item = {job, best};
      selected.push(item);
      for (const role of best) {
        if (!groups.has(role.code)) groups.set(role.code, {role, items: []});
        groups.get(role.code).items.push(item);
      }
    }
    const ranking = Array.from(groups.values(), ({role, items}) => ({
      role, items, count: items.length,
      salary: SkillAnalytics.salaryGroups(items.map(item => item.job), pay)[0] || null
    }));
    ranking.sort((a,b) => b.count - a.count || a.role.code.localeCompare(b.role.code, 'en'));
    return {selected, counts, ranking};
  }

  function profile(items, pay) {
    const jobs = items.map(item => item.job);
    const salary = SkillAnalytics.salaryGroups(jobs, pay)[0] || null;
    const seniority = SkillAnalytics.histogram(jobs, 'seniority');
    const estimated = jobs.filter(j => j.seniority && j.seniority_source === 'experience').length;
    const technology = SkillAnalytics.catalog(jobs, {types: ['technology']}).slice(0, 8).map(skill => {
      const presence = SkillAnalytics.skillPresence(jobs, skill.key);
      return {...skill, required: presence.requiredOnly + presence.both, optional: presence.niceOnly};
    });
    return {size: jobs.length, salary, seniority, estimated, technology};
  }

  return {leaders, overview, profile};
})();
