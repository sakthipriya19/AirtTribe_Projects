import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from issues import storage
from issues.models import CriticalIssue, Issue, LowPriorityIssue, Reporter

REPORTER_FIELDS = ('id', 'name', 'email', 'team')
ISSUE_FIELDS = ('id', 'title', 'description', 'status', 'priority', 'reporter_id')


# ---------- helpers ----------

def _error(message, status):
    return JsonResponse({'error': message}, status=status)


def _parse_body(request, required_fields):
    """Parse the JSON body and check required fields. Returns (data, error_response)."""
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, _error('Request body must be valid JSON', 400)
    if not isinstance(data, dict):
        return None, _error('Request body must be a JSON object', 400)
    missing = [field for field in required_fields if field not in data]
    if missing:
        return None, _error(f"Missing required field(s): {', '.join(missing)}", 400)
    return data, None


def _parse_id_param(request):
    """Read ?id= from the URL. Returns (id_or_None, error_response)."""
    raw = request.GET.get('id')
    if raw is None:
        return None, None
    try:
        return int(raw), None
    except ValueError:
        return None, _error('id must be an integer', 400)


# ---------- reporters ----------

@csrf_exempt
def reporters(request):
    if request.method == 'GET':
        return get_reporters(request)
    if request.method == 'POST':
        return create_reporter(request)
    return _error('Method not allowed', 405)


def get_reporters(request):
    reporter_id, err = _parse_id_param(request)
    if err:
        return err

    all_reporters = storage.load(storage.REPORTERS_FILE)
    if reporter_id is None:
        return JsonResponse(all_reporters, safe=False, status=200)

    reporter = storage.find_by_id(all_reporters, reporter_id)
    if reporter is None:
        return _error('Reporter not found', 404)
    return JsonResponse(reporter, status=200)


def create_reporter(request):
    data, err = _parse_body(request, REPORTER_FIELDS)
    if err:
        return err

    reporter = Reporter(data['id'], data['name'], data['email'], data['team'])
    try:
        reporter.validate()
    except ValueError as e:
        return _error(str(e), 400)

    all_reporters = storage.load(storage.REPORTERS_FILE)
    if storage.find_by_id(all_reporters, reporter.id):
        return _error(f'Reporter with id {reporter.id} already exists', 409)

    all_reporters.append(reporter.to_dict())
    storage.save(storage.REPORTERS_FILE, all_reporters)
    return JsonResponse(reporter.to_dict(), status=201)


# ---------- issues ----------

@csrf_exempt
def issues(request):
    if request.method == 'GET':
        return get_issues(request)
    if request.method == 'POST':
        return create_issue(request)
    return _error('Method not allowed', 405)


def get_issues(request):
    issue_id, err = _parse_id_param(request)
    if err:
        return err

    all_issues = storage.load(storage.ISSUES_FILE)

    if issue_id is not None:
        issue = storage.find_by_id(all_issues, issue_id)
        if issue is None:
            return _error('Issue not found', 404)
        return JsonResponse(issue, status=200)

    status = request.GET.get('status')
    if status is not None:
        if status not in Issue.STATUSES:
            return _error(f"Invalid status. Must be one of: {', '.join(Issue.STATUSES)}", 400)
        all_issues = [issue for issue in all_issues if issue['status'] == status]

    return JsonResponse(all_issues, safe=False, status=200)


def create_issue(request):
    data, err = _parse_body(request, ISSUE_FIELDS)
    if err:
        return err

    args = [data[field] for field in ISSUE_FIELDS]
    if data['priority'] == 'critical':
        issue = CriticalIssue(*args)
    elif data['priority'] == 'low':
        issue = LowPriorityIssue(*args)
    else:
        issue = Issue(*args)

    try:
        issue.validate()
    except ValueError as e:
        return _error(str(e), 400)

    # Enforce the 1:many relationship: the reporter must exist.
    if storage.find_by_id(storage.load(storage.REPORTERS_FILE), issue.reporter_id) is None:
        return _error(f'Reporter with id {issue.reporter_id} does not exist', 400)

    all_issues = storage.load(storage.ISSUES_FILE)
    if storage.find_by_id(all_issues, issue.id):
        return _error(f'Issue with id {issue.id} already exists', 409)

    all_issues.append(issue.to_dict())
    storage.save(storage.ISSUES_FILE, all_issues)

    response_data = issue.to_dict()
    response_data['message'] = issue.describe()
    return JsonResponse(response_data, status=201)
