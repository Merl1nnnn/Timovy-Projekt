"""Rank occupations using official titles, locally corroborated roles and existing dictionary URIs."""
import re
from collections import Counter
from math import log
from unicodedata import normalize

from occupations.catalog import VERSION, digest
from occupations.role_hints import role_hints, unrelated_context

STOP = set("a an and the or of for in na pre v s z do senior junior medior lead m f d z ka sk en".split())


# Narrow implementation roles take precedence over a generic software
# development signal when both are evidenced. Keep both as candidates.
DEVELOPMENT_SPECIALISMS = frozenset({
    "2512.4.1", "2512.5", "2512.8", "2512.9", "2513.1", "2513.5",
    "2514.2", "2514.2.1", "2514.2.2", "2514.3", "2514.4", "2521.3",
})


def phrase(text):
    folded = normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return tuple(word for word in re.findall(r"[a-z0-9+#]+", folded) if word not in STOP)


def contains_phrase(parts, label):
    return any(part[i:i + len(label)] == label for part in parts for i in range(len(part) - len(label) + 1))


class OccupationRanker:
    """Rank by official names, corroborated duties and existing skill links."""
    def __init__(self, rows):
        self.codes = {row["code"] for row in rows}
        self.items = []
        freq = Counter()
        for row in rows:
            names = [(label.strip(), phrase(label)) for label in [*row["labels"].values(), *row["aliases"]]]
            freq.update({term for _, name in names for term in name})
            self.items.append((row, names, set(row["essential"]), set(row["optional"])))
        self.weight = {term: 1 + log((1 + len(rows)) / (1 + n)) for term, n in freq.items()}

    def score(self, terms):
        return sum(self.weight.get(term, 1) for term in sorted(terms))

    def rank(self, title, confirmed, hints=None):
        # A title can advertise several roles. Never join "Data" on one side
        # of a separator with "Architect" on the other to invent a third role.
        parts = [phrase(part) for part in re.split(r"[/|;,•–—]|\s+-\s+", title)]
        words = set(phrase(title))
        segments = [set(part) for part in parts]
        # A rule outside a supplied subcatalogue must not lower a valid match.
        hints = {k: v for k, v in (hints or {}).items() if k in self.codes}
        specialized = not DEVELOPMENT_SPECIALISMS.isdisjoint(hints)
        ranked = []
        for row, names, essential, optional in self.items:
            # Shared fragments such as "systems engineer" must not imply "intelligent systems engineer".
            # Require a full official name/alias, or strong overlap across at least three tokens.
            matches = []
            for label, sequence in names:
                name = set(sequence)
                common = words & name
                if not common or (common != name and len(common) < 3):
                    continue
                if not any(common <= segment for segment in segments):
                    continue
                similarity = 2 * self.score(common) / (self.score(words) + self.score(name))
                if common == name or similarity >= 0.7:
                    adjacent = contains_phrase(parts, sequence)
                    # Preserve useful reordered words, prefer an intact multi-word name.
                    if not adjacent:
                        similarity *= 0.8
                    elif len(name) >= 2:
                        # Keep a complete phrase visible even inside a long advert title.
                        similarity = 0.8 * similarity + 0.2
                    matches.append((similarity, adjacent, label, sorted(common)))
            lexical, adjacent, label, evidence = max(matches, default=(0, False, "", []))
            hint = hints.get(row["code"])
            # A corroborated specialty outranks a generic alias. Retain a smaller
            # title contribution to distinguish candidates within the same tier.
            if hint:
                base = 0.90 if hint["specific"] else 0.76
                if row["code"] == "2512.4" and specialized:
                    base = 0.58
                lexical = base + 0.10 * lexical
            elif hints:
                # Retain exact preferred titles over a broad contextual match.
                preferred = adjacent and lexical == 1 and label in row["labels"].values()
                lexical *= 0.87 if preferred else 0.67
            primary, secondary = confirmed & essential, confirmed & (optional - essential)
            if lexical < 0.4 and len(primary | secondary) < 2:
                continue
            overlap = min(1, (len(primary) + 0.5 * len(secondary)) / 3)
            score = 0.65 * lexical + 0.35 * overlap
            ranked.append({k: row[k] for k in ("uri", "code", "labels")} |
                          {"score": round(score, 4), "title_score": round(lexical, 4),
                           "title_terms": evidence, "role_hint": hint, "matched_label": label, "phrase_match": adjacent,
                           "skill_score": round(overlap, 4), "matched_skills": sorted(primary | secondary)})
        return sorted(ranked, key=lambda row: (-row["score"], row["uri"]))[:5]


def annotate(jobs, catalogue):
    if catalogue["esco_version"] != VERSION:
        raise ValueError(f"Expected ESCO {VERSION}")
    rows = [r for r in catalogue["occupations"] if "/occupation/" in r["uri"]]
    if not rows or len(set(r["uri"] for r in rows)) != len(rows):
        raise ValueError("Empty or duplicate ESCO occupations")
    ranker = OccupationRanker(rows)
    for job in jobs:
        names = {skill["esco_uri"]: skill["canonical"] for skill in job.get("skills", [])
                 if skill.get("status") == "known" and skill.get("esco_uri") and skill.get("canonical")}
        choices = [] if unrelated_context(job) else ranker.rank(job.get("title") or "", set(names), role_hints(job))
        for choice in choices:
            choice["matched_names"] = [names[uri] for uri in choice["matched_skills"]]
        job["occupation_candidates"] = choices
    return {"version": VERSION, "occupations": len(rows), "fingerprint": digest(catalogue),
            "ranker": "title-duties-dictionary-v2"}
