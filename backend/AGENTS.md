# STRICT DEVELOPMENT STANDARDS – MUST FOLLOW THROUGHOUT THE PROJECT

Follow these standards for every file, feature, modification, and GitHub push. These are mandatory requirements, not optional suggestions.

### 1. Code Optimization
- Write clean, concise, modular, and efficient code.
- No single function should exceed **60 lines of code**. Split complex functions into smaller, reusable functions.
- Follow the single responsibility principle.
- Avoid duplicate logic, unnecessary loops, redundant operations, and over-engineering.
- Optimize performance without compromising readability or maintainability.
- Do not compress code merely to reduce line count.

### 2. Code Hygiene
Maintain professional, production-level code quality.

- Follow consistent naming conventions (PEP 8 for Python).
- Use meaningful variable, function, class, and file names.
- Remove unused imports, variables, dead code, and unreachable code.
- Use appropriate type hints and meaningful docstrings.
- Implement proper exception handling. Avoid empty or overly broad exception blocks.
- Use structured logging instead of unnecessary print statements.
- Avoid hardcoded credentials, configuration values, and magic numbers.
- Maintain consistent formatting, indentation, and import organization.
- Follow modular architecture and maintain clear separation of concerns.
- Avoid unnecessary dependencies and complex implementations.
- Add comments only where they provide meaningful clarification.
- Never leave debugging statements or unjustified TODO/FIXME markers in completed code.

### 3. Environment and Secret Management
- Keep actual credentials, API keys, passwords, and database secrets exclusively in `.env`.
- Maintain `.env.example` with placeholder values for all required environment variables.
- Never expose secrets in source code, logs, documentation, or GitHub commits.
- Never commit `.env`, `.venv`, virtual environments, or other sensitive configuration files.

### 4. Strict `.gitignore` Management
Create or update `.gitignore` based on the actual project structure.

Explicitly include every applicable file pattern and directory that should not be pushed to GitHub, including:

**Environment and secrets**
- `.env`
- `.env.*` (except `.env.example`)
- `.venv/`
- `venv/`
- `env/`
- Other local virtual environment directories

**Python generated files**
- `__pycache__/`
- `*.py[cod]`
- `*.pyo`
- `*.egg-info/`
- `.pytest_cache/`
- `.mypy_cache/`
- `.ruff_cache/`

**Frontend and build files**
- `node_modules/`
- `dist/`
- `build/`
- `.next/`
- `.turbo/`

**Logs and temporary files**
- `*.log`
- `*.tmp`
- `*.bak`
- Temporary and cache directories

**IDE and OS files**
- `.idea/`
- `.vscode/` (unless project-shared settings are intentionally required)
- `.DS_Store`
- `Thumbs.db`

**Local data and generated artifacts**
- Local database files such as `*.db` and `*.sqlite3`, where applicable.
- Generated embeddings, temporary datasets, and cache files where they are not intended as project assets.

Do not blindly copy generic ignore patterns. Inspect the actual project structure and ensure all applicable exclusions are covered. Preserve intentional source files and required project assets.

### 5. Mandatory GitHub Push Verification
Before EVERY GitHub push:

1. Inspect and verify the complete `.gitignore`.
2. Check `git status`.
3. Review staged files using `git diff --cached`.
4. Check whether sensitive files are already tracked by Git.
5. Verify that no `.env`, `.venv`, credentials, API keys, local secrets, or unwanted generated files are included.
6. If sensitive files are already tracked, remove them from Git tracking without deleting local copies.
7. Never proceed with a push if any security or exclusion issue remains unresolved.

**Important:** `.gitignore` does not automatically remove files that are already tracked by Git. Verify this explicitly.

### 6. Final Code Quality Verification
Before completing every feature or module:

- Review code hygiene and function length.
- Check for duplicate logic and unnecessary dependencies.
- Verify imports, naming conventions, exception handling, and type hints.
- Check security and configuration management.
- Run relevant linting, formatting, and tests.
- Fix identified issues before marking the feature complete.

### FINAL NON-NEGOTIABLE RULE
Every implementation must meet the following standards:

**Clean Code | Code Optimization | Code Hygiene | Modular Architecture | Security | Maintainability | Performance**

Never sacrifice code quality for implementation speed. Never skip security checks or GitHub verification. Apply these standards consistently throughout the entire project.