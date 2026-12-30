
# Events/Anwesenheit/anwesenheitslisten.py

CATEGORY_ID = "anwesenheitslisten"
CATEGORY_TITLE = "Anwesenheitslisten"
BANNER = "Anwesenheit/anwesenheitslisten.png"

EVENTS = (
    {'id': 'saison2_anwesenheit', 'name': 'Anwesenheitsliste zum Update für Saison 2', 'start': '2026-12-16', 'end': '2027-03-10', 'date_label': '16.12.2026–10.03.2027', 'custom_id': 'event:details:saison2_anwesenheit', 'maintenance': True},
    {'id': 'chronik_zweite_reise', 'name': 'Chronik der zweiten Reise', 'start': '2026-12-16', 'end': '2027-01-20', 'date_label': '16.12.2026–20.01.2027', 'custom_id': 'event:details:chronik_zweite_reise', 'maintenance': True},
    {'id': 'wundervoller_winter', 'name': 'Beginn eines wundervollen Winters', 'start': '2026-12-16', 'end': '2027-01-06', 'date_label': '16.12.2026–06.01.2027', 'custom_id': 'event:details:wundervoller_winter', 'maintenance': True},
    {'id': 'frohes_winterfest', 'name': 'Frohes Winterfest', 'start': '2026-12-16', 'end': '2026-12-30', 'date_label': '16.12.2026–30.12.2026', 'custom_id': 'event:details:frohes_winterfest', 'maintenance': True},
    {'id': 'neue_reise_des_lichts', 'name': '2027: Eine neue Reise des Lichts', 'start': '2026-12-30', 'end': '2027-02-03', 'date_label': '30.12.2026–03.02.2027', 'custom_id': 'event:details:neue_reise_des_lichts', 'maintenance': True},
)



def buttons():
    return [{"type": 1, "components": [{"type": 2, "style": 2, "label": f'{event["name"]} · {event["date_label"]}', "custom_id": event["custom_id"]} for event in EVENTS]}]


def get_event(custom_id):
    return next((event for event in EVENTS if event["custom_id"] == custom_id), None)
