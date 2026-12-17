## Team Architecture & Ownership

### 1. Role Boundaries (Stay in Your Lane)

Each teammate owns a specific slice of the app. Ping the group chat before editing shared base files (`app.py`, `templates/base.html`, `requirements.txt`).

- **ABU — Auth & Core Security (`feat/auth`)**
	- **Owns:** User registration, login/logout routes, password hashing, session management, route protection decorator (`@login_required`), and `templates/login.html` / `templates/register.html`.
	- **Starts with:** Making sure a user can register, log in, stay authenticated across requests, and be redirected to `/login` when visiting protected routes.

- **UNILAG — List Engine (`feat/lists`)**
	- **Owns:** Create, view, rename, and delete routes for `TodoList`, strictly scoped to the logged-in user.
	- **Starts with:** Querying and modifying only lists where `TodoList.user_id == current_user_id` (returning `404`/`403` if another user tries to access them).

- **FUOYE — Item Engine (`feat/items`)**
	- **Owns:** Create, toggle complete, edit, and delete routes for `TodoItem`, cascading delete behavior, and list item count accuracy.
	- **Starts with:** Verifying the parent `TodoList` belongs to the logged-in user before creating, updating, toggling, or deleting any item.

- **OAU — UI/UX & Frontend Integration (`ui/base-layout`)**
	- **Owns:** `templates/base.html`, `static/style.css`, responsive layout, flash/validation message styling, and shared visual consistency across `dashboard.html`, `login.html`, and `register.html`.
	- **Starts with:** Building a clean, mobile-responsive layout in `base.html` and `style.css` without changing Jinja variable names or backend route logic.

- **Team Lead (FUOYE / Lead) — Integration & QA**
	- **Owns:** PR reviews, schema/architecture alignment, integration testing, `README.md`, and final submission.

### 2. Shared Contracts (Do Not Break Without Group Sign-Off)

- **Locked Database Models:** `User`, `TodoList`, `TodoItem` in `app.py` (no schema changes without Team Lead approval).
- **Ownership Rule:** Every list and item query **must** enforce ownership by the logged-in user.
- **Standard Route / Endpoint Names:** Keep `login`, `register`, `logout`, and `dashboard` consistent so `url_for(...)` links and redirects work cleanly across templates.
- **Shared Files:** `app.py` and `templates/base.html` are shared—keep changes minimal, scoped to your task, and call them out in your PR description.

### 3. How to Start (4 Steps)

1. **Run locally first:** Clone the repo, activate `venv`, install `requirements.txt`, and run `python app.py` to confirm the baseline starts with no errors.
2. **Branch off `main`:** Run `git checkout main && git pull origin main`, then create your branch (e.g., `git checkout -b feat/auth`).
3. **Build & self-test your slice:** Test both happy paths and edge cases (empty inputs, logged-out access, trying to access another user's list/item ID).
4. **Open a Pull Request:** Push your branch, open a PR to `main`, and include 2–3 lines covering:
	 - What you built
	 - Which files you touched
	 - How to test it
