"""Import every model so SQLAlchemy metadata (and Alembic autogenerate) sees all tables."""
from app.modules.ai.models import AIPolicy, AIProvider, AIUsage  # noqa: F401
from app.modules.analytics.models import UsageCounter  # noqa: F401
from app.modules.applications.models import Application  # noqa: F401
from app.modules.audit.models import AuditLog  # noqa: F401
from app.modules.coverletters.models import CoverLetter  # noqa: F401
from app.modules.documents.models import Export  # noqa: F401
from app.modules.identity.models import AuthToken, User, UserSession, UserSettings  # noqa: F401
from app.modules.imports.models import ResumeImport  # noqa: F401
from app.modules.jobmatch.models import JobAnalysis  # noqa: F401
from app.modules.profiles.models import (  # noqa: F401
    Award,
    CareerProfile,
    Certification,
    Education,
    Experience,
    ExperienceBullet,
    Language,
    Project,
    Publication,
    Skill,
    SkillEvidence,
    Volunteering,
)
from app.modules.resumes.models import Resume, ResumeVersion  # noqa: F401
from app.modules.templates.models import Template  # noqa: F401
