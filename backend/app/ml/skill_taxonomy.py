"""Extensible controlled-vocabulary skill taxonomy for CareerMatch AI."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SkillDefinition:
    """Canonical skill entry with category and recognized aliases."""

    canonical_name: str
    category: str
    aliases: tuple[str, ...] = ()


DEFAULT_SKILL_TAXONOMY: tuple[SkillDefinition, ...] = (
    # Technical Skills
    SkillDefinition("Python", "Technical Skills", ("python3", "python 3")),
    SkillDefinition("Java", "Technical Skills"),
    SkillDefinition("C++", "Technical Skills", ("cpp",)),
    SkillDefinition("JavaScript", "Technical Skills", ("js", "ecmascript")),
    SkillDefinition("TypeScript", "Technical Skills", ("ts",)),
    SkillDefinition("SQL", "Technical Skills"),
    SkillDefinition("HTML", "Technical Skills", ("html5",)),
    SkillDefinition("CSS", "Technical Skills", ("css3",)),
    SkillDefinition("React", "Technical Skills", ("reactjs", "react.js")),
    SkillDefinition("Node.js", "Technical Skills", ("nodejs", "node js")),
    SkillDefinition("FastAPI", "Technical Skills", ("fast api",)),
    SkillDefinition("Django", "Technical Skills"),
    SkillDefinition("Flask", "Technical Skills"),
    SkillDefinition("Git", "Technical Skills"),
    SkillDefinition("Docker", "Technical Skills"),
    SkillDefinition("Linux", "Technical Skills"),
    # AI / Machine Learning
    SkillDefinition("Machine Learning", "AI / Machine Learning", ("ml",)),
    SkillDefinition("Deep Learning", "AI / Machine Learning", ("dl",)),
    SkillDefinition(
        "NLP",
        "AI / Machine Learning",
        ("natural language processing",),
    ),
    SkillDefinition(
        "Generative AI",
        "AI / Machine Learning",
        ("genai", "gen ai"),
    ),
    SkillDefinition(
        "Large Language Models",
        "AI / Machine Learning",
        ("llm", "llms", "large language model"),
    ),
    SkillDefinition(
        "RAG",
        "AI / Machine Learning",
        ("retrieval augmented generation", "retrieval-augmented generation"),
    ),
    SkillDefinition("LangChain", "AI / Machine Learning", ("lang chain",)),
    SkillDefinition("TensorFlow", "AI / Machine Learning"),
    SkillDefinition("PyTorch", "AI / Machine Learning"),
    SkillDefinition(
        "Scikit-learn",
        "AI / Machine Learning",
        ("scikit learn", "sklearn"),
    ),
    SkillDefinition("Computer Vision", "AI / Machine Learning"),
    SkillDefinition(
        "Neural Networks",
        "AI / Machine Learning",
        ("neural network",),
    ),
    # Databases
    SkillDefinition("MySQL", "Databases"),
    SkillDefinition("PostgreSQL", "Databases", ("postgres",)),
    SkillDefinition("MongoDB", "Databases", ("mongo",)),
    SkillDefinition("SQLite", "Databases"),
    SkillDefinition("Redis", "Databases"),
    # Cloud / DevOps
    SkillDefinition("AWS", "Cloud / DevOps", ("amazon web services",)),
    SkillDefinition("Azure", "Cloud / DevOps", ("microsoft azure",)),
    SkillDefinition(
        "Google Cloud",
        "Cloud / DevOps",
        ("gcp", "google cloud platform"),
    ),
    SkillDefinition("Kubernetes", "Cloud / DevOps", ("k8s",)),
    SkillDefinition(
        "CI/CD",
        "Cloud / DevOps",
        ("ci cd", "cicd", "continuous integration", "continuous deployment"),
    ),
    # Professional Skills
    SkillDefinition(
        "Communication",
        "Professional Skills",
        ("communication skills", "verbal communication", "written communication"),
    ),
    SkillDefinition(
        "Leadership",
        "Professional Skills",
        ("team leadership", "technical leadership"),
    ),
    SkillDefinition(
        "Problem Solving",
        "Professional Skills",
        ("problem-solving",),
    ),
    SkillDefinition(
        "Teamwork",
        "Professional Skills",
        ("team work", "team collaboration"),
    ),
    SkillDefinition(
        "Project Management",
        "Professional Skills",
        ("project-management",),
    ),
)
