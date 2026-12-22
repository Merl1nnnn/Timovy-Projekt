'use strict';

const {readFileSync} = require('node:fs');
const {filterChatJobs} = require('./analyst_model.cjs');

const {jobs, queries, rates} = JSON.parse(readFileSync(0, 'utf8'));
const ids = queries.map(filters => filters === null ? null :
  filterChatJobs(jobs, filters, rates).map(job => job.id).sort());
process.stdout.write(JSON.stringify(ids));
