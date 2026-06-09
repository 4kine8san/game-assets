UPDATE masters SET sort_order = 21 WHERE master_type = 'hardware' AND value = 'other';

INSERT INTO masters (master_type, value, label, sort_order)
VALUES ('hardware', 'NEOGEO', 'NEOGEO', 20)
ON CONFLICT (master_type, value) DO NOTHING;