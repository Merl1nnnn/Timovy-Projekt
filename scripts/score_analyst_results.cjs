'use strict';

const {readFileSync} = require('node:fs');
const {run} = require('./analyst_model.cjs');

const {fixture, queries} = JSON.parse(readFileSync(0, 'utf8'));
const selected = fixture.jobs.filter(job => fixture.dashboard_ids.includes(job.id));
const context = {
  baseJobs: fixture.jobs, dashboardCandidates: selected, dashboardJobs: selected,
  dataset: fixture.dataset, rates: fixture.rates
};
const results = queries.map(query => query === null ? null : run(query, context));
process.stdout.write(JSON.stringify(results));
