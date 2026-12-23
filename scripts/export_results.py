"""Builds the public JSON for the frontend from the local jobs.jsonl."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys

FIELDS = ('title', 'company', 'location', 'remote', 'employment_type', 'seniority',
          'specialization', 'required_skills', 'nice_to_have_skills', 'skill_evidence', 'min_experience_years',
          'education', 'salary_min', 'salary_max', 'salary_currency', 'summary', 'language', 'source_url',
          'site', 'id', 'confidence', 'low_confidence', 'quality_issues', 'model', 'parsed_at', 'skills', 'ai_focus', 'seniority_source')
SKILL_DETAIL = ('raw', 'canonical', 'type', 'parent', 'esco_uri', 'list', 'status', 'quote')
EMAIL = re.compile(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}')
# Not right after "<digit> ", so amounts like "2 000 - 2 500 EUR" are not taken for phone numbers.
PHONE = re.compile(r'(?<!\w)(?<!\d )(?:\+|00)\d[\d ()-]{7,}\d')


MAX_QUOTE = 400  # skill_evidence holds short quotes, never whole postings


def redact(value):
    # Raw HTML/text and arbitrary internal fields are never exported.
    if isinstance(value, str):
        return PHONE.sub('[phone removed]', EMAIL.sub('[email removed]', value))
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items()}
    return value


def _skill_dictionary():
    """Real postings get canonical skill names from skills/dictionary.csv (synthetic data is left as parsed)."""
    root = str(Path(__file__).resolve().parents[1])
    if root not in sys.path:
        sys.path.insert(0, root)
    from skills.canonicalize import apply
    from skills.dictionary import Dictionary
    dictionary = Dictionary.load()
    return lambda record: apply(record, dictionary)


def export(source: Path, output: Path, kind: str) -> dict:
    jobs = []
    seen = set()
    canonicalize = _skill_dictionary() if kind == 'real' else None
    for number, line in enumerate(source.read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip():
            continue
        record = json.loads(line)
        if not isinstance(record, dict) or not isinstance(record.get('title'), str):
            raise ValueError(f'Рядок {number}: потрібен об’єкт із title')
        for key in ('required_skills', 'nice_to_have_skills', 'quality_issues'):
            if key in record and (not isinstance(record[key], list) or
                                  not all(isinstance(v, str) for v in record[key])):
                raise ValueError(f'Рядок {number}: {key} має бути списком рядків')
        quotes = record.get('skill_evidence', {})
        if not isinstance(quotes, dict) or not all(isinstance(v, str) and len(v) <= MAX_QUOTE for v in quotes.values()):
            raise ValueError(f'Рядок {number}: skill_evidence має містити короткі цитати')
        key = record.get('source_url')
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        if canonicalize:
            record = canonicalize(record)
            # Only the listed keys of each skill leave the machine, and quotes stay short.
            record['skills'] = [{k: s.get(k) for k in SKILL_DETAIL} for s in record['skills']]
            if any(isinstance(s['quote'], str) and len(s['quote']) > MAX_QUOTE for s in record['skills']):
                raise ValueError(f'Рядок {number}: цитата навички довша за {MAX_QUOTE} символів')
        else:
            record.pop('skills', None)
        job = {k: redact(record[k]) for k in FIELDS if k in record}
        for stamp in ('scraped_at', 'published_at'):
            if isinstance(record.get(stamp), str):
                try:
                    datetime.fromisoformat(record[stamp])
                except ValueError:
                    continue
                job[stamp] = record[stamp]
        if record.get('salary_period') in ('hour', 'month', 'year'):
            job['salary_period'] = record['salary_period']
        if type(record.get('company_headcount')) is int and record['company_headcount'] > 0:
            job['company_headcount'] = record['company_headcount']
        digest = record.get('text_hash')
        if kind == 'synthetic' and isinstance(digest, str) and re.fullmatch('[a-f0-9]{64}', digest):
            job['text_hash'] = digest
        jobs.append(job)
    if not jobs:
        raise ValueError('Порожній набір: попередня публікація не буде замінена')
    payload = {'schema_version': 1, 'dataset_kind': kind,
               'generated_at': datetime.now(timezone.utc).isoformat(), 'jobs': jobs}
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(output)
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=None,
                        help='default: frontend/data/jobs.json (synthetic) or frontend/data/jobs_real.json (real)')
    parser.add_argument('--kind', choices=['synthetic', 'real'], default='synthetic')
    args = parser.parse_args()
    output = args.output or Path('frontend/data/jobs_real.json' if args.kind == 'real' else 'frontend/data/jobs.json')
    payload = export(args.input, output, args.kind)
    print(f"Підготовлено {len(payload['jobs'])} публічних записів: {output}")


if __name__ == '__main__':
    main()
