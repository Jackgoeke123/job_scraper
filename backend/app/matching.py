"""Resume-to-posting matching.

Scoring blends three signals, each independently explainable in the UI:

  skills   how much of the resume's skill set the posting asks for
  overlap  TF-IDF cosine similarity between resume text and posting text
  title    whether the job title belongs to a family the resume points at

No model and no API key: everything is computed locally from the corpus that
was just scraped.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

from .skills import SENIOR_MARKERS, SKILLS, TITLE_FAMILIES

# How each role family reads in an explanation.
FAMILY_LABEL = {
    "software": "software engineering",
    "security": "cybersecurity",
    "data": "data and analytics",
    "quant": "quantitative and trading",
    "finance": "finance",
    "product": "product and consulting",
}

WORD_RE = re.compile(r"[a-z][a-z0-9+#.\-]{1,24}")

STOPWORDS = {
    "the", "and", "for", "with", "you", "our", "are", "will", "that", "this", "have", "from",
    "all", "your", "has", "not", "but", "can", "who", "job", "role", "team", "work", "working",
    "experience", "years", "year", "new", "other", "any", "their", "they", "them", "its", "his",
    "her", "about", "more", "most", "such", "also", "been", "than", "when", "what", "which",
    "were", "was", "would", "should", "could", "may", "might", "must", "into", "out", "over",
    "under", "across", "within", "while", "each", "both", "some", "every", "including", "include",
    "includes", "etc", "via", "per", "one", "two", "three", "well", "like", "make", "help",
    "company", "companies", "employee", "employees", "employment", "opportunity", "equal",
    "benefits", "compensation", "salary", "apply", "application", "applicants", "candidate",
    "candidates", "position", "positions", "hiring", "join", "looking", "seeking", "please",
    "required", "requirements", "qualifications", "preferred", "responsibilities", "ability",
    "strong", "excellent", "great", "good", "best", "high", "us", "we", "to", "of", "in", "a",
    "is", "it", "as", "on", "or", "at", "be", "an", "by", "if", "do", "so", "no", "up",
}


def tokenize(text: str) -> list[str]:
    return [t for t in WORD_RE.findall(text.lower()) if t not in STOPWORDS and len(t) > 2]


# Every alias collapses into ONE alternation so a posting is scanned a single
# time instead of once per skill -- the difference between a rescore taking
# minutes and taking seconds across thousands of postings.
_ALIAS_TO_SKILL = {alias.lower(): name for name, aliases in SKILLS.items() for alias in aliases}

# Longest alias first so "javascript" is tried before "java"; the trailing
# guard is what actually prevents the substring match either way.
_SKILL_RE = re.compile(
    r"(?<![\w+#.])(?:"
    + "|".join(sorted((re.escape(a) for a in _ALIAS_TO_SKILL), key=len, reverse=True))
    + r")(?:es|s)?(?![\w+#.])",
    re.I,
)
_SENIOR_RE = re.compile("|".join(re.escape(m) for m in SENIOR_MARKERS), re.I)


def find_skills(text: str) -> set[str]:
    if not text:
        return set()
    found = set()
    for match in _SKILL_RE.finditer(text.lower()):
        token = match.group(0)
        skill = _ALIAS_TO_SKILL.get(token)
        if skill is None and token.endswith("es"):
            skill = _ALIAS_TO_SKILL.get(token[:-2])
        if skill is None and token.endswith("s"):
            skill = _ALIAS_TO_SKILL.get(token[:-1])
        if skill:
            found.add(skill)
    return found


@dataclass
class Profile:
    """What we learned from the resume."""

    skills: list[str] = field(default_factory=list)
    families: list[str] = field(default_factory=list)
    tokens: Counter = field(default_factory=Counter)
    text: str = ""
    source_path: str = ""

    def to_dict(self) -> dict:
        return {
            "skills": self.skills,
            "families": self.families,
            "top_terms": [t for t, _ in self.tokens.most_common(30)],
            "source_path": self.source_path,
            "char_count": len(self.text),
        }


def build_profile(resume_text: str, source_path: str = "") -> Profile:
    """Turn raw resume text into the skill set and role families we match on."""
    skills = sorted(find_skills(resume_text))
    lowered = resume_text.lower()

    families = []
    for family, keywords in TITLE_FAMILIES.items():
        hits = sum(lowered.count(k) for k in keywords)
        if hits:
            families.append((family, hits))
    families.sort(key=lambda pair: -pair[1])

    return Profile(
        skills=skills,
        families=[f for f, _ in families],
        tokens=Counter(tokenize(resume_text)),
        text=resume_text,
        source_path=source_path,
    )


@dataclass
class Prepared:
    """A posting tokenized once, reused by both the IDF pass and scoring."""

    id: str
    title: str
    counts: Counter
    skills: set


def prepare(job_id: str, title: str, text: str) -> Prepared:
    return Prepared(id=job_id, title=title, counts=Counter(tokenize(text)), skills=find_skills(text))


class Matcher:
    """Scores a fixed corpus of postings against one profile."""

    # Blend weights; they sum to 1.0. Because every component is rescaled
    # against the corpus first, the score is just this blend as a percentage
    # -- no fudge factor, and each weight carries its stated influence.
    W_SKILLS, W_OVERLAP, W_TITLE = 0.45, 0.30, 0.25

    def __init__(self, profile: Profile, doc_freq: Counter, n_docs: int):
        self.profile = profile
        self.n_docs = max(n_docs, 1)
        self.doc_freq = doc_freq

        # IDF is looked up once per token occurrence across the whole corpus,
        # so the logarithms are computed up front rather than per lookup.
        self.idf = {
            term: math.log((self.n_docs + 1) / (freq + 1)) + 1.0
            for term, freq in doc_freq.items()
        }
        self.default_idf = math.log(self.n_docs + 1) + 1.0

        self.skill_weight = {s: self._idf(s.lower().split()[0]) for s in profile.skills}
        self.total_skill_weight = sum(self.skill_weight.values()) or 1.0

        self.resume_vec = self._vector(profile.tokens)
        self.resume_norm = math.sqrt(sum(v * v for v in self.resume_vec.values())) or 1.0

        # TF-IDF cosine between a one-page resume and a long posting is small
        # in absolute terms (~0.10 at best), and even an unrelated posting
        # scores above zero on shared job-ad English. The band below is
        # measured from the corpus by calibrate_overlap(): the typical
        # posting sits at the floor and only genuinely above-baseline
        # similarity earns credit.
        self.overlap_floor = 0.0
        self.overlap_ceiling = 0.10

        # Skill coverage needs the same treatment. No posting ever asks for a
        # whole resume, so raw coverage tops out around a quarter -- leaving
        # the component's nominal weight far larger than its real influence.
        self.skill_floor = 0.0
        self.skill_ceiling = 1.0

    def _idf(self, term: str) -> float:
        return self.idf.get(term, self.default_idf)

    def _vector(self, counts: Counter) -> dict[str, float]:
        idf, default = self.idf, self.default_idf
        return {t: (1 + math.log(c)) * idf.get(t, default) for t, c in counts.items()}

    @staticmethod
    def _band(values: list[float]) -> tuple[float, float] | None:
        """Median-to-p98 range of a sampled signal, or None if degenerate."""
        if not values:
            return None
        values.sort()
        at = lambda q: values[min(len(values) - 1, int(len(values) * q))]
        floor, ceiling = at(0.50), at(0.98)
        return (floor, ceiling) if ceiling > floor else None

    def calibrate(self, samples: list[tuple[Counter, set]]) -> dict:
        """Measure each signal's range over the corpus itself, so a typical
        posting sits at zero and the blend weights carry their stated
        influence whatever resume is loaded."""
        resume_skills = set(self.profile.skills)

        if band := self._band([self._cosine(c) for c, _ in samples if c]):
            self.overlap_floor, self.overlap_ceiling = band
        if band := self._band([self._raw_skill_score(sk & resume_skills) for _, sk in samples]):
            self.skill_floor, self.skill_ceiling = band

        return {
            "overlap": (self.overlap_floor, self.overlap_ceiling),
            "skills": (self.skill_floor, self.skill_ceiling),
        }

    @staticmethod
    def _rescale(value: float, floor: float, ceiling: float) -> float:
        span = ceiling - floor
        return 0.0 if span <= 0 else max(0.0, min(1.0, (value - floor) / span))

    def _raw_skill_score(self, matched) -> float:
        return min(
            1.0, sum(self.skill_weight.get(s, 1.0) for s in matched) / self.total_skill_weight
        )

    def _overlap(self, counts: Counter) -> float:
        """Cosine rescaled into the corpus band, clamped to 0-1."""
        return self._rescale(self._cosine(counts), self.overlap_floor, self.overlap_ceiling)

    def _cosine(self, counts: Counter) -> float:
        if not counts:
            return 0.0
        vec = self._vector(counts)
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        shared = self.resume_vec.keys() & vec.keys()
        dot = sum(self.resume_vec[t] * vec[t] for t in shared)
        return dot / (self.resume_norm * norm)

    def _title_score(self, title: str) -> tuple[float, str, bool]:
        """Return (score, matching family, senior-penalty-applied)."""
        lowered = title.lower()
        score, best = 0.0, ""
        for rank, family in enumerate(self.profile.families[:4]):
            if any(k in lowered for k in TITLE_FAMILIES[family]):
                # Earlier families are a stronger signal of what the resume is.
                candidate = 1.0 - 0.15 * rank
                if candidate > score:
                    score, best = candidate, family
        senior = bool(score and _SENIOR_RE.search(lowered))
        if senior:
            score *= 0.45
        return score, best, senior

    def score(self, doc: "Prepared") -> tuple[float, list[str], dict]:
        """Return a 0-100 score, the shared skills, and why it scored that way."""
        matched = sorted(doc.skills & set(self.profile.skills))
        raw_skill = self._raw_skill_score(matched)
        skill_score = self._rescale(raw_skill, self.skill_floor, self.skill_ceiling)
        overlap = self._overlap(doc.counts)
        title_score, family, senior = self._title_score(doc.title)

        composite = (
            self.W_SKILLS * skill_score
            + self.W_OVERLAP * overlap
            + self.W_TITLE * title_score
        )
        score = round(min(100.0, 100 * composite), 1)

        detail = {
            "skills_pct": round(100 * skill_score),
            "overlap_pct": round(100 * overlap),
            "title_pct": round(100 * title_score),
            "reasons": self._reasons(matched, raw_skill, overlap, family, senior),
        }
        return score, matched, detail

    def _reasons(self, matched, raw_skill, overlap, family, senior) -> list[str]:
        """Plain-language, evidence-backed notes on why this posting scored."""
        reasons: list[str] = []

        if matched:
            # Rarest matches first -- those say the most about fit.
            standout = sorted(matched, key=lambda s: -self.skill_weight.get(s, 0))[:3]
            reasons.append(
                f"Asks for {len(matched)} of your {len(self.profile.skills)} resume skills, "
                f"led by {', '.join(standout)}"
            )
            if raw_skill >= 0.25:
                reasons.append("Covers an unusually large share of your skill set")
        else:
            reasons.append("None of your resume skills appear in this posting")

        if family:
            label = FAMILY_LABEL.get(family, family)
            reasons.append(
                f"Senior-level title in your {label} track — likely a stretch right now"
                if senior else f"Title sits squarely in your {label} track"
            )
        else:
            reasons.append("Title isn't in a role family your resume points at")

        if overlap >= 0.70:
            reasons.append("Description wording closely mirrors your resume")
        elif overlap >= 0.40:
            reasons.append("Moderate wording overlap with your resume")
        else:
            reasons.append("Little wording overlap with your resume")

        return reasons

    def score_text(self, title: str, text: str) -> tuple[float, list[str], dict]:
        """Convenience path for scoring a single posting outside a corpus run."""
        return self.score(prepare("", title, text))


def document_frequencies(texts) -> Counter:
    """Count how many documents each term appears in, without retaining them."""
    doc_freq: Counter = Counter()
    for text in texts:
        doc_freq.update(set(tokenize(text)))
    return doc_freq
