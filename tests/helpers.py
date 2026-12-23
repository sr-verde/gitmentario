"""Values shared by several test modules."""

REQUIRED_ENV = {
    "CONTENT_DIR": "content",
    "FORGE__TYPE": "gitlab",
    "FORGE__AUTH_TOKEN": "token",
    "FORGE__PROJECT_ID": "1",
    "FORGE__BASE_URL": "https://gitlab.example.com",
}
"""The environment variables without which the settings do not load."""
