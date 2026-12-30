"""Operational commands.

    python -m app.cli create-admin --email admin@example.com
    python -m app.cli seed-demo
    python -m app.cli backup --out backups/roleprint.tar.gz
    python -m app.cli verify-backup backups/roleprint.tar.gz
    python -m app.cli restore backups/roleprint.tar.gz [--force]
"""
from __future__ import annotations

import argparse
import getpass
import sys
from datetime import datetime, timezone

from sqlalchemy import select

import app.models  # noqa: F401
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.modules.applications.models import Application
from app.modules.identity.models import User, UserSettings
from app.modules.profiles import schemas as ps
from app.modules.profiles import service as profiles
from app.modules.resumes import service as resumes
from app.modules.resumes.schemas import ResumeCreate
from app.modules.templates.service import sync_templates

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "Roleprint-demo-2026"


def create_admin(email: str, password: str | None) -> None:
    password = password or getpass.getpass("Admin password (min 10 chars): ")
    if len(password) < 10:
        sys.exit("Password must be at least 10 characters.")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.lower()))
        if user:
            user.role = "admin"
            print(f"Promoted existing user {email} to admin.")
        else:
            user = User(email=email.lower(), password_hash=hash_password(password), role="admin",
                        email_verified_at=datetime.now(timezone.utc), onboarded_at=datetime.now(timezone.utc))
            user.settings = UserSettings()
            db.add(user)
            print(f"Created admin {email}.")
        db.commit()


def seed_demo() -> None:
    """Synthetic demo profile (no real person's data)."""
    with SessionLocal() as db:
        sync_templates(db)
        if db.scalar(select(User).where(User.email == DEMO_EMAIL)):
            print(f"Demo user already exists: {DEMO_EMAIL}")
            return
        now = datetime.now(timezone.utc)
        user = User(email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD), full_name="Alex Johnson",
                    email_verified_at=now, onboarded_at=now)
        user.settings = UserSettings(country_code="AE", career_stage="senior", role_family="Engineering", language="en-GB")
        db.add(user)
        db.commit()
        uid = user.id

        profiles.patch_profile(db, uid, ps.ProfilePatch(
            full_name="Alex Johnson", headline="Senior AI Engineer", email="alex.johnson@example.com",
            phone="+971 50 123 4567", location="Abu Dhabi, UAE", linkedin="https://linkedin.com/in/alex-johnson-demo",
            github="https://github.com/alex-johnson-demo",
            summary=(
                "Senior AI Engineer with over 15 years of experience in building scalable AI solutions, machine "
                "learning models and intelligent systems. Proven track record in developing and deploying "
                "production-grade applications using Python, deep learning and modern MLOps practices."
            ),
        ))
        exp1 = profiles.create_entry(db, uid, profiles.KINDS["experiences"], ps.ExperienceIn(
            title="Senior AI Engineer", employer="Alpha Data Technologies", location="Abu Dhabi, UAE",
            start_date="2019-01", is_current=True, technologies=["Python", "PyTorch", "Kubernetes", "MLflow"],
            bullets=[
                ps.BulletIn(text="Lead AI projects for enterprise solutions using deep learning and NLP."),
                ps.BulletIn(text="Designed and implemented scalable ML pipelines serving 40+ production models.",
                            metric="40+ models", evidence_note="Platform architecture document and model registry."),
                ps.BulletIn(text="Mentored a team of 6 junior developers and introduced code review standards."),
            ],
        ))
        profiles.create_entry(db, uid, profiles.KINDS["experiences"], ps.ExperienceIn(
            title="Machine Learning Engineer", employer="Global Tech Ltd.", location="Dubai, UAE",
            start_date="2014-03", end_date="2018-12", technologies=["Python", "TensorFlow", "AWS"],
            bullets=[
                ps.BulletIn(text="Built demand-forecasting models that reduced inventory costs for retail clients."),
                ps.BulletIn(text="Migrated batch training workloads to AWS, cutting training time by 35%.", metric="35%"),
            ],
        ))
        profiles.create_entry(db, uid, profiles.KINDS["experiences"], ps.ExperienceIn(
            title="Software Engineer", employer="Innovate Labs", location="Manchester, UK",
            start_date="2009-07", end_date="2014-02", technologies=["Python", "Django", "PostgreSQL"],
            bullets=[ps.BulletIn(text="Developed data-processing services and internal analytics dashboards.")],
        ))
        profiles.create_entry(db, uid, profiles.KINDS["education"], ps.EducationIn(
            institution="University of Wolverhampton", qualification="MSc", field_of_study="Computer Science & AI",
            location="Wolverhampton, UK", start_date="2019", end_date="2021",
        ))
        profiles.create_entry(db, uid, profiles.KINDS["education"], ps.EducationIn(
            institution="University of Leeds", qualification="BSc", field_of_study="Computer Science",
            location="Leeds, UK", start_date="2005", end_date="2009",
        ))
        for name, role, desc, tech in [
            ("SecureFix", "Creator", "Automated vulnerability triage assistant for code repositories.", ["Python", "NLP"]),
            ("SpendSense", "Lead developer", "Personal finance categorisation using gradient-boosted models.", ["Python", "XGBoost"]),
            ("Roleprint", "Contributor", "Career document workspace with explainable job matching.", ["FastAPI", "React"]),
        ]:
            profiles.create_entry(db, uid, profiles.KINDS["projects"], ps.ProjectIn(
                name=name, role=role, description=desc, technologies=tech))
        for name, cat, prof in [
            ("Python", "Programming", "expert"), ("Machine Learning", "AI/ML", "expert"),
            ("Deep Learning", "AI/ML", "advanced"), ("Data Science", "AI/ML", "advanced"),
            ("MLOps", "Platforms", "advanced"), ("AWS", "Platforms", "intermediate"),
            ("Kubernetes", "Platforms", "intermediate"),
        ]:
            profiles.create_entry(db, uid, profiles.KINDS["skills"], ps.SkillIn(
                name=name, category=cat, proficiency=prof,
                evidence_experience_ids=[exp1["id"]] if name in {"Python", "Machine Learning", "MLOps"} else [],
            ))
        profiles.create_entry(db, uid, profiles.KINDS["certifications"], ps.CertificationIn(
            name="AWS Certified Machine Learning – Specialty", issuer="Amazon Web Services", issue_date="2022-05"))
        for lang, level in [("English", "Native"), ("Arabic", "Professional")]:
            profiles.create_entry(db, uid, profiles.KINDS["languages"], ps.LanguageIn(name=lang, proficiency=level))

        r1 = resumes.create_from_profile(db, uid, ResumeCreate(
            title="Senior AI Engineer - Netherlands", target_role="Senior AI Engineer", target_country="NL",
            template_slug="meridian"))
        resumes.create_from_profile(db, uid, ResumeCreate(
            title="AI Engineer - Germany", target_role="AI Engineer", target_country="DE", template_slug="modern-classic"))
        resumes.create_from_profile(db, uid, ResumeCreate(
            title="Machine Learning Engineer", target_role="Machine Learning Engineer", template_slug="technical"))
        for company, role, status in [
            ("Tech Solutions B.V.", "Senior AI Engineer", "applied"),
            ("Global Tech Ltd.", "ML Engineer", "in_review"),
            ("Innovate Labs", "Data Scientist", "shortlisted"),
        ]:
            db.add(Application(owner_id=uid, company=company, role=role, status=status,
                               resume_id=r1.id if status == "applied" else None))
        db.commit()
        print(f"Seeded demo user {DEMO_EMAIL} / {DEMO_PASSWORD}")


def _backup_cmd(args) -> None:
    from pathlib import Path

    from app.core.backup import BackupError, create_backup, restore_backup, verify_backup
    from app.core.config import get_settings

    try:
        if args.cmd == "backup":
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            # Default to the persistent data volume (writable in the container, never itself backed up).
            if args.out:
                out = Path(args.out)
            else:
                folder = get_settings().storage_root / "backups"
                out = folder / f"roleprint-{stamp}.tar.gz"
                n = 2
                while out.exists():  # two backups in the same second (e.g. a quick retry) must not overwrite
                    out = folder / f"roleprint-{stamp}-{n}.tar.gz"
                    n += 1
            out.parent.mkdir(parents=True, exist_ok=True)
            m = create_backup(out)
            print(f"Backup written to {out} (schema {m['schema_revision'] or 'n/a'}, "
                  f"{sum(m['tables'].values())} rows, {m['files']} files).")
        elif args.cmd == "verify-backup":
            m = verify_backup(Path(args.archive))
            print(f"OK: {m['created_at']}, app {m['app_version']}, schema {m['schema_revision'] or 'n/a'}, "
                  f"{sum(m['tables'].values())} rows, {m['files']} files, all checksums match.")
        else:
            m = restore_backup(Path(args.archive), force=args.force)
            print(f"Restored backup from {m['created_at']} ({sum(m['tables'].values())} rows, {m['files']} files).")
    except BackupError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("create-admin", help="Create or promote an administrator")
    a.add_argument("--email", required=True)
    a.add_argument("--password", help="Omit to be prompted securely")
    sub.add_parser("seed-demo", help="Create a demo account with synthetic sample data")
    sub.add_parser("sync-templates", help="Sync template catalogue to the database")
    b = sub.add_parser("backup", help="Write a portable backup (database rows + private files)")
    b.add_argument("--out", help="Archive path (default: <STORAGE_ROOT>/backups/roleprint-<UTC timestamp>.tar.gz)")
    v = sub.add_parser("verify-backup", help="Check a backup's manifest and checksums")
    v.add_argument("archive")
    r = sub.add_parser("restore", help="Restore a backup into an empty, migrated database")
    r.add_argument("archive")
    r.add_argument("--force", action="store_true", help="Replace all existing data and files")
    args = parser.parse_args()
    if args.cmd in ("backup", "verify-backup", "restore"):
        _backup_cmd(args)
        return
    if args.cmd == "create-admin":
        create_admin(args.email, args.password)
    elif args.cmd == "seed-demo":
        seed_demo()
    elif args.cmd == "sync-templates":
        with SessionLocal() as db:
            sync_templates(db)
        print("Templates synced.")


if __name__ == "__main__":
    main()
