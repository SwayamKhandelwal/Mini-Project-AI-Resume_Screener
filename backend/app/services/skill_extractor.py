import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.db_models import CandidateSkill

logger = logging.getLogger(__name__)


# Fallback core taxonomy in case JSON file is inaccessible
DEFAULT_TAXONOMY = {
    "Java": ["java"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript", "ts"],
    "Python": ["python", "py"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp", "c sharp"],
    "Go": ["golang", "go"],
    "Rust": ["rust"],
    "SQL": ["sql"],
    "PostgreSQL": ["postgresql", "postgres", "psql"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "SQLite": ["sqlite"],
    "React": ["react", "react.js", "reactjs"],
    "Node.js": ["node.js", "nodejs", "node"],
    "FastAPI": ["fastapi", "fast-api"],
    "Flask": ["flask"],
    "Django": ["django"],
    "Spring Boot": ["spring boot", "springboot"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "microsoft azure"],
    "Google Cloud": ["google cloud", "gcp"],
    "Git": ["git", "github", "gitlab"],
    "REST API": ["rest api", "rest apis", "restful api", "restful apis", "rest"],
    "GraphQL": ["graphql"],
    "CI/CD": ["ci/cd", "cicd", "continuous integration"],
    "Linux": ["linux", "unix"],
    "PyTorch": ["pytorch"],
    "TensorFlow": ["tensorflow"],
    "Scikit-Learn": ["scikit-learn", "sklearn"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "Natural Language Processing": ["natural language processing", "nlp"],
}


class SkillExtractor:
    """
    Skill extraction service that matches technical skills from raw text
    using exact regex word boundaries, alias mapping, and canonical naming.
    Prevents false-positive substring matches (e.g., 'Java' inside 'JavaScript'
    or 'Go' inside 'Google').
    """

    def __init__(self, taxonomy_path: Optional[Path] = None):
        self.taxonomy_path = taxonomy_path or settings.SKILLS_TAXONOMY_PATH
        self.canonical_map: Dict[str, str] = {}
        self.compiled_patterns: List[Tuple[re.Pattern, str]] = []
        self._load_taxonomy()

    def _load_taxonomy(self) -> None:
        """
        Loads the skills taxonomy JSON, registers aliases, and compiles regex patterns.
        """
        raw_canonical_to_aliases: Dict[str, Set[str]] = {}

        # 1. Start with fallback taxonomy
        for canonical, aliases in DEFAULT_TAXONOMY.items():
            raw_canonical_to_aliases.setdefault(canonical, set()).add(canonical.lower())
            for alias in aliases:
                raw_canonical_to_aliases[canonical].add(alias.lower())

        # 2. Augment from JSON file if present
        if self.taxonomy_path and self.taxonomy_path.is_file():
            try:
                with open(self.taxonomy_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                # Process categories
                categories = data.get("categories", {})
                for _, skill_list in categories.items():
                    for skill in skill_list:
                        raw_canonical_to_aliases.setdefault(skill, set()).add(skill.lower())

                # Process synonyms
                synonyms = data.get("synonyms", {})
                for alias, canonical in synonyms.items():
                    raw_canonical_to_aliases.setdefault(canonical, set()).add(alias.lower())
            except Exception as e:
                logger.warning(f"Could not load custom skills taxonomy from {self.taxonomy_path}: {e}")

        # 3. Compile patterns with boundaries
        # Sort patterns by length descending so longer phrases match first (e.g. 'REST API' before 'REST', 'JavaScript' before 'Java')
        all_matchers: List[Tuple[str, str]] = []
        for canonical, aliases in raw_canonical_to_aliases.items():
            for alias in aliases:
                # Add canonical mapping
                self.canonical_map[alias.lower()] = canonical
                all_matchers.append((alias.lower(), canonical))

        all_matchers.sort(key=lambda x: len(x[0]), reverse=True)

        self.compiled_patterns = []
        for alias, canonical in all_matchers:
            # Build regex pattern with strict word/symbol boundaries
            # Handle special symbols like C++, C#, .NET, Node.js, CI/CD
            escaped_alias = re.escape(alias)
            # Boundary before: not preceded by alphanumeric or # or +
            # Boundary after: not followed by alphanumeric or # or +
            pattern_str = rf"(?<![A-Za-z0-9#+]){escaped_alias}(?![A-Za-z0-9#+])"
            try:
                compiled = re.compile(pattern_str, re.IGNORECASE)
                self.compiled_patterns.append((compiled, canonical))
            except re.error as err:
                logger.error(f"Failed to compile regex for skill alias '{alias}': {err}")

    def extract_skills(self, text: Optional[str]) -> List[str]:
        """
        Extracts recognized skills from text, returns a sorted list of unique canonical skill names.
        """
        if not text or not text.strip():
            return []

        clean_text = text.strip()
        matched_canonical: Set[str] = set()

        # Check each pattern against text
        for pattern, canonical in self.compiled_patterns:
            if pattern.search(clean_text):
                matched_canonical.add(canonical)

        return sorted(list(matched_canonical))

    def save_candidate_skills(
        self, db: Session, candidate_id: int, skills: List[str]
    ) -> List[CandidateSkill]:
        """
        Stores extracted candidate skills in the CandidateSkill table without duplicates.
        """
        if not skills:
            return []

        # Find existing skills for this candidate
        existing_records = (
            db.query(CandidateSkill)
            .filter(CandidateSkill.candidate_id == candidate_id)
            .all()
        )
        existing_skills = {rec.skill_name.lower(): rec for rec in existing_records}

        new_records = []
        for skill_name in skills:
            if skill_name.lower() not in existing_skills:
                new_skill = CandidateSkill(
                    candidate_id=candidate_id,
                    skill_name=skill_name,
                )
                db.add(new_skill)
                new_records.append(new_skill)
                existing_skills[skill_name.lower()] = new_skill

        if new_records:
            db.commit()
            for rec in new_records:
                db.refresh(rec)

        # Return full current list of candidate skills
        return (
            db.query(CandidateSkill)
            .filter(CandidateSkill.candidate_id == candidate_id)
            .all()
        )


# Global singleton instance
skill_extractor = SkillExtractor()
