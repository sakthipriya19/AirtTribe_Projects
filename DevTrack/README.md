# DevTrack

DevTrack is a small backend API for tracking engineering issues, like a stripped-down GitHub Issues. Engineers register as **reporters**, file **issues**, set a priority and track the status.

It's built with Django. The data model is written as plain Python OOP classes, and records are stored in two JSON files (`reporters.json` and `issues.json`), so there is no database.

## Project structure

```
DevTrack/
├── manage.py
├── issues.json          # issue records (JSON "database")
├── reporters.json       # reporter records
├── docs/                # Postman screenshots used in this README
├── devtrack/
│   ├── settings.py      # 'issues' registered in INSTALLED_APPS, DATA_DIR setting
│   └── urls.py          # includes issues.urls under /api/
└── issues/
    ├── models.py        # OOP classes: BaseEntity, Reporter, Issue, CriticalIssue, LowPriorityIssue
    ├── storage.py       # read/write helpers for the JSON files
    ├── views.py         # request handling
    ├── urls.py          # /api/reporters/ and /api/issues/
    └── tests.py         # unit and API tests
```

## How to run

```bash
# 1. Clone and enter the project
git clone https://github.com/sakthipriya19/AirtTribe_Projects.git
cd AirtTribe_Projects/DevTrack

# 2. (Optional) create a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 3. Install Django
pip install -r requirements.txt

# 4. Start the server
python manage.py runserver
```

The API is now at `http://127.0.0.1:8000/api/`.

Run the automated tests with:

```bash
python manage.py test issues
```

> You don't need to run migrations because the API doesn't use the database. Django may print an "unapplied migrations" warning for its built-in apps (admin, auth). It's harmless here.

## Data model

| Reporter | Issue |
|---|---|
| `id` – unique integer | `id` – unique integer |
| `name` – full name | `title` – short summary |
| `email` – contact email | `description` – full details |
| `team` – e.g. backend, frontend, devops | `status` – `open`, `in_progress`, `resolved`, `closed` |
| | `priority` – `low`, `medium`, `high`, `critical` |
| | `reporter_id` – ID of the reporter who filed it |
| | `created_at` – set automatically with `str(datetime.now())` |

**Relationship:** one reporter can file many issues (1:many). Each issue stores the `reporter_id`. The reporter doesn't store a list of its issues.

### OOP design (`issues/models.py`)

- **`BaseEntity`** is an abstract base class (`ABC`). It declares the abstract `validate()` method and provides a shared `to_dict()`.
- **`Reporter(BaseEntity)`** checks that the name isn't empty and that the email contains `@`.
- **`Issue(BaseEntity)`** checks that the title isn't empty and that `status` and `priority` are allowed values. `describe()` returns `"<title> [<priority>]"`.
- **`CriticalIssue(Issue)`** and **`LowPriorityIssue(Issue)`** override `describe()` (method overriding).

`POST /api/issues/` picks the class from the priority: `critical` uses `CriticalIssue`, `low` uses `LowPriorityIssue`, and `medium` or `high` use `Issue`. It then calls `validate()`, saves the record with `to_dict()`, and returns the result of `describe()` as `message`.

## Endpoints

All request and response bodies are JSON. For POST requests in Postman, set **Body → raw → JSON**.

### Reporters

| Method | URL | What it does |
|---|---|---|
| POST | `/api/reporters/` | Create a new reporter |
| GET | `/api/reporters/` | Get all reporters |
| GET | `/api/reporters/?id=1` | Get a single reporter by ID (404 if not found) |

Example `POST /api/reporters/`:

```json
{ "id": 1, "name": "Asha Rao", "email": "asha@example.com", "team": "backend" }
```

Response `201 Created` echoes the reporter back.

### Issues

| Method | URL | What it does |
|---|---|---|
| POST | `/api/issues/` | Create a new issue (the response includes a `message` from `describe()`) |
| GET | `/api/issues/` | Get all issues |
| GET | `/api/issues/?id=1` | Get a single issue by ID (404 if not found) |
| GET | `/api/issues/?status=open` | Get all issues with the given status |

Example `POST /api/issues/`:

```json
{
  "id": 1,
  "title": "Login button not working on mobile",
  "description": "Users on iOS 17 cannot tap the login button",
  "status": "open",
  "priority": "critical",
  "reporter_id": 1
}
```

Response `201 Created`:

```json
{
  "id": 1,
  "title": "Login button not working on mobile",
  "description": "Users on iOS 17 cannot tap the login button",
  "status": "open",
  "priority": "critical",
  "reporter_id": 1,
  "created_at": "2026-11-24 15:56:49.706672",
  "message": "[URGENT] Login button not working on mobile — needs immediate attention"
}
```

### Error responses

| Status | When | Example body |
|---|---|---|
| 400 Bad Request | Validation fails, a field is missing, the body isn't valid JSON, `?id=` isn't an integer, `?status=` isn't allowed, or `reporter_id` doesn't exist | `{"error": "Title cannot be empty"}` |
| 404 Not Found | No record matches `?id=` | `{"error": "Issue not found"}` |
| 405 Method Not Allowed | A method other than GET or POST is used | `{"error": "Method not allowed"}` |
| 409 Conflict | A record with that `id` already exists | `{"error": "Issue with id 1 already exists"}` |

## Postman screenshots

All requests were sent to the local server at `http://127.0.0.1:8000`.

### Success responses

**`POST /api/reporters/` (201 Created)**

![POST reporter success](docs/post-reporters-success.png)

**`POST /api/issues/` with `"priority": "critical"` (201 Created).** Because the priority is critical, the view creates a `CriticalIssue`, so the `message` is `[URGENT] …`.

![POST issue success](docs/post_issues_success.png)

### Failure responses

**`POST /api/issues/` with an empty title (400 Bad Request)**

![POST issue validation error](docs/post-issue-400.png)

**`GET /api/issues/?id=99` (404 Not Found)**

![GET issue not found](docs/get-issue-404.png)

## Design decision: reject issues whose reporter doesn't exist

The brief describes a 1:many relationship where each issue stores a `reporter_id`. JSON files have no foreign keys, so nothing stops a client from filing an issue for reporter `42` when that reporter doesn't exist. That would leave orphaned issues that can't be traced to anyone.

To prevent this, `POST /api/issues/` looks up `reporter_id` in `reporters.json` and returns **400** if no reporter matches. This enforces in code the integrity rule a relational database would enforce with a foreign key. The trade-off is that you have to create reporters before their issues.

Related choices:

- **Duplicate IDs return 409 Conflict.** IDs are supplied by the client, as in the sample request, so a repeated ID is rejected. It doesn't silently overwrite the existing record.
- **The data file path comes from `BASE_DIR`** (the `DATA_DIR` setting). A bare `open('issues.json')` depends on the folder the server is started from. Using `DATA_DIR` also lets the tests point at a temporary folder so they never touch your real data.
- **Validation lives in the model classes and not in the views.** The views only parse the request, call `validate()`, and turn a `ValueError` into a 400 response.
