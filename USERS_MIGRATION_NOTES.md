# Independent Users Service Migrations

Date: December 22, 2026
Branch: be105-microservices

## Objective

Establish independent database ownership for the Users
microservice using migration-driven schema management.

## Architecture

- Service port: 5001
- Application factory: microservices.users_service.create_app
- Configuration: microservices/users_config.py
- Entry point: users_app.py
- Environment variable: USERS_DATABASE_URL
- Database: microservices-data/users_migrated.db
- Migration directory: users_migrations/
- Flask-Migrate: 4.1.0
- Alembic: 1.16.5

The monolith retains its existing database and migration
history. No existing database or user records were copied.

## Migration Commands

Initialize:

    python -m flask \
      --app 'microservices.users_service:create_app()' \
      db init --directory users_migrations

Generate:

    python -m flask \
      --app 'microservices.users_service:create_app()' \
      db migrate --directory users_migrations \
      -m "Initial independent users schema"

Apply:

    python -m flask \
      --app 'microservices.users_service:create_app()' \
      db upgrade --directory users_migrations

Verify:

    python -m flask \
      --app 'microservices.users_service:create_app()' \
      db current --directory users_migrations

## Migration Results

Initial revision: 6be342a7f5a4
Parent revision: None
Current revision: HEAD

Database size before migration: 0 bytes
Database size after migration: 24576 bytes

Tables:
- users
- alembic_version

User columns:
- id
- username
- email
- password_hash
- name
- phone
- address
- role

Constraints:
- Primary key: id
- Unique username
- Unique email
- Role restricted to user or admin
- Default role: user
- No cross-service foreign keys

Initial user record count: 0

## Migration-Only Schema Creation

Removed db.create_all() from the Users service.

Updated integration_tests/conftest.py to apply Users
migrations to temporary databases before seeding accounts.

Temporary database verification:

    Tables before migration: []
    Tables after migration: ['alembic_version', 'users']

    SUCCESS: Startup does not create tables.
    SUCCESS: Migrations create the Users schema.
    SUCCESS: Temporary database verification passed.
    SUCCESS: Temporary database cleaned up.

## Regression Testing

Command:

    python -m pytest -v -x --tb=short

Results:

| Test category | Passed |
|---------------|--------|
| Application tests | 89 |
| Gateway contract tests | 18 |
| Trust boundary tests | 10 |
| Degraded response tests | 7 |
| Total | 124 |

124 passed, 7 warnings in 75.20 seconds.

No failed tests.

Warnings:
- One existing LibreSSL compatibility warning.
- Six Flask-SQLAlchemy get_engine deprecation warnings.

## Engineering Decisions

- Preserve existing authentication routes.
- Maintain independent service database ownership.
- Use migrations instead of automatic schema creation.
- Initialize temporary Users test databases through migrations.
- Keep environment files and database files out of Git.
- Preserve the existing monolith database and migration history.

## Scope and Limitations

The Recipes service schema initialization remains unchanged.

The existing User model was preserved without adding
unrequested fields or timestamps.

Direct registration and login against the migrated development
Users database remain to be verified in the next checkpoint.

## Conclusion

Independent Users database migration checkpoint passed.
All existing regression tests passed.

Next checkpoint: Users registration, login, JWT issuance,
and JWT-based recipe ownership.

## Final Code Quality Verification

The generated Users migration environment initially used
the deprecated Flask-SQLAlchemy get_engine() method.

Updated users_migrations/env.py to use the supported
SQLAlchemy engine property directly.

The migration revision and database schema were unchanged.

### Schema Synchronization

Command:

    python -m flask \
      --app 'microservices.users_service:create_app()' \
      db check --directory users_migrations

Result:

    No new upgrade operations detected.

Current migration revision:

    6be342a7f5a4 (head)

### Final Regression Results

Command:

    python -m pytest -v -x --tb=short

Result:

    124 passed, 1 warning in 74.37s

| Metric | Before correction | After correction |
|--------|-------------------|------------------|
| Tests passed | 124 | 124 |
| Failed tests | 0 | 0 |
| Total warnings | 7 | 1 |
| Migration deprecation warnings | 6 | 0 |
| Execution time | 75.20s | 74.37s |

All six migration deprecation warnings were eliminated.

Total warning reduction: 85.71%.

The remaining warning concerns the existing Python
environment's LibreSSL compatibility with urllib3.

No database schema changes were required.

The Users service migration checkpoint is complete.
