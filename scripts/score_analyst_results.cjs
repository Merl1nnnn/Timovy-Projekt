'use strict';

const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');
const {fixture, queries} = JSON.parse(readFileSync(0, 'utf8'));
const codes = ['analytics-model.js', 'analyst-model.js']
  .map(file => readFileSync(join(__dirname, '../frontend', file), 'utf8')).join('\n');
const results = runInNewContext(codes + `
  const context = {
    baseJobs: fixture.jobs, dashboardCandidates: fixture.jobs.filter(job => fixture.dashboard_ids.includes(job.id)),
    dashboardJobs: fixture.jobs.filter(job => fixture.dashboard_ids.includes(job.id)),
    dataset: fixture.dataset, rates: fixture.rates
  };
  queries.map(query => query === null ? null : AnalystModel.run(query, context))
`, {fixture, queries});
process.stdout.write(JSON.stringify(results));
