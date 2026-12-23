'use strict';
/* Analytics tab "Seniority": postings by level and by minimum years of experience. */

Object.assign(MESSAGES.en, {yearsN: '{n} y'});
Object.assign(MESSAGES.uk, {yearsN: '{n} р.'});
Object.assign(MESSAGES.sk, {yearsN: '{n} r.'});

function renderSeniority(jobs) {
  const levels = rank(jobs, job => (job.seniority ? [job.seniority] : []), SENIORITY_ORDER.length)
    .sort((a, b) => SENIORITY_ORDER.indexOf(a[0]) - SENIORITY_ORDER.indexOf(b[0]));
  bars($('seniority-dist'), levels, jobs.length);
  const years = rank(jobs, job => (job.min_experience_years != null ? [String(job.min_experience_years)] : []), 10)
    .sort((a, b) => Number(a[0]) - Number(b[0])).map(([value, count]) => [t('yearsN', {n: value}), count]);
  bars($('seniority-years'), years, jobs.length);
}

registerAnalyticsSection(renderSeniority);
