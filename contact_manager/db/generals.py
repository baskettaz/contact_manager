import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import (
    closing,
    contextmanager,
)
from pathlib import Path

# fmt: off
DEFAULT_DB_PATH  = Path(__file__).with_name("contact_book.db")
DB_PATH          = DEFAULT_DB_PATH
# fmt: on

BASE_CONTACTS = [
    {
        "full_name": "Vesselin Tsvetanov",
        "title": "Software Engineer",
        "company": "Independent / Consulting",
        "role": "Python Developer",
        "phone": "+359 88 123 4567",
        "email": "vesselin.tsvetanov@example.com",
        "category": "Owner",
        "location": "Sofia, Bulgaria",
        "linkedin": "linkedin.com/in/vesselin-tsvetanov",
        "github": "github.com/vesselin-tsvetanov",
        "website": "www.vesselin-tsvetanov.com",
        "notes": "Technology-focused professional, focused on Python, PyQt, automation, and software design.",
    },
    {
        "full_name": "Maria Petrova",
        "title": "Team Lead",
        "company": "TechNova Solutions",
        "role": "Manager",
        "phone": "+359 88 234 5678",
        "email": "maria.petrova@technova.bg",
        "category": "Professional",
        "location": "Sofia, Bulgaria",
        "linkedin": "linkedin.com/in/maria-petrova",
        "github": "",
        "website": "",
        "notes": "Technical lead and project mentor.",
    },
    {
        "full_name": "Alex Dimitrov",
        "title": "Senior Software Engineer",
        "company": "DigitalFlow Ltd.",
        "role": "Colleague",
        "phone": "+359 87 345 6789",
        "email": "alex.dimitrov@digitalflow.bg",
        "category": "Professional",
        "location": "Plovdiv, Bulgaria",
        "linkedin": "linkedin.com/in/alex-dimitrov",
        "github": "github.com/alex-dimitrov",
        "website": "",
        "notes": "Python and architecture discussions.",
    },
    {
        "full_name": "Elena Koleva",
        "title": "Recruiter",
        "company": "TalentBridge",
        "role": "Recruitment",
        "phone": "+359 89 456 7890",
        "email": "elena.koleva@talentbridge.bg",
        "category": "Professional",
        "location": "Varna, Bulgaria",
        "linkedin": "linkedin.com/in/elena-koleva",
        "github": "",
        "website": "",
        "notes": "Primary hiring contact.",
    },
    {
        "full_name": "Nikolay Petrov",
        "title": "Business Partner",
        "company": "EastBridge Consulting",
        "role": "Partner",
        "phone": "+359 88 567 8901",
        "email": "nikolay.petrov@eastbridge.bg",
        "category": "Professional",
        "location": "Burgas, Bulgaria",
        "linkedin": "linkedin.com/in/nikolay-petrov",
        "github": "",
        "website": "",
        "notes": "Project collaboration and client coordination.",
    },
    {
        "full_name": "Sofia Marinova",
        "title": "Accountant",
        "company": "Freelance Finance Group",
        "role": "Service Provider",
        "phone": "+359 87 678 9012",
        "email": "sofia.marinova@freelancefinance.bg",
        "category": "Professional",
        "location": "Sofia, Bulgaria",
        "linkedin": "linkedin.com/in/sofia-marinova",
        "github": "",
        "website": "",
        "notes": "Budget and invoicing support.",
    },
    {
        "full_name": "Ivan Karadzhov",
        "title": "Legal Advisor",
        "company": "Karadzhov & Partners",
        "role": "Advisor",
        "phone": "+359 89 789 0123",
        "email": "ivan.karadzhov@karadzovpartners.bg",
        "category": "Professional",
        "location": "Sofia, Bulgaria",
        "linkedin": "linkedin.com/in/ivan-karadzhov",
        "github": "",
        "website": "",
        "notes": "Contract and legal review.",
    },
    {
        "full_name": "George Radev",
        "title": "IT Support",
        "company": "NovaTech Services",
        "role": "Technical Support",
        "phone": "+359 88 890 1234",
        "email": "george.radev@novatech.bg",
        "category": "Professional",
        "location": "Ruse, Bulgaria",
        "linkedin": "linkedin.com/in/george-radev",
        "github": "",
        "website": "",
        "notes": "Hardware and system support.",
    },
    {
        "full_name": "Svetla Tsvetanova",
        "title": "Mother",
        "company": "Family",
        "role": "Family Contact",
        "phone": "+359 87 111 2233",
        "email": "svetla@example.com",
        "category": "Personal",
        "location": "Sofia, Bulgaria",
        "linkedin": "",
        "github": "",
        "website": "",
        "notes": "Primary family emergency contact.",
    },
    {
        "full_name": "Dimitar Tsvetanov",
        "title": "Father",
        "company": "Family",
        "role": "Family Contact",
        "phone": "+359 88 222 3344",
        "email": "dimitar@example.com",
        "category": "Personal",
        "location": "Sofia, Bulgaria",
        "linkedin": "",
        "github": "",
        "website": "",
        "notes": "Secondary family contact.",
    },
    {
        "full_name": "Yana Ivanova",
        "title": "Partner",
        "company": "Family",
        "role": "Personal Support",
        "phone": "+359 89 333 4455",
        "email": "yana.ivanova@example.com",
        "category": "Personal",
        "location": "Sofia, Bulgaria",
        "linkedin": "",
        "github": "",
        "website": "",
        "notes": "Personal support and schedule coordination.",
    },
    {
        "full_name": "Emergency Services",
        "title": "Emergency",
        "company": "Bulgaria",
        "role": "Emergency Contact",
        "phone": "112",
        "email": "",
        "category": "Emergency",
        "location": "Bulgaria",
        "linkedin": "",
        "github": "",
        "website": "",
        "notes": "For urgent situations.",
    },
]


def split_full_name(full_name: str) -> tuple[str, str]:
    parts = full_name.strip().split(maxsplit=1)
    if len(parts) == 2:
        return parts[0], parts[1]
    return (parts[0], "") if parts else ("", "")


def split_location(location: str) -> tuple[str, str]:
    parts = [part.strip() for part in location.rsplit(",", maxsplit=1)]
    if len(parts) == 2:
        return parts[0], parts[1]
    return "", parts[0] if parts else ""


def get_connection(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.create_function(
        "CASEFOLD",
        1,
        lambda value: str(value).casefold() if value is not None else "",
    )
    return conn


@contextmanager
def db_connection() -> Iterator[sqlite3.Connection]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database(seed_if_empty: bool = True) -> None:
    with closing(get_connection()) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                first_name TEXT NOT NULL DEFAULT '',
                last_name TEXT NOT NULL DEFAULT '',
                title TEXT,
                company TEXT,
                role TEXT,
                phone TEXT,
                email TEXT,
                category TEXT,
                location TEXT,
                country TEXT NOT NULL DEFAULT '',
                linkedin TEXT,
                github TEXT,
                website TEXT,
                notes TEXT,
                photo BLOB
            )
            """
        )
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(contacts)")}
        if "first_name" not in columns:
            conn.execute(
                "ALTER TABLE contacts ADD COLUMN first_name TEXT NOT NULL DEFAULT ''"
            )
        if "last_name" not in columns:
            conn.execute(
                "ALTER TABLE contacts ADD COLUMN last_name TEXT NOT NULL DEFAULT ''"
            )
        if "country" not in columns:
            conn.execute(
                "ALTER TABLE contacts ADD COLUMN country TEXT NOT NULL DEFAULT ''"
            )
        if "photo" not in columns:
            conn.execute("ALTER TABLE contacts ADD COLUMN photo BLOB")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS contact_methods (
                contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
                kind TEXT NOT NULL CHECK(kind IN ('phone', 'email', 'website')),
                position INTEGER NOT NULL,
                value TEXT NOT NULL,
                PRIMARY KEY (contact_id, kind, position)
            )
            """
        )
        contact_methods_schema = conn.execute(
            """
            SELECT sql FROM sqlite_master
            WHERE type = 'table' AND name = 'contact_methods'
            """
        ).fetchone()
        if contact_methods_schema is not None and "'email'" not in str(
            contact_methods_schema["sql"]
        ):
            conn.execute(
                """
                CREATE TABLE contact_methods_new (
                    contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
                    kind TEXT NOT NULL CHECK(kind IN ('phone', 'email', 'website')),
                    position INTEGER NOT NULL,
                    value TEXT NOT NULL,
                    PRIMARY KEY (contact_id, kind, position)
                )
                """
            )
            conn.execute(
                """
                INSERT INTO contact_methods_new (contact_id, kind, position, value)
                SELECT contact_id, kind, position, value FROM contact_methods
                """
            )
            conn.execute("DROP TABLE contact_methods")
            conn.execute("ALTER TABLE contact_methods_new RENAME TO contact_methods")

        legacy_contacts = conn.execute(
            """
            SELECT id, full_name FROM contacts
            WHERE TRIM(first_name) = '' OR TRIM(last_name) = ''
            """
        ).fetchall()
        for contact in legacy_contacts:
            first_name, last_name = split_full_name(contact["full_name"])
            conn.execute(
                """
                UPDATE contacts
                SET first_name = CASE
                        WHEN TRIM(first_name) = '' THEN ? ELSE first_name
                    END,
                    last_name = CASE
                        WHEN TRIM(last_name) = '' THEN ? ELSE last_name
                    END
                WHERE id = ? AND (TRIM(first_name) = '' OR TRIM(last_name) = '')
                """,
                (first_name, last_name, contact["id"]),
            )

        legacy_locations = conn.execute(
            """
            SELECT id, location FROM contacts
            WHERE TRIM(country) = '' AND TRIM(COALESCE(location, '')) != ''
            """
        ).fetchall()
        for contact in legacy_locations:
            location, country = split_location(contact["location"])
            conn.execute(
                """
                UPDATE contacts
                SET location = ?, country = ?
                WHERE id = ? AND TRIM(country) = ''
                """,
                (location, country, contact["id"]),
            )

        existing_count = conn.execute("SELECT COUNT(*) FROM contacts").fetchone()[0]
        if existing_count == 0 and seed_if_empty:
            conn.executemany(
                """
                INSERT INTO contacts (
                    full_name, first_name, last_name, title, company, role, phone, email,
                    category, location, country, linkedin, github, website, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        item["full_name"],
                        *split_full_name(item["full_name"]),
                        item["title"],
                        item["company"],
                        item["role"],
                        item["phone"],
                        item["email"],
                        item["category"],
                        *split_location(item["location"]),
                        item["linkedin"],
                        item["github"],
                        item["website"],
                        item["notes"],
                    )
                    for item in BASE_CONTACTS
                ],
            )
        conn.commit()


def insert_contact(contact) -> None:
    pass


def insert_contacts(contacts: Iterable) -> None:
    pass


def update_contact(contact) -> None:
    pass


def update_contacts(contacts: Iterable) -> None:
    pass


def delete_contact(contact_id: int) -> None:
    pass


def delete_contacts(contact_id: Iterable[int]) -> None:
    pass
