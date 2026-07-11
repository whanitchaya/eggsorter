EGG_SIZE_CHOICES = [
    (0, "เบอร์ 0 (70 กรัมขึ้นไป)"),
    (1, "เบอร์ 1 (65 - 69 กรัม)"),
    (2, "เบอร์ 2 (60 - 64 กรัม)"),
    (3, "เบอร์ 3 (55 - 59 กรัม)"),
    (4, "เบอร์ 4 (50 - 54 กรัม)"),
    (5, "เบอร์ 5 (45 - 49 กรัม)"),
    (6, "เบอร์ 6 (ต่ำกว่า 45 กรัม)"),
]

EGG_SIZE_REGISTER_ROWS = [
    {"register": 0, "size": "เบอร์ 0", "weight": "70 กรัมขึ้นไป"},
    {"register": 1, "size": "เบอร์ 1", "weight": "65 - 69 กรัม"},
    {"register": 2, "size": "เบอร์ 2", "weight": "60 - 64 กรัม"},
    {"register": 3, "size": "เบอร์ 3", "weight": "55 - 59 กรัม"},
    {"register": 4, "size": "เบอร์ 4", "weight": "50 - 54 กรัม"},
    {"register": 5, "size": "เบอร์ 5", "weight": "45 - 49 กรัม"},
    {"register": 6, "size": "เบอร์ 6", "weight": "ต่ำกว่า 45 กรัม"},
]

BIG_EGG_MAX_SIZE = 2
DASHBOARD_PAGE_SIZE = 25
RECENT_BIG_EGG_LIMIT = 12
RECENT_IMPORT_LIMIT = 5
MODBUS_IMPORT_LIMIT = 10
