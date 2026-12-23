import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.export_results import export


class ExportTests(unittest.TestCase):
    def test_allowlist_redaction_and_deduplication(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = {'title': 'Developer test@example.com +421 900 123 456',
                      'source_url': 'http://localhost/job/1', 'required_skills': ['Python'],
                      'raw_html': 'private raw text', 'api_key': 'SECRET'}
            source = root / 'in.jsonl'
            source.write_text('\n'.join([json.dumps(record)] * 2))
            result = export(source, root / 'out.json', 'synthetic')
            self.assertEqual(len(result['jobs']), 1)
            self.assertEqual(result['jobs'][0]['title'], 'Developer [email removed] [phone removed]')
            self.assertNotIn('api_key', result['jobs'][0])
            self.assertNotIn('raw_html', result['jobs'][0])

    def test_role_ai_focus_and_seniority_source_are_exported(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = {'title': 'ML engineer', 'source_url': 'http://localhost/job/1', 'specialization': 'Data/BI/ML',
                      'ai_focus': True, 'seniority': 'senior', 'seniority_source': 'experience'}
            source = root / 'in.jsonl'
            source.write_text(json.dumps(record))
            job = export(source, root / 'out.json', 'real')['jobs'][0]
            self.assertEqual((job['specialization'], job['ai_focus'], job['seniority_source']),
                             ('Data/BI/ML', True, 'experience'))

    def test_salary_amounts_are_not_redacted_as_phones(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = {'title': 'Developer 2 000 - 2 500 EUR, call 00421 905 123 456',
                      'source_url': 'http://localhost/job/1'}
            source = root / 'in.jsonl'
            source.write_text(json.dumps(record))
            result = export(source, root / 'out.json', 'synthetic')
            self.assertEqual(result['jobs'][0]['title'], 'Developer 2 000 - 2 500 EUR, call [phone removed]')

    def test_skill_quotes_are_exported_redacted_and_must_be_short(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            record = {'title': 'Dev', 'source_url': 'http://localhost/job/1', 'required_skills': ['Python'],
                      'skill_evidence': {'Python': 'Python, write to hr@example.com'}, 'unsupported_skills': ['Rust']}
            source = root / 'in.jsonl'
            source.write_text(json.dumps(record))
            job = export(source, root / 'out.json', 'real')['jobs'][0]
            self.assertEqual(job['skill_evidence'], {'Python': 'Python, write to [email removed]'})
            self.assertNotIn('unsupported_skills', job)
            source.write_text(json.dumps(record | {'skill_evidence': {'Python': 'x' * 401}}))
            with self.assertRaises(ValueError):
                export(source, root / 'out.json', 'real')

    def test_invalid_input_preserves_published_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'out.json'
            output.write_text('previous')
            source = root / 'in.jsonl'
            for content in ['', '{"title":"job","required_skills":"Python"}', 'invalid json']:
                source.write_text(content)
                with self.assertRaises(ValueError):
                    export(source, output, 'synthetic')
                self.assertEqual(output.read_text(), 'previous')


if __name__ == '__main__':
    unittest.main()
