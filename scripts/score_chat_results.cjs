'use strict';

const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');

const model = readFileSync(join(__dirname, '../frontend/analytics-model.js'), 'utf8');
const input = JSON.parse(readFileSync(0, 'utf8'));
const ids = runInNewContext(model + `
  input.queries.map(filters => filters === null ? null :
    SkillAnalytics.filterChatJobs(input.jobs, filters, input.rates).map(job => job.id).sort())
`, {input});
process.stdout.write(JSON.stringify(ids));
