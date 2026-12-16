# 0008: Single-User Local Workspace Without Authentication

V1 targets an individual accountant, distributor, or office operator running the app locally rather than a hosted multi-tenant SaaS. We decided to omit user accounts, authentication, and tenant isolation, reading `GEMINI_API_KEY` from server-side configuration and scoping **Uploads**, **Source Documents**, and **Mapping Profiles** to a single local SQLite workspace with a global *"Clear Session"* wipe.

## Considered Options
- **Multi-user accounts with per-user storage and browser-supplied API keys**: Adds auth, session management, and tenant-scoped file cleanup that delay v1 without serving the local-first workflow.
