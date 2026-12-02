# Recipe Box API — Refactor Plan

## 1. Current Structure and Problems

My Recipe Box API currently has most of its functionality contained in a single `app.py` file. Although the application works, having so many responsibilities mixed together makes it harder to maintain, test, troubleshoot, and expand.

If I need to change how JWTs work, I have to navigate through unrelated database operations, recipe routes, and validation logic. I could easily change something in one place and forget to change it somewhere else, accidentally breaking something that was already working.

Separating these responsibilities should make changes easier and help me feel more confident about maintaining my application.

## 2. Responsibility Definition and Count

I define a distinct responsibility as a specific type of work that serves its own purpose and could reasonably be separated into its own module or grouped with similar functions.

**Total distinct responsibilities: 10**

1. Flask initialization and configuration.
2. Opening and closing database connections.
3. User registration, login, and password hashing.
4. JWT creation and verification.
5. Authorization, ownership, and administrator permissions.
6. Recipe CRUD routes.
7. Input validation.
8. SQL queries and database transactions.
9. JSON response formatting and error handling.
10. Application startup.

## 3. Target Layout

### Top-Level Files and Directories

- `wsgi.py` — Entry point for starting the application.
- `.env` — Stores private environment variables and secrets. Never committed to Git.
- `.env.example` — Provides example environment variables without exposing actual secrets.
- `requirements.txt` — Lists required Python dependencies.
- `instance/recipes.db` — Stores the SQLite database separately from application code.
- `app/` — Main application package.

### Application Package

- `app/__init__.py` — Creates and initializes Flask and registers routes and middleware.
- `app/config.py` — Manages application settings, environment variables, and database location.
- `app/db.py` — Handles database connections, cleanup, and shared database operations.
- `app/models.py` — Defines how user and recipe data are structured and represented.
- `app/services/__init__.py` — Initializes the services package.
- `app/services/auth.py` — Handles password hashing, credential verification, and JWT creation and validation.
- `app/services/recipes.py` — Handles recipe business logic, validation, queries, and saving changes.
- `app/routes/__init__.py` — Initializes the routes package.
- `app/routes/auth.py` — Handles registration and login endpoints.
- `app/routes/recipes.py` — Handles recipe CRUD endpoints.
- `app/routes/main.py` — Handles the main API endpoint.
- `app/middleware.py` — Handles authentication checks, ownership permissions, administrator access, and shared request processing.
- `app/utils.py` — Contains reusable helper functions, response formatting, and shared error responses.

## 4. Public Contract vs. Internal Structure

The public contract is what the client sees and depends on, including endpoint paths, HTTP methods, required JSON fields, response structures, status codes, and authentication behavior.

The internal structure is how I organize the code behind the scenes.

My goal is to change the internal structure without changing the public contract. Someone using my API should not notice a difference after the refactor.

## 5. Acceptance Criteria

Each bullet point counts as one acceptance item. Some items contain multiple variations that will require separate tests.

**Current acceptance item count: 18**

### Registration Failures — 5 Items

- `POST /register` with a duplicate username returns 409 with an error stating that the username or email already exists.
- `POST /register` without a username returns 400 with an error stating that a valid username is required.
- `POST /register` without an email or with an email that fails the existing validation returns 400 with an error stating that a valid email is required.
- `POST /register` with a password shorter than 12 characters or longer than 128 characters returns 400 with an error explaining the password length requirements.
- Failed registration attempts do not create a new user in the database.

### Login Success and Failures — 6 Items

- `POST /login` with correct credentials returns 200 with the username and a JWT token.
- `POST /login` with a correct username but incorrect password returns 401 with the error "invalid credentials".
- `POST /login` with an unknown username returns 401 with the same "invalid credentials" error.
- `POST /login` without a username returns 400 with an error stating that a valid username is required.
- `POST /login` without a password returns 400 with an error stating that a valid password is required.
- Failed login attempts do not return a JWT token.

### Protected Access — 7 Items

- `GET /recipes` without a token returns 200 and only public recipes.
- `GET /recipes` with an invalid or malformed token returns 200 and only public recipes.
- `GET /recipes` with a valid regular user's token returns 200 with public recipes and that user's own private recipes.
- `GET /recipes` with a valid administrator token returns 200 with all recipes.
- `PATCH /recipes/1` without a token or with an invalid token returns 401 with the error "log in first".
- `PATCH /recipes/1` with a valid token belonging to someone who is neither the owner nor an administrator returns 403 with an ownership permission error.
- `PATCH /recipes/1` with a valid owner or administrator token and valid update data returns 200 with the updated recipe.

My `GET /recipes` endpoint is partially public, so an unauthenticated request does not automatically return 401.

These acceptance criteria describe the behavior I intend to preserve. Any cases not previously tested will need to be verified against the existing application before refactoring.

## 6. Remaining Acceptance Areas

I plan to expand my acceptance list to cover:

- Successful user registration and default user roles.
- Creating recipes with valid, invalid, or missing information.
- Listing and retrieving individual public and private recipes.
- Updating recipes and validating allowed fields.
- Preventing unauthorized ownership changes.
- Deleting recipes and verifying permissions.
- Handling nonexistent recipes and 404 responses.
- Handling duplicate recipe titles and 409 responses.
- Expired JWT tokens and additional authentication edge cases.
- Preserving JSON response structures and HTTP status codes.
- Ensuring failed requests do not make unwanted database changes.
- Preserving the main API endpoint's behavior.

## 7. Refactoring Goal

I want to be able to run the same tests before and after restructuring my application and get the same results.

Instead of assuming everything still works because the application starts, I want actual evidence that I haven't broken anything or accidentally changed how my API behaves.

This document is a plan only. No application files have been moved or refactored at this stage.