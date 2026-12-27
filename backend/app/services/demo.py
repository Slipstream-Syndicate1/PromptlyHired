"""The shared sample account behind "Look around first".

Visitors sign in to one read-only account filled with sample data, so every
page has something to show without anyone signing up. ``app.deps`` refuses
every write from it, which also means it can never spend AI quota.

The person and companies are made up. Dates are relative to when the data was
written, and it is rewritten once it is a week old so the board never looks
abandoned. Job rows use ``source_api = "demo"``, which the feed never reads.
"""

from __future__ import annotations

import copy
import secrets
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.models import (
    Application,
    ApplicationEvent,
    ApplicationStatus,
    Communication,
    CommunicationDirection,
    CommunicationKind,
    Company,
    DocumentKind,
    GeneratedDocument,
    InterviewPrep,
    Job,
    JobMatch,
    JobType,
    Resume,
    SavedJob,
    SkillProfile,
    User,
    UserJob,
)
from app.security import hash_password

DEMO_EMAIL = "demo@promptlyhired.app"
DEMO_NAME = "Jordan Lee"
SOURCE_DEMO = "demo"
SAMPLE_MODEL = "sample-data"
REFRESH_AFTER = timedelta(days=7)
# Any constant works; it only has to be the same for every worker.
_SEED_LOCK = 7_310_442

MASTER_RESUME = {
    "full_name": DEMO_NAME,
    "headline": "Computer Science student - backend and full-stack development",
    "contact_line": "Edmonton, AB | jordan.lee@example.com | github.com/example",
    "summary": (
        "Third-year Computer Science student who builds and ships web apps end to end. "
        "Comfortable with Python and React, and with testing and deploying what I write."
    ),
    "sections": [
        {
            "heading": "Education",
            "bullets": [],
            "entries": [
                {
                    "title": "BSc Computer Science",
                    "meta": "University of Alberta",
                    "right": "Sep 2024 - Apr 2028",
                    "subtitle": "GPA 3.7 / 4.0",
                    "subtitle_right": "Edmonton, AB",
                    "bullets": [
                        "Coursework: Data Structures, Databases, Software Engineering, Operating Systems",
                    ],
                }
            ],
        },
        {
            "heading": "Experience",
            "bullets": [],
            "entries": [
                {
                    "title": "Software Developer (Part-time)",
                    "meta": "Campus IT Services",
                    "right": "May 2026 - Present",
                    "subtitle": "",
                    "subtitle_right": "Edmonton, AB",
                    "bullets": [
                        "Built a room-booking API in Python and FastAPI used by 2,000+ students",
                        "Cut page load time by 35% by adding PostgreSQL indexes and caching",
                        "Wrote pytest suites that raised coverage from 40% to 85%",
                    ],
                },
                {
                    "title": "Teaching Assistant, Intro to Programming",
                    "meta": "University of Alberta",
                    "right": "Sep 2025 - Apr 2026",
                    "subtitle": "",
                    "subtitle_right": "Edmonton, AB",
                    "bullets": [
                        "Ran weekly labs for 40 students on Python fundamentals",
                        "Wrote autograder tests for six assignments",
                    ],
                },
            ],
        },
        {
            "heading": "Projects",
            "bullets": [],
            "entries": [
                {
                    "title": "Study Group Finder",
                    "meta": "React, Node.js, MongoDB",
                    "right": "2026",
                    "subtitle": "",
                    "subtitle_right": "",
                    "bullets": [
                        "Matched students by course and schedule; 300 sign-ups in the first month",
                        "Deployed on Render with GitHub Actions running tests on every push",
                    ],
                },
                {
                    "title": "Budget Tracker CLI",
                    "meta": "Python, SQLite",
                    "right": "2025",
                    "subtitle": "",
                    "subtitle_right": "",
                    "bullets": [
                        "Imported bank CSV exports and categorised spending with simple rules",
                    ],
                },
            ],
        },
    ],
    "skills": [
        "Languages: Python, JavaScript, TypeScript, Java, SQL",
        "Frameworks: FastAPI, React, Node.js, Express",
        "Tools: PostgreSQL, Docker, Git, GitHub Actions, AWS (EC2, S3), Linux",
    ],
}

RESUME_TEXT = """Jordan Lee
Edmonton, AB | jordan.lee@example.com

Third-year Computer Science student who builds and ships web apps end to end.

EDUCATION
BSc Computer Science, University of Alberta (2024-2028), GPA 3.7

EXPERIENCE
Software Developer (Part-time), Campus IT Services (2026-present)
- Built a room-booking API in Python and FastAPI used by 2,000+ students
- Cut page load time by 35% with PostgreSQL indexes and caching
- Wrote pytest suites that raised coverage from 40% to 85%
Teaching Assistant, Intro to Programming (2025-2026)

PROJECTS
Study Group Finder - React, Node.js, MongoDB
Budget Tracker CLI - Python, SQLite

SKILLS
Python, JavaScript, TypeScript, Java, SQL, FastAPI, React, Node.js, PostgreSQL,
Docker, Git, GitHub Actions, AWS, Linux
"""

SKILL_PROFILE = {
    "skills": [
        "Python", "JavaScript", "TypeScript", "React", "FastAPI", "Node.js",
        "PostgreSQL", "SQL", "Docker", "Git", "AWS", "Java", "Linux",
    ],
    "job_titles": ["Software Developer Intern", "Backend Developer"],
    "domains": ["Education technology", "Web applications"],
    "locations": ["Edmonton, AB"],
    "seniority": "intern",
    "years_experience": 1.0,
    "summary": (
        "Computer Science student with a year of part-time Python and React work, "
        "strongest on backend APIs and databases."
    ),
}

# Each job: the advert, the match analysis, and what happened with it.
# "status" None means saved but not applied to.
JOBS = [
    {
        "key": "maplewood-swe-intern",
        "company": "Maplewood Analytics",
        "title": "Software Developer Intern (Summer 2027)",
        "location": "Edmonton, AB",
        "salary": "$24 - $28 an hour",
        "job_type": JobType.full_time,
        "posted_days_ago": 26,
        "description": (
            "Maplewood Analytics builds reporting tools for regional hospitals. As a summer intern "
            "you will join the platform team and ship features to production.\n\n"
            "What you will do:\n- Build REST APIs in Python\n- Write and review tests\n"
            "- Work with PostgreSQL and Docker\n\nRequirements:\n- Studying Computer Science or similar\n"
            "- Experience with Python and SQL\n- Familiarity with Git\n\nNice to have:\n"
            "- React\n- Kubernetes\n- Experience with healthcare data"
        ),
        "match": (
            84,
            ["Python APIs (room-booking API in FastAPI)", "SQL and PostgreSQL", "Git", "Docker", "React"],
            ["Kubernetes", "Healthcare data experience"],
            "Strong fit on the core stack: Python, PostgreSQL and Docker all appear in recent work. "
            "Kubernetes and healthcare data are nice-to-haves the resume does not show.",
        ),
        "status": ApplicationStatus.interview,
        "applied_days_ago": 21,
        "history": [
            (ApplicationStatus.applied, 21, None),
            (ApplicationStatus.online_assessment, 14, "Coding assessment link by email"),
            (ApplicationStatus.interview, 6, "Invited to a technical interview"),
        ],
        "next_action": "Technical interview with the platform team",
        "next_action_in_days": 3,
        "communications": [
            (CommunicationKind.email, CommunicationDirection.received, 14, "Priya Shah",
             "Online assessment", "Two coding questions, 90 minutes, due within a week."),
            (CommunicationKind.email, CommunicationDirection.sent, 12, "Priya Shah",
             "Re: Online assessment", "Submitted the assessment and thanked her."),
            (CommunicationKind.call, CommunicationDirection.received, 6, "Priya Shah",
             "Interview invitation", "Phone screen went well. Technical interview booked."),
        ],
        "documents": True,
        "interview_prep": True,
    },
    {
        "key": "northlight-backend-coop",
        "company": "Northlight Health",
        "title": "Backend Developer Co-op",
        "location": "Calgary, AB",
        "salary": "$26 an hour",
        "job_type": JobType.full_time,
        "posted_days_ago": 20,
        "description": (
            "Northlight Health is hiring a backend co-op student for an eight-month term.\n\n"
            "Requirements:\n- Python or Java\n- Relational databases\n- Unit testing\n\n"
            "Nice to have:\n- AWS\n- Message queues such as RabbitMQ"
        ),
        "match": (
            76,
            ["Python", "Java", "PostgreSQL", "Unit testing with pytest", "AWS (EC2, S3)"],
            ["Message queues (RabbitMQ)", "Eight-month availability not stated"],
            "Most requirements are covered. Message queues are missing, and the resume does not "
            "say whether an eight-month term is possible.",
        ),
        "status": ApplicationStatus.online_assessment,
        "applied_days_ago": 12,
        "history": [
            (ApplicationStatus.applied, 12, None),
            (ApplicationStatus.online_assessment, 4, "HackerRank invitation by email"),
        ],
        "next_action": "Finish the online assessment",
        "next_action_in_days": 2,
        "communications": [
            (CommunicationKind.email, CommunicationDirection.received, 4, "Recruiting team",
             "Next step: online assessment", "Three questions, due in five days."),
        ],
    },
    {
        "key": "brightline-fullstack-intern",
        "company": "Brightline Logistics",
        "title": "Full-Stack Developer Intern",
        "location": "Remote (Canada)",
        "salary": None,
        "job_type": JobType.remote,
        "posted_days_ago": 30,
        "description": (
            "Help build the dashboard our dispatchers use every day.\n\nRequirements:\n"
            "- JavaScript or TypeScript\n- React\n- REST APIs\n\nNice to have:\n- GraphQL\n- Go"
        ),
        "match": (
            71,
            ["TypeScript", "React (Study Group Finder)", "REST APIs"],
            ["GraphQL", "Go"],
            "Good front-end and API overlap. GraphQL and Go do not appear on the resume.",
        ),
        "status": ApplicationStatus.applied,
        "applied_days_ago": 18,
        "history": [(ApplicationStatus.applied, 18, None)],
        "next_action": "Follow up with the recruiter",
        "next_action_in_days": -1,
        "communications": [],
    },
    {
        "key": "riverbend-swe-intern",
        "company": "Riverbend Games",
        "title": "Software Engineer Intern",
        "location": "Vancouver, BC",
        "salary": "$30 an hour",
        "job_type": JobType.full_time,
        "posted_days_ago": 60,
        "description": (
            "Work on the tools our game studios use to ship updates.\n\nRequirements:\n"
            "- Any object-oriented language\n- Data structures and algorithms\n- Git"
        ),
        "match": (
            79,
            ["Java and Python", "Data structures coursework", "Git"],
            ["Game development experience"],
            "Meets every listed requirement. No game development on the resume.",
        ),
        "status": ApplicationStatus.offer,
        "applied_days_ago": 50,
        "history": [
            (ApplicationStatus.applied, 50, None),
            (ApplicationStatus.interview, 35, "Two interviews booked"),
            (ApplicationStatus.offer, 8, "Offer received by email"),
        ],
        "next_action": "Reply to the offer",
        "next_action_in_days": 6,
        "communications": [
            (CommunicationKind.meeting, CommunicationDirection.received, 30, "Sam Ortiz",
             "Final interview", "System design and a team chat. Positive feedback."),
            (CommunicationKind.email, CommunicationDirection.received, 8, "Sam Ortiz",
             "Internship offer", "Offer for May to August. Reply needed within two weeks."),
        ],
    },
    {
        "key": "cedarpine-junior-python",
        "company": "Cedar Pine Software",
        "title": "Junior Python Developer",
        "location": "Edmonton, AB",
        "salary": "$60,000 - $70,000",
        "job_type": JobType.full_time,
        "posted_days_ago": 45,
        "description": (
            "Join a small team maintaining Django applications for local businesses.\n\n"
            "Requirements:\n- 2+ years of professional Python\n- Django\n- Completed degree"
        ),
        "match": (
            52,
            ["Python", "SQL"],
            ["2+ years of professional experience", "Django", "Completed degree"],
            "The stack fits, but this is a full-time role asking for experience and a finished degree.",
        ),
        "status": ApplicationStatus.rejected,
        "applied_days_ago": 40,
        "history": [
            (ApplicationStatus.applied, 40, None),
            (ApplicationStatus.rejected, 25, "Rejection email: looking for more experience"),
        ],
        "next_action": None,
        "next_action_in_days": None,
        "communications": [
            (CommunicationKind.email, CommunicationDirection.received, 25, None,
             "Your application", "Moving forward with candidates who have more experience."),
        ],
    },
    {
        "key": "prairie-data-intern",
        "company": "Prairie Signal Labs",
        "title": "Data Engineering Intern",
        "location": "Saskatoon, SK",
        "salary": None,
        "job_type": JobType.full_time,
        "posted_days_ago": 5,
        "description": (
            "Build pipelines that clean sensor data from farms across the prairies.\n\n"
            "Requirements:\n- Python\n- SQL\n\nNice to have:\n- Apache Airflow\n- Spark"
        ),
        "match": (
            63,
            ["Python", "SQL", "PostgreSQL"],
            ["Apache Airflow", "Spark", "Data pipeline experience"],
            "Python and SQL are covered; the data-engineering tools are not.",
        ),
        "status": None,
    },
]

COVER_LETTER = {
    "greeting": "Dear Maplewood Analytics hiring team,",
    "paragraphs": [
        "I am applying for the Software Developer Intern role for Summer 2027. I am a third-year "
        "Computer Science student at the University of Alberta, and the platform team's mix of "
        "Python APIs, PostgreSQL and Docker is the work I already do and enjoy most.",
        "At Campus IT Services I built a room-booking API in FastAPI that more than 2,000 students "
        "use, and cut page load time by 35% with better PostgreSQL indexes and caching. I also "
        "wrote the test suite that took coverage from 40% to 85%, so I am used to shipping code "
        "that others review and rely on.",
        "I have not yet worked with Kubernetes or healthcare data, and I would be glad to learn "
        "both on a team building tools hospitals depend on. Thank you for considering my application.",
    ],
    "closing": "Sincerely,\nJordan Lee",
}

INTERVIEW_PREP = {
    "summary": (
        "A technical interview for a backend-leaning internship. Expect a Python coding problem, "
        "questions on databases, and a chance to walk through the room-booking API."
    ),
    "focus_areas": [
        {
            "topic": "Your room-booking API",
            "why": "It is the closest thing on your resume to the work this team does.",
            "actions": [
                "Sketch its architecture from memory",
                "Explain how you found and fixed the slow queries",
            ],
        },
        {
            "topic": "SQL and indexing",
            "why": "The role works with PostgreSQL every day.",
            "actions": ["Practise joins and GROUP BY", "Be ready to explain when an index helps"],
        },
        {
            "topic": "Kubernetes basics",
            "why": "It is a listed nice-to-have and a gap on your resume.",
            "actions": ["Learn what pods, deployments and services are", "Relate them to Docker"],
        },
    ],
    "likely_questions": [
        {
            "question": "Tell me about a time you made something faster.",
            "how_to_answer": (
                "Use the 35% page-load improvement: how you measured it, what you changed, and the result."
            ),
        },
        {
            "question": "How do you decide what to test?",
            "how_to_answer": (
                "Talk about raising coverage from 40% to 85% and which paths you covered first."
            ),
        },
        {
            "question": "Design a simple API for booking hospital meeting rooms.",
            "how_to_answer": (
                "Start with resources and endpoints, then cover double-booking and how you would store it."
            ),
        },
    ],
    "questions_to_ask": [
        "What does a typical first project look like for an intern?",
        "How does the team review and deploy code?",
        "What makes an intern successful here?",
    ],
    "watch_outs": [
        "Be honest that Kubernetes is new to you, and show how you would learn it.",
        "Healthcare data is a gap; mention any interest in privacy or data handling.",
    ],
}


def _tailored_resume() -> dict:
    """The master resume reordered for the Maplewood role, as tailoring would do."""
    tailored = copy.deepcopy(MASTER_RESUME)
    tailored["headline"] = "Computer Science student - Python APIs, PostgreSQL and Docker"
    experience = tailored["sections"][1]["entries"][0]
    experience["bullets"] = [
        "Built a room-booking REST API in Python and FastAPI, running in Docker, for 2,000+ students",
        "Cut page load time by 35% by adding PostgreSQL indexes and caching",
        "Wrote pytest suites that raised coverage from 40% to 85%",
    ]
    tailored["skills"] = [
        "Languages: Python, SQL, JavaScript, TypeScript, Java",
        "Tools: PostgreSQL, Docker, Git, GitHub Actions, AWS (EC2, S3), Linux",
        "Frameworks: FastAPI, React, Node.js, Express",
    ]
    return tailored


def _company(db: Session, name: str) -> Company:
    key = " ".join(name.lower().split())
    company = db.scalar(select(Company).where(Company.normalized_name == key))
    if company is None:
        company = Company(name=name, normalized_name=key, short_description="Sample company")
        db.add(company)
        db.flush()
    return company


def _upsert_job(db: Session, spec: dict, today: date) -> Job:
    # Looked up first: querying with a half-filled new Job pending would autoflush it.
    company = _company(db, spec["company"])
    job = db.scalar(
        select(Job).where(Job.source_api == SOURCE_DEMO, Job.external_id == spec["key"])
    )
    if job is None:
        job = Job(source_api=SOURCE_DEMO, external_id=spec["key"], company_id=company.id)
        db.add(job)
    job.company_id = company.id
    job.title = spec["title"]
    job.location = spec["location"]
    job.salary_range = spec["salary"]
    job.job_type = spec["job_type"]
    job.description = spec["description"]
    job.posted_date = today - timedelta(days=spec["posted_days_ago"])
    # A made-up job has nowhere to apply, so the Apply button stays hidden.
    job.url = None
    job.source_publisher = "Sample listing"
    db.flush()
    return job


def _write_sample_data(db: Session, user: User) -> None:
    now = datetime.now(timezone.utc)
    today = now.date()

    # Applications and resumes cascade to everything else the account owns.
    db.execute(delete(Application).where(Application.user_id == user.id))
    db.execute(delete(Resume).where(Resume.user_id == user.id))
    db.execute(delete(SavedJob).where(SavedJob.user_id == user.id))
    db.execute(delete(UserJob).where(UserJob.user_id == user.id))
    db.flush()

    resume = Resume(
        user_id=user.id,
        # Nothing is stored for the sample resume; no page links to the file.
        file_url="sample://jordan-lee-resume.pdf",
        original_filename="Jordan_Lee_Resume.pdf",
        content_type="application/pdf",
        extracted_text=RESUME_TEXT,
        master_content=copy.deepcopy(MASTER_RESUME),
        is_active=True,
        uploaded_at=now,
    )
    db.add(resume)
    db.flush()
    db.add(SkillProfile(resume_id=resume.id, model_used=SAMPLE_MODEL, **SKILL_PROFILE))

    for spec in JOBS:
        job = _upsert_job(db, spec, today)
        db.add(UserJob(user_id=user.id, job_id=job.id, added_at=now))
        pct, met, missing, rationale = spec["match"]
        db.add(
            JobMatch(
                user_id=user.id,
                job_id=job.id,
                resume_id=resume.id,
                match_percentage=pct,
                requirements_met=met,
                requirements_missing=missing,
                rationale=rationale,
                model_used=SAMPLE_MODEL,
            )
        )

        if spec["status"] is None:
            db.add(SavedJob(user_id=user.id, job_id=job.id, saved_at=now))
            continue

        history = spec["history"]
        last_change = now - timedelta(days=history[-1][1])
        next_in = spec["next_action_in_days"]
        application = Application(
            user_id=user.id,
            job_id=job.id,
            resume_id=resume.id,
            status=spec["status"],
            applied_date=today - timedelta(days=spec["applied_days_ago"]),
            status_updated_at=last_change,
            next_action=spec["next_action"],
            next_action_date=None if next_in is None else today + timedelta(days=next_in),
        )
        db.add(application)
        db.flush()

        previous = None
        for to_status, days_ago, note in history:
            db.add(
                ApplicationEvent(
                    application_id=application.id,
                    from_status=previous,
                    to_status=to_status,
                    changed_at=now - timedelta(days=days_ago),
                    note=note,
                )
            )
            previous = to_status

        for kind, direction, days_ago, contact, subject, summary in spec["communications"]:
            db.add(
                Communication(
                    application_id=application.id,
                    kind=kind,
                    direction=direction,
                    occurred_at=now - timedelta(days=days_ago),
                    contact_name=contact,
                    subject=subject,
                    summary=summary,
                )
            )

        if spec.get("documents"):
            db.add_all(
                [
                    GeneratedDocument(
                        user_id=user.id,
                        job_id=job.id,
                        resume_id=resume.id,
                        kind=DocumentKind.resume,
                        content=_tailored_resume(),
                        model_used=SAMPLE_MODEL,
                    ),
                    GeneratedDocument(
                        user_id=user.id,
                        job_id=job.id,
                        resume_id=resume.id,
                        kind=DocumentKind.cover_letter,
                        content=copy.deepcopy(COVER_LETTER),
                        model_used=SAMPLE_MODEL,
                    ),
                ]
            )
        if spec.get("interview_prep"):
            db.add(
                InterviewPrep(
                    application_id=application.id,
                    content=copy.deepcopy(INTERVIEW_PREP),
                    model_used=SAMPLE_MODEL,
                )
            )


def ensure_demo_user(db: Session, *, force: bool = False) -> User:
    """Return the sample account, creating or refreshing its data when needed.

    A transaction-level advisory lock serialises this, so visitors arriving
    together cannot both write the sample data.
    """
    db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _SEED_LOCK})

    user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
    if user is None:
        user = User(
            email=DEMO_EMAIL,
            # Nobody knows this password, so the account is reachable only
            # through the demo endpoint.
            password_hash=hash_password(secrets.token_urlsafe(32)),
            name=DEMO_NAME,
            preferred_location="Edmonton, AB",
            is_demo=True,
        )
        db.add(user)
        db.flush()

    resume = db.scalar(
        select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True))
    )
    stale = resume is None or resume.uploaded_at < datetime.now(timezone.utc) - REFRESH_AFTER
    if force or stale:
        _write_sample_data(db, user)
    db.commit()
    return user
