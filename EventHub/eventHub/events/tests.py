from rest_framework.test import APITestCase

from .models import Event, Reservation


class EventHubAPITests(APITestCase):
    def setUp(self):
        self.event = Event.objects.create(
            title='PyCon India 2025',
            venue='NIMHANS Convention Centre, Bangalore',
            date='2025-09-20',
            total_seats=3,
            available_seats=3,
            status='upcoming',
        )

    def reserve(self, seats, event=None):
        return self.client.post('/api/reservations/', {
            'event': (event or self.event).id,
            'attendee_name': 'Priya Sharma',
            'attendee_email': 'priya@example.com',
            'seats_reserved': seats,
        }, format='json')

    def test_create_event(self):
        res = self.client.post('/api/events/', {
            'title': 'DjangoCon', 'venue': 'Chennai Trade Centre', 'date': '2025-10-01',
            'total_seats': 100, 'available_seats': 100, 'status': 'upcoming',
        }, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['reservations_count'], 0)

    def test_event_available_cannot_exceed_total(self):
        res = self.client.post('/api/events/', {
            'title': 'X', 'venue': 'Y', 'date': '2025-10-01',
            'total_seats': 10, 'available_seats': 11,
        }, format='json')
        self.assertEqual(res.status_code, 400)

    def test_filter_events(self):
        Event.objects.create(title='Old', venue='Mumbai', date='2024-01-01',
                             total_seats=10, available_seats=10, status='completed')
        self.assertEqual(len(self.client.get('/api/events/').data), 2)
        self.assertEqual(len(self.client.get('/api/events/?status=completed').data), 1)
        self.assertEqual(len(self.client.get('/api/events/?venue=bangalore').data), 1)

    def test_reservation_deducts_seats(self):
        res = self.reserve(2)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['status'], 'confirmed')
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 1)

    def test_overbooking_returns_400(self):
        self.reserve(2)
        res = self.reserve(2)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data['non_field_errors'], ['Only 1 seat(s) available.'])

    def test_cannot_reserve_for_completed_event(self):
        self.event.status = 'completed'
        self.event.save()
        self.assertEqual(self.reserve(1).status_code, 400)

    def test_cancel_restores_seats(self):
        rid = self.reserve(2).data['id']
        res = self.client.post(f'/api/reservations/{rid}/cancel/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['status'], 'cancelled')
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 3)
        # second cancel is rejected and seats are not double-restored
        self.assertEqual(self.client.post(f'/api/reservations/{rid}/cancel/').status_code, 400)
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 3)

    def test_filter_reservations_by_event(self):
        other = Event.objects.create(title='O', venue='V', date='2025-11-01',
                                     total_seats=5, available_seats=5)
        self.reserve(1)
        self.reserve(1, event=other)
        res = self.client.get(f'/api/reservations/?event_id={other.id}')
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]['event'], other.id)

    def test_cannot_change_seats_via_update(self):
        rid = self.reserve(1).data['id']
        res = self.client.patch(f'/api/reservations/{rid}/', {'seats_reserved': 3}, format='json')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Reservation.objects.get(id=rid).seats_reserved, 1)

    def test_middleware_logs_request(self):
        with self.assertLogs('events.middleware', level='INFO') as logs:
            self.client.get('/api/events/')
        self.assertIn('GET /api/events/ - 200', logs.output[0])
