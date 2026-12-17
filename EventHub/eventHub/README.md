# EventHub

A backend API for a simple event ticketing platform, built with Django and Django REST Framework. Users can browse events, reserve seats and cancel reservations.

## How to run

```bash
# 1. Create and activate a virtual environment
python -m venv env
env\Scripts\activate          # Windows
# source env/bin/activate     # macOS / Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Apply migrations
python manage.py migrate

# 4. Start the server
python manage.py runserver
```

The API is served at `http://127.0.0.1:8000/api/`. Open that URL in a browser to use DRF's browsable API.

Run the tests with:

```bash
python manage.py test events
```

## Endpoints

### Events

| Method | URL | What it does |
|---|---|---|
| GET | `/api/events/` | List all events, ordered by date |
| GET | `/api/events/?status=upcoming` | List events with a given status (`upcoming`, `ongoing`, `completed`, `cancelled`) |
| GET | `/api/events/?venue=bangalore` | List events whose venue contains the text (case-insensitive) |
| POST | `/api/events/` | Create an event |
| GET | `/api/events/{id}/` | Get one event, including `reservations_count` (confirmed reservations only) |
| PUT / PATCH | `/api/events/{id}/` | Update an event. `available_seats` can't exceed `total_seats` |
| DELETE | `/api/events/{id}/` | Delete an event and its reservations |

### Reservations

| Method | URL | What it does |
|---|---|---|
| GET | `/api/reservations/` | List all reservations, newest first |
| GET | `/api/reservations/?event_id=1` | List the reservations for one event |
| POST | `/api/reservations/` | Reserve seats. Takes the seats off the event's `available_seats` |
| GET | `/api/reservations/{id}/` | Get one reservation |
| PUT / PATCH | `/api/reservations/{id}/` | Update the attendee's name or email. The event and seat count can't be changed |
| DELETE | `/api/reservations/{id}/` | Delete a reservation. A confirmed reservation's seats go back to the event |
| POST | `/api/reservations/{id}/cancel/` | Cancel a reservation and return its seats to the event. No request body |

A reservation is rejected with **400 Bad Request** if:

- `seats_reserved` is less than 1
- the event is `completed` or `cancelled`
- more seats are requested than are available, for example `{"non_field_errors": ["Only 1 seat(s) available."]}`

Cancelling a reservation that is already cancelled returns `400 {"error": "Already cancelled."}`.

### Sample requests

Create an event: `POST /api/events/`

```json
{
  "title": "PyCon India 2025",
  "venue": "NIMHANS Convention Centre, Bangalore",
  "date": "2025-09-20",
  "total_seats": 500,
  "available_seats": 500,
  "status": "upcoming"
}
```

Reserve seats: `POST /api/reservations/`

```json
{
  "event": 1,
  "attendee_name": "Priya Sharma",
  "attendee_email": "priya@example.com",
  "seats_reserved": 2
}
```

## Postman screenshots

### Create event (201 Created)

![Create event](screenshots/201_created.png)

### Successful reservation (201 Created)

![Successful reservation](screenshots/reservation_201.png)

### Overbooking failure (400 Bad Request)

![Overbooking failure](screenshots/reservation_400.png)

### Successful cancellation

![Successful cancellation](screenshots/cancel_200.png)

## Request logging

`events/middleware.py` contains `RequestLoggingMiddleware`, which logs the method, path, status code and time taken for every request:

```
[2026-12-13 17:54:18,887] INFO POST /api/reservations/ - 201 - 0.04s
```

Django doesn't print `INFO` logs by default, so `settings.py` has a `LOGGING` block that sends the `events` logger's output to the console.

## Design decision: a reservation's seat count is fixed once it's booked

The brief puts the seat bookkeeping in two places: `create()` takes seats off the event, and the `cancel` action gives them back. A `ModelViewSet` also has update and delete endpoints, though, and by default they would skip that bookkeeping:

- A `PATCH` changing `seats_reserved` from 1 to 50 would hand out 49 seats without checking availability or updating the event.
- A `DELETE` on a confirmed reservation would remove it without giving its seats back, so those seats would be lost.

I fixed both:

1. **Updates can't change `event` or `seats_reserved`.** `ReservationSerializer.validate()` rejects those changes on an existing reservation. Only the attendee's name and email can be edited. To change the seat count, cancel the reservation and make a new one, which goes through the normal availability checks.
2. **Deleting a confirmed reservation gives its seats back.** `ReservationViewSet.perform_destroy()` adds the seats back before deleting. A cancelled reservation's seats were already returned, so they aren't added a second time.

With these changes, every way of creating or removing a reservation keeps `available_seats` correct, and seats are only ever handed out by `create()`, after its checks.

I also changed `EventSerializer.validate()` to use the stored value when a `PATCH` sends only one of `total_seats` or `available_seats`. Otherwise a `PATCH` with just `{"available_seats": 600}` would compare 600 with 0 instead of the event's real total.

As the brief says, the seat deduction isn't protected against two requests arriving at the same moment. A production system would wrap it in `transaction.atomic()` with `select_for_update()` on the event row.
