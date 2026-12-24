"""Skill gap analysis, prioritization, and recommendation engine."""

import re
from collections import defaultdict
from enum import Enum

from pydantic import BaseModel

from backend.app.ml.skill_extractor import ExtractedSkill
from backend.app.ml.skill_taxonomy import DEFAULT_SKILL_TAXONOMY


class SkillPriority(str, Enum):
    """Priority tiers for missing skills."""

    HIGH = "High Priority"
    MEDIUM = "Medium Priority"
    LOW = "Low Priority"


SKILL_GAP_CATEGORIES: tuple[str, ...] = (
    "Programming Languages",
    "AI / Machine Learning",
    "Web Development",
    "Databases",
    "Cloud / DevOps",
    "Professional Skills",
)

_PROGRAMMING_LANGUAGES: frozenset[str] = frozenset(
    {"Python", "Java", "C++", "C#", "JavaScript", "TypeScript", "SQL"}
)
_WEB_DEVELOPMENT: frozenset[str] = frozenset(
    {
        "HTML",
        "CSS",
        "Tailwind CSS",
        "React",
        "Next.js",
        "Node.js",
        "Express.js",
        "FastAPI",
        "Django",
        "Flask",
        "Spring Boot",
        ".NET",
        "REST API",
        "GraphQL",
    }
)
_CLOUD_DEVOPS_FROM_TECH: frozenset[str] = frozenset({"Git", "pytest", "Docker", "Linux"})

# Related canonical skills in the taxonomy for partial-match detection.
_RELATED_SKILL_FAMILIES: tuple[tuple[str, frozenset[str]], ...] = (
    ("Python web frameworks", frozenset({"FastAPI", "Django", "Flask"})),
    ("JavaScript/TypeScript ecosystem", frozenset({"JavaScript", "TypeScript", "React", "Next.js", "Node.js", "Express.js"})),
    ("Relational SQL databases", frozenset({"SQL", "MySQL", "PostgreSQL", "SQLite", "SQLAlchemy"})),
    ("Cloud platforms", frozenset({"AWS", "Azure", "Google Cloud"})),
    ("Deep learning frameworks", frozenset({"PyTorch", "TensorFlow", "Neural Networks", "Transformers"})),
    ("LLM & GenAI stack", frozenset({"Generative AI", "Large Language Models", "RAG", "LangChain"})),
    ("Core ML & NLP", frozenset({"Machine Learning", "Deep Learning", "Scikit-learn", "NLP", "Pandas", "NumPy"})),
    ("Container & DevOps tooling", frozenset({"Docker", "Kubernetes", "CI/CD", "GitHub Actions", "Microservices"})),
)

_NOT_REQUIRED_SENTENCE_RE = re.compile(
    r"\b(?:not\s+required|not\s+needed|not\s+necessary|optional\s*/\s*not\s+required)\b",
    re.IGNORECASE,
)
_HIGH_PRIORITY_CUE_RE = re.compile(
    r"\b(required|must\s+have|essential|mandatory|core|strong|proficient|expert)\b",
    re.IGNORECASE,
)
_LOW_PRIORITY_CUE_RE = re.compile(
    r"\b(preferred|nice\s+to\s+have|bonus|optional|plus|familiarity|desirable)\b",
    re.IGNORECASE,
)

# Concrete, non-URL learning metadata keyed by canonical skill name.
_LEARNING_GUIDE: dict[str, tuple[str, str]] = {
    "Python": ("Data structures, type hints, async I/O, and packaging", "Build a CLI data-processing tool with pytest unit tests"),
    "Java": ("OOP, collections, streams, and Spring Boot basics", "Build a RESTful task service with JUnit tests"),
    "C++": ("Memory management, STL containers, and modern C++17/20", "Implement a fast command-line file indexer"),
    "C#": ("OOP, LINQ, async/await, and ASP.NET Core basics", "Build a typed REST API service with xUnit tests"),
    ".NET": ("ASP.NET Core middleware, dependency injection, and EF Core", "Create a containerized .NET Web API with PostgreSQL"),
    "JavaScript": ("ES6+ async/await, DOM APIs, and module bundling", "Build an interactive API consumer widget with fetch"),
    "TypeScript": ("Static typing, generics, interfaces, and strict mode", "Migrate a small JS API client to strict TypeScript"),
    "SQL": ("Joins, window functions, indexing, and query plans", "Design and query a normalized multi-table analytics schema"),
    "SQLAlchemy": ("Declarative ORM models, sessions, migrations (Alembic), and query tuning", "Build a relational FastAPI data layer using SQLAlchemy 2.0 and Alembic"),
    "Prisma": ("Schema modeling, migrations, and typed queries", "Build a TypeScript API backed by PostgreSQL and Prisma"),
    "REST API": ("Resource modeling, HTTP semantics, validation, and OpenAPI docs", "Design and test a versioned REST API with pagination and error handling"),
    "GraphQL": ("Schemas, resolvers, mutations, and N+1 prevention", "Implement a typed GraphQL API over an existing REST/DB layer"),
    "HTML": ("Semantic HTML5, forms, and accessibility (ARIA)", "Build an accessible multi-section resume preview page"),
    "CSS": ("Flexbox, Grid, responsive layouts, and CSS variables", "Create a responsive dashboard layout without external frameworks"),
    "Tailwind CSS": ("Utility-first styling, design tokens, and responsive breakpoints", "Build a responsive dark-mode component library with Tailwind"),
    "React": ("Hooks, component state, routing, and API integration", "Build a job-tracker UI connected to a REST API"),
    "Next.js": ("App Router, server/client components, and data fetching", "Build a full-stack portfolio tracker with Next.js"),
    "Node.js": ("Event loop, Express/Fastify APIs, and async error handling", "Create a file-upload and validation REST service"),
    "Express.js": ("Routing, middleware, validation, and structured error handling", "Build a REST microservice with Express and automated tests"),
    "Spring Boot": ("Controllers, JPA repositories, validation, and JUnit testing", "Build a layered Spring Boot CRUD service"),
    "FastAPI": ("Pydantic schemas, dependency injection, and OpenAPI", "Build a typed CRUD microservice with pytest TestClient tests"),
    "Django": ("ORM models, migrations, DRF serializers, and auth", "Build a job board API with Django REST Framework"),
    "Flask": ("Blueprints, request validation, and app factory pattern", "Create a lightweight REST API with pytest fixtures"),
    "Git": ("Branching strategies, rebasing, and pull-request workflows", "Practice feature-branching and conflict resolution in a repo"),
    "pytest": ("Fixtures, parametrization, mocking, and coverage reporting", "Write a modular pytest suite covering edge cases and API routes"),
    "GitHub Actions": ("Workflow YAML, matrix testing, caching, and artifact checks", "Set up CI pipelines running lint, pytest, and frontend builds"),
    "Microservices": ("Service boundaries, API contracts, retries, and observability", "Decompose a monolith into two communicating services with health checks"),
    "Nginx": ("Reverse proxying, TLS termination, gzip, and rate limiting", "Put Nginx in front of a FastAPI app with proper proxy headers"),
    "Docker": ("Dockerfiles, multi-stage builds, and Docker Compose", "Containerize a FastAPI + PostgreSQL app with Compose"),
    "Linux": ("Shell scripting, process management, and file permissions", "Write a bash health-check and log-rotation script"),
    "Pandas": ("DataFrames, groupby aggregations, joins, and missing-data handling", "Build an exploratory data-cleaning script with Pandas"),
    "NumPy": ("Vectorized operations, broadcasting, and matrix algebra", "Implement cosine similarity and batch normalization in NumPy"),
    "Transformers": ("Tokenization, encoder models, batching, and inference optimization", "Compare pretrained embedding models on a retrieval benchmark"),
    "ONNX Runtime": ("ONNX graph export, CPU execution providers, and inference latency tuning", "Serve a transformer embedding model with ONNX Runtime on CPU"),
    "Machine Learning": ("Feature engineering, cross-validation, and evaluation metrics", "Train and evaluate a classification pipeline with scikit-learn"),
    "Deep Learning": ("Backpropagation, regularization, and training loops", "Train a multi-layer neural network on tabular or text data"),
    "NLP": ("Tokenization, TF-IDF, NER, and text classification", "Build a document similarity and keyword extraction pipeline"),
    "Generative AI": ("Prompt engineering, structured outputs, and evaluation", "Build an evaluation harness comparing prompt templates"),
    "Large Language Models": ("Transformer architecture, context windows, and fine-tuning", "Benchmark open embedding/generation models on a local task"),
    "RAG": ("Chunking, vector indexing, retrieval, and grounded generation", "Build a local document Q&A prototype over PDFs"),
    "LangChain": ("Chains, retrievers, output parsers, and tool calling", "Implement a structured document extraction chain"),
    "TensorFlow": ("Keras Functional API, tf.data pipelines, and SavedModel", "Train and export a text classifier using Keras"),
    "PyTorch": ("Tensors, Dataset/DataLoader, autograd, and evaluation", "Implement a custom PyTorch classifier with validation loop"),
    "Scikit-learn": ("Pipelines, ColumnTransformer, TF-IDF, and model selection", "Build an end-to-end scikit-learn Pipeline with GridSearchCV"),
    "Computer Vision": ("Image preprocessing, CNNs, and object detection basics", "Build an image classification pipeline with data augmentation"),
    "Neural Networks": ("Activations, loss functions, optimizers, and regularization", "Implement a feed-forward network and plot learning curves"),
    "MySQL": ("Relational modeling, transactions, and query optimization", "Design a normalized schema and optimize slow JOIN queries"),
    "PostgreSQL": ("JSONB, indexing (B-tree/GIN), transactions, and CTEs", "Build a job-search database using full-text search in PostgreSQL"),
    "MongoDB": ("Document modeling, aggregation pipelines, and indexes", "Store and query semi-structured resume profiles in MongoDB"),
    "SQLite": ("Embedded transactions, schema migrations, and indexing", "Build a local persistence layer using Python's sqlite3"),
    "Redis": ("In-memory caching, TTLs, pub/sub, and rate limiting", "Add a response-caching layer with TTL invalidation"),
    "AWS": ("IAM, S3, EC2/ECS, and serverless deployment patterns", "Deploy a containerized Python API to ECS or App Runner"),
    "Azure": ("Azure App Service, Blob Storage, and Managed Identities", "Deploy a container app with Blob Storage integration"),
    "Google Cloud": ("Cloud Run, GCS, IAM, and Cloud Build", "Deploy a FastAPI container to Cloud Run with GCS uploads"),
    "Kubernetes": ("Pods, Deployments, Services, ConfigMaps, and probes", "Deploy a FastAPI service locally on kind/minikube with health probes"),
    "CI/CD": ("Automated linting, pytest pipelines, and container builds", "Create a GitHub Actions workflow running pytest and flake8/ruff"),
    "Communication": ("Technical writing, stakeholder updates, and clear PR docs", "Write architecture decision records (ADRs) for a project"),
    "Leadership": ("Mentoring, code reviews, and technical ownership", "Lead a code-review checklist and system design walkthrough"),
    "Problem Solving": ("Root-cause analysis, debugging, and trade-off evaluation", "Document and solve 3 real production-style debugging scenarios"),
    "Teamwork": ("Cross-functional collaboration and pair programming", "Collaborate on a multi-module project with clear API contracts"),
    "Project Management": ("Task scoping, milestone tracking, and risk mitigation", "Break down an engineering feature into milestones and acceptance criteria"),
}


class PartialSkillMatch(BaseModel):
    """Represents a required job skill partially covered by a related resume skill."""

    required_skill: str
    related_resume_skill: str
    relationship: str


class MissingSkillPriority(BaseModel):
    """Priority classification and evidence for a missing skill."""

    skill: str
    priority: SkillPriority
    reason: str


class LearningSuggestion(BaseModel):
    """Actionable learning plan item for a missing skill."""

    skill: str
    priority: SkillPriority
    why_it_matters: str
    suggested_topic: str
    suggested_project: str


class SkillGapReport(BaseModel):
    """Complete skill gap, prioritization, and recommendation result."""

    matching_skills: list[str]
    missing_skills: list[str]
    partial_matches: list[PartialSkillMatch]
    additional_skills: list[str]
    categorized_skills: dict[str, dict[str, list[str]]]
    priority_classification: dict[str, list[str]]
    priority_details: list[MissingSkillPriority]
    learning_suggestions: list[LearningSuggestion]
    recommendations: list[str]


def map_skill_to_gap_category(skill_name: str, taxonomy_category: str | None = None) -> str:
    """Map a canonical skill into one of the six skill-gap categories."""
    if skill_name in _PROGRAMMING_LANGUAGES:
        return "Programming Languages"
    if skill_name in _WEB_DEVELOPMENT:
        return "Web Development"
    if skill_name in _CLOUD_DEVOPS_FROM_TECH:
        return "Cloud / DevOps"

    if taxonomy_category in SKILL_GAP_CATEGORIES:
        return taxonomy_category

    for entry in DEFAULT_SKILL_TAXONOMY:
        if entry.canonical_name == skill_name:
            if entry.category in SKILL_GAP_CATEGORIES:
                return entry.category
            break

    return "Cloud / DevOps"


def _classify_missing_skill_priority(
    skill: ExtractedSkill,
    job_description: str,
    gap_category: str,
) -> MissingSkillPriority:
    """Classify missing skill importance using consistent mention context and JD evidence."""
    # Respect upstream context classification first so preferred/optional/ambiguous skills
    # never contradict the extracted job requirement status.
    if skill.mention_context == "preferred":
        return MissingSkillPriority(
            skill=skill.name,
            priority=SkillPriority.LOW,
            reason="Marked as preferred/optional in the job description (not a mandatory requirement).",
        )
    if skill.mention_context == "not_required":
        return MissingSkillPriority(
            skill=skill.name,
            priority=SkillPriority.LOW,
            reason="Explicitly marked as not required in the job description.",
        )
    if skill.mention_context == "ambiguous":
        return MissingSkillPriority(
            skill=skill.name,
            priority=SkillPriority.MEDIUM,
            reason="Mentioned with mixed requirement cues in the job description; verify whether it is required.",
        )

    has_high_cue = False
    has_low_cue = False
    sentences = [s.strip() for s in re.split(r"[.!?\n]+", job_description) if s.strip()]
    variants = skill.matched_text or [skill.name]

    for sentence in sentences:
        lower_sentence = sentence.lower()
        if any(
            re.search(rf"(?<![A-Za-z0-9_+]){re.escape(v.lower())}(?![A-Za-z0-9_+])", lower_sentence)
            for v in variants
        ):
            stripped_sentence = _NOT_REQUIRED_SENTENCE_RE.sub(" ", sentence)
            if _HIGH_PRIORITY_CUE_RE.search(stripped_sentence):
                has_high_cue = True
            if _LOW_PRIORITY_CUE_RE.search(sentence):
                has_low_cue = True

    if has_low_cue and not has_high_cue and skill.mention_context != "required":
        return MissingSkillPriority(
            skill=skill.name,
            priority=SkillPriority.LOW,
            reason="Marked as preferred/optional in the job description (not a mandatory requirement).",
        )

    if skill.mention_context == "required" or skill.occurrences >= 2 or has_high_cue:
        reasons: list[str] = []
        if skill.occurrences >= 2:
            reasons.append(f"mentioned {skill.occurrences} times in the job description")
        if has_high_cue or skill.mention_context == "required":
            reasons.append("explicitly paired with requirement wording")
        return MissingSkillPriority(
            skill=skill.name,
            priority=SkillPriority.HIGH,
            reason="High priority because it is " + " and ".join(reasons) + ".",
        )

    if gap_category == "Professional Skills":
        return MissingSkillPriority(
            skill=skill.name,
            priority=SkillPriority.LOW,
            reason="Single mention as a professional skill without explicit requirement wording.",
        )

    return MissingSkillPriority(
        skill=skill.name,
        priority=SkillPriority.MEDIUM,
        reason="Mentioned once in the job description without explicit priority wording.",
    )


def _find_partial_matches(
    missing_skills: list[str],
    resume_skill_names: set[str],
) -> list[PartialSkillMatch]:
    """Identify taxonomy-supported partial matches for missing job skills."""
    partials: list[PartialSkillMatch] = []
    for missing in missing_skills:
        for family_name, members in _RELATED_SKILL_FAMILIES:
            if missing in members:
                related = sorted(
                    candidate
                    for candidate in members
                    if candidate != missing and candidate in resume_skill_names
                )
                if related:
                    partials.append(
                        PartialSkillMatch(
                            required_skill=missing,
                            related_resume_skill=related[0],
                            relationship=family_name,
                        )
                    )
                    break
    return partials


def _build_learning_suggestions(
    priority_details: list[MissingSkillPriority],
    job_title: str,
) -> list[LearningSuggestion]:
    """Build structured learning suggestions for each missing skill."""
    suggestions: list[LearningSuggestion] = []
    for item in priority_details:
        gap_cat = map_skill_to_gap_category(item.skill)
        topic, project = _LEARNING_GUIDE.get(
            item.skill,
            (
                f"Core concepts and idiomatic usage of {item.skill}",
                f"Build a small end-to-end sample project demonstrating {item.skill}",
            ),
        )
        if "preferred/optional" in item.reason.lower():
            why = (
                f"Listed as preferred/optional in the '{job_title}' description under {gap_cat}; "
                f"{item.reason.rstrip('.').lower()}."
            )
        else:
            why = (
                f"Requested in the '{job_title}' description under {gap_cat}; "
                f"{item.reason.rstrip('.').lower()}."
            )
        suggestions.append(
            LearningSuggestion(
                skill=item.skill,
                priority=item.priority,
                why_it_matters=why,
                suggested_topic=topic,
                suggested_project=project,
            )
        )
    return suggestions


def _build_recommendations(
    matching_skills: list[str],
    missing_skills: list[str],
    partial_matches: list[PartialSkillMatch],
    additional_skills: list[str],
    priority_classification: dict[str, list[str]],
    job_has_skills: bool,
) -> list[str]:
    """Generate personalized, gap-driven recommendations."""
    if not job_has_skills:
        return [
            "No recognized skills were detected in the job description; consider adding specific technical or professional requirements for a detailed gap analysis."
        ]

    recommendations: list[str] = []
    high = priority_classification[SkillPriority.HIGH.value]
    medium = priority_classification[SkillPriority.MEDIUM.value]
    low = priority_classification[SkillPriority.LOW.value]

    if not missing_skills:
        recommendations.append(
            f"Strong skill coverage: your resume already includes all {len(matching_skills)} detected job skills ({', '.join(matching_skills)})."
        )
        recommendations.append(
            "Highlight measurable outcomes and relevant project experience using these matching skills to strengthen resume alignment."
        )
        return recommendations

    if high:
        recommendations.append(
            f"Prioritize learning or demonstrating high-priority missing skills: {', '.join(high)}."
        )
    if medium:
        recommendations.append(
            f"Build practical project experience with medium-priority missing skills: {', '.join(medium)}."
        )
    if low and not high and not medium:
        recommendations.append(
            f"Core detected skills are covered; consider optional/preferred skills ({', '.join(low)}) to further strengthen alignment."
        )
    elif low:
        recommendations.append(
            f"Optional/preferred skills to consider later (not mandatory): {', '.join(low)}."
        )
    if partial_matches:
        pairs = ", ".join(
            f"{p.related_resume_skill} -> {p.required_skill}"
            for p in partial_matches
        )
        recommendations.append(
            f"Leverage transferable experience from partially matching skills ({pairs}) to bridge the gap faster."
        )
    if matching_skills:
        recommendations.append(
            f"Keep matching skills ({', '.join(matching_skills)}) prominent in your summary and recent project bullets."
        )
    if additional_skills and not matching_skills:
        recommendations.append(
            f"Your resume lists additional skills ({', '.join(additional_skills[:5])}) not requested in this job; tailor your resume to emphasize role-relevant competencies."
        )

    return recommendations


def analyze_skill_gaps(
    resume_skills: list[ExtractedSkill],
    job_skills: list[ExtractedSkill],
    job_description: str,
    job_title: str,
) -> SkillGapReport:
    """Compare resume and job skills and produce categorized gaps and recommendations."""
    resume_by_name = {s.name: s for s in resume_skills}
    job_by_name = {s.name: s for s in job_skills}

    resume_names = set(resume_by_name.keys())
    job_names = set(job_by_name.keys())

    matching_skills = sorted(resume_names & job_names)
    missing_skills = sorted(job_names - resume_names)
    additional_skills = sorted(resume_names - job_names)

    partial_matches = _find_partial_matches(missing_skills, resume_names)

    # Categorize into the 6 standard buckets.
    categorized: dict[str, dict[str, list[str]]] = {
        cat: {"matching": [], "missing": [], "additional": []}
        for cat in SKILL_GAP_CATEGORIES
    }
    for name in matching_skills:
        cat = map_skill_to_gap_category(name, resume_by_name[name].category)
        categorized[cat]["matching"].append(name)
    for name in missing_skills:
        cat = map_skill_to_gap_category(name, job_by_name[name].category)
        categorized[cat]["missing"].append(name)
    for name in additional_skills:
        cat = map_skill_to_gap_category(name, resume_by_name[name].category)
        categorized[cat]["additional"].append(name)

    # Prioritize missing skills.
    priority_details: list[MissingSkillPriority] = []
    priority_classification: dict[str, list[str]] = {
        SkillPriority.HIGH.value: [],
        SkillPriority.MEDIUM.value: [],
        SkillPriority.LOW.value: [],
    }
    for name in missing_skills:
        job_skill = job_by_name[name]
        gap_cat = map_skill_to_gap_category(name, job_skill.category)
        detail = _classify_missing_skill_priority(job_skill, job_description, gap_cat)
        priority_details.append(detail)
        priority_classification[detail.priority.value].append(name)

    # Order priority_details High -> Medium -> Low, then alphabetically.
    order = {
        SkillPriority.HIGH: 0,
        SkillPriority.MEDIUM: 1,
        SkillPriority.LOW: 2,
    }
    priority_details.sort(key=lambda d: (order[d.priority], d.skill))

    learning_suggestions = _build_learning_suggestions(priority_details, job_title)
    recommendations = _build_recommendations(
        matching_skills=matching_skills,
        missing_skills=missing_skills,
        partial_matches=partial_matches,
        additional_skills=additional_skills,
        priority_classification=priority_classification,
        job_has_skills=bool(job_skills),
    )

    return SkillGapReport(
        matching_skills=matching_skills,
        missing_skills=missing_skills,
        partial_matches=partial_matches,
        additional_skills=additional_skills,
        categorized_skills=categorized,
        priority_classification=priority_classification,
        priority_details=priority_details,
        learning_suggestions=learning_suggestions,
        recommendations=recommendations,
    )
