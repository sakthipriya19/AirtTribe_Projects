"""
Plain-Python OOP models for DevTrack.

These are intentionally NOT Django ORM models: data is persisted in JSON files
(see issues/storage.py). The classes own validation and serialisation so the
views stay thin.
"""
from abc import ABC, abstractmethod
from datetime import datetime


class BaseEntity(ABC):
    """Common contract for every entity: it can validate itself and turn into a dict."""

    @abstractmethod
    def validate(self):
        pass

    def to_dict(self):
        return {
            key: value
            for key, value in self.__dict__.items()
        }


class Reporter(BaseEntity):
    def __init__(self, id, name, email, team):
        self.id = id
        self.name = name
        self.email = email
        self.team = team

    def validate(self):
        if not isinstance(self.id, int) or isinstance(self.id, bool) or self.id < 1:
            raise ValueError('ID must be a positive integer')
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError('Name cannot be empty')
        if not isinstance(self.email, str) or '@' not in self.email:
            raise ValueError('Invalid email')
        if not isinstance(self.team, str) or not self.team.strip():
            raise ValueError('Team cannot be empty')


class Issue(BaseEntity):
    STATUSES = ('open', 'in_progress', 'resolved', 'closed')
    PRIORITIES = ('low', 'medium', 'high', 'critical')

    def __init__(self, id, title, description, status, priority, reporter_id, created_at=None):
        self.id = id
        self.title = title
        self.description = description
        self.status = status
        self.priority = priority
        self.reporter_id = reporter_id
        self.created_at = created_at or str(datetime.now())

    def validate(self):
        if not isinstance(self.id, int) or isinstance(self.id, bool) or self.id < 1:
            raise ValueError('ID must be a positive integer')
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError('Title cannot be empty')
        if not isinstance(self.description, str):
            raise ValueError('Description must be a string')
        if self.status not in self.STATUSES:
            raise ValueError(f"Invalid status. Must be one of: {', '.join(self.STATUSES)}")
        if self.priority not in self.PRIORITIES:
            raise ValueError(f"Invalid priority. Must be one of: {', '.join(self.PRIORITIES)}")
        if not isinstance(self.reporter_id, int) or isinstance(self.reporter_id, bool):
            raise ValueError('reporter_id must be an integer')

    def describe(self):
        return f"{self.title} [{self.priority}]"


class CriticalIssue(Issue):
    def describe(self):
        return f"[URGENT] {self.title} — needs immediate attention"


class LowPriorityIssue(Issue):
    def describe(self):
        return f"{self.title} — low priority, handle when free"
